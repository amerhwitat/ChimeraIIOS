/* Per-CPU IRQL state and priority-mask contract. */
#include "chimera/irql.h"

#if defined(_MSC_VER)
#include <intrin.h>
#define CHIMERA_IRQL_BARRIER() _ReadWriteBarrier()
#else
#define CHIMERA_IRQL_BARRIER() __sync_synchronize()
#endif

namespace {

volatile chimera_irql_t g_irql[CHIMERA_IRQL_MAX_CPUS];
volatile uint32_t g_cpu_count = 1u;
volatile uint32_t g_current_cpu = 0u;
volatile chimera_irql_mask_notifier g_notifier = 0;
void *volatile g_notifier_context = 0;

inline bool valid_cpu(uint32_t cpu) {
    return cpu < g_cpu_count && cpu < CHIMERA_IRQL_MAX_CPUS;
}

inline bool valid_irql(chimera_irql_t irql) {
    return irql <= CHIMERA_IRQL_MAX;
}

void notify(uint32_t cpu, chimera_irql_t irql) {
    chimera_irql_mask_notifier fn = g_notifier;
    if (fn) fn(cpu, irql, g_notifier_context);
}

} // namespace

extern "C" int chimera_irql_init(uint32_t cpu_count) {
    if (cpu_count == 0u || cpu_count > CHIMERA_IRQL_MAX_CPUS) return -1;
    CHIMERA_IRQL_BARRIER();
    for (uint32_t i = 0; i < CHIMERA_IRQL_MAX_CPUS; ++i) g_irql[i] = CHIMERA_IRQL_PASSIVE;
    g_current_cpu = 0u;
    g_cpu_count = cpu_count;
    CHIMERA_IRQL_BARRIER();
    return 0;
}

extern "C" uint32_t chimera_irql_cpu_count(void) {
    return g_cpu_count;
}

extern "C" int chimera_irql_set_cpu(uint32_t cpu) {
    if (!valid_cpu(cpu)) return -1;
    g_current_cpu = cpu;
    CHIMERA_IRQL_BARRIER();
    return 0;
}

extern "C" uint32_t chimera_irql_current_cpu(void) {
    return g_current_cpu < CHIMERA_IRQL_MAX_CPUS ? g_current_cpu : 0u;
}

extern "C" chimera_irql_t chimera_irql_query(uint32_t cpu) {
    if (!valid_cpu(cpu)) return CHIMERA_IRQL_INVALID;
    CHIMERA_IRQL_BARRIER();
    return g_irql[cpu];
}

extern "C" chimera_irql_t chimera_irql_raise(chimera_irql_t new_irql) {
    if (!valid_irql(new_irql)) return CHIMERA_IRQL_INVALID;
    const uint32_t cpu = chimera_irql_current_cpu();
    if (!valid_cpu(cpu)) return CHIMERA_IRQL_INVALID;
    CHIMERA_IRQL_BARRIER();
    const chimera_irql_t old = g_irql[cpu];
    /* KeRaiseIrql contract: the new level must be >= the current level. */
    if (new_irql < old) return CHIMERA_IRQL_INVALID;
    g_irql[cpu] = new_irql;
    CHIMERA_IRQL_BARRIER();
    notify(cpu, new_irql);
    return old;
}

extern "C" int chimera_irql_lower(chimera_irql_t new_irql) {
    if (!valid_irql(new_irql)) return -1;
    const uint32_t cpu = chimera_irql_current_cpu();
    if (!valid_cpu(cpu)) return -1;
    CHIMERA_IRQL_BARRIER();
    const chimera_irql_t old = g_irql[cpu];
    /* KeLowerIrql contract: only lower to a level <= the current level. */
    if (new_irql > old) return -1;
    g_irql[cpu] = new_irql;
    CHIMERA_IRQL_BARRIER();
    notify(cpu, new_irql);
    return 0;
}

extern "C" int chimera_irql_set_mask_notifier(chimera_irql_mask_notifier notifier, void *context) {
    g_notifier_context = context;
    g_notifier = notifier;
    CHIMERA_IRQL_BARRIER();
    return 0;
}

extern "C" int chimera_irql_interrupt_masked(uint32_t cpu, chimera_irql_t device_irql) {
    const chimera_irql_t current = chimera_irql_query(cpu);
    if (current == CHIMERA_IRQL_INVALID || !valid_irql(device_irql)) return -1;
    /* Raising IRQL masks interrupts of equivalent or lower priority. */
    return device_irql <= current ? 1 : 0;
}
