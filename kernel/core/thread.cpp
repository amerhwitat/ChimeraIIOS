#include "chimera/thread.h"

extern "C" int chimera_thread_create(chimera_task_fn entry, void *argument,
                                      uint32_t priority, uint32_t affinity_mask,
                                      chimera_thread_id *out_id) {
    if (!entry || !out_id) return -1;

    /* UINT32_MAX is the public "all online CPUs" sentinel used by callers.
       The scheduler API accepts only bits for configured CPUs, so normalize
       the sentinel before submitting the task. Validate every other mask
       before submission: an invalid affinity must not leave an unreachable
       READY task behind when creation reports failure. */
    uint32_t effective_affinity = affinity_mask;
    if (affinity_mask != 0) {
        const uint32_t online_cpus = chimera_sched_cpu_count();
        if (online_cpus == 0) return -2;
        const uint32_t online_mask = online_cpus >= 32u
            ? UINT32_MAX
            : ((1u << online_cpus) - 1u);
        if (affinity_mask == UINT32_MAX) {
            effective_affinity = online_mask;
        } else if ((affinity_mask & ~online_mask) != 0) {
            return -3;
        }
    }

    int id = chimera_sched_submit(entry, argument, priority);
    if (id < 0) return id;
    if (effective_affinity != 0 &&
        chimera_sched_set_affinity((uint32_t)id, effective_affinity) != 0) {
        return -3;
    }
    *out_id = (chimera_thread_id)id;
    return 0;
}

extern "C" int chimera_thread_exit(void) {
    chimera_sched_exit();
    return 0;
}

extern "C" int chimera_thread_yield(void) {
    chimera_sched_yield();
    return 0;
}

extern "C" int chimera_thread_block(void) {
    chimera_sched_block();
    return 0;
}

extern "C" int chimera_thread_wake(chimera_thread_id id) {
    chimera_sched_wake(id);
    return 0;
}

extern "C" int chimera_thread_current(chimera_thread_id *out_id) {
    if (!out_id) return -1;
    chimera_task_info snapshot[1024];
    uint32_t n = chimera_sched_snapshot(snapshot, 1024);
    for (uint32_t i = 0; i < n; ++i) {
        if (snapshot[i].state == CHIMERA_TASK_RUNNING) {
            *out_id = snapshot[i].id;
            return 0;
        }
    }
    return -2;
}

extern "C" uint32_t chimera_thread_snapshot(chimera_thread_info *out,
                                              uint32_t capacity) {
    if (!out || capacity == 0) return 0;
    chimera_task_info snapshot[1024];
    uint32_t n = chimera_sched_snapshot(snapshot, 1024);
    if (n > capacity) n = capacity;
    for (uint32_t i = 0; i < n; ++i) {
        out[i].id = snapshot[i].id;
        out[i].priority = snapshot[i].priority;
        out[i].cpu = snapshot[i].cpu;
        out[i].state = snapshot[i].state;
        out[i].affinity_mask = snapshot[i].affinity_mask;
        out[i].runs = snapshot[i].runs;
        out[i].ticks = snapshot[i].ticks;
        out[i].argument = 0;
    }
    return n;
}
