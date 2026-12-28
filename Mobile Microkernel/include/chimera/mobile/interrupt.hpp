#pragma once
#include <array>
#include <atomic>
#include <cstddef>
#include <cstdint>

namespace chimera::mobile {

using InterruptId = std::uint32_t;
using InterruptHandler = void (*)(InterruptId, void*);
using InterruptAcknowledger = void (*)(std::uint32_t cpu, InterruptId id, void* context);

class InterruptController {
public:
    static constexpr std::uint32_t MaxCpus = 64;
    static constexpr std::uint32_t MaxVectors = 256;
    static constexpr std::uint32_t PendingCapacity = 64;
    using Irql = std::uint8_t;

    struct Hooks {
        InterruptAcknowledger acknowledge{};
        InterruptAcknowledger end_of_interrupt{};
        void* context{};
    };

    bool initialize(std::uint32_t cpu_count) noexcept { return initialize(cpu_count, Hooks{}); }

    bool initialize(std::uint32_t cpu_count, Hooks hooks) noexcept {
        Guard guard(lock_);
        if (cpu_count == 0 || cpu_count > MaxCpus) return false;
        cpu_count_ = cpu_count;
        hooks_ = hooks;
        for (auto& cpu : cpus_) cpu = CpuState{};
        for (auto& table : handlers_)
            for (auto& entry : table) entry = HandlerEntry{};
        return true;
    }

    bool register_handler(std::uint32_t cpu, InterruptId id, Irql level,
                          InterruptHandler handler, void* context) noexcept {
        if (!valid_cpu(cpu) || id == 0 || id >= MaxVectors || !handler) return false;
        Guard guard(lock_);
        auto& entry = handlers_[cpu][id];
        if (entry.handler) return false;
        entry = HandlerEntry{handler, context, level};
        return true;
    }

    // Raising IRQL never lowers it. The caller must restore the returned level.
    bool raise_irql(std::uint32_t cpu, Irql requested, Irql& previous) noexcept {
        if (!valid_cpu(cpu)) return false;
        Guard guard(lock_);
        auto& state = cpus_[cpu];
        if (requested < state.current_irql) return false;
        previous = state.current_irql;
        state.current_irql = requested;
        return true;
    }

    bool lower_irql(std::uint32_t cpu, Irql previous) noexcept {
        if (!valid_cpu(cpu)) return false;
        Guard guard(lock_);
        auto& state = cpus_[cpu];
        if (previous > state.current_irql) return false;
        state.current_irql = previous;
        return true;
    }

    Irql current_irql(std::uint32_t cpu) const noexcept {
        if (!valid_cpu(cpu)) return 0;
        Guard guard(lock_);
        return cpus_[cpu].current_irql;
    }

    // Host-testable dispatch model. Architecture entry stubs must call this
    // only after saving the real trap frame and establishing CPU identity.
    bool dispatch(std::uint32_t cpu, InterruptId id) noexcept {
        if (!valid_cpu(cpu) || id == 0 || id >= MaxVectors) return false;
        HandlerEntry entry{};
        Hooks hooks{};
        Irql previous_irql{};
        {
            Guard guard(lock_);
            entry = handlers_[cpu][id];
            hooks = hooks_;
            if (!entry.handler) return false;
            if (entry.level <= cpus_[cpu].current_irql) {
                auto& state = cpus_[cpu];
                if (state.pending_count == PendingCapacity) return false;
                const auto tail = (state.pending_head + state.pending_count) % PendingCapacity;
                state.pending[tail] = id;
                ++state.pending_count;
                return true;
            }
            previous_irql = cpus_[cpu].current_irql;
            cpus_[cpu].current_irql = entry.level;
        }
        if (hooks.acknowledge) hooks.acknowledge(cpu, id, hooks.context);
        entry.handler(id, entry.context);
        if (hooks.end_of_interrupt) hooks.end_of_interrupt(cpu, id, hooks.context);
        {
            Guard guard(lock_);
            cpus_[cpu].current_irql = previous_irql;
        }
        return true;
    }

    // Drain only interrupts whose priority is above the caller's current IRQL.
    std::uint32_t drain_pending(std::uint32_t cpu, std::uint32_t budget) noexcept {
        if (!valid_cpu(cpu)) return 0;
        std::uint32_t completed = 0;
        while (completed < budget) {
            InterruptId id = 0;
            {
                Guard guard(lock_);
                auto& state = cpus_[cpu];
                if (!state.pending_count) break;
                id = state.pending[state.pending_head];
                const auto& entry = handlers_[cpu][id];
                if (!entry.handler || entry.level <= state.current_irql) break;
                state.pending_head = (state.pending_head + 1) % PendingCapacity;
                --state.pending_count;
            }
            if (dispatch(cpu, id)) ++completed;
            else break;
        }
        return completed;
    }

    std::uint32_t pending(std::uint32_t cpu) const noexcept {
        if (!valid_cpu(cpu)) return 0;
        Guard guard(lock_);
        return cpus_[cpu].pending_count;
    }

private:
    struct HandlerEntry { InterruptHandler handler{}; void* context{}; Irql level{}; };
    struct CpuState {
        Irql current_irql{};
        std::array<InterruptId, PendingCapacity> pending{};
        std::uint32_t pending_head{};
        std::uint32_t pending_count{};
    };
    struct Guard {
        explicit Guard(std::atomic_flag& flag) : flag_(flag) {
            while (flag_.test_and_set(std::memory_order_acquire)) {}
        }
        ~Guard() { flag_.clear(std::memory_order_release); }
        std::atomic_flag& flag_;
    };
    bool valid_cpu(std::uint32_t cpu) const noexcept { return cpu < cpu_count_; }

    mutable std::atomic_flag lock_ = ATOMIC_FLAG_INIT;
    std::uint32_t cpu_count_{};
    Hooks hooks_{};
    std::array<CpuState, MaxCpus> cpus_{};
    std::array<std::array<HandlerEntry, MaxVectors>, MaxCpus> handlers_{};
};

} // namespace chimera::mobile
