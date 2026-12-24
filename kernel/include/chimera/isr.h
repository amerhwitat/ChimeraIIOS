/* Koronos interrupt-object / ISR-to-DPC deferral contract.
 *
 * Windows ISR/DPC semantics: an interrupt service routine acknowledges or
 * quiesces the device, performs minimal state capture, queues deferred work,
 * and returns quickly at its device IRQL (DIRQL). Shared interrupt vectors
 * chain registered ISR objects; unhandled interrupts are counted rather than
 * silently dropped. Deferred DPC objects run at DISPATCH_LEVEL after the ISR
 * finishes and IRQL is restored to the exact pre-interrupt level.
 */
#pragma once
#include <stdint.h>
#include "chimera/irql.h"
#include "chimera/dpc.h"

#ifdef __cplusplus
extern "C" {
#endif

#define CHIMERA_ISR_MAX_VECTORS 64u
#define CHIMERA_ISR_MAX_OBJECTS 64u
#define CHIMERA_ISR_MAX_PER_VECTOR 8u
#define CHIMERA_ISR_UNHANDLED 0
#define CHIMERA_ISR_HANDLED 1
#define CHIMERA_ISR_OBJECT_MAGIC 0x4953524Fu

typedef int (*chimera_isr_ack_fn)(uint32_t vector, void *context);
typedef int (*chimera_isr_handler_fn)(uint32_t vector, void *context);

typedef struct chimera_isr_object {
    uint32_t magic;
    uint32_t vector;
    chimera_irql_t dirql;
    chimera_isr_ack_fn ack;
    chimera_isr_handler_fn handler;
    void *context;
    uint32_t dpc_cpu;
    chimera_dpc_object *deferred_dpc;
    uint8_t registered;
} chimera_isr_object;

int chimera_isr_init(void);
int chimera_isr_object_init(chimera_isr_object *object, uint32_t vector,
                            chimera_irql_t dirql, chimera_isr_ack_fn ack,
                            chimera_isr_handler_fn handler, void *context,
                            uint32_t dpc_cpu, chimera_dpc_object *deferred_dpc);
int chimera_isr_register(chimera_isr_object *object);
int chimera_isr_unregister(chimera_isr_object *object);
int chimera_isr_dispatch(uint32_t vector);
uint32_t chimera_isr_delivered_count(uint32_t vector);
uint32_t chimera_isr_unhandled_count(uint32_t vector);
uint32_t chimera_isr_dpc_defer_count(uint32_t vector);
uint32_t chimera_isr_registered_count(uint32_t vector);

#ifdef __cplusplus
}
#endif
