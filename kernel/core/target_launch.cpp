#include <stdint.h>
#include <stddef.h>
#include "chimera/target_launch.h"
#include "chimera/multiboot_modules.h"
#include "chimera/vfs.h"
#include "chimera/process_loader.h"
#include "chimera/process.h"
#include "chimera/process_supervisor.h"
#include "chimera/user_entry.h"
#include "chimera/address_space.h"
#include "chimera/elf64.h"
#include "chimera/frame_allocator.h"
#include "chimera/physmap.h"
#include "chimera/console_input.h"

namespace {
constexpr uint64_t USER_STACK_TOP = 0x00007FFFFFFFE000ull; // Loader requires a page-aligned stack ceiling
constexpr uint64_t USER_STACK_SIZE = 64ull * 1024ull;
constexpr uint64_t MAX_INIT_IMAGE = 64ull * 1024ull * 1024ull;
enum Target : uint32_t { TARGET_NONE=0, TARGET_LIVE=1, TARGET_INSTALLER=2, TARGET_RECOVERY=3 };
static volatile uint32_t active_target = TARGET_NONE;
static volatile uint32_t ready_seen = 0;
static uint32_t active_pid = 0;
static uint64_t active_root = 0;
static uint32_t syscall_ack_seen = 0;
static bool attempted = false;

extern "C" void koronos_target_log(const char *message);
extern "C" void koronos_syscall_release_process_fds(uint32_t pid);

static bool token(const char *text, const char *needle) {
    if (!text || !needle) return false;
    const uint64_t nlen = [&]() { uint64_t n=0; while (needle[n]) ++n; return n; }();
    for (uint64_t i=0; text[i]; ++i) {
        if (i && text[i-1] != ' ') continue;
        uint64_t j=0;
        while (j<nlen && text[i+j] == needle[j]) ++j;
        if (j==nlen && (text[i+j]==0 || text[i+j]==' ')) return true;
    }
    return false;
}
static Target parse_target(const char *cmdline) {
    const bool live = token(cmdline,"target=live");
    const bool installer = token(cmdline,"target=installer");
    const bool recovery = token(cmdline,"target=recovery");
    if ((live?1:0)+(installer?1:0)+(recovery?1:0) != 1) return TARGET_NONE;
    return live ? TARGET_LIVE : (installer ? TARGET_INSTALLER : TARGET_RECOVERY);
}
static const char *target_name(Target target) {
    switch (target) {
        case TARGET_LIVE: return "live";
        case TARGET_INSTALLER: return "installer";
        case TARGET_RECOVERY: return "recovery";
        default: return "unknown";
    }
}
static void log_user_init_syscall(Target target, uint32_t pid) {
    char message[96];
    const char *name = target_name(target);
    const char prefix[] = "USER INIT SYSCALL: target=";
    size_t used = 0;
    for (size_t i = 0; i < sizeof(prefix) - 1u; ++i) message[used++] = prefix[i];
    while (*name) message[used++] = *name++;
    const char middle[] = " init_pid=";
    for (size_t i = 0; i < sizeof(middle) - 1u; ++i) message[used++] = middle[i];
    char reversed[10]; size_t digits = 0;
    do { reversed[digits++] = (char)('0' + (pid % 10u)); pid /= 10u; }
    while (pid && digits < sizeof(reversed));
    while (digits) message[used++] = reversed[--digits];
    message[used] = 0;
    koronos_target_log(message);
}
static bool marker_prefix_matches(const char *bytes, uint64_t length,
                                  const char *prefix, uint64_t prefix_len,
                                  uint32_t pid) {
    /* The canonical production contract is
         USERSPACE READY: target=<t> init_pid=<pid>
       The earlier acceptance probe used
         USERSPACE READY: <t> init pid=<pid>
       Accept both so a real payload is not reported as missing, while still
       requiring the exact target and PID the kernel itself assigned. */
    if (length < prefix_len + 2u) return false;
    for (uint64_t i = 0; i + prefix_len < length; ++i) {
        uint64_t j = 0;
        while (j < prefix_len && bytes[i + j] == prefix[j]) ++j;
        if (j != prefix_len) continue;
        uint64_t k = i + prefix_len;
        uint32_t parsed = 0, digits = 0;
        while (k < length && bytes[k] >= '0' && bytes[k] <= '9') {
            parsed = parsed * 10u + (uint32_t)(bytes[k] - '0');
            ++k; ++digits;
        }
        if (digits && parsed == pid &&
            (k == length || bytes[k] == '\n' || bytes[k] == '\r' || bytes[k] == ' ')) {
            return true;
        }
    }
    return false;
}

static bool target_marker(const char *bytes, uint64_t length, Target target, uint32_t pid) {
    const char *name = target_name(target);
    char canonical[96];
    char legacy[96];
    uint64_t c = 0, l = 0;
    const char *a = "USERSPACE READY: target=";
    while (*a) canonical[c++] = *a++;
    const char *n = name;
    while (*n) canonical[c++] = *n++;
    const char *b = " init_pid=";
    while (*b) canonical[c++] = *b++;

    const char *p = "USERSPACE READY: ";
    while (*p) legacy[l++] = *p++;
    n = name;
    while (*n) legacy[l++] = *n++;
    const char *q = " init pid=";
    while (*q) legacy[l++] = *q++;
    if (marker_prefix_matches(bytes, length, canonical, c, pid)) return true;
    return marker_prefix_matches(bytes, length, legacy, l, pid);
}
}

