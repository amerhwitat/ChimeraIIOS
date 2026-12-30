#include "../include/chimera/koronos_abi.h"
#include "chimera/ai_model.h"
#include "chimera/scheduler.h"
#include "chimera/driver.h"
#include "chimera/learning.h"
#include "chimera/multiboot_modules.h"
#include "chimera/frame_allocator.h"
#include "chimera/physmap.h"
#include "chimera/address_space.h"
#include "chimera/user_entry.h"
#include "chimera/target_launch.h"
#include "chimera/hardware.h"
#include "chimera/device.h"
#include "chimera/firmware.h"
#include "chimera/service.h"
#include "chimera/platform_features.h"
#include "chimera/process.h"
#include "chimera/console_input.h"
#include "chimera/native_net.h"
#include "chimera/display.h"
#include "chimera/dpc.h"

extern "C" void koronos_outb(uint16_t port, uint8_t value);
extern "C" void koronos_target_log(const char *message);

/* Monitor task id, used by the idle loop to drive a periodic diagnostic tick.
   Without it every bootstrap service blocks and the scheduler has no runnable
   work, which reads as a stalled runtime. */
extern "C" { uint32_t koronos_monitor_task_id = 0; }

namespace {
volatile uint32_t koronos_state = 0;

static uint8_t serial_in8(uint16_t port) {
    uint8_t v;
    __asm__ volatile("inb %1,%0" : "=a"(v) : "Nd"(port));
    return v;
}

static void serial_init() {
    koronos_outb(0x3F9, 0);
    koronos_outb(0x3FB, 0x80);
    koronos_outb(0x3F8, 3);
    koronos_outb(0x3F9, 0);
    koronos_outb(0x3FB, 3);
    koronos_outb(0x3FA, 0xC7);
    koronos_outb(0x3FC, 3);
}

/*
 * COM1 is a diagnostic sink, never a boot/runtime dependency.  Some VMs and
 * physical machines expose the UART but do not drain THR.  The old 100000
 * iteration wait therefore made every kernel log line capable of stalling the
 * cooperative scheduler for a long time.  Bound the poll and drop the byte if
 * the UART is not ready; VGA remains the authoritative early-console path.
 */
static void debugcon_write8(uint8_t v) {
    // Use inline port I/O so early diagnostics do not depend on an outb
    // wrapper, UART readiness, or a platform console being initialized.
    __asm__ volatile("outb %0, $0xE9" : : "a"(v));
}

static void debugcon_write(const char *s) {
    if (!s) return;
    while (*s) debugcon_write8((uint8_t)*s++);
    debugcon_write8('\n');
}

static void serial_write8(uint8_t v) {
    // QEMU/Bochs debugcon (I/O port 0xE9) gives CI a deterministic early-boot
    // trace even when the virtual UART is not configured as a serial sink.
    debugcon_write8(v);
    for (uint32_t i = 0; i < 1024u; ++i) {
        if (serial_in8(0x3FD) & 0x20) {
            koronos_outb(0x3F8, v);
            return;
        }
    }
}

static void serial_write(const char *s) {
    if (!s) return;
    while (*s) serial_write8((uint8_t)*s++);
    serial_write8('\r');
    serial_write8('\n');
}

static void vga_clear() {
    volatile uint16_t *v = (volatile uint16_t *)0xB8000;
    for (uint32_t i = 0; i < 80u * 25u; ++i) v[i] = 0x0720;
}

static void vga_scroll(volatile uint16_t *v) {
    for (uint32_t r = 1; r < 25; ++r)
        for (uint32_t c = 0; c < 80; ++c)
            v[(r - 1) * 80 + c] = v[r * 80 + c];
    for (uint32_t c = 0; c < 80; ++c) v[24 * 80 + c] = 0x0720;
}

static uint32_t vga_row = 0, vga_col = 0;
static bool vga_cleared = false;

static void vga_putc(char c) {
    volatile uint16_t *v = (volatile uint16_t *)0xB8000;
    if (!vga_cleared) {
        vga_clear();
        vga_cleared = true;
    }
    if (c == '\r') {
        vga_col = 0;
        return;
    }
    if (c == '\n') {
        vga_col = 0;
        if (++vga_row >= 25) {
            vga_scroll(v);
            vga_row = 24;
        }
        return;
    }
    if (c == '\t') {
        const uint32_t stop = (vga_col + 8u) & ~7u;
        while (vga_col < stop && vga_col < 80u) vga_putc(' ');
        return;
    }
    if (c < 0x20 || c == 0x7F) return;
    if (vga_col >= 80) {
        vga_col = 0;
        if (++vga_row >= 25) {
            vga_scroll(v);
            vga_row = 24;
        }
    }
    v[vga_row * 80 + vga_col++] = (uint16_t)(0x0F00u | (uint8_t)c);
}

static void vga_write(const char *s) {
    if (!s) return;
    while (*s) vga_putc(*s++);
}

static void console_write(const char *s) {
    /* Never let a diagnostic UART hold up the visible kernel console. */
    vga_write(s);
    vga_write("\r\n");
    serial_write(s);
}

static void console_raw(const char *s) {
    if (!s) return;
    vga_write(s);
    while (*s) serial_write8((uint8_t)*s++);
}

static void console_endline() {
    vga_write("\r\n");
    serial_write8('\r');
    serial_write8('\n');
}

static void console_u32_raw(uint32_t v) {
    char s[11];
    uint32_t i = 10;
    s[i] = 0;
    if (v == 0) {
        console_raw("0");
        return;
    }
    while (v && i) {
        s[--i] = (char)('0' + v % 10u);
        v /= 10u;
    }
    console_raw(&s[i]);
}

static void console_progress(uint32_t percent, const char *label) {
    if (percent > 100u) percent = 100u;
    const uint32_t filled = (percent * 20u) / 100u;
    console_raw("[PROG] [");
    for (uint32_t i = 0; i < 20u; ++i) console_raw(i < filled ? "#" : "-");
    console_raw("] ");
    console_u32_raw(percent);
    console_raw("% ");
    console_raw(label ? label : "Boot phase");
    console_endline();
}

static void console_u32(uint32_t v) {
    char s[11];
    uint32_t i = 10;
    s[i] = 0;
    if (v == 0) {
        console_write("0");
        return;
    }
    while (v && i) {
        s[--i] = (char)('0' + v % 10u);
        v /= 10u;
    }
    console_write(&s[i]);
}

static void console_hex32_raw(uint32_t v) {
    static const char h[] = "0123456789ABCDEF";
    char s[9];
    for (int i = 7; i >= 0; --i) {
        s[i] = h[v & 15u];
        v >>= 4;
    }
    s[8] = 0;
    console_raw(s);
}

static void console_hex32(uint32_t v) {
    static const char h[] = "0123456789ABCDEF";
    char s[9];
    for (int i = 7; i >= 0; --i) {
        s[i] = h[v & 15u];
        v >>= 4;
    }
    s[8] = 0;
    console_write(s);
}

static const char *module_kind_name(uint32_t k) {
    switch (k) {
        case CHIMERA_MODULE_LIVE_INITRAMFS: return "LIVE INITRAMFS";
        case CHIMERA_MODULE_LIVE_MANIFEST: return "LIVE MANIFEST";
        case CHIMERA_MODULE_RECOVERY_INITRAMFS: return "RECOVERY INITRAMFS";
        case CHIMERA_MODULE_RECOVERY_MANIFEST: return "RECOVERY MANIFEST";
        case CHIMERA_MODULE_INSTALL_IMAGE: return "INSTALL IMAGE";
        case CHIMERA_MODULE_INSTALL_MANIFEST: return "INSTALL MANIFEST";
        case CHIMERA_MODULE_INSTALL_CONTRACT: return "INSTALL CONTRACT";
        case CHIMERA_MODULE_INSTALL_PHASES: return "INSTALL PHASES";
        case CHIMERA_MODULE_INSTALL_PROFILES: return "INSTALL PROFILES";
        default: return "OTHER";
    }
}

static void console_modules() {
    uint32_t n = chimera_multiboot_module_count();
    console_write("[MB2 ] Module registry: ");
    console_u32(n);
    console_write(" module(s)");
    for (uint32_t i = 0; i < n; ++i) {
        const chimera_boot_module *m = chimera_multiboot_module(i);
        if (!m) continue;
        console_write("[MB2 ] type=");
        console_write(module_kind_name(m->kind));
        console_write("[MB2 ] cmdline=");
        console_write(m->cmdline);
        console_write("[MB2 ] base=");
        console_hex32((uint32_t)m->base);
        console_write("[MB2 ] size=");
        console_hex32((uint32_t)m->size);
    }
}

static volatile uint32_t console_task_runs = 0;
static volatile uint32_t module_task_runs = 0;
static volatile uint32_t live_task_runs = 0;
static volatile uint32_t installer_phase = 0;

static void task_console(void *) {
    if (console_task_runs++ == 0) console_write("[TASK] Console service online");
    // Registration is a one-shot bootstrap action, not a continuously runnable task.
    chimera_sched_block();
}

static void task_modules(void *) {
    if (module_task_runs++ == 0) {
        console_write("[TASK] Module manager online");
        console_modules();
    }
    // Module discovery completes during bootstrap; do not spin in READY forever.
    chimera_sched_block();
}

static bool module_has_target(const chimera_boot_module *module, const char *target) {
    if (!module || !target) return false;
    const char *text = module->cmdline;
    const uint32_t target_len = static_cast<uint32_t>(__builtin_strlen(target));
    for (uint32_t i = 0; text && text[i]; ++i) {
        if (i && text[i - 1] != ' ') continue;
        const char key[] = "target=";
        uint32_t k = 0;
        while (key[k] && text[i + k] == key[k]) ++k;
        if (key[k]) continue;
        uint32_t j = 0;
        while (j < target_len && text[i + k + j] == target[j]) ++j;
        if (j == target_len && (text[i + k + j] == 0 || text[i + k + j] == ' '))
            return true;
    }
    return false;
}

static const chimera_boot_module *find_target_init(const char *target) {
    for (uint32_t i = 0; i < chimera_multiboot_module_count(); ++i) {
        const chimera_boot_module *module = chimera_multiboot_module(i);
        if (module && module->kind == CHIMERA_MODULE_USER_INIT_ELF &&
            module_has_target(module, target))
            return module;
    }
    return nullptr;
}

static void launch_target_init(const char *target) {
    console_write(target[0] == 'l' ? "[RUN ] Launching Live native init ELF" :
                  (target[0] == 'i' ? "[RUN ] Launching Installer native init ELF" :
                   "[RUN ] Launching Recovery native init ELF"));
    const int rc = koronos_launch_selected_userspace();
    if (rc != 0) {
        console_write("[RUN ] Selected userspace target failed its launch/readiness acceptance gate");
    } else {
        console_write("[RUN ] Target userspace launch/readiness gate passed");
    }
}

static void task_live(void *) {
    if (live_task_runs++ == 0) {
        if (find_target_init("live")) {
            launch_target_init("live");
            chimera_sched_block();
            return;
        }
        const chimera_boot_module *m = chimera_multiboot_find(CHIMERA_MODULE_LIVE_INITRAMFS);
        if (m) {
            console_write("[LIVE] Live initramfs module recognized");
            console_write("[USER] Handoff withheld: production initramfs requires a supported native init ELF/runtime; no process was launched");
            chimera_sched_block();
        } else if (!chimera_multiboot_find(CHIMERA_MODULE_INSTALL_IMAGE)) {
            console_write("[LIVE] No live initramfs module; live service idle");
            chimera_sched_block();
        } else {
            // Installer media is handled by task_installer. There is no live
            // payload to poll for, so the live service must block as well.
            console_write("[LIVE] Installer target detected; live service idle");
            chimera_sched_block();
        }
    }
}

static void task_recovery(void *) {
    const chimera_boot_module *image = chimera_multiboot_find(CHIMERA_MODULE_RECOVERY_INITRAMFS);
    if (find_target_init("recovery")) {
        if (image) console_write("[REC ] Recovery initramfs module recognized");
        launch_target_init("recovery");
    } else if (image) {
        console_write("[REC ] Recovery initramfs module recognized");
        console_write("[USER] Recovery handoff withheld: no native recovery init ELF/runtime is wired to this payload");
    } else {
        console_write("[REC ] Recovery target not selected: no recovery initramfs module");
    }
    chimera_sched_block();
}

static void task_installer(void *) {
    const chimera_boot_module *image = chimera_multiboot_find(CHIMERA_MODULE_INSTALL_IMAGE);
    const chimera_boot_module *manifest = chimera_multiboot_find(CHIMERA_MODULE_INSTALL_MANIFEST);
    const chimera_boot_module *contract = chimera_multiboot_find(CHIMERA_MODULE_INSTALL_CONTRACT);
    const chimera_boot_module *phases = chimera_multiboot_find(CHIMERA_MODULE_INSTALL_PHASES);
    const chimera_boot_module *profiles = chimera_multiboot_find(CHIMERA_MODULE_INSTALL_PROFILES);

    if (find_target_init("installer")) {
        console_write("[INST] Installer target native init ELF recognized");
        launch_target_init("installer");
        chimera_sched_block();
        return;
    }

    if (!image && !manifest && !contract && !phases && !profiles) {
        if (installer_phase++ == 0)
            console_write("[INST] Installer target not selected: no installer modules");
        chimera_sched_block();
        return;
    }

    switch (installer_phase++) {
        case 0:
            console_write("[INST] Installer target detected");
            if (image) console_write("[INST] Installation image accepted");
            else console_write("[INST] ERROR: installation image module missing");
            if (manifest) console_write("[INST] Installation manifest accepted");
            else console_write("[INST] WARNING: installation manifest module missing");
            if (contract) console_write("[INST] Installer contract accepted");
            else console_write("[INST] WARNING: installer contract module missing");
            break;
        case 1:
            console_write("[INST] Installer runtime initialization");
            console_write("[INST] Initializing installer services in parallel");
            break;
        case 2:
            console_write("[INST] Hardware discovery service started");
            console_write("[INST] Storage discovery service started");
            break;
        case 3:
            if (phases) console_write("[INST] Installation phases loaded");
            if (profiles) console_write("[INST] Installer profiles loaded");
            console_write("[INST] Installer UI scaffolding initialized; graphical userspace is not running");
            break;
        case 4:
            console_write("[INST] Installer metadata/service scaffolding complete; install execution is not verified");
            console_write("[USER] Installer handoff withheld: production payload has no supported native init ELF/runtime");
            chimera_sched_block();
            break;
        default:
            chimera_sched_block();
            break;
    }
}

static const char *task_state_name(uint32_t state) {
    switch (state) {
        case CHIMERA_TASK_READY: return "READY";
        case CHIMERA_TASK_RUNNING: return "RUNNING";
        case CHIMERA_TASK_BLOCKED: return "BLOCKED";
        case CHIMERA_TASK_EXITED: return "EXITED";
        default: return "UNKNOWN";
    }
}

static void task_monitor(void *) {
    // Driven by the idle loop (koronos_idle_loop), which wakes this task when
    // nothing else is runnable. Each wake emits one snapshot, then blocks again
    // so the monitor never consumes the whole scheduler.
    chimera_task_info info[32]{};
    uint32_t n = chimera_sched_snapshot(info, 32);
    console_write("[MON ] ===== REAL-TIME KORONOS TASKS =====");
    console_write("[MON ] CPUs: ");
    console_u32(chimera_sched_cpu_count());
    console_write("[MON ] Runnable: ");
    console_u32(chimera_sched_runnable_count());
    for (uint32_t i = 0; i < n; ++i) {
        // Keep each process record on one VGA/serial line. The previous
        // label/value-per-line format made the monitor look corrupted once
        // the 25-row VGA console started scrolling.
        console_raw("[PROC] id=");
        console_u32_raw(info[i].id);
        console_raw(" cpu=");
        console_u32_raw(info[i].cpu);
        console_raw(" state=");
        console_raw(task_state_name(info[i].state));
        console_raw(" priority=");
        console_u32_raw(info[i].priority);
        console_raw(" runs=");
        console_u32_raw((uint32_t)info[i].runs);
        console_endline();
    }
    /* One snapshot per wake: block until the idle loop drives the next tick,
       otherwise the scheduler re-dispatches the monitor immediately. */
    chimera_sched_block();
}

static void task_kore(void *) {
    static bool started = false;
    if (!started) {
        started = true;
        chimera_kore_bootstrap();
        console_write("[KORE] Service orchestration online");
        console_write("[KORE] Core storage/security/logging services active");
    }
    // Bootstrap orchestration is complete; a service worker must block until
    // an event source wakes it rather than consume every scheduler dispatch.
    chimera_sched_block();
}

static void koronos_submit_bootstrap_tasks() {
    int a = chimera_sched_submit(task_console, 0, 100);
    int b = chimera_sched_submit(task_modules, 0, 90);
    int c = chimera_sched_submit(task_live, 0, 80);
    int d = chimera_sched_submit(task_installer, 0, 80);
    int e = chimera_sched_submit(task_kore, 0, 95);
    int r = chimera_sched_submit(task_recovery, 0, 80);
    int m = chimera_sched_submit(task_monitor, 0, 60);
    if (m > 0) koronos_monitor_task_id = (uint32_t)m;
    console_write("[SCH ] Bootstrap tasks submitted");
    console_write("[SCH ] console/module/live/installer/recovery/Kore services registered");
    if (a < 0 || b < 0 || c < 0 || d < 0 || e < 0 || r < 0 || m < 0)
        console_write("[SCH ] WARNING: bootstrap task registration incomplete");
}
}

