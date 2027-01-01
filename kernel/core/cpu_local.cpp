#include "chimera/cpu_local.h"

#if defined(_MSC_VER)
#include <intrin.h>
#define __ATOMIC_RELAXED 0
#define __ATOMIC_ACQUIRE 1
#define __ATOMIC_RELEASE 2
#define __ATOMIC_ACQ_REL 3
static inline uint32_t chimera_atomic_load(const volatile uint32_t *ptr, int) {
    return static_cast<uint32_t>(_InterlockedOr(
        reinterpret_cast<volatile long *>(const_cast<uint32_t *>(ptr)), 0L));
}
static inline bool chimera_atomic_cas(volatile uint32_t *ptr, uint32_t *expected,
                                     uint32_t desired, int, int) {
    const long observed = _InterlockedCompareExchange(
        reinterpret_cast<volatile long *>(ptr), static_cast<long>(desired),
        static_cast<long>(*expected));
    if (static_cast<uint32_t>(observed) == *expected) return true;
    *expected = static_cast<uint32_t>(observed);
    return false;
}
static inline uint32_t chimera_atomic_add(volatile uint32_t *ptr, uint32_t value, int) {
    return static_cast<uint32_t>(_InterlockedExchangeAdd(
        reinterpret_cast<volatile long *>(ptr), static_cast<long>(value)));
}
#define __atomic_load_n(ptr, order) chimera_atomic_load((ptr), (order))
#define __atomic_compare_exchange_n(ptr, expected, desired, weak, success, failure) \
    chimera_atomic_cas((ptr), (expected), (desired), (success), (failure))
#define __atomic_fetch_add(ptr, value, order) chimera_atomic_add((ptr), (value), (order))
#define __atomic_fetch_sub(ptr, value, order) chimera_atomic_add((ptr), 0u - (value), (order))
#endif

namespace {
alignas(64) chimera_cpu_local cpu_blocks[CHIMERA_CPU_LOCAL_MAX_CPUS]{};
uint32_t configured_count = 0;
#if defined(CHIMERA_CPU_LOCAL_HOST_TEST)
thread_local chimera_cpu_local *host_current = nullptr;
#endif

static bool registered(uint32_t logical_id) {
    return logical_id < configured_count &&
           cpu_blocks[logical_id].self == &cpu_blocks[logical_id];
}

#if !defined(CHIMERA_CPU_LOCAL_HOST_TEST) && defined(__x86_64__)
static int write_local_apic_tpr(uint32_t irql) {
    uint32_t tpr = irql <= CHIMERA_IRQL_DISPATCH ? 0u : (irql - CHIMERA_IRQL_DISPATCH) << 4u;
    if (tpr > 0xF0u) tpr = 0xF0u;
    uint32_t lo = 0, hi = 0;
    __asm__ volatile("rdmsr" : "=a"(lo), "=d"(hi) : "c"(0x1Bu));
    const uint64_t apic_base = (static_cast<uint64_t>(hi) << 32) | lo;
    if ((apic_base & (1ull << 11u)) == 0) {
        const uint64_t enabled = apic_base | (1ull << 11u);
        __asm__ volatile("wrmsr" : : "c"(0x1Bu),
                         "a"(static_cast<uint32_t>(enabled)),
                         "d"(static_cast<uint32_t>(enabled >> 32)) : "memory");
    }
    if (apic_base & (1ull << 10u)) {
        const uint32_t value = tpr;
        __asm__ volatile("wrmsr" : : "c"(0x808u), "a"(value), "d"(0u) : "memory");
    } else {
        const uintptr_t base = static_cast<uintptr_t>(apic_base & 0xFFFFF000ull);
        if (!base) return -4;
        *reinterpret_cast<volatile uint32_t *>(base + 0x80u) = tpr;
    }
    return 0;
}

/* Resolve the hardware APIC ID without relying on GS or a bound CPU-local
 * block. This is safe during early BSP boot, before IA32_GS_BASE is written,
 * and on an AP that has not yet bound its own GS base. */
static uint32_t current_apic_id() {
    uint32_t lo = 0, hi = 0;
    __asm__ volatile("rdmsr" : "=a"(lo), "=d"(hi) : "c"(0x1Bu));
    const uint64_t apic_base = (static_cast<uint64_t>(hi) << 32) | lo;
    if (apic_base & (1ull << 10u)) {
        __asm__ volatile("rdmsr" : "=a"(lo) : "c"(0x802u));
        return lo;
    }
    uint32_t eax = 0, ebx = 0, ecx = 0, edx = 0;
    __asm__ volatile("cpuid" : "=a"(eax), "=b"(ebx), "=c"(ecx), "=d"(edx) : "a"(1u));
    return (ebx >> 24) & 0xFFu;
}
#endif
}

