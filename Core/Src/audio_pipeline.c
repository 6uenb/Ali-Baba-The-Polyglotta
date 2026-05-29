#include "audio_pipeline.h"
#include "i2s.h"
#include "usbd_cdc_if.h"
#include "pdm2pcm.h"
#include <stdlib.h>  // For abs()
#include <string.h>  // For strlen()

#define PDM_BUFFER_SIZE 2048
#define PCM_BUFFER_SIZE 256

static uint16_t pdm_buffer[PDM_BUFFER_SIZE];
static int16_t pcm_buffer[PCM_BUFFER_SIZE];
static volatile uint8_t pdm_half_ready = 0;
static volatile uint8_t pdm_data_ready = 0;

// ---- 2nd-Order Butterworth High-Pass Filter (Fc = 150Hz @ Fs = 16kHz) ----
#define IIR_B0 ( 0.95920315f)
#define IIR_B1 (-1.91840630f)
#define IIR_B2 ( 0.95920315f)
#define IIR_A1 ( 1.91674122f)
#define IIR_A2 (-0.92007138f)

static float iir_w1 = 0.0f;
static float iir_w2 = 0.0f;

static void audio_filter_apply(int16_t *samples, uint32_t n_samples) {
    float w1 = iir_w1;
    float w2 = iir_w2;

    for (uint32_t i = 0; i < n_samples; i++) {
        float x = (float)samples[i];
        float w0 = x + IIR_A1 * w1 + IIR_A2 * w2;
        float y = IIR_B0 * w0 + IIR_B1 * w1 + IIR_B2 * w2;

        w2 = w1;
        w1 = w0;

        if (y > 32767.0f) {
            y = 32767.0f;
        } else if (y < -32768.0f) {
            y = -32768.0f;
        }
        samples[i] = (int16_t)y;
    }

    iir_w1 = w1;
    iir_w2 = w2;
}

// ---- Voice Activity Detection (VAD) ----
#define VAD_THRESHOLD 1000
#define VAD_HANGOVER_BLOCKS 50  // ~400ms hangover (50 blocks * 128 samples = 6400 samples)

static uint32_t vad_hangover_counter = 0;
static uint8_t vad_active = 0;
static int32_t vad_last_energy = 0;

static uint8_t audio_vad_process(const int16_t *samples, uint32_t n_samples) {
    int32_t sum = 0;
    for (uint32_t i = 0; i < n_samples; i++) {
        sum += abs(samples[i]);
    }
    vad_last_energy = sum / n_samples;

    if (vad_last_energy > VAD_THRESHOLD) {
        vad_hangover_counter = VAD_HANGOVER_BLOCKS;
        vad_active = 1;
    } else {
        if (vad_hangover_counter > 0) {
            vad_hangover_counter--;
        } else {
            vad_active = 0;
        }
    }
    return vad_active;
}

uint8_t audio_vad_is_active(void) {
    return vad_active;
}

int32_t audio_vad_get_last_energy(void) {
    return vad_last_energy;
}

// ---- Inference Ring Buffer (40,000 samples / 2.5s) ----
#define INFERENCE_BUFFER_SIZE 40000
#define VIRTUAL_CCM_SIZE      30000
#define VIRTUAL_SRAM_SIZE     10000  // INFERENCE_BUFFER_SIZE - VIRTUAL_CCM_SIZE

// Place 60 KB in core-coupled CCMRAM
__attribute__((section(".ccmram")))
static int16_t ccm_buffer[VIRTUAL_CCM_SIZE];

// Place 20 KB in general SRAM1
static int16_t sram_buffer[VIRTUAL_SRAM_SIZE];

static uint32_t inference_ring_write_idx = 0;
static uint32_t inference_ring_count = 0;

static void virtual_array_set(uint32_t idx, int16_t val) {
    if (idx < VIRTUAL_CCM_SIZE) {
        ccm_buffer[idx] = val;
    } else {
        sram_buffer[idx - VIRTUAL_CCM_SIZE] = val;
    }
}

