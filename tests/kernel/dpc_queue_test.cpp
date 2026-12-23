#include <assert.h>
#include <atomic>
#include <stdint.h>
#include <thread>
#include <vector>
#include "chimera/dpc.h"

static std::atomic<uint32_t> callbacks{0};
static void callback(chimera_dpc_id, void*) {
    callbacks.fetch_add(1, std::memory_order_relaxed);
}

int main() {
    assert(chimera_dpc_init_cpu_count(2) == 0);
    std::vector<std::thread> producers;
    for (uint32_t cpu = 0; cpu < 2; ++cpu) {
        for (uint32_t producer = 0; producer < 2; ++producer) {
            producers.emplace_back([cpu]() {
                for (uint32_t i = 0; i < 100; ++i) {
                    chimera_dpc_id id = 0;
                    assert(chimera_dpc_queue_on_cpu(cpu, callback, nullptr, &id) == 0);
                    assert(id != 0);
                }
            });
        }
    }
    for (auto& producer : producers) producer.join();

    assert(chimera_dpc_pending_on_cpu(0) == 200);
    assert(chimera_dpc_pending_on_cpu(1) == 200);
    assert(chimera_dpc_run_on_cpu(0, 1000) == 200);
    assert(callbacks.load(std::memory_order_relaxed) == 200);
    assert(chimera_dpc_pending_on_cpu(1) == 200);
    assert(chimera_dpc_run_on_cpu(1, 1000) == 200);
    assert(callbacks.load(std::memory_order_relaxed) == 400);

    chimera_dpc_id cancelled = 0;
    assert(chimera_dpc_queue_on_cpu(1, callback, nullptr, &cancelled) == 0);
    assert(chimera_dpc_cancel_on_cpu(1, cancelled) == 0);
    assert(chimera_dpc_pending_on_cpu(1) == 0);
    assert(chimera_dpc_run_on_cpu(1, 1) == 0);
    assert(callbacks.load(std::memory_order_relaxed) == 400);
    return 0;
}
