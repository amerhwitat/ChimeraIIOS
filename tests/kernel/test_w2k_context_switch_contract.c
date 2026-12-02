#include <assert.h>
#include <stdint.h>
#include "../../kernel/include/koronos/w2k_context_switch_contract.h"

static koronos_context_switch_record_t valid_record(void)
{
    koronos_context_switch_record_t r = {
        .abi_version = KORONOS_CONTEXT_ABI_VERSION,
        .cpu_id = 0,
        .previous_thread_id = 1,
        .next_thread_id = 2,
        .previous_kernel_stack = (uintptr_t)0x1000,
        .next_kernel_stack = (uintptr_t)0x2000,
        .previous_address_space = (uintptr_t)0x3000,
        .next_address_space = (uintptr_t)0x4000,
        .sequence = 1
    };
    return r;
}

int main(void)
{
    koronos_context_switch_record_t r = valid_record();
    assert(koronos_context_switch_record_valid(&r));
    assert(!koronos_context_switch_record_valid(0));

    r.abi_version++;
    assert(!koronos_context_switch_record_valid(&r));
    r = valid_record();
    r.previous_thread_id = r.next_thread_id;
    assert(!koronos_context_switch_record_valid(&r));
    r = valid_record();
    r.next_kernel_stack = 0;
    assert(!koronos_context_switch_record_valid(&r));
    r = valid_record();
    r.sequence = 0;
    assert(!koronos_context_switch_record_valid(&r));
    r = valid_record();
    r.previous_thread_id = 0;
    assert(!koronos_context_switch_record_valid(&r));
    return 0;
}
