#!/usr/bin/env python3
"""Static regression for the native Koronos PS/2 + COM1 console input path."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[2]
INPUT = (ROOT / "kernel/core/console_input.cpp").read_text()
HEADER = (ROOT / "kernel/include/chimera/console_input.h").read_text()
LAUNCH = (ROOT / "kernel/core/target_launch.cpp").read_text()
LIVE = (ROOT / "kernel/targets/live_init.c").read_text()
SYSCALL = (ROOT / "kernel/core/syscall.cpp").read_text()


class ConsoleInputContractTests(unittest.TestCase):
    def test_ps2_controller_irq_and_scanning_are_explicitly_enabled(self):
        self.assertIn("keyboard_controller_enable_irq", INPUT)
        self.assertIn("out8(0x64u, 0x20u)", INPUT)  # read config byte
        self.assertIn("out8(0x64u, 0x60u)", INPUT)  # write config byte
        self.assertIn("(config | 0x01u) & ~0x10u", INPUT)  # IRQ1 on, clock on
        self.assertIn("out8(0x64u, 0xAEu)", INPUT)  # first port enabled
        self.assertIn("out8(0x60u, 0xF4u)", INPUT)  # keyboard scanning enabled

    def test_pic_unmasks_only_keyboard_uart_and_timer(self):
        self.assertIn("keyboard_ready ? 0xECu : 0xEEu", INPUT)
        self.assertIn("out8(0xA1u, 0xFFu)", INPUT)
        self.assertIn("return (keyboard_ready ? 1 : 0) | 2", INPUT)

    def test_pid1_handoff_reports_available_input_sources(self):
        self.assertIn("int koronos_console_start(void)", HEADER)
        self.assertIn("PS/2 controller IRQ1 enabled", LAUNCH)
        self.assertIn("use COM1 serial input", LAUNCH)
        self.assertIn("COM1 RX IRQ4 enabled", LAUNCH)

    def test_stdin_read_dispatches_to_interrupt_driven_console(self):
        self.assertIn("if (frame->rdi == 0u)", SYSCALL)
        self.assertIn("koronos_console_read_user(frame->rsi, frame->rdx)", SYSCALL)

    def test_live_pid1_runs_interactive_read_eval_loop(self):
        self.assertIn("for (;;)", LIVE)
        self.assertIn("init_read(0, line", LIVE)
        self.assertIn('token_eq(tok, len, "help")', LIVE)
        self.assertIn('token_eq(tok, len, "echo")', LIVE)
        self.assertIn('token_eq(tok, len, "pid")', LIVE)
        self.assertIn('token_eq(tok, len, "desktop")', LIVE)


if __name__ == "__main__":
    unittest.main(verbosity=2)
