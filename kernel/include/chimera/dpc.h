#pragma once
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

typedef uint32_t chimera_dpc_id;
typedef void (*chimera_dpc_callback)(chimera_dpc_id id, void *context);

#define CHIMERA_DPC_MAX 256u
#define CHIMERA_DPC_MAX_CPUS 64u

/* Legacy entry points operate on CPU 0. They remain for bootstrap callers. */
int chimera_dpc_init(void);
int chimera_dpc_queue(chimera_dpc_callback callback, void *context, chimera_dpc_id *out_id);
uint32_t chimera_dpc_run(uint32_t budget);
uint32_t chimera_dpc_pending(void);
int chimera_dpc_cancel(chimera_dpc_id id);

/* Explicit CPU-indexed operations. The caller must pass its actual logical
 * CPU index; these APIs do not infer CPU identity or start AP workers. */
int chimera_dpc_init_cpu_count(uint32_t cpu_count);
int chimera_dpc_queue_on_cpu(uint32_t cpu, chimera_dpc_callback callback,
                             void *context, chimera_dpc_id *out_id);
uint32_t chimera_dpc_run_on_cpu(uint32_t cpu, uint32_t budget);
uint32_t chimera_dpc_pending_on_cpu(uint32_t cpu);
int chimera_dpc_cancel_on_cpu(uint32_t cpu, chimera_dpc_id id);
uint32_t chimera_dpc_cpu_count(void);

#ifdef __cplusplus
}
#endif
