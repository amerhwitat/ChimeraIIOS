/* Calling-convention contract tables and validation for all Koronos targets. */
#include "chimera/abi_thunks.h"

namespace {

inline uint32_t bit(uint32_t reg) {
    return reg < 32u ? (1u << reg) : 0u;
}

inline uint32_t popcount32(uint32_t v) {
    uint32_t n = 0;
    while (v) { n += v & 1u; v >>= 1; }
    return n;
}

constexpr uint8_t kX8664Args[] = {7, 6, 2, 1, 8, 9};
constexpr uint8_t kX8664Ret[]  = {0};
constexpr uint8_t kX8632Ret[]  = {0};
constexpr uint8_t kArm64Args[] = {0, 1, 2, 3, 4, 5, 6, 7};
constexpr uint8_t kArm64Ret[]  = {0};
constexpr uint8_t kRv64Args[]  = {10, 11, 12, 13, 14, 15, 16, 17};
constexpr uint8_t kRv64Ret[]   = {10, 11};

} // namespace

extern "C" int chimera_abi_contract_get(uint32_t arch_id, chimera_abi_contract *out) {
    if (!out) return -1;
    chimera_abi_contract c = {};
    c.arch_id = arch_id;
    switch (arch_id) {
    case CHIMERA_ABI_ARCH_X86_64:
        c.word_bits = 64;
        c.stack_align = 16;
        c.entry_sp_remainder = 8;
        c.stack_arg_offset = 8;
        c.red_zone_bytes = 128;
        c.arg_reg_count = sizeof(kX8664Args);
        for (uint32_t i = 0; i < c.arg_reg_count; ++i) c.arg_regs[i] = kX8664Args[i];
        c.ret_reg_count = sizeof(kX8664Ret);
        for (uint32_t i = 0; i < c.ret_reg_count; ++i) c.ret_regs[i] = kX8664Ret[i];
        c.callee_saved_mask_lo = bit(3) | bit(5) |
                                 bit(12) | bit(13) | bit(14) | bit(15);
        c.callee_saved_count = 6;
        break;
    case CHIMERA_ABI_ARCH_X86_32:
        c.word_bits = 32;
        c.stack_align = 16;
        c.entry_sp_remainder = 12;
        c.stack_arg_offset = 4;
        c.red_zone_bytes = 0;
        c.arg_reg_count = 0; /* cdecl passes every argument on the stack */
        c.ret_reg_count = sizeof(kX8632Ret);
        for (uint32_t i = 0; i < c.ret_reg_count; ++i) c.ret_regs[i] = kX8632Ret[i];
        c.callee_saved_mask_lo = bit(3) | bit(5) | bit(6) | bit(7);
        c.callee_saved_count = 4;
        break;
    case CHIMERA_ABI_ARCH_AARCH64:
        c.word_bits = 64;
        c.stack_align = 16;
        c.entry_sp_remainder = 0;
        c.stack_arg_offset = 0;
        c.red_zone_bytes = 0;
        c.arg_reg_count = sizeof(kArm64Args);
        for (uint32_t i = 0; i < c.arg_reg_count; ++i) c.arg_regs[i] = kArm64Args[i];
        c.ret_reg_count = sizeof(kArm64Ret);
        for (uint32_t i = 0; i < c.ret_reg_count; ++i) c.ret_regs[i] = kArm64Ret[i];
        c.callee_saved_mask_lo = 0u;
        for (uint32_t r = 19; r <= 29; ++r) c.callee_saved_mask_lo |= bit(r);
        c.callee_saved_mask_hi = 0u;
        c.callee_saved_count = 11; /* x19-x28, x29 (FP) */
        break;
    case CHIMERA_ABI_ARCH_RISCV64:
        c.word_bits = 64;
        c.stack_align = 16;
        c.entry_sp_remainder = 0;
        c.stack_arg_offset = 0;
        c.red_zone_bytes = 0;
        c.arg_reg_count = sizeof(kRv64Args);
        for (uint32_t i = 0; i < c.arg_reg_count; ++i) c.arg_regs[i] = kRv64Args[i];
        c.ret_reg_count = sizeof(kRv64Ret);
        for (uint32_t i = 0; i < c.ret_reg_count; ++i) c.ret_regs[i] = kRv64Ret[i];
        c.callee_saved_mask_lo = bit(1) | bit(2) | bit(8) | bit(9);
        for (uint32_t r = 18; r <= 27; ++r) c.callee_saved_mask_lo |= bit(r);
        c.callee_saved_count = 14; /* ra, sp, s0-s11 */
        break;
    default:
        return -2;
    }
    if (chimera_abi_contract_validate(&c) != 0) return -3;
    *out = c;
    return 0;
}

extern "C" int chimera_abi_contract_validate(const chimera_abi_contract *c) {
    if (!c) return -1;
    if (c->word_bits != 32u && c->word_bits != 64u) return -2;
    if (c->stack_align < 4u || (c->stack_align & (c->stack_align - 1u)) != 0u) return -3;
    if (c->entry_sp_remainder >= c->stack_align) return -4;
    if (c->red_zone_bytes > 128u || (c->red_zone_bytes % 16u) != 0u) return -5;
    if (c->arg_reg_count > CHIMERA_ABI_MAX_REGS ||
        c->ret_reg_count > 4u) return -6;
    uint32_t seen = 0;
    for (uint32_t i = 0; i < c->arg_reg_count; ++i) {
        if (c->arg_regs[i] >= CHIMERA_ABI_MAX_REGS) return -7;
        const uint32_t m = bit(c->arg_regs[i]);
        if (seen & m) return -8;
        seen |= m;
    }
    uint32_t ret_seen = 0;
    for (uint32_t i = 0; i < c->ret_reg_count; ++i) {
        if (c->ret_regs[i] >= CHIMERA_ABI_MAX_REGS) return -9;
        const uint32_t m = bit(c->ret_regs[i]);
        if (ret_seen & m) return -10;
        ret_seen |= m;
    }
    const uint32_t saved = popcount32(c->callee_saved_mask_lo) +
                           popcount32(c->callee_saved_mask_hi);
    if (saved != c->callee_saved_count) return -11;
    return 0;
}

extern "C" int chimera_abi_contract_check_sp(uint32_t arch_id, uint64_t entry_sp) {
    chimera_abi_contract c = {};
    if (chimera_abi_contract_get(arch_id, &c) != 0) return -1;
    return (entry_sp % c.stack_align) == c.entry_sp_remainder ? 0 : -2;
}

extern "C" uint32_t chimera_abi_arch_count(void) { return 4u; }
