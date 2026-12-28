/* x87/FXSAVE/XSAVE state detection, ownership, save/restore and migration. */
#include "chimera/fpu_context.h"

#if defined(__x86_64__) || defined(__i386__)
#define CHIMERA_FPU_X86 1
#else
#define CHIMERA_FPU_X86 0
#endif

namespace {

chimera_fpu_features g_features = {};
volatile uint32_t g_features_set = 0u;

#if CHIMERA_FPU_X86
inline void cpuid(uint32_t leaf, uint32_t subleaf,
                  uint32_t &a, uint32_t &b, uint32_t &c, uint32_t &d) {
    __asm__ volatile("cpuid"
                     : "=a"(a), "=b"(b), "=c"(c), "=d"(d)
                     : "a"(leaf), "c"(subleaf));
}

inline uint64_t xgetbv0() {
    uint32_t lo = 0, hi = 0;
    __asm__ volatile(".byte 0x0f, 0x01, 0xd0"
                     : "=a"(lo), "=d"(hi)
                     : "c"(0u));
    return (static_cast<uint64_t>(hi) << 32) | lo;
}

inline void fxsave(void *state) {
    __asm__ volatile("fxsave (%0)" : : "r"(state) : "memory");
}

inline void fxrstor(const void *state) {
    __asm__ volatile("fxrstor (%0)" : : "r"(state) : "memory");
}

/* XSAVE/XRSTOR require EDX:EAX to hold the 64-bit component bitmap mask;
 * pass the OS-enabled XCR0 bits so all active state components are saved. */
inline uint32_t xsave_component_mask() {
    uint32_t lo = 0, hi = 0;
    __asm__ volatile(".byte 0x0f, 0x01, 0xd0"
                     : "=a"(lo), "=d"(hi)
                     : "c"(0u));
    (void)hi;
    return lo;
}

inline void xsave_state(void *state) {
    const uint32_t mask = xsave_component_mask();
    __asm__ volatile("xsave (%2)"
                     : : "a"(mask), "d"(0u), "r"(state) : "memory");
}

inline void xrstor_state(const void *state) {
    const uint32_t mask = xsave_component_mask();
    __asm__ volatile("xrstor (%2)"
                     : : "a"(mask), "d"(0u), "r"(state) : "memory");
}

inline void fninit() {
    __asm__ volatile("fninit" ::: "memory");
}

inline void ldmxcsr_default() {
    const uint32_t mxcsr = 0x1F80u;
    __asm__ volatile("ldmxcsr (%0)" : : "r"(&mxcsr) : "memory");
}
#endif

inline bool aligned(const void *p, uint32_t alignment) {
    return (reinterpret_cast<uintptr_t>(p) % alignment) == 0u;
}

inline bool uses_xsave(const chimera_fpu_features &f) {
    return (f.flags & CHIMERA_FPU_FEATURE_XSAVE) != 0u &&
           (f.flags & CHIMERA_FPU_FEATURE_OSXSAVE) != 0u &&
           (f.xcr0 & (CHIMERA_FPU_XCR0_X87 | CHIMERA_FPU_XCR0_SSE)) ==
               (CHIMERA_FPU_XCR0_X87 | CHIMERA_FPU_XCR0_SSE) &&
           f.xsave_size >= CHIMERA_FPU_MIN_XSAVE_SIZE &&
           f.xsave_size <= CHIMERA_FPU_MAX_STATE_SIZE;
}

} // namespace

