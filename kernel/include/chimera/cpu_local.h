#pragma once
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

#define CHIMERA_CPU_LOCAL_MAX_CPUS 64u
#define CHIMERA_CPU_LOCAL_ABI 2u
#define CHIMERA_IRQL_PASSIVE 0u
#define CHIMERA_IRQL_APC 1u
#define CHIMERA_IRQL_DISPATCH 2u
#define CHIMERA_IRQL_DEVICE_BASE 3u
#define CHIMERA_IRQL_MAX 31u

typedef struct chimera_cpu_local {
    struct chimera_cpu_local *self; /* Must remain at GS:0. */
    uint32_t logical_id;
    uint32_t apic_id;
    volatile uint32_t online;
    volatile uint32_t interrupt_depth;
    volatile uint32_t dpc_pending;
    uint32_t reserved;
    void *current_thread;
    /* Appended fields preserve offsets consumed by the existing GS:0 ABI. */
    volatile uint32_t irql;
} chimera_cpu_local;

/* Boot-time BSP setup; call before registering or starting application CPUs. */
int chimera_cpu_local_init(uint32_t cpu_count, uint32_t bsp_apic_id);
/* AP registration is explicit and must complete before that AP is marked online. */
int chimera_cpu_local_register_ap(uint32_t logical_id, uint32_t apic_id);
/* Bind the current execution context's GS base to its registered CPU-local block. */
int chimera_cpu_local_bind(uint32_t logical_id);
chimera_cpu_local *chimera_cpu_local_current(void);
chimera_cpu_local *chimera_cpu_local_by_id(uint32_t logical_id);
int32_t chimera_cpu_local_id_from_apic(uint32_t apic_id);
uint32_t chimera_cpu_local_count(void);

/* Software priority state is per-CPU; it does not by itself mask hardware IRQs. */
int chimera_irql_raise(uint32_t new_irql, uint32_t *previous_irql);
int chimera_irql_lower(uint32_t previous_irql);
uint32_t chimera_irql_current(void);
/* Interrupt nesting is tracked independently for each bound CPU. */
int chimera_interrupt_enter(void);
int chimera_interrupt_leave(void);
uint32_t chimera_interrupt_nesting(void);

#ifdef __cplusplus
}
#endif
