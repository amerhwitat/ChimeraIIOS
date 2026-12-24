/* Executable x87/FXSAVE/XSAVE context ownership, save/restore and migration
 * tests compiled against the real freestanding kernel sources.
 *
 * This verifies the kernel FPU state contract on the host CPU with actual
 * FXSAVE/FXRSTOR (and XSAVE/XRSTOR when the host OS enables XSAVE). It is a
 * unit/contract test, not a claim of native graphical-session acceptance.
 */
#include "chimera/fpu_context.h"
#include <cassert>
#include <cstdint>
#include <cstring>

namespace {

/* 80-bit extended 1.0: mantissa 0x8000000000000000, exponent 0x3FFF. */
const uint8_t kExt80One[10] = {0, 0, 0, 0, 0, 0, 0, 0x80, 0xFF, 0x3F};
const uint8_t kExt80Alt[10] = {0, 0, 0, 0, 0, 0, 0, 0xC0, 0x00, 0x40}; /* 2.0 */

__attribute__((always_inline)) inline void clear_x87() {
    __asm__ volatile("fninit" ::: "memory");
}

__attribute__((always_inline)) inline void load_x87(const uint8_t ext80[10]) {
    __asm__ volatile("fldt (%0)" : : "r"(ext80) : "st", "memory");
}

__attribute__((always_inline)) inline void store_x87(uint8_t ext80[10]) {
    __asm__ volatile("fstpt (%0)" : : "r"(ext80) : "st", "memory");
}

__attribute__((always_inline)) inline void load_xmm0(const uint8_t bytes[16]) {
    __asm__ volatile("movdqu (%0), %%xmm0" : : "r"(bytes) : "xmm0", "memory");
}

__attribute__((always_inline)) inline void store_xmm0(uint8_t bytes[16]) {
    __asm__ volatile("movdqu %%xmm0, (%0)" : : "r"(bytes) : "memory");
}

} // namespace

