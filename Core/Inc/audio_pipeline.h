#ifndef AUDIO_PIPELINE_H
#define AUDIO_PIPELINE_H

#include "main.h"

void audio_pipeline_init(void);
void audio_pipeline_process(void);
void audio_pdm_half_callback(void);
void audio_pdm_full_callback(void);

#endif
