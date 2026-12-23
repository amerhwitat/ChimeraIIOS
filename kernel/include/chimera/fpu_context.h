/* Koronos x86 x87/FXSAVE/XSAVE task-state ownership contract.
 *
 * References (clean-room implementation, no copied upstream code):
 * - Intel SDM Vol. 1: x87/SSE state, FXSAVE/FXRSTOR 512-byte image, 16-byte
 *   alignment, MXCSR, XSAVE/XRSTOR extended-state area, XCR0 and CPUID leaf
 *   0xD subleaf enumeration.
 * - W2K-ASM V86 transition notes: align the FP save area before FXSAVE and
 *   establish a defined kernel/user transition frame.
 * - Linux x86 FPU ownership: per-task state, lazy kernel ownership, restore
 *   on return to the owning task, and exact state preservation on migration.
 *
 * A context owns one caller-provided aligned state buffer. Saving requires
 * the owner task identity and records the owning CPU; migration saves on the
 * source CPU and restores on the destination CPU without merging foreign state.
 * XSAVE is selected only when CPUID reports XSAVE+OSXSAVE, XCR0 has both x87
 * and SSE enabled, and the caller's buffer meets 64-byte alignment and the
 * enumerated total XSAVE size. Otherwise the architectural FXSAVE 512-byte
 * path is used with 16-byte alignment.
 */
#pragma once
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

#define CHIMERA_FPU_LEGACY_SIZE      512u
#define CHIMERA_FPU_MIN_XSAVE_SIZE   576u
#define CHIMERA_FPU_MAX_STATE_SIZE   4096u
#define CHIMERA_FPU_ALIGN_FXSR       16u
#define CHIMERA_FPU_ALIGN_XSAVE      64u

#define CHIMERA_FPU_FEATURE_X87      0x01u
#define CHIMERA_FPU_FEATURE_FXSR     0x02u
#define CHIMERA_FPU_FEATURE_SSE      0x04u
#define CHIMERA_FPU_FEATURE_XSAVE    0x08u
#define CHIMERA_FPU_FEATURE_OSXSAVE  0x10u
#define CHIMERA_FPU_FEATURE_AVX      0x20u
#define CHIMERA_FPU_FEATURE_AVX512   0x40u

#define CHIMERA_FPU_XCR0_X87         (1u << 0)
#define CHIMERA_FPU_XCR0_SSE         (1u << 1)
#define CHIMERA_FPU_XCR0_AVX         (1u << 2)
#define CHIMERA_FPU_XCR0_OPMASK      (1u << 5)
#define CHIMERA_FPU_XCR0_ZMM_HI256   (1u << 6)
#define CHIMERA_FPU_XCR0_HI16_ZMM    (1u << 7)

typedef struct chimera_fpu_features {
    uint32_t flags;
    uint32_t legacy_size;
    uint32_t xsave_size;
    uint32_t xcr0;
    uint32_t xsave_align;
    uint32_t reserved;
} chimera_fpu_features;

typedef struct chimera_fpu_context {
    void *state;
    uint32_t size;
    uint32_t owner_task;
    uint32_t owner_cpu;
    uint32_t generation;
    uint32_t migrations;
    uint8_t initialized;
    uint8_t uses_xsave;
    uint16_t reserved;
} chimera_fpu_context;

int chimera_fpu_detect(chimera_fpu_features *out);
int chimera_fpu_set_features(const chimera_fpu_features *features);
const chimera_fpu_features *chimera_fpu_get_features(void);
int chimera_fpu_context_init(chimera_fpu_context *ctx, void *state,
                             uint32_t capacity, uint32_t owner_task);
int chimera_fpu_context_save(chimera_fpu_context *ctx, uint32_t cpu);
int chimera_fpu_context_restore(chimera_fpu_context *ctx, uint32_t cpu);
int chimera_fpu_context_migrate(chimera_fpu_context *ctx,
                                uint32_t from_cpu, uint32_t to_cpu);

#ifdef __cplusplus
}
#endif