extern "C" int chimera_fpu_detect(chimera_fpu_features *out) {
    chimera_fpu_features f = {};
    f.legacy_size = CHIMERA_FPU_LEGACY_SIZE;
    f.xsave_align = CHIMERA_FPU_ALIGN_FXSR;
#if CHIMERA_FPU_X86
    uint32_t a = 0, b = 0, c = 0, d = 0;
    cpuid(0, 0, a, b, c, d);
    const uint32_t max_basic = a;
    if (max_basic < 1u) return -1;

    cpuid(1, 0, a, b, c, d);
    if (d & (1u << 24)) f.flags |= CHIMERA_FPU_FEATURE_FXSR;
    if (d & (1u << 25)) f.flags |= CHIMERA_FPU_FEATURE_SSE;
    if ((d & (1u << 24)) && (d & (1u << 25))) f.flags |= CHIMERA_FPU_FEATURE_X87;
    if (c & (1u << 27)) f.flags |= CHIMERA_FPU_FEATURE_OSXSAVE;
    if (c & (1u << 28)) f.flags |= CHIMERA_FPU_FEATURE_AVX;

    if (max_basic >= 7u) {
        cpuid(7, 0, a, b, c, d);
        if (b & (1u << 16)) f.flags |= CHIMERA_FPU_FEATURE_AVX512;
    }
    if ((f.flags & CHIMERA_FPU_FEATURE_X87) == 0u) return -2;

    if ((f.flags & CHIMERA_FPU_FEATURE_OSXSAVE) && max_basic >= 0xDu) {
        /* XGETBV is Legal only when OSXSAVE is set. */
        const uint64_t xcr0 = xgetbv0();
        f.xcr0 = static_cast<uint32_t>(xcr0);
        cpuid(0xD, 0, a, b, c, d);
        if ((a & (CHIMERA_FPU_XCR0_X87 | CHIMERA_FPU_XCR0_SSE)) ==
                (CHIMERA_FPU_XCR0_X87 | CHIMERA_FPU_XCR0_SSE) &&
            (f.xcr0 & (CHIMERA_FPU_XCR0_X87 | CHIMERA_FPU_XCR0_SSE)) ==
                (CHIMERA_FPU_XCR0_X87 | CHIMERA_FPU_XCR0_SSE)) {
            f.flags |= CHIMERA_FPU_FEATURE_XSAVE;
            uint32_t total = CHIMERA_FPU_MIN_XSAVE_SIZE;
            const uint32_t max_subleaf = c; /* CPUID.(0xD,0).ECX = max subleaf */
            for (uint32_t sub = 2u; sub <= max_subleaf && sub < 64u; ++sub) {
                uint32_t sa = 0, sb = 0, sc = 0, sd = 0;
                cpuid(0xD, sub, sa, sb, sc, sd);
                if ((sa & 1u) && (f.xcr0 & (1u << sub))) {
                    const uint64_t component = static_cast<uint64_t>(sc) + sd;
                    if (component > CHIMERA_FPU_MAX_STATE_SIZE ||
                        total + component > CHIMERA_FPU_MAX_STATE_SIZE) {
                        total = CHIMERA_FPU_MAX_STATE_SIZE + 1u;
                        break;
                    }
                    total += static_cast<uint32_t>(component);
                }
            }
            const uint32_t enumerated = b > c ? b : c; /* max enabled area */
            uint32_t required = total > enumerated ? total : enumerated;
            if (required <= CHIMERA_FPU_MAX_STATE_SIZE && required >= CHIMERA_FPU_MIN_XSAVE_SIZE) {
                f.xsave_size = required;
                f.xsave_align = CHIMERA_FPU_ALIGN_XSAVE;
            } else {
                /* Oversize XSAVE state: stay on the portable FXSAVE path. */
                f.flags &= ~CHIMERA_FPU_FEATURE_XSAVE;
                f.xcr0 = 0;
                f.xsave_size = 0;
                f.xsave_align = CHIMERA_FPU_ALIGN_FXSR;
            }
        }
    }
#else
    return -9; /* unsupported architecture */
#endif
    if (g_features_set == 0u) {
        g_features = f;
        g_features_set = 1u;
    }
    if (out) *out = f;
    return 0;
}

extern "C" int chimera_fpu_set_features(const chimera_fpu_features *features) {
    if (!features) return -1;
    if ((features->flags & CHIMERA_FPU_FEATURE_X87) == 0u) return -1;
    if (uses_xsave(*features)) {
        if (features->xsave_align != CHIMERA_FPU_ALIGN_XSAVE ||
            features->xsave_size > CHIMERA_FPU_MAX_STATE_SIZE) return -1;
    }
    g_features = *features;
    g_features_set = 1u;
    return 0;
}

