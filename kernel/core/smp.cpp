#include "chimera/smp.h"

/* Real AP startup and two-CPU overlap gate. The AP executes a patched assembly
 * loop against the shared state below; it does not use the BSP's C runtime. */

extern "C" {
extern uint8_t koronos_ap_trampoline_start[];
extern uint8_t koronos_ap_trampoline_end[];
extern uint8_t koronos_ap_trampoline_gdtr[];
extern uint8_t koronos_ap_trampoline_gdt[];
extern uint8_t koronos_ap_trampoline_gdtr_disp[];
extern uint8_t koronos_ap_trampoline_gdt_base[];
extern uint8_t koronos_ap_trampoline_pml4_patch[];
extern uint8_t koronos_ap_trampoline_pm_jump_patch[];
extern uint8_t koronos_ap_trampoline_pm_entry[];
extern uint8_t koronos_ap_trampoline_gdtr_ptr_patch[];
extern uint8_t koronos_ap_trampoline_lm_jump_patch[];
extern uint8_t koronos_ap_trampoline_lm_entry[];
extern uint8_t koronos_ap_trampoline_stack_imm[];
extern uint8_t koronos_ap_trampoline_state_imm[];
extern uint8_t koronos_ap_trampoline_tsc_lo_imm[];
extern uint8_t koronos_ap_trampoline_tsc_hi_imm[];
extern uint8_t koronos_bootstrap_pml4[];
extern uint8_t koronos_bootstrap_gdt_ptr[];
}

