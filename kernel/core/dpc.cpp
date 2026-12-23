#if defined(_MSC_VER)
#include <intrin.h>
#ifndef __sync_lock_test_and_set
#define __sync_lock_test_and_set(ptr, value) _InterlockedExchange(reinterpret_cast<volatile long *>(ptr), static_cast<long>(value))
#define __sync_lock_release(ptr) ((void)_InterlockedExchange(reinterpret_cast<volatile long *>(ptr), 0L))
#endif
#endif
#include "chimera/dpc.h"

namespace {
struct Dpc {
    chimera_dpc_callback callback;
    void *context;
    chimera_dpc_id id;
    uint8_t queued;
};
struct DpcQueue {
    Dpc entries[CHIMERA_DPC_MAX];
    volatile uint32_t lock_word;
};
DpcQueue queues[CHIMERA_DPC_MAX_CPUS]{};
volatile uint32_t id_lock = 0;
uint32_t next_id = 1;
uint32_t configured_cpus = 1;

static void lock(volatile uint32_t *word) {
    while (__sync_lock_test_and_set(word, 1u)) {}
}
static void unlock(volatile uint32_t *word) {
    __sync_lock_release(word);
}
static chimera_dpc_id allocate_id() {
    lock(&id_lock);
    chimera_dpc_id id = next_id++;
    if (next_id == 0) next_id = 1;
    unlock(&id_lock);
    return id;
}
}

extern "C" int chimera_dpc_init_cpu_count(uint32_t cpu_count) {
    if (cpu_count == 0 || cpu_count > CHIMERA_DPC_MAX_CPUS) return -1;
    /* Initialization is a boot-time operation: callers must ensure no DPC
       producer or consumer is active while queue storage is reset. */
    for (uint32_t cpu = 0; cpu < CHIMERA_DPC_MAX_CPUS; ++cpu) {
        lock(&queues[cpu].lock_word);
        for (uint32_t i = 0; i < CHIMERA_DPC_MAX; ++i)
            queues[cpu].entries[i] = {};
        unlock(&queues[cpu].lock_word);
    }
    lock(&id_lock);
    next_id = 1;
    configured_cpus = cpu_count;
    unlock(&id_lock);
    return 0;
}

extern "C" int chimera_dpc_init(void) {
    return chimera_dpc_init_cpu_count(1);
}

extern "C" int chimera_dpc_queue_on_cpu(uint32_t cpu, chimera_dpc_callback cb,
                                         void *ctx, chimera_dpc_id *out) {
    if (!cb || !out) return -1;
    if (cpu >= configured_cpus) return -2;
    DpcQueue &q = queues[cpu];
    lock(&q.lock_word);
    for (uint32_t i = 0; i < CHIMERA_DPC_MAX; ++i) {
        if (!q.entries[i].queued) {
            q.entries[i] = {cb, ctx, allocate_id(), 1};
            *out = q.entries[i].id;
            unlock(&q.lock_word);
            return 0;
        }
    }
    unlock(&q.lock_word);
    return -3;
}

extern "C" int chimera_dpc_queue(chimera_dpc_callback cb, void *ctx,
                                  chimera_dpc_id *out) {
    return chimera_dpc_queue_on_cpu(0, cb, ctx, out);
}

extern "C" uint32_t chimera_dpc_run_on_cpu(uint32_t cpu, uint32_t budget) {
    if (cpu >= configured_cpus) return 0;
    uint32_t done = 0;
    DpcQueue &q = queues[cpu];
    while (done < budget) {
        chimera_dpc_callback cb = nullptr;
        void *ctx = nullptr;
        chimera_dpc_id id = 0;
        lock(&q.lock_word);
        for (uint32_t i = 0; i < CHIMERA_DPC_MAX; ++i) {
            Dpc &entry = q.entries[i];
            if (entry.queued) {
                cb = entry.callback;
                ctx = entry.context;
                id = entry.id;
                entry = {};
                break;
            }
        }
        unlock(&q.lock_word);
        if (!cb) break;
        cb(id, ctx);
        ++done;
    }
    return done;
}

extern "C" uint32_t chimera_dpc_run(uint32_t budget) {
    return chimera_dpc_run_on_cpu(0, budget);
}

extern "C" uint32_t chimera_dpc_pending_on_cpu(uint32_t cpu) {
    if (cpu >= configured_cpus) return 0;
    uint32_t count = 0;
    DpcQueue &q = queues[cpu];
    lock(&q.lock_word);
    for (uint32_t i = 0; i < CHIMERA_DPC_MAX; ++i)
        count += q.entries[i].queued ? 1u : 0u;
    unlock(&q.lock_word);
    return count;
}

extern "C" uint32_t chimera_dpc_pending(void) {
    return chimera_dpc_pending_on_cpu(0);
}

extern "C" int chimera_dpc_cancel_on_cpu(uint32_t cpu, chimera_dpc_id id) {
    if (!id) return -1;
    if (cpu >= configured_cpus) return -2;
    DpcQueue &q = queues[cpu];
    lock(&q.lock_word);
    for (uint32_t i = 0; i < CHIMERA_DPC_MAX; ++i) {
        if (q.entries[i].queued && q.entries[i].id == id) {
            q.entries[i] = {};
            unlock(&q.lock_word);
            return 0;
        }
    }
    unlock(&q.lock_word);
    return -3;
}

extern "C" int chimera_dpc_cancel(chimera_dpc_id id) {
    if (!id) return -1;
    const uint32_t cpus = configured_cpus;
    for (uint32_t cpu = 0; cpu < cpus; ++cpu) {
        const int result = chimera_dpc_cancel_on_cpu(cpu, id);
        if (result == 0) return 0;
    }
    return -2;
}

extern "C" uint32_t chimera_dpc_cpu_count(void) {
    return configured_cpus;
}
