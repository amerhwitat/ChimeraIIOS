#!/usr/bin/env python3
"""Static regression test for the legacy PIC IRQ1 / scheduler-vector collision."""
from pathlib import Path

root = Path(__file__).resolve().parents[2]
asm = (root / "kernel/arch/x86_64/interrupts.asm").read_text()
sched = (root / "kernel/core/preemptive_sched.cpp").read_text()
irq = (root / "kernel/core/interrupt.cpp").read_text()
keyboard = (root / "kernel/core/console_input.cpp").read_text()

assert "%elif v = 241" in asm, "scheduler yield must use the reserved 0xF1 vector"
assert "%elif v = 33" not in asm, "PIC IRQ1 (0x21) must not be intercepted as scheduler yield"
assert "int $0xF1" in sched, "scheduler yield call site must match the reserved vector"
assert "VECTOR_YIELD = 241u" in sched, "scheduler vector accounting must match assembly"
assert "vector == 0x21u" in irq and "koronos_keyboard_input_irq()" in irq
assert "in8(0x60u)" in keyboard, "PS/2 keyboard data port must be read"
assert "out8(0x21u, 0xECu)" in keyboard, "IRQ0, IRQ1 and IRQ4 must be unmasked"
assert "sti; hlt; cli" in keyboard, "empty console reads must block until an interrupt"
print("PASS: IRQ1 keyboard input no longer aliases scheduler yield; PS/2 and COM1 input are enabled")