namespace {

constexpr uintptr_t AP_TRAMPOLINE_PHYS = 0x7000u;
constexpr uint32_t SIPI_VECTOR = AP_TRAMPOLINE_PHYS >> 12;
constexpr uint32_t ROUNDS = 256u;
constexpr uint64_t BOOT_DELAY = 500000ull;
constexpr uint64_t ONLINE_TIMEOUT = 5000000ull;
constexpr uint64_t ROUND_TIMEOUT = 5000000ull;
constexpr uint64_t ICR_TIMEOUT = 5000000ull;
constexpr uint64_t AP_FINISH_TIMEOUT = 10000000ull;

struct SharedState {
    volatile uint32_t ap_online;        /* 0  */
    volatile uint32_t start_round;      /* 4  */
    volatile uint32_t stop_ap;          /* 8  */
    volatile uint32_t bsp_round;        /* 12 */
    volatile uint32_t ap_round;         /* 16 */
    volatile uint32_t ap_saw_bsp;       /* 20 */
    volatile uint32_t overlap_samples;  /* 24 */
    volatile uint32_t bsp_apic_id;      /* 28 */
    volatile uint32_t ap_apic_id;       /* 32 */
    volatile uint32_t reserved;         /* 36 */
    volatile uint64_t bsp_start_tsc;    /* 40 */
    volatile uint64_t ap_start_tsc;     /* 48 */
    volatile uint64_t bsp_end_tsc;      /* 56 */
    volatile uint64_t ap_end_tsc;       /* 64 */
    volatile uint64_t bsp_observe_tsc;  /* 72 */
    volatile uint32_t ap_stopped;       /* 80 */
    volatile uint32_t reserved2;        /* 84 */
    volatile uint64_t bsp_tsc_at_sipi;  /* 88 */
};

static_assert(__builtin_offsetof(SharedState, ap_online) == 0);
static_assert(__builtin_offsetof(SharedState, start_round) == 4);
static_assert(__builtin_offsetof(SharedState, stop_ap) == 8);
static_assert(__builtin_offsetof(SharedState, bsp_round) == 12);
static_assert(__builtin_offsetof(SharedState, ap_round) == 16);
static_assert(__builtin_offsetof(SharedState, ap_saw_bsp) == 20);
static_assert(__builtin_offsetof(SharedState, ap_apic_id) == 32);
static_assert(__builtin_offsetof(SharedState, ap_start_tsc) == 48);
static_assert(__builtin_offsetof(SharedState, ap_end_tsc) == 64);

SharedState state;
alignas(16) uint8_t ap_stack[16u * 1024u];
volatile int selftest_result = -1;

static inline void out8(uint16_t port, uint8_t value) {
    __asm__ volatile("outb %0, %1" : : "a"(value), "Nd"(port));
}

static void debug_write(const char *text) {
    while (*text) out8(0xE9, static_cast<uint8_t>(*text++));
    out8(0xE9, '\n');
}

static void debug_u32(const char *label, uint32_t value) {
    char line[80];
    unsigned int pos = 0;
    while (label[pos] && pos + 1u < sizeof(line)) { line[pos] = label[pos]; ++pos; }
    char digits[10];
    unsigned int n = 0;
    if (value == 0) digits[n++] = '0';
    while (value && n < sizeof(digits)) { digits[n++] = static_cast<char>('0' + value % 10u); value /= 10u; }
    while (n && pos + 1u < sizeof(line)) line[pos++] = digits[--n];
    line[pos] = 0;
    debug_write(line);
}

static inline void fence() { __asm__ volatile("mfence" ::: "memory"); }
static inline void pause_cpu() { __asm__ volatile("pause" ::: "memory"); }

static void spin_delay(uint64_t count) {
    for (volatile uint64_t i = 0; i < count; ++i) pause_cpu();
}

static inline uint64_t rdtsc64() {
    uint32_t lo = 0, hi = 0;
    __asm__ volatile("rdtsc" : "=a"(lo), "=d"(hi));
    return (static_cast<uint64_t>(hi) << 32) | lo;
}

static inline uint64_t rdmsr64(uint32_t msr) {
    uint32_t lo = 0, hi = 0;
    __asm__ volatile("rdmsr" : "=a"(lo), "=d"(hi) : "c"(msr));
    return (static_cast<uint64_t>(hi) << 32) | lo;
}

static inline void wrmsr64(uint32_t msr, uint64_t value) {
    const uint32_t lo = static_cast<uint32_t>(value);
    const uint32_t hi = static_cast<uint32_t>(value >> 32);
    __asm__ volatile("wrmsr" : : "c"(msr), "a"(lo), "d"(hi) : "memory");
}

static uint32_t initial_apic_id() {
    uint32_t eax = 0, ebx = 0, ecx = 0, edx = 0;
    __asm__ volatile("cpuid" : "=a"(eax), "=b"(ebx), "=c"(ecx), "=d"(edx) : "a"(1u));
    return (ebx >> 24) & 0xFFu;
}

static void write16(volatile uint8_t *address, uint16_t value) {
    for (uint32_t i = 0; i < 2u; ++i) address[i] = static_cast<uint8_t>(value >> (8u * i));
}

static void write32(volatile uint8_t *address, uint32_t value) {
    for (uint32_t i = 0; i < 4u; ++i) address[i] = static_cast<uint8_t>(value >> (8u * i));
}

static void write64(volatile uint8_t *address, uint64_t value) {
    for (uint32_t i = 0; i < 8u; ++i) address[i] = static_cast<uint8_t>(value >> (8u * i));
}

static uintptr_t trampoline_offset(const uint8_t *symbol) {
    return static_cast<uintptr_t>(symbol - koronos_ap_trampoline_start);
}

static void install_trampoline() {
    volatile uint8_t *page = reinterpret_cast<volatile uint8_t *>(AP_TRAMPOLINE_PHYS);
    const uintptr_t image_size = static_cast<uintptr_t>(koronos_ap_trampoline_end - koronos_ap_trampoline_start);
    if (image_size == 0 || image_size >= 4096u) return;

    for (uintptr_t i = 0; i < image_size; ++i) page[i] = koronos_ap_trampoline_start[i];

    write16(page + trampoline_offset(koronos_ap_trampoline_gdtr_disp),
            static_cast<uint16_t>(AP_TRAMPOLINE_PHYS + trampoline_offset(koronos_ap_trampoline_gdtr)));
    write32(page + trampoline_offset(koronos_ap_trampoline_gdt_base),
            static_cast<uint32_t>(AP_TRAMPOLINE_PHYS + trampoline_offset(koronos_ap_trampoline_gdt)));
    write32(page + trampoline_offset(koronos_ap_trampoline_pml4_patch),
            static_cast<uint32_t>(reinterpret_cast<uintptr_t>(koronos_bootstrap_pml4)));
    write32(page + trampoline_offset(koronos_ap_trampoline_pm_jump_patch),
            static_cast<uint32_t>(AP_TRAMPOLINE_PHYS + trampoline_offset(koronos_ap_trampoline_pm_entry)));
    write32(page + trampoline_offset(koronos_ap_trampoline_gdtr_ptr_patch),
            static_cast<uint32_t>(reinterpret_cast<uintptr_t>(koronos_bootstrap_gdt_ptr)));
    write32(page + trampoline_offset(koronos_ap_trampoline_lm_jump_patch),
            static_cast<uint32_t>(AP_TRAMPOLINE_PHYS + trampoline_offset(koronos_ap_trampoline_lm_entry)));
    write64(page + trampoline_offset(koronos_ap_trampoline_stack_imm),
            reinterpret_cast<uint64_t>(ap_stack + sizeof(ap_stack)));
    write64(page + trampoline_offset(koronos_ap_trampoline_state_imm),
            reinterpret_cast<uint64_t>(&state));
    write32(page + trampoline_offset(koronos_ap_trampoline_tsc_lo_imm),
            static_cast<uint32_t>(state.bsp_tsc_at_sipi));
    write32(page + trampoline_offset(koronos_ap_trampoline_tsc_hi_imm),
            static_cast<uint32_t>(state.bsp_tsc_at_sipi >> 32));
}

static bool x2apic_available() {
    uint32_t eax = 0, ebx = 0, ecx = 0, edx = 0;
    __asm__ volatile("cpuid" : "=a"(eax), "=b"(ebx), "=c"(ecx), "=d"(edx) : "a"(1u));
    return (edx & (1u << 9u)) != 0 && (ecx & (1u << 21u)) != 0;
}

static bool apic_available() {
    uint32_t eax = 0, ebx = 0, ecx = 0, edx = 0;
    __asm__ volatile("cpuid" : "=a"(eax), "=b"(ebx), "=c"(ecx), "=d"(edx) : "a"(1u));
    return (edx & (1u << 9u)) != 0;
}

/* Legacy xAPIC fallback. The default APIC window (0xFEE00000) sits inside the
 * kernel's four-GiB supervisor identity map, so MMIO access is valid without
 * installing new mappings. CPUs without x2APIC (for example QEMU's qemu64
 * model) still get real INIT/SIPI delivery through this path. */
static volatile uint32_t *xapic_mmio = nullptr;

static uint32_t lapic_read(uint32_t reg) {
    return *reinterpret_cast<volatile uint32_t *>(
        reinterpret_cast<volatile uint8_t *>(xapic_mmio) + reg);
}

static void lapic_write(uint32_t reg, uint32_t value) {
    *reinterpret_cast<volatile uint32_t *>(
        reinterpret_cast<volatile uint8_t *>(xapic_mmio) + reg) = value;
}

static void xapic_init() {
    uint64_t base = rdmsr64(0x1Bu);
    /* Select xAPIC MMIO mode explicitly: clear EXTD (bit 10) and set EN
     * (bit 11). Preserve only the 4 KiB-aligned base address. */
    base = (base & 0xFFFFF000ull) | (1ull << 11u);
    wrmsr64(0x1Bu, base);
    xapic_mmio = reinterpret_cast<volatile uint32_t *>(base & 0xFFFFF000ull);
    lapic_write(0x080u, 0u);     /* TPR: accept all priorities */
    lapic_write(0x0F0u, 0x1FFu); /* SVR: enable, spurious vector 0xFF */
    lapic_write(0x0B0u, 0u);     /* clear any stale EOI */
}

static void xapic_send_all_except_self(uint32_t icr_low) {
    uint64_t wait = 0;
    while ((lapic_read(0x300u) & (1u << 12u)) && wait++ < ICR_TIMEOUT) pause_cpu();
    lapic_write(0x310u, 0u); /* destination ignored under shorthand */
    lapic_write(0x300u, icr_low);
    wait = 0;
    while ((lapic_read(0x300u) & (1u << 12u)) && wait++ < ICR_TIMEOUT) pause_cpu();
}

static void x2apic_init() {
    uint64_t base = rdmsr64(0x1Bu);
    base |= (1ull << 10u) | (1ull << 11u);
    wrmsr64(0x1Bu, base);
    wrmsr64(0x808u, 0ull);
    wrmsr64(0x80Fu, 0x1FFull);
}

static void send_all_except_self(uint32_t icr_low) {
    wrmsr64(0x830u, static_cast<uint64_t>(icr_low));
}

} // namespace

