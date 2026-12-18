from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[2]

class FramebufferContractTests(unittest.TestCase):
    def test_multiboot_framebuffer_tag_is_parsed_and_exposed(self):
        source = (ROOT / "kernel/core/multiboot_modules.cpp").read_text()
        header = (ROOT / "kernel/include/chimera/multiboot_modules.h").read_text()
        self.assertIn("type==8", source)
        self.assertIn("chimera_multiboot_framebuffer", header)

    def test_driver_validates_rgb_modes_and_identity_map_bounds(self):
        source = (ROOT / "kernel/core/framebuffer.cpp").read_text()
        for token in ("boot->type != 1", "boot->bpp != 16", "boot->bpp != 24", "boot->bpp != 32",
                      "boot->pitch < boot->width * bpp_bytes", "range_ok(boot->address, length)",
                      "0x100000000ull - address", "channel_masks_overlap(*boot)"):
            self.assertIn(token, source)

    def test_framebuffer_console_has_bitmap_text_and_scrolling(self):
        source = (ROOT / "kernel/core/framebuffer.cpp").read_text()
        font = (ROOT / "kernel/include/chimera/font8x8_basic.h").read_text()
        self.assertIn("chimera_font8x8_basic", font)
        self.assertIn("scroll_text()", source)
        self.assertIn("chimera_framebuffer_console_write", source)

    def test_keyboard_irq_is_routed_to_bounded_stdin_ring(self):
        source = (ROOT / "kernel/core/interrupt.cpp").read_text()
        keyboard = (ROOT / "kernel/core/console_input.cpp").read_text()
        self.assertIn("vector == 0x31u", source)
        self.assertIn("CHIMERA_IRQ_BASE 0x30u", (ROOT / "kernel/include/chimera/interrupt.h").read_text())
        self.assertIn("VECTOR_PIT = 48u", (ROOT / "kernel/core/preemptive_sched.cpp").read_text())
        self.assertIn("VECTOR_YIELD = 240u", (ROOT / "kernel/core/preemptive_sched.cpp").read_text())
        self.assertIn("%elif v = 240", (ROOT / "kernel/arch/x86_64/interrupts.asm").read_text())
        self.assertIn("int $0xF0", (ROOT / "kernel/core/preemptive_sched.cpp").read_text())
        self.assertIn("koronos_keyboard_input_irq", keyboard)
        self.assertIn("ps2_keyboard_init()", keyboard)
        # Keep the device in default Set-2; the 8042 translation bit feeds Set-1 bytes to the decoder.
        self.assertIn("Keep the keyboard in its default Set-2 mode.", keyboard)
        self.assertIn("(config|0x41u)&~0x10u", keyboard)
        self.assertNotIn("ps2_device_byte(0xF0u)", keyboard)
        self.assertIn("ps2_device_byte(0xF4u)", keyboard)
        self.assertIn("out8(0x21u,keyboard_ready?0xECu:0xEEu)", keyboard)

    def test_desktop_session_module_has_a_human_readable_boot_label(self):
        source = (ROOT / "kernel/core/koronos.cpp").read_text()
        self.assertIn('case CHIMERA_MODULE_DESKTOP_SESSIONS: return "DESKTOP SESSIONS";', source)
        self.assertIn('Native display/session supervisor is not registered; retaining text console', source)

    def test_live_boot_calls_graphical_backend_and_keeps_fallback(self):
        source = (ROOT / "kernel/core/koronos.cpp").read_text()
        self.assertIn("chimera_framebuffer_init()", source)
        self.assertIn("chimera_framebuffer_present_boot_ui", source)
        self.assertIn("type 5", (ROOT / "boot/iso/multiboot2.S").read_text())
        self.assertIn("FRAMEBUFFER unavailable; retaining VGA/serial console", source)
        self.assertIn("FRAMEBUFFER graphical boot surface initialized", source)

if __name__ == "__main__":
    unittest.main()