extern "C" uint32_t koronos_target_userspace_ready(void) { return ready_seen; }
extern "C" uint32_t koronos_target_active_pid(void) {
    return active_target != TARGET_NONE ? active_pid : 0u;
}
static uint32_t validate_active_user_context(uint64_t user_rip) {
    if (active_target == TARGET_NONE || !active_pid || !active_root) return 0u;
    if (user_rip < 0x0000000100000000ull || user_rip >= 0x0000800000000000ull) return 0u;
    uint64_t current_cr3 = 0;
    __asm__ volatile("mov %%cr3, %0" : "=r"(current_cr3));
    return ((current_cr3 & 0x000FFFFFFFFFF000ull) == active_root) ? active_pid : 0u;
}
extern "C" uint32_t koronos_target_validate_syscall_context(uint64_t user_rip) {
    return validate_active_user_context(user_rip);
}
extern "C" uint32_t koronos_target_note_user_syscall(uint64_t user_rip, uint64_t user_cs) {
    /* This acknowledgement is only reachable from the DPL3 INT 0x80 gate.
       The CPU-saved CS RPL, not an inferred user RIP, proves CPL3 origin. */
    if ((user_cs & 3u) != 3u) return 0u;
    const uint32_t pid = validate_active_user_context(user_rip);
    if (!pid) return 0u;
    if (!syscall_ack_seen) {
        syscall_ack_seen = 1u;
        log_user_init_syscall(static_cast<Target>(active_target), pid);
    }
    return pid;
}
static void log_pid1_active(Target target, uint32_t pid) {
    char message[96];
    const char prefix[] = "KORONOS PID1 ACTIVE: target=";
    size_t used = 0;
    for (size_t i = 0; i < sizeof(prefix) - 1u; ++i) message[used++] = prefix[i];
    const char *name = target_name(target);
    while (*name) message[used++] = *name++;
    const char middle[] = " init_pid=";
    for (size_t i = 0; i < sizeof(middle) - 1u; ++i) message[used++] = middle[i];
    char reversed[10]; size_t digits = 0;
    do { reversed[digits++] = (char)('0' + (pid % 10u)); pid /= 10u; }
    while (pid && digits < sizeof(reversed));
    while (digits) message[used++] = reversed[--digits];
    message[used] = 0;
    koronos_target_log(message);
}

