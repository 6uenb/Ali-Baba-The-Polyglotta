/* USER CODE BEGIN Header */
/**
 ******************************************************************************
  * File Name          : pdm2pcm.c
  * Description        : This file provides code for the configuration
  *                      of the pdm2pcm instances.
  ******************************************************************************
  * @attention
  *
  * Copyright (c) 2026 STMicroelectronics.
  * All rights reserved.
  *
  * This software is licensed under terms that can be found in the LICENSE file
  * in the root directory of this software component.
  * If no LICENSE file comes with this software, it is provided AS-IS.
  *
  ******************************************************************************
  */
/* USER CODE END Header */

/* Includes ------------------------------------------------------------------*/
#include "pdm2pcm.h"

/* USER CODE BEGIN 0 */
/* USER CODE END 0 */

/* Global variables ---------------------------------------------------------*/
PDM_Filter_Handler_t PDM1_filter_handler;
PDM_Filter_Config_t PDM1_filter_config;

/* USER CODE BEGIN 1 */
/* USER CODE END 1 */

/* PDM2PCM init function */
void MX_PDM2PCM_Init(void)
{
  /* USER CODE BEGIN 2 */
  /* USER CODE END 2 */

   /**
  */
  PDM1_filter_handler.bit_order = PDM_FILTER_BIT_ORDER_MSB;
  PDM1_filter_handler.endianness = PDM_FILTER_ENDIANNESS_LE;
  PDM1_filter_handler.high_pass_tap = 2104533974;
  PDM1_filter_handler.in_ptr_channels = 1;
  PDM1_filter_handler.out_ptr_channels = 1;
  PDM_Filter_Init(&PDM1_filter_handler);

  PDM1_filter_config.decimation_factor = PDM_FILTER_DEC_FACTOR_128;
  PDM1_filter_config.output_samples_number = 16;
  PDM1_filter_config.mic_gain = 16;
  PDM_Filter_setConfig(&PDM1_filter_handler, &PDM1_filter_config);

  /* USER CODE BEGIN 3 */
  /* USER CODE END 3 */

}

/* USER CODE BEGIN 4 */
uint8_t MX_PDM2PCM_Process(uint16_t *PDMBuf, uint16_t *PCMBuf)
{
  uint8_t index = 0;
  for(index = 0; index < 16; index++)
  {
    /* Giải mã toàn bộ buffer: 16 lần * 256 bytes PDM -> 256 mẫu PCM */
    PDM_Filter(&((uint8_t*)PDMBuf)[index * 256], &PCMBuf[index * 16], &PDM1_filter_handler);
  }
  return 0;
}

uint8_t MX_PDM2PCM_ProcessHalf(uint16_t *PDMBuf, uint16_t *PCMBuf)
{
  uint8_t index = 0;
  for(index = 0; index < 8; index++)
  {
    /* Giải mã một nửa buffer: 8 lần * 256 bytes PDM -> 128 mẫu PCM */
    PDM_Filter(&((uint8_t*)PDMBuf)[index * 256], &PCMBuf[index * 16], &PDM1_filter_handler);
  }
  return 0;
}
/* USER CODE END 4 */

/**
  * @}
  */
