/* Koronos W2K-compatible per-CPU IRQL contract.
 *
 * Semantics follow the Windows kernel IRQL rules:
 * - PASSIVE_LEVEL is ordinary pageable work; APC_LEVEL is APC delivery;
 *   DISPATCH_LEVEL is DPC/dispatcher work; device interrupt levels are above
 *   DISPATCH_LEVEL.
 * - Raising IRQL on a processor masks interrupts of equal or lower priority on
 *   that processor only. Lowering IRQL restores the exact saved prior level.
 * - Invalid transitions (lowering via raise, raising via lower, out-of-range
 *   levels, unknown CPU) are rejected, not silently clamped.
 *
 * This is a clean-room Koronos contract, not an NT ABI or copied Windows code.
 * The mask notifier lets the platform HAL wire APIC/TPR priority masking.
 */
#pragma once
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

#define CHIMERA_IRQL_PASSIVE      0u
#define CHIMERA_IRQL_APC          1u
#define CHIMERA_IRQL_DISPATCH     2u
#define CHIMERA_IRQL_DEVICE_BASE  3u
#define CHIMERA_IRQL_MAX          31u
#define CHIMERA_IRQL_MAX_CPUS     8u
#define CHIMERA_IRQL_INVALID      ((chimera_irql_t)0xFFu)

typedef uint8_t chimera_irql_t;
typedef void (*chimera_irql_mask_notifier)(uint32_t cpu, chimera_irql_t irql, void *context);

int chimera_irql_init(uint32_t cpu_count);
uint32_t chimera_irql_cpu_count(void);
int chimera_irql_set_cpu(uint32_t cpu);
uint32_t chimera_irql_current_cpu(void);
chimera_irql_t chimera_irql_query(uint32_t cpu);
chimera_irql_t chimera_irql_raise(chimera_irql_t new_irql);
int chimera_irql_lower(chimera_irql_t new_irql);
int chimera_irql_set_mask_notifier(chimera_irql_mask_notifier notifier, void *context);
int chimera_irql_interrupt_masked(uint32_t cpu, chimera_irql_t device_irql);

#ifdef __cplusplus
}
#endif
