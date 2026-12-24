/* RISC-V LP64 conformance thunk for Koronos riscv64 targets.
 *
 * uint64_t chimera_abi_thunk_riscv64(uint64_t (*target)(7 args),
 *                                    uint64_t a1..a7);
 * Entry: a0(x10)=target, a1(x11)..a7(x17)=a1..a7, SP % 16 == 0.
 * Preserves ra(x1), s0-s1(x8,x9), s2-s11(x18-x27) and SP; forwards a1..a7
 * in a0..a6 (x10..x16).
 * Assembled for EM_RISCV in CI to verify the ABI assembly surface; not
 * claimed executed on riscv64 hardware without a native boot run.
 */
    .text
    .align 2
    .global chimera_abi_thunk_riscv64
    .type chimera_abi_thunk_riscv64, @function
chimera_abi_thunk_riscv64:
    mv t0, a0
    mv a0, a1
    mv a1, a2
    mv a2, a3
    mv a3, a4
    mv a4, a5
    mv a5, a6
    mv a6, a7

    addi sp, sp, -112
    sd ra, 0(sp)
    sd s0, 8(sp)
    sd s1, 16(sp)
    sd s2, 24(sp)
    sd s3, 32(sp)
    sd s4, 40(sp)
    sd s5, 48(sp)
    sd s6, 56(sp)
    sd s7, 64(sp)
    sd s8, 72(sp)
    sd s9, 80(sp)
    sd s10, 88(sp)
    sd s11, 96(sp)
    /* 112 bytes keeps SP 16-byte aligned; 8 tail bytes are unused padding. */
    jalr t0
    ld s11, 96(sp)
    ld s10, 88(sp)
    ld s9, 80(sp)
    ld s8, 72(sp)
    ld s7, 64(sp)
    ld s6, 56(sp)
    ld s5, 48(sp)
    ld s4, 40(sp)
    ld s3, 32(sp)
    ld s2, 24(sp)
    ld s1, 16(sp)
    ld s0, 8(sp)
    ld ra, 0(sp)
    addi sp, sp, 112
    ret
    .size chimera_abi_thunk_riscv64, .-chimera_abi_thunk_riscv64
