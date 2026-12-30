/* i386 cdecl conformance thunk for Koronos x86_32 targets.
 *
 * uint32_t chimera_abi_thunk_x86_32(uint32_t (*target)(7 args),
 *                                   uint32_t a1..a7);
 * Entry (after the 4-byte return address): ESP % 16 == 12,
 * [ESP+4]=target, [ESP+8]=a1 .. [ESP+32]=a7.
 * Preserves EBX, ESI, EDI, EBP and ESP; forwards a1..a7 on the stack in
 * cdecl order with ESP % 16 == 0 before CALL; caller cleans the arguments.
 * Assembled for EM_386 in CI to verify the ABI assembly surface; not claimed
 * executed on i386 hardware without a native boot run.
 */
    .text
    .align 2
    .globl chimera_abi_thunk_x86_32
    .type chimera_abi_thunk_x86_32, @function
chimera_abi_thunk_x86_32:
    pushl %ebp
    movl %esp, %ebp
    pushl %ebx
    pushl %esi
    pushl %edi
    /* ESP % 16 == 12 at entry; four pushes (16 bytes) keep ESP % 16 == 12. */
    pushl 32(%ebp)
    pushl 28(%ebp)
    pushl 24(%ebp)
    pushl 20(%ebp)
    pushl 16(%ebp)
    pushl 12(%ebp)
    pushl 8(%ebp)
    /* 28 bytes of arguments put ESP % 16 == 0 before CALL. */
    movl 4(%ebp), %eax
    call *%eax
    addl $28, %esp
    popl %edi
    popl %esi
    popl %ebx
    popl %ebp
    ret
    .size chimera_abi_thunk_x86_32, .-chimera_abi_thunk_x86_32
