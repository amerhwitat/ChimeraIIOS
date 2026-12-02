/*
 * Koronos W2K-derived context-switch contract (portable C11).
 *
 * This is a design/validation interface, not transplanted Windows kernel
 * assembly. The architecture backend must implement register save/restore,
 * interrupt state, CR3/ASID changes, FPU/SIMD state and per-CPU locking.
 */
#ifndef KORONOS_W2K_CONTEXT_SWITCH_CONTRACT_H
#define KORONOS_W2K_CONTEXT_SWITCH_CONTRACT_H

#include <stdbool.h>
#include <stdint.h>

#define KORONOS_CONTEXT_ABI_VERSION 1u

typedef enum {
    KORONOS_THREAD_NEW = 0,
    KORONOS_THREAD_READY,
    KORONOS_THREAD_RUNNING,
    KORONOS_THREAD_BLOCKED,
    KORONOS_THREAD_EXITED
} koronos_thread_state_t;

typedef struct {
    uint32_t abi_version;
    uint32_t cpu_id;
    uint64_t previous_thread_id;
    uint64_t next_thread_id;
    uintptr_t previous_kernel_stack;
    uintptr_t next_kernel_stack;
    uintptr_t previous_address_space;
    uintptr_t next_address_space;
    uint64_t sequence;
} koronos_context_switch_record_t;

/* Caller holds the scheduler/runqueue synchronization primitive. */
static inline bool
koronos_context_switch_record_valid(
    const koronos_context_switch_record_t *r)
{
    return r != 0 &&
           r->abi_version == KORONOS_CONTEXT_ABI_VERSION &&
           r->previous_thread_id != 0 &&
           r->next_thread_id != 0 &&
           r->previous_thread_id != r->next_thread_id &&
           r->previous_kernel_stack != 0 &&
           r->next_kernel_stack != 0 &&
           r->sequence != 0;
}

/*
 * Backend ordering contract:
 * 1. Prevent local preemption while scheduler invariants are held.
 * 2. Save outgoing ABI-defined register and extended processor state.
 * 3. Keep the outgoing address-space object alive through address-space swap.
 * 4. Switch address space and kernel stack using architecture-specific code.
 * 5. Publish incoming RUNNING state and per-CPU current-thread pointer.
 * 6. Release locks in the documented global lock order.
 * 7. Restore interrupt/preemption state and handle pending reschedule work.
 *
 * Reject interrupt/DPC-context switches unless the backend explicitly
 * implements and tests that execution mode.
 */
#endif
