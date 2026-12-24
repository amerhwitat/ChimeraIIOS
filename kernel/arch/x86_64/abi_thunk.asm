BITS 64

section .data
global chimera_abi_thunk_x86_64_sp_mod
global chimera_abi_probe_x86_64_sp_mod
chimera_abi_thunk_x86_64_sp_mod: dd 0
chimera_abi_probe_x86_64_sp_mod: dd 0

section .text
global chimera_abi_thunk_x86_64
global chimera_abi_probe_x86_64
global chimera_abi_callee_saved_probe
extern chimera_abi_target_x86_64

; uint64_t chimera_abi_thunk_x86_64(target, a1, a2, a3, a4, a5, a6, a7)
;
; SysV AMD64 conformance thunk. On entry RSP % 16 == 8, RDI=target,
; RSI=a1, RDX=a2, RCX=a3, R8=a4, R9=a5, [RSP+8]=a6, [RSP+16]=a7.
; Preserves RBX, RBP, R12-R15, aligns the stack to 16 before CALL, forwards
; all seven arguments (six in registers, seventh on the stack) and returns
; the target's RAX result unchanged.
chimera_abi_thunk_x86_64:
    mov eax, esp
    and eax, 15
    mov [rel chimera_abi_thunk_x86_64_sp_mod], eax

    push rbx
    push rbp
    push r12
    push r13
    push r14
    push r15
    ; RSP = entry_RSP - 48; a6 is at [RSP+56], a7 at [RSP+64].
    mov r12, [rsp + 56]
    mov r13, [rsp + 64]
    mov r14, rdi                    ; callee-saved slot holds target pointer
    sub rsp, 8                      ; RSP % 16 == 0

    mov rdi, rsi                    ; a1
    mov rsi, rdx                    ; a2
    mov rdx, rcx                    ; a3
    mov rcx, r8                     ; a4
    mov r8, r9                      ; a5
    mov r9, r12                     ; a6

    sub rsp, 16                     ; RSP % 16 == 0, [RSP] = seventh argument
    mov [rsp], r13
    call r14
    add rsp, 16
    add rsp, 8
    pop r15
    pop r14
    pop r13
    pop r12
    pop rbp
    pop rbx
    ret

; uint64_t chimera_abi_probe_x86_64(a1, a2, a3, a4, a5, a6, a7)
;
; Records its own entry RSP % 16 and forwards all seven arguments unchanged
; to chimera_abi_target_x86_64, so the target observes a genuine SysV AMD64
; call frame rather than a compiler-generated approximation.
chimera_abi_probe_x86_64:
    mov eax, esp
    and eax, 15
    mov [rel chimera_abi_probe_x86_64_sp_mod], eax

    push rbx                        ; RSP % 16 == 0, saved RBX at [RSP]
    sub rsp, 16                     ; RSP % 16 == 0
    mov rbx, [rsp + 32]             ; a7 = [entry_RSP + 8]
    mov [rsp], rbx                  ; target's first stack argument
    call chimera_abi_target_x86_64
    add rsp, 16
    pop rbx
    ret

; uint32_t chimera_abi_callee_saved_probe(const uint64_t args[8])
;
; Installs distinct sentinels in RBX, RBP, R12-R15, calls
; chimera_abi_thunk_x86_64 with the provided (target, a1..a7) arguments,
; and returns a bitmask of callee-saved registers modified by the thunk.
chimera_abi_callee_saved_probe:
    push rbx
    push rbp
    push r12
    push r13
    push r14
    push r15
    sub rsp, 8                      ; RSP % 16 == 0
    mov r10, rdi                    ; pointer to args[8]
    push qword [r10 + 56]           ; a7
    push qword [r10 + 48]           ; a6 (RSP still % 16 == 0)
    mov rax, [r10]                  ; target
    mov rdi, [r10 + 8]
    mov rsi, [r10 + 16]
    mov rdx, [r10 + 24]
    mov rcx, [r10 + 32]
    mov r8, [r10 + 40]              ; a5
    mov r9, [r10 + 48]              ; a6
    mov rbx, 0x1111111111111111
    mov rbp, 0x2222222222222222
    mov r12, 0x3333333333333333
    mov r13, 0x4444444444444444
    mov r14, 0x5555555555555555
    mov r15, 0x6666666666666666
    call rax
    add rsp, 16
    xor eax, eax
    mov rcx, 0x1111111111111111
    cmp rbx, rcx
    je .rbx_ok
    or eax, 1
.rbx_ok:
    mov rcx, 0x2222222222222222
    cmp rbp, rcx
    je .rbp_ok
    or eax, 2
.rbp_ok:
    mov rcx, 0x3333333333333333
    cmp r12, rcx
    je .r12_ok
    or eax, 4
.r12_ok:
    mov rcx, 0x4444444444444444
    cmp r13, rcx
    je .r13_ok
    or eax, 8
.r13_ok:
    mov rcx, 0x5555555555555555
    cmp r14, rcx
    je .r14_ok
    or eax, 16
.r14_ok:
    mov rcx, 0x6666666666666666
    cmp r15, rcx
    je .r15_ok
    or eax, 32
.r15_ok:
    add rsp, 8
    pop r15
    pop r14
    pop r13
    pop r12
    pop rbp
    pop rbx
    ret