extern "C" int koronos_target_note_user_write(const char *bytes, uint64_t length) {
    if (!bytes || !length || active_target==TARGET_NONE || !active_pid) return 0;
    /* The syscall dispatcher validated this caller's RIP and CR3. Require
       the prior DPL3 acknowledgement and the same PID in RUNNING state. */
    if (!ready_seen && syscall_ack_seen &&
        target_marker(bytes,length,static_cast<Target>(active_target),active_pid)) {
        chimera_process_image current{};
        if (chimera_process_get(active_pid, &current) != 0 ||
            current.pid != active_pid || current.state != CHIMERA_PROCESS_RUNNING) {
            koronos_target_log("[RUN ] ERROR: readiness rejected; PID 1 is not kernel-state RUNNING");
            return 0;
        }
        if (koronos_supervisor_mark_ready(active_pid) != 0) {
            koronos_target_log("[RUN ] ERROR: process supervisor rejected PID 1 readiness");
            return 0;
        }
        ready_seen=1;
        if (koronos_supervisor_text_fallback_active())
            koronos_target_log("[SUPV] PID 1 ready; text fallback remains active until display and input services are independently supervised");
        /* The startup deadline ends only after kernel-verified readiness.
           The current synchronous entry remains occupied by PID 1; this does
           not yet provide scheduling or child supervision. */
        koronos_user_timeout_disarm();
        /* Readiness is the point where the target owns the console. Enable
           COM1 RX (IRQ4) and the tick (IRQ0) so read(0) can block and be
           woken by the UART instead of spinning. */
        koronos_console_start();
        log_pid1_active(static_cast<Target>(active_target), active_pid);
        return 1;
    }
    return 0;
}

