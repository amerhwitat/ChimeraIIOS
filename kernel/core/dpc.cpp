/* Per-CPU DPC queues with Windows-style DISPATCH_LEVEL execution.
 *
 * Design references:
 * - Windows DPC semantics: a DPC object cannot be queued multiple times
 *   simultaneously; DPC/ISR code may run concurrently on SMP machines;
 *   deferred work executes at DISPATCH_LEVEL after the ISR acknowledges the
 *   device and returns.
 * - Linux softirq/per-CPU deferred-work architecture: per-CPU queues and
 *   bounded dispatch budgets, used here as an architectural comparison only.
 *
 * Each CPU owns an independent slot array and spinlock. A global atomic
 * counter guarantees unique DPC IDs without serializing dispatch across CPUs.
 */
#if defined(_MSC_VER)
#include <intrin.h>
#ifndef __sync_lock_test_and_set
#define __sync_lock_test_and_set(ptr, value) _InterlockedExchange(reinterpret_cast<volatile long *>(ptr), static_cast<long>(value))
#define __sync_lock_release(ptr) ((void)_InterlockedExchange(reinterpret_cast<volatile long *>(ptr), 0L))
#endif
#ifndef __sync_fetch_and_add
#define __sync_fetch_and_add(ptr, value) _InterlockedExchangeAdd(reinterpret_cast<volatile long *>(ptr), static_cast<long>(value))
#endif
#endif
#include "chimera/dpc.h"

namespace {

struct DpcSlot {
    chimera_dpc_callback callback;
    void *context;
    chimera_dpc_id id;
    chimera_dpc_object *object;
    uint8_t queued;
};

DpcSlot g_slots[CHIMERA_DPC_MAX_CPUS][CHIMERA_DPC_PER_CPU_MAX];
volatile uint32_t g_locks[CHIMERA_DPC_MAX_CPUS];
volatile uint32_t g_next_id = 1u;

inline void cpu_lock(uint32_t cpu) {
    while (__sync_lock_test_and_set(&g_locks[cpu], 1u)) {}
}

inline void cpu_unlock(uint32_t cpu) {
    __sync_lock_release(&g_locks[cpu]);
}

chimera_dpc_id alloc_id(void) {
    chimera_dpc_id id = (chimera_dpc_id)__sync_fetch_and_add(&g_next_id, 1u);
    return id ? id : (chimera_dpc_id)__sync_fetch_and_add(&g_next_id, 1u);
}

void clear_slot(DpcSlot &slot) {
    slot.callback = 0;
    slot.context = 0;
    slot.id = 0;
    slot.object = 0;
    slot.queued = 0;
}

} // namespace

extern "C" int chimera_dpc_init(void) {
    if (chimera_irql_init(CHIMERA_DPC_MAX_CPUS) != 0) return -1;
    for (uint32_t cpu = 0; cpu < CHIMERA_DPC_MAX_CPUS; ++cpu) {
        cpu_lock(cpu);
        for (uint32_t i = 0; i < CHIMERA_DPC_PER_CPU_MAX; ++i) clear_slot(g_slots[cpu][i]);
        cpu_unlock(cpu);
    }
    g_next_id = 1u;
    return 0;
}

extern "C" int chimera_dpc_queue(chimera_dpc_callback callback, void *context, chimera_dpc_id *out_id) {
    if (!callback || !out_id) return -1;
    const uint32_t cpu = chimera_irql_current_cpu();
    if (cpu >= CHIMERA_DPC_MAX_CPUS) return -1;
    cpu_lock(cpu);
    for (uint32_t i = 0; i < CHIMERA_DPC_PER_CPU_MAX; ++i) {
        DpcSlot &slot = g_slots[cpu][i];
        if (!slot.queued) {
            slot.callback = callback;
            slot.context = context;
            slot.id = alloc_id();
            slot.object = 0;
            slot.queued = 1;
            *out_id = slot.id;
            cpu_unlock(cpu);
            return 0;
        }
    }
    cpu_unlock(cpu);
    return -2; /* queue saturation */
}

extern "C" int chimera_dpc_object_init(chimera_dpc_object *object, uint32_t cpu,
                                       chimera_dpc_callback callback, void *context) {
    if (!object || !callback || cpu >= CHIMERA_DPC_MAX_CPUS) return -1;
    object->magic = CHIMERA_DPC_OBJECT_MAGIC;
    object->cpu = cpu;
    object->slot_index = CHIMERA_DPC_PER_CPU_MAX;
    object->id = 0;
    object->callback = callback;
    object->context = context;
    object->queued = 0;
    return 0;
}

