#include "ei_wrapper.h"
#include "edge-impulse-sdk/classifier/ei_run_classifier.h"
#include "main.h"
#include "usbd_cdc_if.h"
#include "crc.h"
#include <stdio.h>
#include <string.h>
#include <stdarg.h>
#include <stdlib.h>

// Forward declarations of ring buffer functions from audio_pipeline.c
extern "C" {
    int16_t audio_ring_buffer_get_sample(uint32_t index);
    uint32_t audio_ring_buffer_get_count(void);
    void audio_ring_buffer_clear(void);
}

// System state machine variables
enum SystemState {
    STATE_LOCKED,
    STATE_UNLOCKED,
    STATE_PENALTY
};

static SystemState current_state = STATE_LOCKED;
static uint32_t penalty_start_time = 0;
static uint32_t consecutive_failures = 0;
static volatile bool run_inference_requested = false;
static uint32_t message_counter = 0;

// Helper to calculate signature using hardware CRC32
static uint32_t compute_signature(uint32_t command_id, uint32_t counter) {
    uint32_t data[3] = { command_id, counter, 0x51554E47 }; // QUNG pre-shared key
    return HAL_CRC_Calculate(&hcrc, data, 3);
}

// Helper to calculate Zero Crossing Rate (ZCR) and Short-Time Energy (STE)
static void calculate_spectral_metrics(uint32_t *out_zcr, uint32_t *out_ste) {
    uint32_t zcr_count = 0;
    uint64_t energy_sum = 0;
    int16_t prev_sample = audio_ring_buffer_get_sample(0);

    for (uint32_t i = 0; i < 40000; i++) {
        int16_t sample = audio_ring_buffer_get_sample(i);
        energy_sum += abs(sample);
        if (i > 0) {
            if ((prev_sample >= 0 && sample < 0) || (prev_sample < 0 && sample >= 0)) {
                zcr_count++;
            }
        }
        prev_sample = sample;
    }
    *out_zcr = zcr_count;
    *out_ste = (uint32_t)(energy_sum / 40000);
}

// Helper to print float as whole and fractional parts (4 decimal places) without using %f
static void format_double_to_str(char *buf, float val) {
    if (val < 0) {
        *buf++ = '-';
        val = -val;
    }
    int32_t whole = (int32_t)val;
    int32_t frac = (int32_t)((val - (float)whole) * 10000.0f + 0.5f);
    if (frac >= 10000) {
        whole++;
        frac -= 10000;
    }
    sprintf(buf, "%ld.%04ld", (long)whole, (long)frac);
}

// Custom blocking USB CDC printing helpers to prevent static buffer corruption
void ei_printf(const char *format, ...) {
    static char buf[256];
    va_list args;
    va_start(args, format);
    int len = vsnprintf(buf, sizeof(buf), format, args);
    va_end(args);

    if (len > 0) {
        // Wait until previous transmission is complete
        uint32_t t = HAL_GetTick();
        while (1) {
            extern USBD_HandleTypeDef hUsbDeviceFS;
            USBD_CDC_HandleTypeDef *hcdc = (USBD_CDC_HandleTypeDef*)hUsbDeviceFS.pClassData;
            if (hcdc == NULL || hcdc->TxState == 0) {
                break;
            }
            if (HAL_GetTick() - t > 50) break; // Timeout
        }

        // Transmit current buffer
        CDC_Transmit_FS((uint8_t*)buf, len);

        // Wait until this transmission is fully finished before returning
        t = HAL_GetTick();
        while (1) {
            extern USBD_HandleTypeDef hUsbDeviceFS;
            USBD_CDC_HandleTypeDef *hcdc = (USBD_CDC_HandleTypeDef*)hUsbDeviceFS.pClassData;
            if (hcdc == NULL || hcdc->TxState == 0) {
                break;
            }
            if (HAL_GetTick() - t > 50) break;
        }
    }
}

