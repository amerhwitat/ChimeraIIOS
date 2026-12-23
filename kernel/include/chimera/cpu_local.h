#pragma once
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

#define CHIMERA_CPU_LOCAL_MAX_CPUS 64u
#define CHIMERA_CPU_LOCAL_ABI 1u

typedef struct chimera_cpu_local {
    struct chimera_cpu_local *self; /* Must remain at GS:0. */
    uint32_t logical_id;
    uint32_t apic_id;
    volatile uint32_t online;
    volatile uint32_t interrupt_depth;
    volatile uint32_t dpc_pending;
    uint32_t reserved;
    void *current_thread;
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

#ifdef __cplusplus
}
#endif