extern "C" int chimera_dpc_object_queue(chimera_dpc_object *object, chimera_dpc_id *out_id) {
    if (!object || object->magic != CHIMERA_DPC_OBJECT_MAGIC || !object->callback) return -1;
    if (object->cpu >= CHIMERA_DPC_MAX_CPUS) return -1;
    const uint32_t cpu = object->cpu;
    cpu_lock(cpu);
    /* Duplicate insertion of a pending DPC object is rejected. */
    if (object->queued) {
        cpu_unlock(cpu);
        return -3;
    }
    for (uint32_t i = 0; i < CHIMERA_DPC_PER_CPU_MAX; ++i) {
        DpcSlot &slot = g_slots[cpu][i];
        if (!slot.queued) {
            slot.callback = object->callback;
            slot.context = object->context;
            slot.id = alloc_id();
            slot.object = object;
            slot.queued = 1;
            object->slot_index = i;
            object->id = slot.id;
            object->queued = 1;
            if (out_id) *out_id = slot.id;
            cpu_unlock(cpu);
            return 0;
        }
    }
    cpu_unlock(cpu);
    return -2;
}

extern "C" int chimera_dpc_object_cancel(chimera_dpc_object *object) {
    if (!object || object->magic != CHIMERA_DPC_OBJECT_MAGIC) return -1;
    const uint32_t cpu = object->cpu;
    if (cpu >= CHIMERA_DPC_MAX_CPUS) return -1;
    cpu_lock(cpu);
    if (!object->queued || object->slot_index >= CHIMERA_DPC_PER_CPU_MAX) {
        cpu_unlock(cpu);
        return -2;
    }
    DpcSlot &slot = g_slots[cpu][object->slot_index];
    if (slot.object != object || !slot.queued) {
        cpu_unlock(cpu);
        return -2;
    }
    clear_slot(slot);
    object->queued = 0;
    object->id = 0;
    object->slot_index = CHIMERA_DPC_PER_CPU_MAX;
    cpu_unlock(cpu);
    return 0;
}

extern "C" uint32_t chimera_dpc_object_pending(const chimera_dpc_object *object) {
    if (!object || object->magic != CHIMERA_DPC_OBJECT_MAGIC) return 0;
    return object->queued ? 1u : 0u;
}

extern "C" uint32_t chimera_dpc_run_cpu(uint32_t cpu, uint32_t budget) {
    if (cpu >= CHIMERA_DPC_MAX_CPUS || budget == 0u) return 0;
    uint32_t done = 0;
    while (done < budget) {
        const chimera_irql_t old_irql = chimera_irql_raise(CHIMERA_IRQL_DISPATCH);
        if (old_irql == CHIMERA_IRQL_INVALID) break;
        DpcSlot slot;
        cpu_lock(cpu);
        uint32_t found = CHIMERA_DPC_PER_CPU_MAX;
        for (uint32_t i = 0; i < CHIMERA_DPC_PER_CPU_MAX; ++i) {
            if (g_slots[cpu][i].queued) { found = i; break; }
        }
        if (found == CHIMERA_DPC_PER_CPU_MAX) {
            cpu_unlock(cpu);
            chimera_irql_lower(old_irql);
            break;
        }
        slot = g_slots[cpu][found];
        clear_slot(g_slots[cpu][found]);
        if (slot.object) {
            slot.object->queued = 0;
            slot.object->id = 0;
            slot.object->slot_index = CHIMERA_DPC_PER_CPU_MAX;
        }
        cpu_unlock(cpu);
        if (slot.callback) slot.callback(slot.id, slot.context);
        chimera_irql_lower(old_irql);
        ++done;
    }
    return done;
}

extern "C" uint32_t chimera_dpc_run(uint32_t budget) {
    return chimera_dpc_run_cpu(chimera_irql_current_cpu(), budget);
}

extern "C" uint32_t chimera_dpc_pending_cpu(uint32_t cpu) {
    if (cpu >= CHIMERA_DPC_MAX_CPUS) return 0;
    uint32_t n = 0;
    cpu_lock(cpu);
    for (uint32_t i = 0; i < CHIMERA_DPC_PER_CPU_MAX; ++i) n += g_slots[cpu][i].queued ? 1u : 0u;
    cpu_unlock(cpu);
    return n;
}

extern "C" uint32_t chimera_dpc_pending(void) {
    uint32_t n = 0;
    for (uint32_t cpu = 0; cpu < CHIMERA_DPC_MAX_CPUS; ++cpu) n += chimera_dpc_pending_cpu(cpu);
    return n;
}

extern "C" int chimera_dpc_cancel(chimera_dpc_id id) {
    if (!id) return -1;
    for (uint32_t cpu = 0; cpu < CHIMERA_DPC_MAX_CPUS; ++cpu) {
        cpu_lock(cpu);
        for (uint32_t i = 0; i < CHIMERA_DPC_PER_CPU_MAX; ++i) {
            DpcSlot &slot = g_slots[cpu][i];
            if (slot.queued && slot.id == id) {
                if (slot.object) {
                    slot.object->queued = 0;
                    slot.object->id = 0;
                    slot.object->slot_index = CHIMERA_DPC_PER_CPU_MAX;
                }
                clear_slot(slot);
                cpu_unlock(cpu);
                return 0;
            }
        }
        cpu_unlock(cpu);
    }
    return -2;
}