extern "C" int chimera_cpu_local_init(uint32_t cpu_count, uint32_t bsp_apic_id) {
    if (cpu_count == 0 || cpu_count > CHIMERA_CPU_LOCAL_MAX_CPUS) return -1;
    configured_count = 0;
    for (uint32_t i = 0; i < CHIMERA_CPU_LOCAL_MAX_CPUS; ++i)
        cpu_blocks[i] = {};
    configured_count = cpu_count;
    chimera_cpu_local &bsp = cpu_blocks[0];
    bsp.self = &bsp;
    bsp.logical_id = 0;
    bsp.apic_id = bsp_apic_id;
    bsp.online = 1;
    bsp.irql = CHIMERA_IRQL_PASSIVE;
    return 0;
}

extern "C" int chimera_cpu_local_register_ap(uint32_t logical_id, uint32_t apic_id) {
    if (logical_id == 0 || logical_id >= configured_count) return -1;
    for (uint32_t i = 0; i < configured_count; ++i) {
        if (cpu_blocks[i].self == &cpu_blocks[i] && cpu_blocks[i].apic_id == apic_id)
            return -2;
    }
    chimera_cpu_local &cpu = cpu_blocks[logical_id];
    if (cpu.self == &cpu) return -3;
    cpu.self = &cpu;
    cpu.logical_id = logical_id;
    cpu.apic_id = apic_id;
    cpu.online = 0;
    cpu.interrupt_depth = 0;
    cpu.dpc_pending = 0;
    cpu.current_thread = nullptr;
    cpu.irql = CHIMERA_IRQL_PASSIVE;
    return 0;
}

extern "C" int chimera_cpu_local_bind(uint32_t logical_id) {
    if (!registered(logical_id)) return -1;
    chimera_cpu_local *cpu = &cpu_blocks[logical_id];
#if defined(CHIMERA_CPU_LOCAL_HOST_TEST)
    host_current = cpu;
#else
#if !defined(__x86_64__)
    (void)cpu;
    return -2;
#else
    __asm__ volatile("outb %0, $0xE9" : : "a"((uint8_t)'1'));
    const uint64_t base = reinterpret_cast<uint64_t>(cpu);
    const uint32_t lo = static_cast<uint32_t>(base);
    const uint32_t hi = static_cast<uint32_t>(base >> 32);
    __asm__ volatile("outb %0, $0xE9" : : "a"((uint8_t)'2'));
    /* IA32_GS_BASE (0xC0000101): kernel GS is used directly; no SWAPGS ABI. */
    __asm__ volatile("wrmsr" : : "c"(0xC0000101u), "a"(lo), "d"(hi) : "memory");
    __asm__ volatile("outb %0, $0xE9" : : "a"((uint8_t)'3'));
#endif
#endif
    cpu->online = 1;
#if !defined(CHIMERA_CPU_LOCAL_HOST_TEST) && defined(__x86_64__)
    __asm__ volatile("outb %0, $0xE9" : : "a"((uint8_t)'4'));
#endif
    return 0;
}

extern "C" chimera_cpu_local *chimera_cpu_local_current(void) {
#if defined(CHIMERA_CPU_LOCAL_HOST_TEST)
    return host_current;
#else
#if defined(__x86_64__)
    if (__atomic_load_n(&configured_count, __ATOMIC_ACQUIRE) == 0u) return nullptr;
    /* Fast path: GS is bound to a registered CPU-local block (no SWAPGS ABI). */
    uint32_t lo = 0, hi = 0;
    __asm__ volatile("rdmsr" : "=a"(lo), "=d"(hi) : "c"(0xC0000101u));
    const uint64_t gs_base = (static_cast<uint64_t>(hi) << 32) | lo;
    const uintptr_t first = reinterpret_cast<uintptr_t>(cpu_blocks);
    if (gs_base >= first &&
        gs_base < first + sizeof(cpu_blocks)) {
        chimera_cpu_local *cpu = reinterpret_cast<chimera_cpu_local *>(static_cast<uintptr_t>(gs_base));
        if (cpu->self == cpu) return cpu;
    }
    /* Before GS binding, identify the current CPU from its local APIC ID. */
    const int32_t logical = chimera_cpu_local_id_from_apic(current_apic_id());
    return logical >= 0 ? &cpu_blocks[logical] : nullptr;
#else
    return nullptr;
#endif
#endif
}