int main() {
    chimera_fpu_features real_features = {};
    assert(chimera_fpu_detect(&real_features) == 0);
    assert((real_features.flags & CHIMERA_FPU_FEATURE_X87) != 0);
    assert((real_features.flags & CHIMERA_FPU_FEATURE_FXSR) != 0);
    assert((real_features.flags & CHIMERA_FPU_FEATURE_SSE) != 0);
    assert(real_features.legacy_size == CHIMERA_FPU_LEGACY_SIZE);
    assert(chimera_fpu_get_features() != nullptr);

    alignas(64) uint8_t state_a[CHIMERA_FPU_MAX_STATE_SIZE];
    alignas(64) uint8_t state_b[CHIMERA_FPU_MAX_STATE_SIZE];
    alignas(64) uint8_t state_c[CHIMERA_FPU_MAX_STATE_SIZE];
    std::memset(state_a, 0, sizeof(state_a));
    std::memset(state_b, 0, sizeof(state_b));
    std::memset(state_c, 0, sizeof(state_c));

    /* Misaligned buffers and insufficient capacity are rejected. */
    chimera_fpu_context bad = {};
    assert(chimera_fpu_context_init(&bad, state_a + 1, sizeof(state_a) - 1, 99) == -2);
    assert(chimera_fpu_context_init(&bad, state_a, 16u, 99) == -2);
    assert(chimera_fpu_context_save(&bad, 0) == -1);
    assert(chimera_fpu_context_restore(&bad, 0) == -1);
    assert(chimera_fpu_context_migrate(&bad, 0, 1) == -1);

    chimera_fpu_context ctx_a = {}, ctx_b = {}, ctx_c = {};
    assert(chimera_fpu_context_init(&ctx_a, state_a, sizeof(state_a), 11) == 0);
    assert(chimera_fpu_context_init(&ctx_b, state_b, sizeof(state_b), 22) == 0);
    assert(chimera_fpu_context_init(&ctx_c, state_c, sizeof(state_c), 33) == 0);
    const bool xsave_path = ctx_a.uses_xsave != 0u;
    assert(xsave_path == ((real_features.flags & CHIMERA_FPU_FEATURE_XSAVE) != 0));
    assert(ctx_a.size >= CHIMERA_FPU_LEGACY_SIZE);
    assert(ctx_a.owner_task == 11 && ctx_a.owner_cpu == 0 && ctx_a.initialized == 1);
    assert(ctx_a.generation == 1 && ctx_a.migrations == 0);

    /* Mutate real x87 + SSE state, then save the owner's context. */
    const uint8_t xmm_a[16] = {0x11, 0x22, 0x33, 0x44, 0x55, 0x66, 0x77, 0x88,
                               0x99, 0xAA, 0xBB, 0xCC, 0xDD, 0xEE, 0xFF, 0x01};
    const uint8_t xmm_b[16] = {0xFE, 0xDC, 0xBA, 0x98, 0x76, 0x54, 0x32, 0x10,
                               0x01, 0x23, 0x45, 0x67, 0x89, 0xAB, 0xCD, 0xEF};
    clear_x87();
    load_x87(kExt80One);
    load_xmm0(xmm_a);
    assert(chimera_fpu_context_save(&ctx_a, 0) == 0);
    assert(ctx_a.owner_cpu == 0 && ctx_a.generation == 2);
    assert(std::memcmp(state_a + 32, kExt80One, 10) == 0);
    assert(std::memcmp(state_a + 160, xmm_a, 16) == 0);

    /* A different owner clobbers the live FPU/SSE registers. */
    clear_x87();
    load_x87(kExt80Alt);
    load_xmm0(xmm_b);
    assert(chimera_fpu_context_save(&ctx_b, 1) == 0);
    assert(ctx_b.owner_cpu == 1);
    assert(std::memcmp(state_b + 32, kExt80Alt, 10) == 0);
    assert(std::memcmp(state_b + 160, xmm_b, 16) == 0);
    assert(std::memcmp(state_a + 160, state_b + 160, 16) != 0);

    /* Capture restored caller-visible registers immediately. The SysV AMD64
     * ABI makes x87 and XMM registers caller-saved, so library calls such as
     * memcmp must not occur between XRSTOR/FXRSTOR and these observations.
     * FSTPT pops ST0; reload the test value before the independent image-save
     * and migration checks below. */
    assert(chimera_fpu_context_restore(&ctx_a, 1) == 0);
    assert(ctx_a.owner_cpu == 1);
    uint8_t observed_x87[10] = {};
    uint8_t observed_xmm[16] = {};
    store_x87(observed_x87);
    store_xmm0(observed_xmm);
    assert(std::memcmp(observed_x87, kExt80One, 10) == 0);
    assert(std::memcmp(observed_xmm, xmm_a, 16) == 0);

    load_x87(kExt80One);
    load_xmm0(xmm_a);
    assert(chimera_fpu_context_save(&ctx_c, 1) == 0);
    assert(ctx_c.owner_cpu == 1 && ctx_c.generation == 2);
    assert(std::memcmp(state_a + 0, state_c + 0, 2) == 0);       /* FCW */
    assert(std::memcmp(state_a + 24, state_c + 24, 4) == 0);     /* MXCSR */
    assert(std::memcmp(state_a + 32, state_c + 32, 10) == 0);    /* ST0 */
    assert(std::memcmp(state_a + 160, state_c + 160, 16) == 0);  /* XMM0 */

    /* Migration saves on the source CPU and restores on the target CPU; a
     * stale source CPU is rejected without advancing migration state. */
    assert(chimera_fpu_context_migrate(&ctx_a, 1, 3) == 0);
    assert(ctx_a.owner_cpu == 3 && ctx_a.migrations == 1);
    assert(chimera_fpu_context_migrate(&ctx_a, 1, 4) == -3);
    store_x87(observed_x87);
    store_xmm0(observed_xmm);
    assert(std::memcmp(observed_x87, kExt80One, 10) == 0);
    assert(std::memcmp(observed_xmm, xmm_a, 16) == 0);
    assert(chimera_fpu_context_migrate(&ctx_a, 1, 4) == -3);
    assert(ctx_a.owner_cpu == 3 && ctx_a.migrations == 1);

    /* Synthetic feature negotiation: OSXSAVE without XCR0 SSE must stay on
     * the 16-byte-aligned FXSAVE path. */
    chimera_fpu_features sse_disabled = real_features;
    sse_disabled.flags |= CHIMERA_FPU_FEATURE_XSAVE | CHIMERA_FPU_FEATURE_OSXSAVE;
    sse_disabled.xcr0 = CHIMERA_FPU_XCR0_X87;
    assert(chimera_fpu_set_features(&sse_disabled) == 0);
    chimera_fpu_context fxsr_ctx = {};
    assert(chimera_fpu_context_init(&fxsr_ctx, state_a + 16, CHIMERA_FPU_LEGACY_SIZE, 44) == 0);
    assert(fxsr_ctx.uses_xsave == 0 && fxsr_ctx.size == CHIMERA_FPU_LEGACY_SIZE);
    assert(chimera_fpu_context_save(&fxsr_ctx, 0) == 0);
    assert(chimera_fpu_context_restore(&fxsr_ctx, 0) == 0);
    assert(chimera_fpu_context_migrate(&fxsr_ctx, 0, 5) == 0);

    assert(chimera_fpu_set_features(&real_features) == 0);
    return 0;
}
