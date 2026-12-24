/* AAPCS64 conformance thunk for Koronos aarch64 targets.
 *
 * uint64_t chimera_abi_thunk_aarch64(uint64_t (*target)(8 args),
 *                                    uint64_t a1..a8);
 * Entry: x0=target, x1..x8=a1..a8, SP % 16 == 0.
 * Preserves x19-x28, x29 (FP), x30 (LR) and SP; forwards a1..a8 in x0..x7.
 * Assembled for EM_AARCH64 in CI to verify the ABI assembly surface; not
 * claimed executed on aarch64 hardware without a native aarch64 boot run.
 */
    .text
    .align 2
    .global chimera_abi_thunk_aarch64
    .type chimera_abi_thunk_aarch64, %function
chimera_abi_thunk_aarch64:
    mov x9, x0
    mov x0, x1
    mov x1, x2
    mov x2, x3
    mov x3, x4
    mov x4, x5
    mov x5, x6
    mov x6, x7
    mov x7, x8

    stp x29, x30, [sp, #-16]!
    mov x29, sp
    stp x19, x20, [sp, #-16]!
    stp x21, x22, [sp, #-16]!
    stp x23, x24, [sp, #-16]!
    stp x25, x26, [sp, #-16]!
    stp x27, x28, [sp, #-16]!
    /* SP remains 16-byte aligned across the entire call. */
    blr x9
    ldp x27, x28, [sp], #16
    ldp x25, x26, [sp], #16
    ldp x23, x24, [sp], #16
    ldp x21, x22, [sp], #16
    ldp x19, x20, [sp], #16
    ldp x29, x30, [sp], #16
    ret
    .size chimera_abi_thunk_aarch64, .-chimera_abi_thunk_aarch64
