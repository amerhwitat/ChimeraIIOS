#pragma once
#include <stdint.h>
#include "chimera/irql.h"

#ifdef __cplusplus
extern "C" {
#endif

typedef uint32_t chimera_dpc_id;
typedef void (*chimera_dpc_callback)(chimera_dpc_id id, void *context);

#define CHIMERA_DPC_MAX 256u
#define CHIMERA_DPC_MAX_CPUS CHIMERA_IRQL_MAX_CPUS
#define CHIMERA_DPC_PER_CPU_MAX 32u
#define CHIMERA_DPC_OBJECT_MAGIC 0x4450434Fu

/* Explicit DPC object: a single object may be queued on at most one CPU at a
 * time, matching the Windows rule that a DPC cannot be inserted twice while
 * already pending. DPC callbacks execute at DISPATCH_LEVEL on the owning CPU. */
typedef struct chimera_dpc_object {
    uint32_t magic;
    uint32_t cpu;
    uint32_t slot_index;
    chimera_dpc_id id;
    chimera_dpc_callback callback;
    void *context;
    uint8_t queued;
} chimera_dpc_object;

int chimera_dpc_init(void);
int chimera_dpc_queue(chimera_dpc_callback callback, void *context, chimera_dpc_id *out_id);
uint32_t chimera_dpc_run(uint32_t budget);
uint32_t chimera_dpc_pending(void);
int chimera_dpc_cancel(chimera_dpc_id id);

int chimera_dpc_object_init(chimera_dpc_object *object, uint32_t cpu,
                            chimera_dpc_callback callback, void *context);
int chimera_dpc_object_queue(chimera_dpc_object *object, chimera_dpc_id *out_id);
int chimera_dpc_object_cancel(chimera_dpc_object *object);
uint32_t chimera_dpc_object_pending(const chimera_dpc_object *object);
uint32_t chimera_dpc_run_cpu(uint32_t cpu, uint32_t budget);
uint32_t chimera_dpc_pending_cpu(uint32_t cpu);

#ifdef __cplusplus
}
#endif