void ei_printf_float(float f) {
    char str_f[16];
    format_double_to_str(str_f, f);
    ei_printf("%s", str_f);
}

// Callback for Edge Impulse to fetch PCM audio data from our ring buffer
static int ei_get_audio_data(size_t offset, size_t length, float *out_ptr) {
    for (size_t i = 0; i < length; i++) {
        out_ptr[i] = (float)audio_ring_buffer_get_sample(offset + i);
    }
    return 0;
}

// Function to dump 80 KB raw binary audio data over USB CDC in chunks of 512 bytes
static void dump_audio_pcm(float score_vn, float score_en, float score_de, float score_noise, float score_unknown) {
    uint32_t total_samples = audio_ring_buffer_get_count();
    
    // 1. Send Header
    char str_vn[16], str_en[16], str_de[16], str_noise[16], str_unknown[16];
    format_double_to_str(str_vn, score_vn);
    format_double_to_str(str_en, score_en);
    format_double_to_str(str_de, score_de);
    format_double_to_str(str_noise, score_noise);
    format_double_to_str(str_unknown, score_unknown);

    ei_printf("START_AUDIO_DUMP:%s:%s:%s:%s:%s:%lu\n",
               str_vn, str_en, str_de, str_noise, str_unknown, (unsigned long)total_samples);
    
    // 2. Send PCM data in chunks of 256 samples (512 bytes)
    static int16_t chunk_buf[256];
    uint32_t samples_sent = 0;
    
    while (samples_sent < total_samples) {
        uint32_t to_send = total_samples - samples_sent;
        if (to_send > 256) {
            to_send = 256;
        }
        
        // Wait until USB CDC is free before we modify chunk_buf
        uint32_t start_t = HAL_GetTick();
        while (1) {
            extern USBD_HandleTypeDef hUsbDeviceFS;
            USBD_CDC_HandleTypeDef *hcdc = (USBD_CDC_HandleTypeDef*)hUsbDeviceFS.pClassData;
            if (hcdc == NULL || hcdc->TxState == 0) {
                break;
            }
            if (HAL_GetTick() - start_t > 50) {
                ei_printf("ERR: USB CDC transmission timeout\n");
                return;
            }
            HAL_Delay(1);
        }
        
        // Fill buffer
        for (uint32_t i = 0; i < to_send; i++) {
            chunk_buf[i] = audio_ring_buffer_get_sample(samples_sent + i);
        }
        
        // Transmit chunk
        CDC_Transmit_FS((uint8_t*)chunk_buf, to_send * sizeof(int16_t));
        
        samples_sent += to_send;
        HAL_Delay(1); // Short delay to yield CPU
    }
    
    // Wait for the last chunk to finish transmitting before sending footer
    uint32_t start_t = HAL_GetTick();
    while (1) {
        extern USBD_HandleTypeDef hUsbDeviceFS;
        USBD_CDC_HandleTypeDef *hcdc = (USBD_CDC_HandleTypeDef*)hUsbDeviceFS.pClassData;
        if (hcdc == NULL || hcdc->TxState == 0) {
            break;
        }
        if (HAL_GetTick() - start_t > 50) break;
        HAL_Delay(1);
    }
    
    // 3. Send Footer
    ei_printf("\nEND_AUDIO_DUMP\n");
}

// Initialize states and reset LEDs
extern "C" void ei_wrapper_init(void) {
    current_state = STATE_LOCKED;
    consecutive_failures = 0;
    run_inference_requested = false;
    message_counter = 0;
    
    // Initial LED State: Green OFF, Red OFF, Orange OFF, Blue OFF
    HAL_GPIO_WritePin(GPIOD, LD4_Pin, GPIO_PIN_RESET); // Green (PD12)
    HAL_GPIO_WritePin(GPIOD, LD3_Pin, GPIO_PIN_RESET); // Orange (PD13)
    HAL_GPIO_WritePin(GPIOD, LD5_Pin, GPIO_PIN_RESET); // Red (PD14)
    HAL_GPIO_WritePin(GPIOD, LD6_Pin, GPIO_PIN_RESET); // Blue (PD15)
    
    // Send authenticated boot packet (command_id = 0, counter = 0)
    uint32_t sig = compute_signature(0, 0);
    ei_printf("SYSTEM_BOOT:0:0x%08lX\n", (unsigned long)sig);
}

