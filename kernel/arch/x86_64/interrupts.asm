BITS 64

section .text
extern chimera_interrupt_dispatch
global chimera_interrupt_common
global chimera_isr_table

; Every vector has a dedicated entry point so the vector number is preserved.
%assign v 0
%rep 256
global chimera_isr_%+v
chimera_isr_%+v:
    push qword v
%if v = 32
    jmp koronos_timer_irq_common
%elif v = 241
    jmp koronos_preempt_yield_common
%else
    jmp chimera_interrupt_common
%endif
%assign v v+1
%endrep

extern koronos_preempt_irq_handler
extern koronos_preempt_current_ctx
extern koronos_user_timeout_irq
extern koronos_user_timeout_abort

; IRQ0 timer. Kernel-mode entries may switch stacks; CPL3 entries use timeout.
koronos_timer_irq_common:
    test qword [rsp + 16], 3
    jnz koronos_timer_user_path
    mov rdi, 32
    jmp koronos_preempt_common

; Reserved software-only yield vector. Do not use 0x21: PIC IRQ1 is vector 33.
koronos_preempt_yield_common:
    mov rdi, 241
    jmp koronos_preempt_common

koronos_preempt_common:
    push rax
    push rcx
    push rdx
    push rbx
    push rbp
    push rsi
    push rdi
    push r8
    push r9
    push r10
    push r11
    push r12
    push r13
    push r14
    push r15
    mov rbx, rsp
    and rsp, -16
    call koronos_preempt_irq_handler
    mov rsp, rbx
    test rax, rax
    jz koronos_preempt_restore
    mov rdx, [rel koronos_preempt_current_ctx]
    mov [rdx], rsp
    mov [rel koronos_preempt_current_ctx], rax
    mov rsp, [rax]
koronos_preempt_restore:
    pop r15
    pop r14
    pop r13
    pop r12
    pop r11
    pop r10
    pop r9
    pop r8
    pop rdi
    pop rsi
    pop rbp
    pop rbx
    pop rdx
    pop rcx
    pop rax
    add rsp, 8
    iretq

koronos_timer_user_path:
    swapgs
    push rax
    push rcx
    push rdx
    push rbx
    push rbp
    push rsi
    push rdi
    push r8
    push r9
    push r10
    push r11
    push r12
    push r13
    push r14
    push r15
    sub rsp, 8
    call koronos_user_timeout_irq
    add rsp, 8
    test eax, eax
    jnz koronos_user_timeout_abort
    pop r15
    pop r14
    pop r13
    pop r12
    pop r11
    pop r10
    pop r9
    pop r8
    pop rdi
    pop rsi
    pop rbp
    pop rbx
    pop rdx
    pop rcx
    pop rax
    add rsp, 8
    swapgs
    iretq

chimera_interrupt_common:
    push rax
    push rcx
    push rdx
    push rbx
    push rbp
    push rsi
    push rdi
    push r8
    push r9
    push r10
    push r11
    push r12
    push r13
    push r14
    push r15
    mov rdi, [rsp + 120]
    mov rsi, rsp
    mov rbx, rsp
    and rsp, -16
    call chimera_interrupt_dispatch
    mov rsp, rbx
    mov rax, [rsp + 120]
    cmp eax, 8
    je .error_code
    cmp eax, 10
    je .error_code
    cmp eax, 11
    je .error_code
    cmp eax, 12
    je .error_code
    cmp eax, 13
    je .error_code
    cmp eax, 14
    je .error_code
    cmp eax, 17
    je .error_code
    cmp eax, 21
    je .error_code
    cmp eax, 29
    je .error_code
    cmp eax, 30
    je .error_code
    pop r15
    pop r14
    pop r13
    pop r12
    pop r11
    pop r10
    pop r9
    pop r8
    pop rdi
    pop rsi
    pop rbp
    pop rbx
    pop rdx
    pop rcx
    pop rax
    add rsp, 8
    iretq
.error_code:
    pop r15
    pop r14
    pop r13
    pop r12
    pop r11
    pop r10
    pop r9
    pop r8
    pop rdi
    pop rsi
    pop rbp
    pop rbx
    pop rdx
    pop rcx
    pop rax
    add rsp, 16
    iretq

section .rodata
align 8
chimera_isr_table:
%assign v 0
%rep 256
    dq chimera_isr_%+v
%assign v v+1
%endrep
