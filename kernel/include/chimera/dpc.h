#pragma once
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

typedef uint32_t chimera_dpc_id;
typedef void (*chimera_dpc_callback)(chimera_dpc_id id, void *context);

#define CHIMERA_DPC_MAX 256u
#define CHIMERA_DPC_MAX_CPUS 256u

/* Legacy API uses CPU 0. The per-CPU API is explicit and rejects offline CPUs. */
int chimera_dpc_init(void);
int chimera_dpc_init_cpus(uint32_t cpu_count);
int chimera_dpc_queue(chimera_dpc_callback callback, void *context, chimera_dpc_id *out_id);
int chimera_dpc_queue_on_cpu(uint32_t cpu, chimera_dpc_callback callback, void *context, chimera_dpc_id *out_id);
uint32_t chimera_dpc_run(uint32_t budget);
uint32_t chimera_dpc_run_on_cpu(uint32_t cpu, uint32_t budget);
uint32_t chimera_dpc_pending(void);
uint32_t chimera_dpc_pending_on_cpu(uint32_t cpu);
int chimera_dpc_cancel(chimera_dpc_id id);
int chimera_dpc_cancel_on_cpu(uint32_t cpu, chimera_dpc_id id);

#ifdef __cplusplus
}
#endif
