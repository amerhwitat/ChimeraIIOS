/* Executable W2K IRQL / per-CPU DPC / ISR-to-DPC contract tests.
 *
 * Compiles the real freestanding kernel sources (irql.cpp, dpc.cpp, isr.cpp)
 * against a POSIX host for deterministic semantic verification. This tests the
 * kernel contract only; it is not a claim of native hardware or SMP acceptance.
 */
#include <assert.h>
#include <stdint.h>
#include <atomic>
#include <thread>
#include <vector>

#include "chimera/irql.h"
#include "chimera/dpc.h"
#include "chimera/isr.h"

namespace {

std::atomic<uint32_t> g_notifier_calls{0};
std::atomic<chimera_irql_t> g_last_notified{0};

void mask_notifier(uint32_t cpu, chimera_irql_t irql, void *context) {
    (void)cpu;
    (void)context;
    g_last_notified.store(irql);
    g_notifier_calls.fetch_add(1);
}

std::atomic<uint32_t> g_dpc_hits{0};
std::atomic<bool> g_dpc_saw_dispatch{false};

void dpc_callback(chimera_dpc_id, void *context) {
    const chimera_irql_t current = chimera_irql_query(chimera_irql_current_cpu());
    if (current == CHIMERA_IRQL_DISPATCH) g_dpc_saw_dispatch.store(true);
    g_dpc_hits.fetch_add(1);
    if (context) static_cast<std::atomic<uint32_t> *>(context)->fetch_add(1);
}

struct IsrState {
    std::atomic<uint32_t> acks{0};
    std::atomic<uint32_t> handlers{0};
    std::atomic<bool> saw_dirql_mask{false};
    std::atomic<bool> saw_higher_unmasked{false};
};

int isr_ack(uint32_t vector, void *context) {
    (void)vector;
    IsrState *state = static_cast<IsrState *>(context);
    if (state) state->acks.fetch_add(1);
    return 0;
}

int isr_handled(uint32_t vector, void *context) {
    (void)vector;
    IsrState *state = static_cast<IsrState *>(context);
    if (state) {
        state->handlers.fetch_add(1);
        const uint32_t cpu = chimera_irql_current_cpu();
        if (chimera_irql_interrupt_masked(cpu, CHIMERA_IRQL_DEVICE_BASE + 3u) == 1 &&
            chimera_irql_interrupt_masked(cpu, CHIMERA_IRQL_DEVICE_BASE + 4u) == 0) {
            state->saw_dirql_mask.store(true);
        }
    }
    return CHIMERA_ISR_HANDLED;
}

int isr_unhandled(uint32_t vector, void *context) {
    (void)vector;
    IsrState *state = static_cast<IsrState *>(context);
    if (state) state->handlers.fetch_add(1);
    return CHIMERA_ISR_UNHANDLED;
}

void test_irql() {
    assert(chimera_irql_init(4) == 0);
    assert(chimera_irql_cpu_count() == 4u);
    assert(chimera_irql_set_mask_notifier(mask_notifier, nullptr) == 0);
    assert(chimera_irql_set_cpu(0) == 0);
    assert(chimera_irql_query(0) == CHIMERA_IRQL_PASSIVE);
    assert(chimera_irql_set_cpu(4) == -1);
    assert(chimera_irql_query(4) == CHIMERA_IRQL_INVALID);

    /* Nested raise/lower and exact restoration. */
    assert(chimera_irql_raise(CHIMERA_IRQL_APC) == CHIMERA_IRQL_PASSIVE);
    assert(chimera_irql_raise(CHIMERA_IRQL_DEVICE_BASE + 3u) == CHIMERA_IRQL_APC);
    assert(chimera_irql_query(0) == CHIMERA_IRQL_DEVICE_BASE + 3u);
    /* Equal or lower device interrupts are masked; higher ones are not. */
    assert(chimera_irql_interrupt_masked(0, CHIMERA_IRQL_DEVICE_BASE + 3u) == 1);
    assert(chimera_irql_interrupt_masked(0, CHIMERA_IRQL_DEVICE_BASE + 2u) == 1);
    assert(chimera_irql_interrupt_masked(0, CHIMERA_IRQL_DEVICE_BASE + 4u) == 0);
    /* Invalid transitions are rejected without mutating state. */
    assert(chimera_irql_raise(CHIMERA_IRQL_DISPATCH) == CHIMERA_IRQL_INVALID);
    assert(chimera_irql_lower(CHIMERA_IRQL_DEVICE_BASE + 4u) == -1);
    assert(chimera_irql_raise(CHIMERA_IRQL_MAX + 1u) == CHIMERA_IRQL_INVALID);
    assert(chimera_irql_query(0) == CHIMERA_IRQL_DEVICE_BASE + 3u);
    assert(chimera_irql_lower(CHIMERA_IRQL_APC) == 0);
    assert(chimera_irql_lower(CHIMERA_IRQL_PASSIVE) == 0);
    assert(chimera_irql_query(0) == CHIMERA_IRQL_PASSIVE);
    assert(g_notifier_calls.load() >= 4u);
    assert(g_last_notified.load() == CHIMERA_IRQL_PASSIVE);

    /* Per-CPU isolation: raising on CPU 1 must not mask CPU 0. */
    assert(chimera_irql_set_cpu(1) == 0);
    assert(chimera_irql_raise(CHIMERA_IRQL_DISPATCH) == CHIMERA_IRQL_PASSIVE);
    assert(chimera_irql_query(0) == CHIMERA_IRQL_PASSIVE);
    assert(chimera_irql_query(1) == CHIMERA_IRQL_DISPATCH);
    assert(chimera_irql_interrupt_masked(0, CHIMERA_IRQL_DISPATCH) == 0);
    assert(chimera_irql_interrupt_masked(1, CHIMERA_IRQL_DISPATCH) == 1);
    assert(chimera_irql_lower(CHIMERA_IRQL_PASSIVE) == 0);
    assert(chimera_irql_set_cpu(0) == 0);
}

void test_dpc() {
    assert(chimera_dpc_init() == 0);
    assert(chimera_irql_set_mask_notifier(mask_notifier, nullptr) == 0);

    chimera_dpc_id id = 0;
    assert(chimera_dpc_queue(dpc_callback, nullptr, &id) == 0 && id != 0);
    assert(chimera_dpc_pending_cpu(0) == 1u);
    assert(chimera_dpc_run_cpu(0, 1) == 1u);
    assert(g_dpc_hits.load() == 1u);
    assert(g_dpc_saw_dispatch.load());
    assert(chimera_irql_query(chimera_irql_current_cpu()) == CHIMERA_IRQL_PASSIVE);
    assert(chimera_dpc_pending() == 0u);

    /* Explicit DPC object: duplicate insertion, cancel, re-queue. */
    chimera_dpc_object object;
    assert(chimera_dpc_object_init(&object, 1u, dpc_callback, nullptr) == 0);
    chimera_dpc_id first = 0, duplicate = 0;
    assert(chimera_dpc_object_queue(&object, &first) == 0);
    assert(chimera_dpc_object_pending(&object) == 1u);
    assert(chimera_dpc_pending_cpu(1) == 1u);
    assert(chimera_dpc_object_queue(&object, &duplicate) == -3);
    assert(chimera_dpc_cancel(first) == 0);
    assert(chimera_dpc_object_pending(&object) == 0u);
    assert(chimera_dpc_object_cancel(&object) == -2);
    assert(chimera_dpc_object_queue(&object, nullptr) == 0);
    assert(chimera_dpc_run_cpu(1, 8) == 1u);
    assert(g_dpc_hits.load() == 2u);
    assert(chimera_dpc_object_pending(&object) == 0u);

    /* Bounded dispatch budget. */
    for (uint32_t i = 0; i < 4; ++i) {
        assert(chimera_dpc_queue(dpc_callback, nullptr, &id) == 0);
    }
    assert(chimera_dpc_pending_cpu(0) == 4u);
    assert(chimera_dpc_run_cpu(0, 2) == 2u);
    assert(chimera_dpc_pending_cpu(0) == 2u);
    assert(chimera_dpc_run_cpu(0, 8) == 2u);
    assert(g_dpc_hits.load() == 6u);
}

void test_isr() {
    assert(chimera_isr_init() == 0);
    IsrState a, b;
    chimera_dpc_object dpc;
    assert(chimera_dpc_object_init(&dpc, 0u, dpc_callback, nullptr) == 0);

    chimera_isr_object isr_a, isr_b;
    assert(chimera_isr_object_init(&isr_a, 10u, CHIMERA_IRQL_DEVICE_BASE + 3u,
                                   isr_ack, isr_handled, &a, 0u, &dpc) == 0);
    assert(chimera_isr_object_init(&isr_b, 10u, CHIMERA_IRQL_DEVICE_BASE + 1u,
                                   isr_ack, isr_unhandled, &b, 0u, nullptr) == 0);
    assert(chimera_isr_register(&isr_a) == 0);
    assert(chimera_isr_register(&isr_b) == 0);
    assert(chimera_isr_register(&isr_a) == -1);
    assert(chimera_isr_registered_count(10u) == 2u);

    assert(chimera_isr_dispatch(10u) == CHIMERA_ISR_HANDLED);
    assert(a.acks.load() == 1u && a.handlers.load() == 1u);
    assert(b.acks.load() == 1u && b.handlers.load() == 1u);
    assert(a.saw_dirql_mask.load());
    assert(chimera_isr_delivered_count(10u) == 1u);
    assert(chimera_isr_dpc_defer_count(10u) == 1u);
    assert(chimera_dpc_object_pending(&dpc) == 1u);
    assert(chimera_dpc_run_cpu(0, 1) == 1u);
    assert(chimera_irql_query(chimera_irql_current_cpu()) == CHIMERA_IRQL_PASSIVE);

    /* Re-dispatch after the DPC drained: a new deferral is accepted and
     * counted. Dispatching again while that DPC is still pending must be
     * rejected by the duplicate-object guard without changing the counter. */
    assert(chimera_isr_dispatch(10u) == CHIMERA_ISR_HANDLED);
    assert(chimera_isr_dpc_defer_count(10u) == 2u);
    assert(chimera_dpc_object_pending(&dpc) == 1u);
    assert(chimera_dpc_pending_cpu(0) == 1u);
    assert(chimera_isr_dispatch(10u) == CHIMERA_ISR_HANDLED);
    assert(chimera_isr_dpc_defer_count(10u) == 2u);
    assert(chimera_dpc_pending_cpu(0) == 1u);
    assert(chimera_dpc_run_cpu(0, 4) == 1u);

    assert(chimera_isr_unregister(&isr_a) == 0);
    assert(chimera_isr_unregister(&isr_b) == 0);
    assert(chimera_isr_dispatch(10u) == CHIMERA_ISR_UNHANDLED);
    assert(chimera_isr_unhandled_count(10u) == 1u);
    assert(chimera_isr_dispatch(63u) == CHIMERA_ISR_UNHANDLED);
}

void test_smp_races() {
    assert(chimera_dpc_init() == 0);
    constexpr uint32_t kThreads = 4u;
    constexpr uint32_t kPerThread = 16u;
    std::atomic<uint32_t> hits{0};
    std::vector<chimera_dpc_object> objects(kThreads * kPerThread);
    std::vector<std::thread> workers;

    for (uint32_t t = 0; t < kThreads; ++t) {
        workers.emplace_back([&, t] {
            const uint32_t cpu = t % CHIMERA_DPC_MAX_CPUS;
            for (uint32_t i = 0; i < kPerThread; ++i) {
                chimera_dpc_object &obj = objects[t * kPerThread + i];
                assert(chimera_dpc_object_init(&obj, cpu, dpc_callback, &hits) == 0);
                assert(chimera_dpc_object_queue(&obj, nullptr) == 0);
                assert(chimera_dpc_object_queue(&obj, nullptr) == -3);
            }
            assert(chimera_dpc_run_cpu(cpu, kPerThread) == kPerThread);
        });
    }
    for (auto &worker : workers) worker.join();
    assert(chimera_dpc_pending() == 0u);
    assert(hits.load() == kThreads * kPerThread);
}

} // namespace

int main() {
    test_irql();
    test_dpc();
    test_isr();
    test_smp_races();
    return 0;
}
