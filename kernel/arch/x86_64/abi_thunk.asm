BITS 64

section .data
global chimera_abi_thunk_x86_64_sp_mod
chimera_abi_thunk_x86_64_sp_mod: dd 0

section .text
global chimera_abi_thunk_x86_64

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
