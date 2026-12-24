/* Explicit Koronos architecture ABI calling-convention contracts and thunk
 * verifier for the four supported target architectures.
 *
 * Register numbering:
 *   x86_64   0=rax 1=rcx 2=rdx 3=rbx 4=rsp 5=rbp 6=rsi 7=rdi 8..15=r8..r15
 *   x86_32   0=eax 1=ecx 2=edx 3=ebx 4=esp 5=ebp 6=esi 7=edi
 *   aarch64  0=x0 .. 30=x30 31=sp
 *   riscv64  0=x0 .. 31=x31 (a0..a7 = x10..x17, s0/s1 = x8/x9,
 *            s2..s11 = x18..x27)
 *
 * Conventions:
 *   x86_64  SysV AMD64: args rdi,rsi,rdx,rcx,r8,r9 then stack; return rax;
 *           callee-saved rbx,rbp,r12-r15; caller aligns RSP to 16 before CALL,
 *           so entry RSP % 16 == 8 and first stack argument is [RSP+8].
 *   x86_32  cdecl: all arguments on stack, return eax, callee-saved
 *           ebx,ebp,esi,edi; caller aligns ESP to 16 before CALL, so entry
 *           ESP % 16 == 12 and first stack argument is [ESP+4].
 *   aarch64 AAPCS64: args x0-x7 then stack; return x0; callee-saved
 *           x19-x28,x29 (FP),sp; SP % 16 == 0 at every call boundary.
 *   riscv64 LP64: args a0-a7 (x10-x17) then stack; return a0,a1;
 *           callee-saved s0-s11 (x8,x9,x18-x27), ra (x1), sp (x2);
 *           SP % 16 == 0 at every call boundary.
 *
 * This is a clean-room contract definition; no upstream ABI implementation
 * code is copied. Thunks must preserve every bit of the callee-saved set,
 * present the documented stack alignment, and forward all arguments.
 */
#pragma once
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

#define CHIMERA_ABI_MAX_REGS 32u

#define CHIMERA_ABI_ARCH_X86_64  1u
#define CHIMERA_ABI_ARCH_X86_32  2u
#define CHIMERA_ABI_ARCH_AARCH64 3u
#define CHIMERA_ABI_ARCH_RISCV64 4u

typedef struct chimera_abi_contract {
    uint32_t arch_id;
    uint32_t word_bits;
    uint32_t stack_align;
    uint32_t entry_sp_remainder;
    uint32_t stack_arg_offset;
    uint32_t callee_saved_mask_lo;
    uint32_t callee_saved_mask_hi;
    uint8_t red_zone_bytes;
    uint8_t arg_reg_count;
    uint8_t arg_regs[CHIMERA_ABI_MAX_REGS];
    uint8_t ret_reg_count;
    uint8_t ret_regs[4];
    uint8_t callee_saved_count;
} chimera_abi_contract;

int chimera_abi_contract_get(uint32_t arch_id, chimera_abi_contract *out);
int chimera_abi_contract_validate(const chimera_abi_contract *contract);
int chimera_abi_contract_check_sp(uint32_t arch_id, uint64_t entry_sp);
uint32_t chimera_abi_arch_count(void);

/* x86_64 SysV conformance thunk and target probe implemented in
 * kernel/arch/x86_64/abi_thunk.asm. */
extern uint32_t chimera_abi_thunk_x86_64_sp_mod;
extern uint32_t chimera_abi_probe_x86_64_sp_mod;

uint64_t chimera_abi_thunk_x86_64(uint64_t (*target)(uint64_t, uint64_t,
                                                     uint64_t, uint64_t,
                                                     uint64_t, uint64_t,
                                                     uint64_t),
                                  uint64_t a1, uint64_t a2, uint64_t a3,
                                  uint64_t a4, uint64_t a5, uint64_t a6,
                                  uint64_t a7);
uint64_t chimera_abi_probe_x86_64(uint64_t a1, uint64_t a2, uint64_t a3,
                                  uint64_t a4, uint64_t a5, uint64_t a6,
                                  uint64_t a7);

#ifdef __cplusplus
}
#endif
