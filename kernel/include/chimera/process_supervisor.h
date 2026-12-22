#pragma once
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

typedef enum koronos_supervisor_role {
    KORONOS_SUPERVISOR_INIT = 1,
    KORONOS_SUPERVISOR_DISPLAY = 2,
    KORONOS_SUPERVISOR_INPUT = 3
} koronos_supervisor_role;

typedef enum koronos_supervisor_state {
    KORONOS_SUPERVISOR_COLD = 0,
    KORONOS_SUPERVISOR_INIT_STARTING = 1,
    KORONOS_SUPERVISOR_TEXT_FALLBACK = 2,
    KORONOS_SUPERVISOR_DESKTOP_READY = 3,
    KORONOS_SUPERVISOR_INIT_FAILED = 4
} koronos_supervisor_state;

/* Readiness/lifecycle gate only. This module does not spawn processes, switch
 * ring-3 contexts, or claim that cooperative scheduler callbacks are processes. */
void koronos_supervisor_init(void);
int koronos_supervisor_register(uint32_t pid, koronos_supervisor_role role);
int koronos_supervisor_mark_ready(uint32_t pid);
int koronos_supervisor_note_exit(uint32_t pid, int32_t exit_status);
koronos_supervisor_state koronos_supervisor_get_state(void);
int koronos_supervisor_can_start_desktop(void);
int koronos_supervisor_text_fallback_active(void);

#ifdef __cplusplus
}
#endif