extern "C" int koronos_launch_selected_userspace(void) {
    if (attempted) return 0;
    attempted=true;
    koronos_supervisor_init();
    const chimera_boot_module *selected=nullptr;
    uint32_t count=0;
    for (uint32_t i=0;i<chimera_multiboot_module_count();++i) {
        const chimera_boot_module *m=chimera_multiboot_module(i);
        if (m && m->kind==CHIMERA_MODULE_USER_INIT_ELF) { selected=m; ++count; }
    }
    if (count==0) return 0; // Kernel-only smoke boots intentionally have no user ELF.
    if (count!=1 || !selected || !selected->base || selected->size<sizeof(koronos_elf64_ehdr) ||
        selected->size>MAX_INIT_IMAGE || selected->base>=KORONOS_FRAME_PHYS_LIMIT ||
        selected->size>KORONOS_FRAME_PHYS_LIMIT-selected->base) {
        koronos_target_log("[RUN ] ERROR: expected exactly one bounded USER_INIT_ELF module");
        return -1;
    }
    const Target target=parse_target(selected->cmdline);
    if (target==TARGET_NONE) {
        koronos_target_log("[RUN ] ERROR: user init module must select exactly one target=live|installer|recovery");
        return -2;
    }

    const uint32_t root_kind = target==TARGET_LIVE ? CHIMERA_MODULE_LIVE_INITRAMFS :
                               (target==TARGET_RECOVERY ? CHIMERA_MODULE_RECOVERY_INITRAMFS :
                                CHIMERA_MODULE_INSTALL_IMAGE);
    const chimera_boot_module *root_module = chimera_multiboot_find(root_kind);
    if (!root_module || !root_module->base || root_module->size==0 ||
        root_module->base>=KORONOS_FRAME_PHYS_LIMIT ||
        root_module->size>KORONOS_FRAME_PHYS_LIMIT-root_module->base) {
        koronos_target_log("[RUN ] ERROR: selected target has no bounded uncompressed initramfs module");
        return -16;
    }
    const void *root_archive = koronos_phys_to_virt(root_module->base,root_module->size);
    if (!root_archive || koronos_vfs_mount_initramfs(root_archive,root_module->size)!=0) {
        koronos_target_log("[RUN ] ERROR: target initramfs failed newc validation or RAM namespace mount");
        return -17;
    }
    uint32_t init_node = 0;
    koronos_initramfs_stat init_stat{};
    if (koronos_initramfs_lookup("/init",&init_node)!=0 ||
        koronos_initramfs_stat_node(init_node,&init_stat)!=0 || init_stat.type!=2u) {
        koronos_initramfs_unmount();
        koronos_target_log("[RUN ] ERROR: target initramfs has no regular /init entry");
        return -18;
    }
    koronos_target_log("[RAM ] / mounted from validated read-only CPIO; bounded writable /tmp tmpfs reserved; /init validated (not yet a general VFS mount)");
    if (!koronos_address_space_ready()) {
        koronos_target_log("[RUN ] ERROR: address-space/ring-3 backend unavailable");
        return -3;
    }
    const chimera_elf_load_ops *ops=koronos_address_space_loader_ops();
    if (!ops) {
        koronos_target_log("[RUN ] ERROR: ELF loader has no real address-space operations");
        return -4;
    }

    const void *init_image = koronos_phys_to_virt(selected->base, selected->size);
    if (!init_image) {
        koronos_target_log("[RUN ] ERROR: USER_INIT_ELF has no verified physical-to-virtual alias");
        return -5;
    }
    chimera_process_image process{};
    const int pid=chimera_process_admit_elf(init_image,
        selected->size,KORONOS_EM_X86_64,USER_STACK_TOP,&process);
    if (pid<=0) {
        koronos_target_log("[RUN ] ERROR: selected user init failed protected-process admission");
        return -5;
    }
    chimera_loaded_elf loaded{};
    const int load_rc=chimera_elf_load_user_image(
        init_image,selected->size,
        KORONOS_EM_X86_64,USER_STACK_TOP,USER_STACK_SIZE,ops,nullptr,&loaded);
    if (load_rc!=0) {
        (void)chimera_process_fault(static_cast<uint32_t>(pid), load_rc);
        koronos_target_log("[RUN ] ERROR: selected user init ELF load failed");
        return -6;
    }
    const uint64_t root=koronos_address_space_root(loaded.address_space);
    if (!root) {
        ops->destroy_address_space(nullptr,loaded.address_space);
        (void)chimera_process_fault(static_cast<uint32_t>(pid), -7);
        koronos_target_log("[RUN ] ERROR: selected user init has no owned CR3 root");
        return -7;
    }
    active_target=target;
    active_pid=static_cast<uint32_t>(pid);
    active_root=root;
    syscall_ack_seen=0;
    ready_seen=0;
    if (chimera_process_set_state(active_pid,CHIMERA_PROCESS_RUNNING) != 0 ||
        koronos_supervisor_register(active_pid,KORONOS_SUPERVISOR_INIT) != 0) {
        ops->destroy_address_space(nullptr,loaded.address_space);
        (void)chimera_process_fault(active_pid,-12);
        active_target=TARGET_NONE;
        active_pid=0;
        active_root=0;
        koronos_target_log("[RUN ] ERROR: PID 1 could not be registered with the process supervisor");
        return -12;
    }
    // 100 Hz PIT deadline: 1,000 ticks gives user init ten seconds to return
    // and emit readiness. This is enforced by IRQ0 inside the kernel, not by
    // the outer QEMU test timeout.
    if (koronos_user_timeout_arm(1000u) != 0) {
        ops->destroy_address_space(nullptr,loaded.address_space);
        (void)chimera_process_fault(active_pid, -10);
        active_target=TARGET_NONE;
        koronos_target_log("[RUN ] ERROR: failed to arm PIT-backed in-kernel user timeout");
        return -10;
    }
    koronos_target_log("[RUN ] Dispatching selected user init through CR3 + ring-3 entry with 10s kernel deadline");
    /* _start is a freestanding C entry, not a CRT process-entry shim.
     * Give it the SysV function-entry stack alignment (RSP % 16 == 8).
     * The full final stack page is already mapped by the ELF loader. */
    const uint64_t user_entry_stack = loaded.user_stack_top - sizeof(uint64_t);
    const int exit_code=koronos_arch_enter_user(root,loaded.entry,user_entry_stack);
    koronos_user_timeout_disarm();
    ops->destroy_address_space(nullptr,loaded.address_space);
    if (exit_code == 0) (void)chimera_process_exit(active_pid, 0);
    else (void)chimera_process_fault(active_pid, exit_code);
    (void)koronos_supervisor_note_exit(active_pid,exit_code);
    /* Drop this process's descriptor table only after it has left ring 3. */
    koronos_syscall_release_process_fds(active_pid);
    active_target=TARGET_NONE;
    active_root=0;
    if (exit_code == -10) {
        koronos_target_log("[RUN ] ERROR: in-kernel PIT deadline expired; user process aborted and address space will be reclaimed");
        return -11;
    }
    if (!ready_seen) {
        koronos_target_log("[RUN ] ERROR: userspace init exited before its target-specific USERSPACE READY handshake");
        return -8;
    }
    if (exit_code!=0) {
        koronos_target_log("[RUN ] ERROR: userspace init exited nonzero after readiness");
        return -9;
    }
    koronos_target_log("[RUN ] Target userspace init emitted its own readiness handshake and exited cleanly");
    return 0;
}