extern "C" void chimera_register_virtio_drivers(void);
extern "C" void chimera_register_display_drivers(void);
extern "C" void chimera_register_pci_generic_drivers(void);
extern "C" int koronos_preemptive_selftest(void);
extern "C" int koronos_smp_selftest(void);
extern "C" int koronos_native_stack_selftest(void);
extern "C" int koronos_install_recovery_selftest(void);

extern "C" void koronos_syscall_trace(const char *message) {
    /* Syscall-context diagnostics must not touch VGA or UART console paths. */
    debugcon_write(message);
}

extern "C" void koronos_console_write_bytes(const uint8_t *bytes, uint64_t length) {
    if (!bytes) return;
    /* User console output must reach the real console devices, not only the
     * QEMU debugcon trace port. serial_write8 also mirrors to debugcon. */
    for (uint64_t i = 0; i < length; ++i) {
        const char c = static_cast<char>(bytes[i]);
        vga_putc(c);
        serial_write8(static_cast<uint8_t>(c));
    }
}

extern "C" int64_t koronos_console_write_user(uint64_t address, uint64_t length) {
    koronos_syscall_trace("[SYSC] WRITE entered kernel copy path");
    if (length == 0) return 0;
    if (length > 4096u) {
        koronos_syscall_trace("[SYSC] WRITE rejected: length exceeds one-page limit");
        return -22;
    }
    uint64_t root = 0;
    __asm__ volatile("mov %%cr3, %0" : "=r"(root));
    if (koronos_address_space_validate_user_range(root, address, length, 0u) != 0) {
        koronos_syscall_trace("[SYSC] WRITE rejected: user buffer is outside mapped user pages");
        return -14;
    }
    koronos_syscall_trace("[SYSC] WRITE user range validated");
    const auto *bytes = reinterpret_cast<const uint8_t *>(static_cast<uintptr_t>(address));
    koronos_console_write_bytes(bytes, length);
    /* Preserve trace causality: user readiness bytes precede kernel PID1 ACTIVE. */
    if (koronos_target_note_user_write(reinterpret_cast<const char *>(bytes), length))
        koronos_syscall_trace("[USER] target-specific readiness marker accepted");
    koronos_syscall_trace("[SYSC] WRITE completed");
    return static_cast<int64_t>(length);
}