// Request to run inference from the audio pipeline (C context)
extern "C" void ei_wrapper_run_inference(void) {
    if (current_state == STATE_LOCKED) {
        run_inference_requested = true;
    }
}

// Main execution loop called from while(1) in main.c
extern "C" void ei_wrapper_update(void) {
    // 1. Check User Button (B1 / PA0) to manually lock the door
    if (HAL_GPIO_ReadPin(GPIOA, B1_Pin) == GPIO_PIN_SET) {
        HAL_Delay(50); // Debounce
        if (HAL_GPIO_ReadPin(GPIOA, B1_Pin) == GPIO_PIN_SET) {
            if (current_state == STATE_UNLOCKED) {
                current_state = STATE_LOCKED;
                consecutive_failures = 0;
                
                // LED mapping: Lock door -> Green LED OFF, Red LED OFF
                HAL_GPIO_WritePin(GPIOD, LD4_Pin, GPIO_PIN_RESET); // Green OFF
                HAL_GPIO_WritePin(GPIOD, LD5_Pin, GPIO_PIN_RESET); // Red OFF
                
                message_counter++;
                uint32_t sig = compute_signature(2, message_counter); // command_id = 2 (DOOR_LOCKED)
                ei_printf("DOOR_LOCKED:%lu:0x%08lX\n", (unsigned long)message_counter, (unsigned long)sig);
            }
            // Wait for release
            while (HAL_GPIO_ReadPin(GPIOA, B1_Pin) == GPIO_PIN_SET);
        }
    }



    // 2. Handle Penalty Lockout Timeout
    if (current_state == STATE_PENALTY) {
        if (HAL_GetTick() - penalty_start_time >= 3000) {
            current_state = STATE_LOCKED;
            consecutive_failures = 0;
            HAL_GPIO_WritePin(GPIOD, LD5_Pin, GPIO_PIN_RESET); // Red LED OFF
            ei_printf("PENALTY_EXPIRED: Lockout cleared. System listening...\n");
        }
        run_inference_requested = false;
        return;
    }

    // 3. Process Inference Request
    if (run_inference_requested) {
        run_inference_requested = false;
        if (current_state != STATE_LOCKED) {
            return; // Skip inference if already unlocked or in penalty
        }
        
        if (audio_ring_buffer_get_count() < 40000) {
            return; // Ring buffer not fully populated (needs 2.5s)
        }
        
        signal_t signal;
        signal.total_length = 40000;
        signal.get_data = &ei_get_audio_data;
        
        ei_impulse_result_t result = { 0 };
        
        // Execute Edge Impulse classifier
        EI_IMPULSE_ERROR res = run_classifier(&signal, &result, false);
        if (res != EI_IMPULSE_OK) {
            ei_printf("ERR: Failed to run classifier (%d)\n", res);
            return;
        }
        
        // Extract scores
        float score_vn = 0.0f;
        float score_en = 0.0f;
        float score_de = 0.0f;
        float score_noise = 0.0f;
        float score_unknown = 0.0f;
        
        for (size_t ix = 0; ix < EI_CLASSIFIER_LABEL_COUNT; ix++) {
            if (strcmp(result.classification[ix].label, "vung_oi_mo_ra_vn") == 0) {
                score_vn = result.classification[ix].value;
            } else if (strcmp(result.classification[ix].label, "open_sesame_en") == 0) {
                score_en = result.classification[ix].value;
            } else if (strcmp(result.classification[ix].label, "sesam_oeffne_dich_de") == 0) {
                score_de = result.classification[ix].value;
            } else if (strcmp(result.classification[ix].label, "noise") == 0) {
                score_noise = result.classification[ix].value;
            } else if (strcmp(result.classification[ix].label, "unknown") == 0) {
                score_unknown = result.classification[ix].value;
            }
        }
        
        // Find best score among target keywords
        float best_keyword_score = score_vn;
        if (score_en > best_keyword_score) best_keyword_score = score_en;
        if (score_de > best_keyword_score) best_keyword_score = score_de;
        
        char str_vn[16], str_en[16], str_de[16], str_noise[16], str_unknown[16];
        format_double_to_str(str_vn, score_vn);
        format_double_to_str(str_en, score_en);
        format_double_to_str(str_de, score_de);
        format_double_to_str(str_noise, score_noise);
        format_double_to_str(str_unknown, score_unknown);
        
        ei_printf("INF: vn:%s en:%s de:%s noise:%s unknown:%s (dsp:%dms nn:%dms)\n",
                   str_vn, str_en, str_de, str_noise, str_unknown,
                   result.timing.dsp, result.timing.classification);
        
        // Check activation
        if (best_keyword_score >= 0.85f) {
            // CONFIDENT SUCCESS
            current_state = STATE_UNLOCKED;
            consecutive_failures = 0;
            
            // LED mapping: Open -> Green LED ON, Red LED OFF
            HAL_GPIO_WritePin(GPIOD, LD4_Pin, GPIO_PIN_SET);   // Green ON
            HAL_GPIO_WritePin(GPIOD, LD5_Pin, GPIO_PIN_RESET); // Red OFF
            
            char str_best[16];
            format_double_to_str(str_best, best_keyword_score);
            
            message_counter++;
            uint32_t sig = compute_signature(1, message_counter); // command_id = 1 (DOOR_UNLOCKED)
            ei_printf("DOOR_UNLOCKED:%lu:0x%08lX:%s\n", (unsigned long)message_counter, (unsigned long)sig, str_best);
            
            // Dump success audio
            dump_audio_pcm(score_vn, score_en, score_de, score_noise, score_unknown);
            
        } else {
            // FAILED ATTEMPT
            consecutive_failures++;
            
            uint32_t zcr = 0;
            uint32_t ste = 0;
            calculate_spectral_metrics(&zcr, &ste);
            
            const char *reason = "unknown";
            if (best_keyword_score >= 0.50f) {
                reason = "mispronunciation";
            } else if (score_unknown > 0.50f) {
                reason = "incorrect_passphrase";
            } else {
                reason = "noise";
            }
            
            char str_best[16];
            format_double_to_str(str_best, best_keyword_score);
            
            message_counter++;
            uint32_t sig = compute_signature(3, message_counter); // command_id = 3 (DOOR_REJECTED)
            ei_printf("DOOR_REJECTED:%lu:0x%08lX:%s:%s:%lu:%lu\n",
                      (unsigned long)message_counter,
                      (unsigned long)sig,
                      reason,
                      str_best,
                      (unsigned long)zcr,
                      (unsigned long)ste);
            
            // Conditional dump for near-matches (>=50%)
            if (best_keyword_score >= 0.50f) {
                dump_audio_pcm(score_vn, score_en, score_de, score_noise, score_unknown);
            }
            
            // Lockout penalty triggers at 5 failed attempts
            if (consecutive_failures >= 5) {
                current_state = STATE_PENALTY;
                penalty_start_time = HAL_GetTick();
                
                // LED mapping: Penalty lockout -> Red LED ON
                HAL_GPIO_WritePin(GPIOD, LD5_Pin, GPIO_PIN_SET); // Red ON
                
                ei_printf("SYSTEM_LOCKOUT: 3-second penalty active\n");
            }
        }
    }
}
