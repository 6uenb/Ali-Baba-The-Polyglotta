#ifndef AUDIO_PIPELINE_H
#define AUDIO_PIPELINE_H

#include "main.h"

void audio_pipeline_init(void);
void audio_pipeline_process(void);
void audio_pdm_half_callback(void);
void audio_pdm_full_callback(void);

// ---- VAD Status API ----
uint8_t audio_vad_is_active(void);
int32_t audio_vad_get_last_energy(void);

// ---- Ring Buffer Accessors ----
void audio_ring_buffer_push(const int16_t *samples, uint32_t len);
int16_t audio_ring_buffer_get_sample(uint32_t index);
uint32_t audio_ring_buffer_get_count(void);
void audio_ring_buffer_clear(void);

#endif
