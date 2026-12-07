#include <cassert>
#include <cstdint>
#include "chimera/thread.h"

static uint32_t runs = 0;
static void worker(void *) { ++runs; chimera_thread_yield(); }

int main() {
    chimera_sched_init(2);
    chimera_thread_id id = 0;
    assert(chimera_thread_create(worker, nullptr, 10, 0xffffffffu, &id) == 0);
    assert(id != 0);
    assert(chimera_sched_runnable_count() == 1);
    assert(chimera_sched_run_once(0) == 1);
    assert(runs == 1);
    assert(chimera_sched_run_once(1) == 1);
    assert(runs == 2);
    assert(chimera_thread_wake(id) == 0);

    /* Invalid masks fail before submission; all-CPUs sentinel is normalized
       to the configured online CPU set (bits 0 and 1 here). */
    chimera_sched_init(2);
    chimera_thread_id untouched = 0xA5A5u;
    assert(chimera_thread_create(worker, nullptr, 10, 0x4u, &untouched) == -3);
    assert(untouched == 0xA5A5u);
    assert(chimera_sched_runnable_count() == 0);

    runs = 0;
    assert(chimera_thread_create(worker, nullptr, 10, UINT32_MAX, &id) == 0);
    chimera_thread_info snapshot[4] = {};
    assert(chimera_thread_snapshot(snapshot, 4) == 1);
    assert(snapshot[0].affinity_mask == 0x3u);
    assert(chimera_sched_runnable_count() == 1);
    return 0;
}
