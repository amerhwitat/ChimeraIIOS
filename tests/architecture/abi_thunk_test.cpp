/* Executable ABI register/stack conformance suite.
 *
 * Validates all four Koronos architecture calling-convention contracts from
 * the real kernel source and executes the x86_64 SysV AMD64 assembly thunk +
 * probe to verify argument forwarding, return value, stack alignment and
 * callee-saved register preservation. Cross-architecture assembly thunks are
 * assembled for their target ISAs by tests/architecture/abi/check-abi-thunks.sh.
 */
#include "chimera/abi_thunks.h"
#include <cassert>
#include <cstdint>

namespace {

const uint64_t kArgs[7] = {
    0x1111111111111111ULL, 0x2222222222222222ULL, 0x3333333333333333ULL,
    0x4444444444444444ULL, 0x5555555555555555ULL, 0x6666666666666666ULL,
    0x7777777777777777ULL
};

} // namespace

extern "C" uint64_t chimera_abi_target_x86_64(uint64_t a1, uint64_t a2,
                                               uint64_t a3, uint64_t a4,
                                               uint64_t a5, uint64_t a6,
                                               uint64_t a7) {
    if (a1 != kArgs[0] || a2 != kArgs[1] || a3 != kArgs[2] ||
        a4 != kArgs[3] || a5 != kArgs[4] || a6 != kArgs[5] || a7 != kArgs[6]) {
        return 0u;
    }
    uint64_t mix = 0x9E3779B97F4A7C15ULL;
    for (uint32_t i = 0; i < 7u; ++i) mix ^= kArgs[i] + (i + 1u);
    return mix;
}

extern "C" uint32_t chimera_abi_callee_saved_probe(const uint64_t args[8]);

