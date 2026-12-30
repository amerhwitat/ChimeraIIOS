#include <assert.h>
#include <stdint.h>
#include "chimera/scheduler.h"
#include "chimera/thread.h"
#include "chimera/sync.h"
#include "chimera/timer.h"
#include "chimera/apc.h"
#include "chimera/dpc.h"

static chimera_waitable event_obj;
static uint32_t task_runs;
static chimera_wait_result last_wait;
static uint32_t timer_hits, apc_hits, dpc_hits;
static chimera_waitable mutex_obj;
static chimera_waitable timeout_event;
static uint32_t timeout_runs;
static chimera_wait_result timeout_result;

static void wait_task(void*) {
    ++task_runs;
    last_wait = chimera_wait_one(&event_obj, task_runs == 1 ? 1u : 0u, 1u);
    if (task_runs == 2) {
        assert(chimera_mutex_init(&mutex_obj) == 0);
        assert(chimera_wait_one(&mutex_obj, 0, 0) == CHIMERA_WAIT_SIGNALED);
        assert(chimera_wait_one(&mutex_obj, 0, 0) == CHIMERA_WAIT_SIGNALED);
        assert(chimera_mutex_release(&mutex_obj) == 0);
        assert(chimera_mutex_release(&mutex_obj) == 0);
    }
}

static void timer_cb(chimera_timer_id, void*) { ++timer_hits; }
static void timeout_task(void*) {
    ++timeout_runs;
    timeout_result = chimera_wait_one(&timeout_event, timeout_runs == 1 ? 2u : 0u, 0);
}
static void apc_cb(chimera_thread_id, void*) { ++apc_hits; }
static void dpc_cb(chimera_dpc_id, void*) { ++dpc_hits; }
static uint32_t dpc_cpu_hits[2];
static void dpc_cpu_cb(chimera_dpc_id, void *context) { ++*static_cast<uint32_t *>(context); }


int main() {
    chimera_sched_init(1);
    chimera_event_init(&event_obj, 0, 0);

    chimera_thread_id tid = 0;
    assert(chimera_thread_create(wait_task, nullptr, 8, 1, &tid) == 0);
    assert(chimera_sched_run_once(0) == 1);
    assert(last_wait == CHIMERA_WAIT_BLOCKED);
    assert(chimera_waiter_count(&event_obj) == 1);

    assert(chimera_event_set(&event_obj) == 0);
    assert(chimera_sched_run_once(0) == 1);
    assert(last_wait == CHIMERA_WAIT_SIGNALED);

    chimera_waitable sem;
    uint32_t previous = 0;
    assert(chimera_semaphore_init(&sem, 0, 2) == 0);
    assert(chimera_semaphore_release(&sem, 1, &previous) == 0 && previous == 0);
    assert(chimera_wait_one(&sem, 0, 0) == CHIMERA_WAIT_SIGNALED);
    assert(chimera_wait_one(&sem, 0, 0) == CHIMERA_WAIT_TIMEOUT);

    assert(chimera_timer_init() == 0);
    chimera_timer_id timer = 0;
    /* Keep this one-shot timer separate from the timeout-waiter's deadline. */
    assert(chimera_timer_create(4, 0, timer_cb, nullptr, &timer) == 0);
    assert(chimera_timer_tick(1) == 0);
    assert(timer_hits == 0);

    chimera_event_init(&timeout_event, 0, 0);
    chimera_thread_id timeout_tid = 0;
    assert(chimera_thread_create(timeout_task, nullptr, 8, 1, &timeout_tid) == 0);
    assert(chimera_sched_run_once(0) == 1);
    assert(timeout_result == CHIMERA_WAIT_BLOCKED);
    assert(chimera_timer_tick(1) == 0);
    assert(chimera_timer_tick(1) == 0);
    /* Other runnable threads may be selected first; keep scheduling until the
     * awakened timeout waiter resumes, with a strict bound to catch stalls. */
    for (uint32_t attempts = 0; attempts < 8 && timeout_result != CHIMERA_WAIT_TIMEOUT; ++attempts) {
        assert(chimera_sched_run_once(0) >= 1);
    }
    assert(timeout_result == CHIMERA_WAIT_TIMEOUT);
    assert(chimera_timer_tick(1) == 1);
    assert(timer_hits == 1);
    assert(chimera_timer_active_count() == 0);

    assert(chimera_apc_queue(tid, apc_cb, nullptr) == 0);
    assert(chimera_apc_pending(tid) == 1);
    assert(chimera_apc_deliver(tid, 1, 8) == 1);
    assert(apc_hits == 1);

    assert(chimera_dpc_init_cpu_count(2) == 0);
    assert(chimera_dpc_cpu_count() == 2);
    chimera_dpc_id dpc = 0, cpu1_dpc = 0, cancelled_dpc = 0;
    assert(chimera_dpc_queue(dpc_cb, nullptr, &dpc) == 0); /* legacy CPU 0 */
    assert(chimera_dpc_queue_on_cpu(1, dpc_cb, nullptr, &cpu1_dpc) == 0);
    assert(chimera_dpc_queue_on_cpu(2, dpc_cb, nullptr, &cancelled_dpc) == -2);
    assert(chimera_dpc_queue_on_cpu(1, dpc_cb, nullptr, &cancelled_dpc) == 0);
    assert(chimera_dpc_pending() == 1);
    assert(chimera_dpc_pending_on_cpu(1) == 2);
    assert(chimera_dpc_run_on_cpu(0, 8) == 1);
    assert(dpc_hits == 1);
    assert(chimera_dpc_pending_on_cpu(1) == 2); /* CPU 0 cannot drain CPU 1 */
    assert(chimera_dpc_cancel_on_cpu(1, cancelled_dpc) == 0);
    assert(chimera_dpc_cancel_on_cpu(1, cancelled_dpc) == -3);
    assert(chimera_dpc_run_on_cpu(1, 8) == 1);
    assert(dpc_hits == 2);
    assert(chimera_dpc_pending_on_cpu(1) == 0);
    assert(chimera_dpc_init_cpu_count(0) == -1);
    assert(chimera_dpc_init_cpu_count(CHIMERA_DPC_MAX_CPUS + 1) == -1);

    /* Per-CPU DPC queues: draining one CPU must never execute another CPU's
       deferred work. The compatibility API remains pinned to CPU 0. */
    assert(chimera_dpc_init_cpus(2) == 0);
    chimera_dpc_id cpu0_dpc=0,cpu1_dpc=0;
    assert(chimera_dpc_queue_on_cpu(0,dpc_cpu_cb,&dpc_cpu_hits[0],&cpu0_dpc)==0);
    assert(chimera_dpc_queue_on_cpu(1,dpc_cpu_cb,&dpc_cpu_hits[1],&cpu1_dpc)==0);
    assert(chimera_dpc_pending()==2);
    assert(chimera_dpc_pending_on_cpu(0)==1 && chimera_dpc_pending_on_cpu(1)==1);
    assert(chimera_dpc_run_on_cpu(0,8)==1);
    assert(dpc_cpu_hits[0]==1 && dpc_cpu_hits[1]==0);
    assert(chimera_dpc_pending()==1);
    assert(chimera_dpc_cancel_on_cpu(1,cpu1_dpc)==0);
    assert(chimera_dpc_run_on_cpu(1,8)==0);
    assert(dpc_cpu_hits[1]==0 && chimera_dpc_pending()==0);
    assert(chimera_dpc_queue_on_cpu(2,dpc_cpu_cb,&dpc_cpu_hits[1],&cpu1_dpc)==-3);

    return 0;
}
