/* Interrupt object registration, shared-vector chaining and ISR->DPC deferral. */
#if defined(_MSC_VER)
#include <intrin.h>
#ifndef __sync_lock_test_and_set
#define __sync_lock_test_and_set(ptr, value) _InterlockedExchange(reinterpret_cast<volatile long *>(ptr), static_cast<long>(value))
#define __sync_lock_release(ptr) ((void)_InterlockedExchange(reinterpret_cast<volatile long *>(ptr), 0L))
#endif
#endif
#include "chimera/isr.h"

namespace {

chimera_isr_object *g_vectors[CHIMERA_ISR_MAX_VECTORS][CHIMERA_ISR_MAX_PER_VECTOR];
volatile uint32_t g_delivered[CHIMERA_ISR_MAX_VECTORS];
volatile uint32_t g_unhandled[CHIMERA_ISR_MAX_VECTORS];
volatile uint32_t g_deferred[CHIMERA_ISR_MAX_VECTORS];
volatile uint32_t g_lock = 0u;

inline void lock_isr(void) {
    while (__sync_lock_test_and_set(&g_lock, 1u)) {}
}

inline void unlock_isr(void) {
    __sync_lock_release(&g_lock);
}

} // namespace

extern "C" int chimera_isr_init(void) {
    lock_isr();
    for (uint32_t v = 0; v < CHIMERA_ISR_MAX_VECTORS; ++v) {
        for (uint32_t i = 0; i < CHIMERA_ISR_MAX_PER_VECTOR; ++i) g_vectors[v][i] = 0;
        g_delivered[v] = 0;
        g_unhandled[v] = 0;
        g_deferred[v] = 0;
    }
    unlock_isr();
    return 0;
}

extern "C" int chimera_isr_object_init(chimera_isr_object *object, uint32_t vector,
                                       chimera_irql_t dirql, chimera_isr_ack_fn ack,
                                       chimera_isr_handler_fn handler, void *context,
                                       uint32_t dpc_cpu, chimera_dpc_object *deferred_dpc) {
    if (!object || !handler || vector >= CHIMERA_ISR_MAX_VECTORS) return -1;
    if (dirql < CHIMERA_IRQL_DISPATCH || dirql > CHIMERA_IRQL_MAX) return -1;
    if (dpc_cpu >= CHIMERA_DPC_MAX_CPUS && deferred_dpc) return -1;
    if (deferred_dpc && deferred_dpc->magic != CHIMERA_DPC_OBJECT_MAGIC) return -1;
    object->magic = CHIMERA_ISR_OBJECT_MAGIC;
    object->vector = vector;
    object->dirql = dirql;
    object->ack = ack;
    object->handler = handler;
    object->context = context;
    object->dpc_cpu = dpc_cpu;
    object->deferred_dpc = deferred_dpc;
    object->registered = 0;
    return 0;
}

extern "C" int chimera_isr_register(chimera_isr_object *object) {
    if (!object || object->magic != CHIMERA_ISR_OBJECT_MAGIC) return -1;
    const uint32_t vector = object->vector;
    if (vector >= CHIMERA_ISR_MAX_VECTORS || object->registered) return -1;
    lock_isr();
    for (uint32_t i = 0; i < CHIMERA_ISR_MAX_PER_VECTOR; ++i) {
        if (g_vectors[vector][i] == object) {
            unlock_isr();
            return -1;
        }
    }
    for (uint32_t i = 0; i < CHIMERA_ISR_MAX_PER_VECTOR; ++i) {
        if (!g_vectors[vector][i]) {
            g_vectors[vector][i] = object;
            object->registered = 1;
            unlock_isr();
            return 0;
        }
    }
    unlock_isr();
    return -2; /* vector chain saturated */
}

extern "C" int chimera_isr_unregister(chimera_isr_object *object) {
    if (!object || object->magic != CHIMERA_ISR_OBJECT_MAGIC) return -1;
    const uint32_t vector = object->vector;
    if (vector >= CHIMERA_ISR_MAX_VECTORS) return -1;
    lock_isr();
    for (uint32_t i = 0; i < CHIMERA_ISR_MAX_PER_VECTOR; ++i) {
        if (g_vectors[vector][i] == object) {
            g_vectors[vector][i] = 0;
            object->registered = 0;
            unlock_isr();
            return 0;
        }
    }
    unlock_isr();
    return -2;
}

extern "C" uint32_t chimera_isr_registered_count(uint32_t vector) {
    if (vector >= CHIMERA_ISR_MAX_VECTORS) return 0;
    uint32_t n = 0;
    lock_isr();
    for (uint32_t i = 0; i < CHIMERA_ISR_MAX_PER_VECTOR; ++i) n += g_vectors[vector][i] ? 1u : 0u;
    unlock_isr();
    return n;
}

extern "C" int chimera_isr_dispatch(uint32_t vector) {
    if (vector >= CHIMERA_ISR_MAX_VECTORS) return -1;
    chimera_isr_object *chain[CHIMERA_ISR_MAX_PER_VECTOR];
    uint32_t count = 0;
    chimera_irql_t dirql = CHIMERA_IRQL_DISPATCH;
    lock_isr();
    for (uint32_t i = 0; i < CHIMERA_ISR_MAX_PER_VECTOR; ++i) {
        chimera_isr_object *obj = g_vectors[vector][i];
        if (!obj) continue;
        chain[count++] = obj;
        if (obj->dirql > dirql) dirql = obj->dirql;
    }
    unlock_isr();
    if (count == 0u) {
        g_unhandled[vector] = g_unhandled[vector] + 1u;
        return CHIMERA_ISR_UNHANDLED;
    }
    const chimera_irql_t old_irql = chimera_irql_raise(dirql);
    if (old_irql == CHIMERA_IRQL_INVALID) return -1;
    g_delivered[vector] = g_delivered[vector] + 1u;
    int handled = CHIMERA_ISR_UNHANDLED;
    for (uint32_t i = 0; i < count; ++i) {
        chimera_isr_object *obj = chain[i];
        if (obj->ack) (void)obj->ack(vector, obj->context);
        const int rc = obj->handler(vector, obj->context);
        if (rc == CHIMERA_ISR_HANDLED) {
            handled = CHIMERA_ISR_HANDLED;
            if (obj->deferred_dpc) {
                chimera_dpc_id ignored = 0;
                if (chimera_dpc_object_queue(obj->deferred_dpc, &ignored) == 0)
                    g_deferred[vector] = g_deferred[vector] + 1u;
            }
        }
    }
    if (handled == CHIMERA_ISR_UNHANDLED)
        g_unhandled[vector] = g_unhandled[vector] + 1u;
    chimera_irql_lower(old_irql);
    return handled;
}

extern "C" uint32_t chimera_isr_delivered_count(uint32_t vector) {
    return vector < CHIMERA_ISR_MAX_VECTORS ? g_delivered[vector] : 0u;
}

extern "C" uint32_t chimera_isr_unhandled_count(uint32_t vector) {
    return vector < CHIMERA_ISR_MAX_VECTORS ? g_unhandled[vector] : 0u;
}

extern "C" uint32_t chimera_isr_dpc_defer_count(uint32_t vector) {
    return vector < CHIMERA_ISR_MAX_VECTORS ? g_deferred[vector] : 0u;
}