extern "C" const chimera_fpu_features *chimera_fpu_get_features(void) {
    if (g_features_set == 0u) {
        if (chimera_fpu_detect(nullptr) != 0) return nullptr;
    }
    return g_features_set ? &g_features : nullptr;
}

extern "C" int chimera_fpu_context_init(chimera_fpu_context *ctx, void *state,
                                        uint32_t capacity, uint32_t owner_task) {
    const chimera_fpu_features *f = chimera_fpu_get_features();
    if (!ctx || !state || !f) return -1;
    const bool xsave = uses_xsave(*f);
    const uint32_t required = xsave ? f->xsave_size : f->legacy_size;
    const uint32_t align = xsave ? CHIMERA_FPU_ALIGN_XSAVE : CHIMERA_FPU_ALIGN_FXSR;
    if (capacity < required || !aligned(state, align)) return -2;

    ctx->state = state;
    ctx->size = required;
    ctx->owner_task = owner_task;
    ctx->owner_cpu = 0;
    ctx->generation = 0;
    ctx->migrations = 0;
    ctx->initialized = 0;
    ctx->uses_xsave = xsave ? 1u : 0u;
    ctx->reserved = 0;

    /* Zero the entire area first so reserved fields are deterministic, then
     * install a clean architectural initial state before the first save. */
    uint8_t *bytes = static_cast<uint8_t *>(state);
    for (uint32_t i = 0; i < capacity; ++i) bytes[i] = 0;
#if CHIMERA_FPU_X86
    fninit();
    if (f->flags & CHIMERA_FPU_FEATURE_SSE) ldmxcsr_default();
    if (xsave) xsave_state(state);
    else fxsave(state);
#else
    return -9;
#endif
    ctx->initialized = 1;
    ctx->generation = 1;
    return 0;
}

extern "C" int chimera_fpu_context_save(chimera_fpu_context *ctx, uint32_t cpu) {
    if (!ctx || !ctx->initialized || !ctx->state) return -1;
    const chimera_fpu_features *f = chimera_fpu_get_features();
    if (!f) return -1;
    const bool xsave = ctx->uses_xsave != 0u;
    if (xsave != uses_xsave(*f)) return -4;
    const uint32_t align = xsave ? CHIMERA_FPU_ALIGN_XSAVE : CHIMERA_FPU_ALIGN_FXSR;
    if (!aligned(ctx->state, align)) return -2;
#if CHIMERA_FPU_X86
    if (xsave) xsave_state(ctx->state);
    else fxsave(ctx->state);
#else
    return -9;
#endif
    ctx->owner_cpu = cpu;
    ++ctx->generation;
    return 0;
}

extern "C" int chimera_fpu_context_restore(chimera_fpu_context *ctx, uint32_t cpu) {
    if (!ctx || !ctx->initialized || !ctx->state) return -1;
    const chimera_fpu_features *f = chimera_fpu_get_features();
    if (!f) return -1;
    const bool xsave = ctx->uses_xsave != 0u;
    if (xsave != uses_xsave(*f)) return -4;
    const uint32_t align = xsave ? CHIMERA_FPU_ALIGN_XSAVE : CHIMERA_FPU_ALIGN_FXSR;
    if (!aligned(ctx->state, align)) return -2;
#if CHIMERA_FPU_X86
    if (xsave) xrstor_state(ctx->state);
    else fxrstor(ctx->state);
#else
    return -9;
#endif
    ctx->owner_cpu = cpu;
    return 0;
}

extern "C" int chimera_fpu_context_migrate(chimera_fpu_context *ctx,
                                           uint32_t from_cpu, uint32_t to_cpu) {
    if (!ctx || !ctx->initialized) return -1;
    if (ctx->owner_cpu != from_cpu) return -3;
    if (chimera_fpu_context_save(ctx, from_cpu) != 0) return -4;
    if (chimera_fpu_context_restore(ctx, to_cpu) != 0) return -5;
    ++ctx->migrations;
    return 0;
}
