#include "audio_pipeline.h"
#include "i2s.h"
#include "usbd_cdc_if.h"

#define PDM_BUFFER_SIZE 512

static uint16_t pdm_buffer[PDM_BUFFER_SIZE];
static volatile uint8_t pdm_half_ready = 0;
static volatile uint8_t pdm_data_ready = 0;

void audio_pipeline_init(void) {
    HAL_I2S_Receive_DMA(&hi2s2, pdm_buffer, PDM_BUFFER_SIZE);

}

void audio_pdm_half_callback(void) {
    pdm_half_ready = 0;
    HAL_GPIO_TogglePin(GPIOD, GPIO_PIN_13);  // LED cam toggle mỗi callback
    pdm_data_ready = 1;
}

void audio_pdm_full_callback(void) {
    pdm_half_ready = 1;
    pdm_data_ready = 1;
}

void audio_pipeline_process(void) {
    if (!pdm_data_ready) return;
    pdm_data_ready = 0;

    uint16_t *chunk = pdm_half_ready ? &pdm_buffer[256] : &pdm_buffer[0];

    uint32_t t = HAL_GetTick();
    while (CDC_Transmit_FS((uint8_t*)chunk, 256 * sizeof(uint16_t)) == USBD_BUSY) {
        if (HAL_GetTick() - t > 10) break;
    }
}
