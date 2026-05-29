#ifndef EI_WRAPPER_H
#define EI_WRAPPER_H

#ifdef __cplusplus
extern "C" {
#endif

#include <stdint.h>

void ei_wrapper_init(void);
void ei_wrapper_run_inference(void);
void ei_wrapper_update(void);

#ifdef __cplusplus
}
#endif

#endif /* EI_WRAPPER_H */