static void test_contracts() {
    assert(chimera_abi_arch_count() == 4u);

    chimera_abi_contract c = {};
    assert(chimera_abi_contract_get(CHIMERA_ABI_ARCH_X86_64, &c) == 0);
    assert(c.word_bits == 64 && c.stack_align == 16 && c.entry_sp_remainder == 8);
    assert(c.stack_arg_offset == 8 && c.red_zone_bytes == 128);
    assert(c.arg_reg_count == 6 && c.ret_reg_count == 1 && c.ret_regs[0] == 0);
    assert(c.arg_regs[0] == 7 && c.arg_regs[1] == 6 && c.arg_regs[2] == 2 &&
           c.arg_regs[3] == 1 && c.arg_regs[4] == 8 && c.arg_regs[5] == 9);
    assert(c.callee_saved_count == 6);
    assert((c.callee_saved_mask_lo & ((1u << 3) | (1u << 5) |
           (1u << 12) | (1u << 13) | (1u << 14) | (1u << 15))) ==
           c.callee_saved_mask_lo);
    assert(chimera_abi_contract_check_sp(CHIMERA_ABI_ARCH_X86_64, 0x1008ULL) == 0);
    assert(chimera_abi_contract_check_sp(CHIMERA_ABI_ARCH_X86_64, 0x1000ULL) == -2);

    assert(chimera_abi_contract_get(CHIMERA_ABI_ARCH_X86_32, &c) == 0);
    assert(c.word_bits == 32 && c.arg_reg_count == 0 && c.ret_regs[0] == 0);
    assert(c.stack_align == 16 && c.entry_sp_remainder == 12 && c.stack_arg_offset == 4);
    assert(c.red_zone_bytes == 0 && c.callee_saved_count == 4);
    assert(chimera_abi_contract_check_sp(CHIMERA_ABI_ARCH_X86_32, 0x100CULL) == 0);
    assert(chimera_abi_contract_check_sp(CHIMERA_ABI_ARCH_X86_32, 0x1000ULL) == -2);

    assert(chimera_abi_contract_get(CHIMERA_ABI_ARCH_AARCH64, &c) == 0);
    assert(c.word_bits == 64 && c.arg_reg_count == 8 && c.ret_reg_count == 1);
    assert(c.arg_regs[0] == 0 && c.arg_regs[7] == 7 && c.ret_regs[0] == 0);
    assert(c.stack_align == 16 && c.entry_sp_remainder == 0 && c.stack_arg_offset == 0);
    assert(c.callee_saved_count == 11);
    assert((c.callee_saved_mask_lo & (0x7FFu << 19)) == (0x7FFu << 19));
    assert(chimera_abi_contract_check_sp(CHIMERA_ABI_ARCH_AARCH64, 0x1000ULL) == 0);
    assert(chimera_abi_contract_check_sp(CHIMERA_ABI_ARCH_AARCH64, 0x1008ULL) == -2);

    assert(chimera_abi_contract_get(CHIMERA_ABI_ARCH_RISCV64, &c) == 0);
    assert(c.word_bits == 64 && c.arg_reg_count == 8 && c.ret_reg_count == 2);
    assert(c.arg_regs[0] == 10 && c.arg_regs[7] == 17);
    assert(c.ret_regs[0] == 10 && c.ret_regs[1] == 11);
    assert(c.stack_align == 16 && c.entry_sp_remainder == 0 && c.stack_arg_offset == 0);
    assert(c.callee_saved_count == 14);
    assert((c.callee_saved_mask_lo & ((1u << 1) | (1u << 2) | (1u << 8) | (1u << 9))) ==
           ((1u << 1) | (1u << 2) | (1u << 8) | (1u << 9)));
    assert(chimera_abi_contract_check_sp(CHIMERA_ABI_ARCH_RISCV64, 0x1000ULL) == 0);
    assert(chimera_abi_contract_check_sp(CHIMERA_ABI_ARCH_RISCV64, 0x1008ULL) == -2);
    assert(chimera_abi_contract_get(99u, &c) == -2);
    assert(chimera_abi_contract_validate(nullptr) == -1);

    /* Negative validation: duplicate arg register, bad alignment, wrong
     * callee-saved count and out-of-range register are all rejected. */
    chimera_abi_contract bad = c;
    bad.arg_regs[1] = bad.arg_regs[0];
    assert(chimera_abi_contract_validate(&bad) == -8);
    bad = c;
    bad.stack_align = 12;
    assert(chimera_abi_contract_validate(&bad) == -3);
    bad = c;
    bad.callee_saved_count = 99;
    assert(chimera_abi_contract_validate(&bad) == -11);
    bad = c;
    bad.arg_regs[0] = 64;
    assert(chimera_abi_contract_validate(&bad) == -7);
}

static void test_x86_64_thunk() {
    chimera_abi_thunk_x86_64_sp_mod = 0u;
    chimera_abi_probe_x86_64_sp_mod = 0u;

    const uint64_t expected = chimera_abi_target_x86_64(kArgs[0], kArgs[1],
                                                        kArgs[2], kArgs[3],
                                                        kArgs[4], kArgs[5],
                                                        kArgs[6]);
    assert(expected != 0u);

    const uint64_t result = chimera_abi_thunk_x86_64(
        chimera_abi_probe_x86_64,
        kArgs[0], kArgs[1], kArgs[2], kArgs[3], kArgs[4], kArgs[5], kArgs[6]);
    assert(result == expected);
    assert(chimera_abi_thunk_x86_64_sp_mod == 8u);
    assert(chimera_abi_probe_x86_64_sp_mod == 8u);

    uint64_t probe_args[8] = {
        reinterpret_cast<uint64_t>(&chimera_abi_probe_x86_64),
        kArgs[0], kArgs[1], kArgs[2], kArgs[3], kArgs[4], kArgs[5], kArgs[6]
    };
    chimera_abi_thunk_x86_64_sp_mod = 0u;
    chimera_abi_probe_x86_64_sp_mod = 0u;
    assert(chimera_abi_callee_saved_probe(probe_args) == 0u);
    assert(chimera_abi_thunk_x86_64_sp_mod == 8u);
    assert(chimera_abi_probe_x86_64_sp_mod == 8u);
}

int main() {
    test_contracts();
    test_x86_64_thunk();
    return 0;
}