extern "C" void koronos_target_log(const char *message) {
    if (!message) return;
    debugcon_write(message);
    console_write(message);
}

extern "C" void koronos_boot(const koronos_boot_context *ctx) {
    debugcon_write("[KRN ] koronos_boot entered");
    serial_init();
    console_write("CHIMERA II OS / KORONOS");
    console_write("[BOOT] Boot handoff: ");
    if (!ctx || ctx->magic != KORONOS_BOOTINFO_MAGIC || ctx->version != KORONOS_ABI_VERSION) {
        koronos_state = 0xBAD00001u;
        console_write("INVALID BOOT CONTEXT");
        return;
    }

    console_write("OK");
    console_progress(5, "Koronos boot context accepted");
    console_write("[HW  ] Initializing hardware...");
    uint32_t modules = chimera_multiboot_scan(ctx->boot_info);
    {
        uint32_t kb_bytes = 0;
        const uint32_t kb_entries = chimera_ai_kb_scan(&kb_bytes);
        if (kb_entries) {
            console_raw("[AI  ] Knowledge database staged: ");
            console_u32_raw(kb_entries);
            console_raw(" entries, ");
            console_u32_raw(kb_bytes);
            console_raw(" bytes");
            console_endline();
        } else {
            console_write("[AI  ] No knowledge database module staged");
        }
    }
    console_write("[MB2 ] Scanned Multiboot2 modules");
    const int physmap_init = koronos_physmap_init();
    if (physmap_init == 0) {
        console_write("[MM  ] Verified four-GiB supervisor identity map");
    } else {
        console_write("[MM  ] ERROR: bootstrap physical mapping contract is invalid");
    }
    int display_init = -1;
    chimera_bochs_vbe_mode vbe{};
    if (physmap_init == 0) {
        const int vbe_rc = chimera_bochs_vbe_set_mode(&vbe);
        if (vbe_rc == 0) {
            console_raw("[GFX ] Bochs VBE DISPI mode verified: ");
            console_u32_raw(vbe.width);
            console_raw("x");
            console_u32_raw(vbe.height);
            console_raw("x");
            console_u32_raw(vbe.bpp);
            console_raw(" @ ");
            console_hex32_raw(static_cast<uint32_t>(vbe.address));
            console_raw(" (PCI ");
            console_hex32_raw((vbe.bdf >> 16) & 0xFFu);
            console_raw(":");
            console_hex32_raw((vbe.bdf >> 11) & 0x1Fu);
            console_raw(".");
            console_hex32_raw((vbe.bdf >> 8) & 0x7u);
            console_raw(", ID ");
            console_hex32_raw(vbe.id);
            console_raw(", pixel readback PASS)");
            console_endline();
            display_init = koronos_display_init_bochs(&vbe);
            if (display_init != 0) {
                console_write("[GFX ] Bochs VBE framebuffer init failed; trying Multiboot RGB framebuffer");
                display_init = koronos_display_init(reinterpret_cast<const void*>(static_cast<uintptr_t>(ctx->boot_info)));
            }
        } else {
            console_write("[GFX ] Bochs VBE mode-set unavailable; trying Multiboot RGB framebuffer");
            display_init = koronos_display_init(reinterpret_cast<const void*>(static_cast<uintptr_t>(ctx->boot_info)));
        }
    }
    if (display_init == 0) {
        const koronos_display_info *display = koronos_display_get_info();
        console_write("[GFX ] Multiboot RGB framebuffer backend ready");
        console_write("[GFX ] Current mode width x height: ");
        console_u32_raw(display->width);
        console_raw(" x ");
        console_u32_raw(display->height);
        console_endline();
    } else {
        console_write("[GFX ] Framebuffer unavailable or unsupported; VGA text console remains active");
    }
    const int frame_init = (physmap_init == 0)
        ? koronos_frame_allocator_init(ctx->boot_info, ctx->kernel_base, ctx->kernel_end) : -6;
    if (frame_init == 0) {
        console_write("[MM  ] Physical frame allocator initialized; free 4 KiB frames: ");
        console_u32(static_cast<uint32_t>(koronos_frame_free_count()));
        const uint64_t frame_probe = koronos_frame_alloc_contiguous(2u);
        if (frame_probe && koronos_frame_free_contiguous(frame_probe, 2u) == 0) {
            console_write("[MM  ] Frame allocation/free self-test passed");
        } else {
            console_write("[MM  ] ERROR: frame allocation/free self-test failed");
        }
    } else {
        console_write("[MM  ] ERROR: physical frame allocator initialization failed");
        console_write("[MM  ] User-image launch must remain disabled until memory ownership is valid");
    }
    console_progress(15, "Multiboot2 modules scanned");
    console_write("[MB2 ] Count: ");
    console_u32(modules);
    koronos_arch_init(ctx);
    const int address_space_init = (frame_init == 0) ? koronos_address_space_init() : -1;
    const int address_space_test = (address_space_init == 0) ? koronos_address_space_self_test() : -1;
    const int user_entry_init = (address_space_test == 0) ? koronos_user_entry_init() : -1;
    if (address_space_test == 0 && user_entry_init == 0) {
        console_write("[MM  ] Process page-table self-test passed: kernel identity mappings preserved; user U/RW/NX permissions verified; frames reclaimed");
        console_write("[ARCH] GDT/TSS RSP0 and native SYSCALL entry initialized; user-image launch remains gated on target payload acceptance");
        console_write("[MM  ] User virtual addresses must begin at or above 4 GiB to avoid the bootstrap identity map");
    } else {
        console_write("[MM  ] ERROR: process address-space or ring-3 entry setup failed; user-image launch remains disabled");
    }
    console_progress(25, "Architecture discovery and address-space safety checks complete");

    const struct koronos_cpu_features *f = koronos_get_cpu_features();
    console_write("[CPU ] ");
    console_write(f->vendor);
    console_write("[CPU ] Logical CPUs: ");
    console_hex32(f->logical_cpus);
    console_write("[VM  ] Hypervisor detected: ");
    console_hex32(f->hypervisor);

    console_write("[SCH ] Initializing scheduler on bootstrap processor only");
    /* CPUID reports hardware capacity, not online scheduler workers. Until
       AP startup, per-CPU stacks and cross-CPU dispatch are implemented and
       acknowledged, expose only the BSP as schedulable. This prevents affinity
       and diagnostics from implying that unstarted APs can run tasks. */
    chimera_sched_init(1);
    const int dpc_init_rc = chimera_dpc_init_cpus(1u);
    console_write(dpc_init_rc == 0
        ? "[DPC ] Deferred work initialized for BSP; timer IRQ drains bounded batches"
        : "[DPC ] ERROR: deferred-work initialization failed");
    console_write("[SCH ] Online scheduler CPUs: 1 (AP is parked after startup self-test)");
    chimera_learning_init(f->logical_cpus);
    console_progress(35, "Scheduler and learning runtime initialized");

    console_write("[IO  ] Initializing virtual I/O drivers...");
    chimera_register_virtio_drivers();
    chimera_register_display_drivers();
    chimera_register_pci_generic_drivers();
    console_progress(45, "Display and PCI driver registries populated");

    chimera_hardware_profile hw{};
    if (chimera_hardware_probe(&hw) == 0) {
        console_write("[HW  ] Architecture profile ready");
        console_write("[HW  ] Native N-bit mode: ");
        console_u32(hw.native_nbit_mode);
        console_write("[HW  ] Best N-bit mode: ");
        console_u32(hw.best_nbit_mode);
    }

    chimera_firmware_profile fw{};
    if (chimera_firmware_probe(ctx, &fw) == 0) {
        console_write("[FW  ] Firmware: ");
        console_write(fw.type == CHIMERA_FW_UEFI ? "UEFI" :
                      fw.type == CHIMERA_FW_BIOS ? "BIOS" : "UNKNOWN");
        console_write("[FW  ] ACPI present: ");
        console_write(fw.acpi_rsdp ? "yes" : "no");
        console_write("[FW  ] SMBIOS present: ");
        console_write(fw.smbios_entry ? "yes" : "no");
        console_write("[FW  ] UEFI system table: ");
        console_write(fw.efi_system_table ? "present" : "absent");
    }

    chimera_device_inventory inv{};
    int devices = chimera_hardware_enumerate_devices(&inv);
    console_write("[PCI ] Enumerated devices: ");
    console_progress(55, "Hardware inventory enumerated");
    console_u32(devices < 0 ? 0 : (uint32_t)devices);

    int bound = chimera_driver_probe_all();
    console_write("[DRV ] Native/compatible bindings: ");
    console_u32(bound);
    int running = chimera_driver_start_all();
    console_write("[DRV ] Active driver set: ");
    console_progress(65, "Driver probing and start requests completed");
    console_u32(running);

    chimera_platform_init(0);
    chimera_platform_probe();
    chimera_platform_snapshot platform_snapshot{};
    chimera_platform_get_snapshot(&platform_snapshot);

    chimera_learning_record(1, f->logical_cpus);
    koronos_elf64_init();
    chimera_process_init();
    console_write("[PROC] Protected-process admission layer ready (load-plan mode)");
    console_progress(75, "Process admission and module registries initialized");
    koronos_module_init();
    koronos_state = 0x4B4F524Fu;
    console_write("[PLT ] Native platform feature registry ready");
    debugcon_write("[KRN ] KORONOS READY");
    console_write("[KRN ] KORONOS READY");
    console_write("[IO  ] Console: VGA text + COM1");
    koronos_submit_bootstrap_tasks();
    console_progress(90, "Bootstrap services registered");
    const int preempt_rc = koronos_preemptive_selftest();
    console_write(preempt_rc == 0
        ? "[PMT ] Native x86_64 context-save/timer-preemption gate passed"
        : "[PMT ] Native x86_64 context-save/timer-preemption gate FAILED");
    int smp_rc = -1;
    if (preempt_rc == 0) {
        smp_rc = koronos_smp_selftest();
        console_write(smp_rc == 0
            ? "[SMP ] Native x86_64 AP startup/two-CPU overlap gate passed"
            : "[SMP ] Native x86_64 AP startup/two-CPU overlap gate FAILED");
    } else {
        console_write("[SMP ] gate not started: preemption gate failed");
    }
    int native_rc = -1;
    if (preempt_rc == 0 && smp_rc == 0) {
        native_rc = koronos_native_stack_selftest();
        console_write(native_rc == 0
            ? "[NST ] Native block/VFS/PID1 gate passed"
            : "[NST ] Native block/VFS/PID1 gate FAILED");
    } else {
        console_write("[NST ] gate not started: CPU gates did not pass");
    }
    if (preempt_rc == 0 && smp_rc == 0 && native_rc == 0) {
        const int install_rc = koronos_install_recovery_selftest();
        console_write(install_rc == 0
            ? "[INS ] Native installer/installed-root/recovery gate passed"
            : "[INS ] Native installer/installed-root/recovery gate FAILED");
    } else {
        console_write("[INS ] gate not started: earlier native gates did not pass");
    }
    const int net_rc = koronos_native_net_selftest();
    console_write(net_rc == 0
        ? "[NET ] native NIC gate complete"
        : "[NET ] native NIC gate FAILED");
    console_write("[RUN ] Starting cooperative scheduler runtime...");
    console_write("[RUN ] Scheduler now has runnable bootstrap tasks");
    console_write("[RUN ] Entering Koronos scheduler loop");
    console_progress(100, "Kernel initialization complete; scheduler loop entered (not desktop readiness)");
}
