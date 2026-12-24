BITS 64

; x87/SSE preemption test probe. The kernel is compiled with -mno-sse so GCC
; forbids xmm register clobbers in inline asm; executing the real x87 and SSE
; instructions belongs in assembly. These helpers are called around the
; guarded spin in preemptive_sched so a timer preemption can interleave two
; distinct per-task FPU states.

section .text
global chimera_fpu_probe_load
global chimera_fpu_probe_store

; void chimera_fpu_probe_load(const uint8_t x87[10], const uint8_t xmm[16])
chimera_fpu_probe_load:
    fninit
    fld tword [rdi]
    movdqu xmm0, [rsi]
    ret

; void chimera_fpu_probe_store(uint8_t x87[10], uint8_t xmm[16])
chimera_fpu_probe_store:
    fstp tword [rdi]
    movdqu [rsi], xmm0
    ret