extern "C" chimera_cpu_local *chimera_cpu_local_by_id(uint32_t logical_id) {
    return registered(logical_id) ? &cpu_blocks[logical_id] : nullptr;
}

extern "C" int32_t chimera_cpu_local_id_from_apic(uint32_t apic_id) {
    for (uint32_t i = 0; i < configured_count; ++i)
        if (registered(i) && cpu_blocks[i].apic_id == apic_id)
            return static_cast<int32_t>(i);
    return -1;
}

extern "C" uint32_t chimera_cpu_local_count(void) {
    return configured_count;
}

extern "C" int chimera_irql_raise(uint32_t new_irql, uint32_t *previous_irql) {
    chimera_cpu_local *cpu = chimera_cpu_local_current();
    if (!cpu || !previous_irql || new_irql > CHIMERA_IRQL_MAX) return -1;
    uint32_t current = __atomic_load_n(&cpu->irql, __ATOMIC_ACQUIRE);
    if (new_irql <= current) return -2;
#if !defined(CHIMERA_CPU_LOCAL_HOST_TEST) && defined(__x86_64__)
    if (write_local_apic_tpr(new_irql) != 0) return -4;
#endif
    if (!__atomic_compare_exchange_n(&cpu->irql, &current, new_irql, false,
                                     __ATOMIC_ACQ_REL, __ATOMIC_ACQUIRE)) {
#if !defined(CHIMERA_CPU_LOCAL_HOST_TEST) && defined(__x86_64__)
        (void)write_local_apic_tpr(current);
#endif
        return -3;
    }
    *previous_irql = current;
    return 0;
}

extern "C" int chimera_irql_lower(uint32_t previous_irql) {
    chimera_cpu_local *cpu = chimera_cpu_local_current();
    if (!cpu || previous_irql > CHIMERA_IRQL_MAX) return -1;
    uint32_t current = __atomic_load_n(&cpu->irql, __ATOMIC_ACQUIRE);
    if (previous_irql > current) return -2;
#if !defined(CHIMERA_CPU_LOCAL_HOST_TEST) && defined(__x86_64__)
    /* Lower the hardware threshold before publishing the restored software
     * level. If the state CAS loses a race, restore the previous TPR. */
    if (write_local_apic_tpr(previous_irql) != 0) return -4;
#endif
    if (!__atomic_compare_exchange_n(&cpu->irql, &current, previous_irql, false,
                                     __ATOMIC_ACQ_REL, __ATOMIC_ACQUIRE)) {
#if !defined(CHIMERA_CPU_LOCAL_HOST_TEST) && defined(__x86_64__)
        (void)write_local_apic_tpr(current);
#endif
        return -3;
    }
    return 0;
}

extern "C" uint32_t chimera_irql_current(void) {
    chimera_cpu_local *cpu = chimera_cpu_local_current();
    return cpu ? __atomic_load_n(&cpu->irql, __ATOMIC_ACQUIRE) : UINT32_MAX;
}

extern "C" int chimera_interrupt_enter(void) {
    chimera_cpu_local *cpu = chimera_cpu_local_current();
    if (!cpu) return -1;
    const uint32_t old = __atomic_fetch_add(&cpu->interrupt_depth, 1u, __ATOMIC_ACQ_REL);
    if (old == UINT32_MAX) {
        __atomic_fetch_sub(&cpu->interrupt_depth, 1u, __ATOMIC_RELEASE);
        return -2;
    }
    return 0;
}

extern "C" int chimera_interrupt_leave(void) {
    chimera_cpu_local *cpu = chimera_cpu_local_current();
    if (!cpu) return -1;
    uint32_t depth = __atomic_load_n(&cpu->interrupt_depth, __ATOMIC_ACQUIRE);
    for (;;) {
        if (depth == 0) return -2;
        if (__atomic_compare_exchange_n(&cpu->interrupt_depth, &depth, depth - 1u, false,
                                        __ATOMIC_ACQ_REL, __ATOMIC_ACQUIRE)) return 0;
    }
}

extern "C" uint32_t chimera_interrupt_nesting(void) {
    chimera_cpu_local *cpu = chimera_cpu_local_current();
    return cpu ? __atomic_load_n(&cpu->interrupt_depth, __ATOMIC_ACQUIRE) : UINT32_MAX;
}