static int16_t virtual_array_get(uint32_t idx) {
    if (idx < VIRTUAL_CCM_SIZE) {
        return ccm_buffer[idx];
    } else {
        return sram_buffer[idx - VIRTUAL_CCM_SIZE];
    }
}

void audio_ring_buffer_push(const int16_t *samples, uint32_t len) {
    for (uint32_t i = 0; i < len; i++) {
        virtual_array_set(inference_ring_write_idx, samples[i]);
        inference_ring_write_idx++;
        if (inference_ring_write_idx >= INFERENCE_BUFFER_SIZE) {
            inference_ring_write_idx = 0;
        }
        if (inference_ring_count < INFERENCE_BUFFER_SIZE) {
            inference_ring_count++;
        }
    }
}

int16_t audio_ring_buffer_get_sample(uint32_t index) {
    if (index >= inference_ring_count) {
        return 0;
    }
    uint32_t start_idx = 0;
    if (inference_ring_count >= INFERENCE_BUFFER_SIZE) {
        start_idx = inference_ring_write_idx;
    }
    uint32_t real_idx = (start_idx + index) % INFERENCE_BUFFER_SIZE;
    return virtual_array_get(real_idx);
}

uint32_t audio_ring_buffer_get_count(void) {
    return inference_ring_count;
}

void audio_ring_buffer_clear(void) {
    inference_ring_write_idx = 0;
    inference_ring_count = 0;
}

// Forward declaration of C++ wrapper trigger
void ei_wrapper_run_inference(void);

// ---- Core Audio Pipeline Interface ----
void audio_pipeline_init(void) {
    HAL_I2S_Receive_DMA(&hi2s2, pdm_buffer, PDM_BUFFER_SIZE);
}

static uint8_t prev_vad_active = 0;
static uint32_t vad_active_block_count = 0;

static void audio_pipeline_process_block(uint8_t half) {
    /*
     * half == 0: DMA completed first half (offset 0 -> 1023)
     *            -> decode to pcm_buffer[0..127]
     * half == 1: DMA completed second half (offset 1024 -> 2047)
     *            -> decode to pcm_buffer[128..255]
     */
    uint16_t *pdm_src = half ? &pdm_buffer[1024] : &pdm_buffer[0];
    int16_t *pcm_dest = half ? &pcm_buffer[128] : &pcm_buffer[0];

    // Phase 1: Decimation from PDM to PCM
    MX_PDM2PCM_ProcessHalf(pdm_src, (uint16_t*)pcm_dest);

    // Phase 2: Apply High-Pass filter in-place (Fc=150Hz)
    audio_filter_apply(pcm_dest, 128);

    // Phase 3: Run Voice Activity Detection (VAD)
    uint8_t active = audio_vad_process(pcm_dest, 128);

    // Update Orange LED (PD13 / LD3) based on VAD activity
    HAL_GPIO_WritePin(GPIOD, LD3_Pin, active ? GPIO_PIN_SET : GPIO_PIN_RESET);

    // Phase 4: Push filtered samples into the inference ring buffer
    audio_ring_buffer_push(pcm_dest, 128);

    // Phase 5: Trigger Edge Impulse inference when speech is active/finishing
    if (active) {
        vad_active_block_count++;
        // Trigger inference every ~250ms of continuous active speech (31 blocks * 8ms = ~248ms)
        if (vad_active_block_count >= 31) {
            vad_active_block_count = 0;
            ei_wrapper_run_inference();
        }
    } else {
        // Transition from Active -> Inactive (finished speaking): run final inference
        if (prev_vad_active == 1) {
            ei_wrapper_run_inference();
        }
        vad_active_block_count = 0;
    }
    prev_vad_active = active;
}

void audio_pdm_half_callback(void) {
    audio_pipeline_process_block(0);
}

void audio_pdm_full_callback(void) {
    HAL_GPIO_TogglePin(GPIOD, GPIO_PIN_15);  // LED xanh dương (LD6) nhấp nháy báo ngắt DMA
    audio_pipeline_process_block(1);
}

void audio_pipeline_process(void) {
    // Xử lý âm thanh được thực hiện hoàn toàn trong ngắt DMA để tránh mất gói âm thanh trong lúc nhận dạng mô hình.
}