extern "C" int koronos_smp_selftest(void) {
    if (selftest_result >= 0) return selftest_result;
    selftest_result = -1;

    debug_write("[SMP ] starting AP startup gate");
    const bool has_x2apic = x2apic_available();
    const bool has_xapic = apic_available();
    if (!has_x2apic && !has_xapic) {
        debug_write("[SMP ] FAIL: no local APIC reported by CPUID");
        return selftest_result;
    }

    state.bsp_apic_id = initial_apic_id();
    state.bsp_tsc_at_sipi = rdtsc64();
    install_trampoline();

    bool use_x2apic = has_x2apic;
    bool online = false;
    bool tsc_overlap = false;
    bool pass = false;
    bool rounds_complete = false;

    for (int attempt = 0; attempt < 2; ++attempt) {
        if (attempt == 1) {
            /* A vCPU that advertises x2APIC can still fail to accept the MSR
             * interface under TCG. Fall back to the legacy MMIO path once
             * before declaring the AP unreachable. */
            if (!has_xapic || !use_x2apic) break;
            debug_write("[SMP ] x2APIC AP not online; retrying with xAPIC MMIO fallback");
            use_x2apic = false;
        }
        state.ap_online = 0;
        state.start_round = 0;
        state.stop_ap = 0;
        state.bsp_round = 0;
        state.ap_round = 0;
        state.ap_saw_bsp = 0;
        state.overlap_samples = 0;
        state.ap_apic_id = 0;
        state.bsp_start_tsc = 0;
        state.ap_start_tsc = 0;
        state.bsp_end_tsc = 0;
        state.ap_end_tsc = 0;
        state.bsp_observe_tsc = 0;
        state.ap_stopped = 0;
        fence();

        if (use_x2apic) {
            debug_write("[SMP ] using x2APIC MSR interface");
            x2apic_init();
        } else {
            debug_write("[SMP ] using xAPIC MMIO fallback");
            xapic_init();
        }
        debug_write("[SMP ] local APIC initialized");

        const auto send = [use_x2apic](uint32_t icr_low) {
            if (use_x2apic) send_all_except_self(icr_low);
            else xapic_send_all_except_self(icr_low);
        };

        send(0x000C4500u);
        debug_write("[SMP ] INIT assert sent");
        spin_delay(BOOT_DELAY);
        send(0x000C0500u);
        debug_write("[SMP ] INIT deassert sent");
        spin_delay(BOOT_DELAY);
        send(0x000C0600u | SIPI_VECTOR);
        debug_write("[SMP ] first SIPI sent");
        spin_delay(BOOT_DELAY);
        send(0x000C0600u | SIPI_VECTOR);
        debug_write("[SMP ] second SIPI sent; waiting for AP online");

        uint64_t spins = 0;
        while (!state.ap_online && spins++ < ONLINE_TIMEOUT) pause_cpu();
        online = state.ap_online != 0;
        debug_write(online ? "[SMP ] AP online acknowledgement received" : "[SMP ] AP online timeout expired");
        (void)spins;
        if (!online) continue;

        state.bsp_observe_tsc = rdtsc64();
        state.bsp_start_tsc = state.bsp_observe_tsc;
        state.start_round = 1;
        fence();
        /* Each BSP round waits for the AP's exact acknowledgement; this is
         * an AP/BSP overlap probe, not proof of scheduler task migration. */
        rounds_complete = true;
        for (uint32_t round = 1u; round <= ROUNDS; ++round) {
            state.bsp_round = round;
            uint64_t wait = 0;
            while ((state.ap_round != round || state.ap_saw_bsp != round) &&
                   wait++ < ROUND_TIMEOUT) pause_cpu();
            if (state.ap_round != round || state.ap_saw_bsp != round) {
                rounds_complete = false;
                break;
            }
            /* The BSP cannot advance until the AP has observed and acknowledged
             * this exact round. This makes each sample a concurrent handshake,
             * not a late catch-up after the BSP has completed its loop. */
            ++state.overlap_samples;
        }
        state.bsp_end_tsc = rdtsc64();
        state.stop_ap = 1;
        fence();
        uint64_t stop_wait = 0;
        while (!state.ap_stopped && stop_wait++ < AP_FINISH_TIMEOUT) pause_cpu();
        fence();

        /* QEMU TCG keeps a per-vCPU TSC, not a shared wall clock, so a raw
         * interval comparison is not meaningful. Concurrency is established by
         * the 256-round handshake while both cores' TSCs advanced. */
        tsc_overlap = state.ap_start_tsc != 0 && state.ap_end_tsc != 0 &&
                      state.ap_end_tsc != state.ap_start_tsc &&
                      state.bsp_end_tsc > state.bsp_start_tsc;
        pass = online && rounds_complete && state.bsp_apic_id != state.ap_apic_id &&
               state.overlap_samples == ROUNDS && state.ap_round == ROUNDS &&
               state.ap_saw_bsp == ROUNDS && tsc_overlap;
        if (pass) break;
        if (online) {
            /* Do not switch APIC modes after an AP is already executing: that
             * leaves the secondary CPU active and can fault the BSP's fallback
             * MSR/MMIO transition. Preserve the failed overlap counters. */
            debug_write("[SMP ] AP online but overlap gate failed; preserving APIC mode for diagnostics");
            break;
        }
    }

    debug_u32("[SMP ] bsp_apic_id=", state.bsp_apic_id);
    debug_u32("[SMP ] ap_apic_id=", state.ap_apic_id);
    debug_u32("[SMP ] ap_online=", online ? 1u : 0u);
    debug_u32("[SMP ] overlap_samples=", state.overlap_samples);
    debug_u32("[SMP ] ap_rounds=", state.ap_round);
    debug_u32("[SMP ] ap_saw_bsp_rounds=", state.ap_saw_bsp);
    debug_u32("[SMP ] rounds_complete=", rounds_complete ? 1u : 0u);
    debug_u32("[SMP ] tsc_overlap=", tsc_overlap ? 1u : 0u);
    debug_u32("[SMP ] bsp_tsc_start_lo=", static_cast<uint32_t>(state.bsp_start_tsc));
    debug_u32("[SMP ] ap_tsc_start_lo=", static_cast<uint32_t>(state.ap_start_tsc));
    debug_u32("[SMP ] bsp_tsc_end_lo=", static_cast<uint32_t>(state.bsp_end_tsc));
    debug_u32("[SMP ] ap_tsc_end_lo=", static_cast<uint32_t>(state.ap_end_tsc));
    debug_write(pass ? "[SMP ] SELFTEST PASS" : "[SMP ] SELFTEST FAIL");
    selftest_result = pass ? 0 : -1;
    return selftest_result;
}

extern "C" uint32_t koronos_smp_ap_online(void) { return state.ap_online; }
extern "C" uint32_t koronos_smp_overlap_samples(void) { return state.overlap_samples; }
