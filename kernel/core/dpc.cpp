#if defined(_MSC_VER)
#include <intrin.h>
#ifndef __sync_lock_test_and_set
#define __sync_lock_test_and_set(ptr, value) _InterlockedExchange(reinterpret_cast<volatile long *>(ptr), static_cast<long>(value))
#define __sync_lock_release(ptr) ((void)_InterlockedExchange(reinterpret_cast<volatile long *>(ptr), 0L))
#endif
#endif
#include "chimera/dpc.h"

namespace {
struct Dpc { chimera_dpc_callback callback; void *context; uint32_t id; uint8_t queued, cancelled; };
Dpc queues[CHIMERA_DPC_MAX_CPUS][CHIMERA_DPC_MAX];
volatile uint32_t lock_word=0;
uint32_t next_id=1, online_cpus=1;
static void lock(){while(__sync_lock_test_and_set(&lock_word,1u)){}}
static void unlock(){__sync_lock_release(&lock_word);}
static uint32_t allocate_id(){
    uint32_t id=next_id++;
    if(id==0){id=next_id++;if(id==0){id=1;next_id=2;}}
    return id;
}
}
extern "C" int chimera_dpc_init_cpus(uint32_t cpu_count){
    lock();
    online_cpus=cpu_count?cpu_count:1;
    if(online_cpus>CHIMERA_DPC_MAX_CPUS)online_cpus=CHIMERA_DPC_MAX_CPUS;
    for(uint32_t cpu=0;cpu<CHIMERA_DPC_MAX_CPUS;++cpu)
        for(uint32_t i=0;i<CHIMERA_DPC_MAX;++i)queues[cpu][i]={};
    next_id=1;
    unlock();
    return 0;
}
extern "C" int chimera_dpc_init(void){return chimera_dpc_init_cpus(1);}
extern "C" int chimera_dpc_queue_on_cpu(uint32_t cpu,chimera_dpc_callback cb,void*ctx,chimera_dpc_id*out){
    if(!cb||!out)return -1;
    lock();
    if(cpu>=online_cpus){unlock();return -3;}
    for(uint32_t i=0;i<CHIMERA_DPC_MAX;++i){
        if(!queues[cpu][i].queued){
            queues[cpu][i]={cb,ctx,allocate_id(),1,0};
            *out=queues[cpu][i].id;
            unlock();
            return 0;
        }
    }
    unlock();
    return -2;
}
extern "C" int chimera_dpc_queue(chimera_dpc_callback cb,void*ctx,chimera_dpc_id*out){
    return chimera_dpc_queue_on_cpu(0,cb,ctx,out);
}
extern "C" int chimera_dpc_cancel_on_cpu(uint32_t cpu,chimera_dpc_id id){
    if(!id)return -1;
    lock();
    if(cpu>=online_cpus){unlock();return -3;}
    for(uint32_t i=0;i<CHIMERA_DPC_MAX;++i)
        if(queues[cpu][i].queued&&queues[cpu][i].id==id){
            queues[cpu][i].cancelled=1;queues[cpu][i].queued=0;unlock();return 0;
        }
    unlock();return -2;
}
extern "C" int chimera_dpc_cancel(chimera_dpc_id id){
    if(!id)return -1;
    lock();
    for(uint32_t cpu=0;cpu<online_cpus;++cpu)
        for(uint32_t i=0;i<CHIMERA_DPC_MAX;++i)
            if(queues[cpu][i].queued&&queues[cpu][i].id==id){
                queues[cpu][i].cancelled=1;queues[cpu][i].queued=0;unlock();return 0;
            }
    unlock();return -2;
}
extern "C" uint32_t chimera_dpc_run_on_cpu(uint32_t cpu,uint32_t budget){
    uint32_t done=0;
    lock();const bool valid_cpu=cpu<online_cpus;unlock();
    if(!valid_cpu)return 0;
    while(done<budget){
        chimera_dpc_callback cb=0;void*ctx=0;chimera_dpc_id id=0;
        lock();
        for(uint32_t i=0;i<CHIMERA_DPC_MAX;++i)
            if(queues[cpu][i].queued&&!queues[cpu][i].cancelled){
                id=queues[cpu][i].id;cb=queues[cpu][i].callback;ctx=queues[cpu][i].context;
                queues[cpu][i].queued=0;break;
            }
        unlock();
        if(!cb)break;
        cb(id,ctx);++done;
    }
    return done;
}
extern "C" uint32_t chimera_dpc_run(uint32_t budget){return chimera_dpc_run_on_cpu(0,budget);}
extern "C" uint32_t chimera_dpc_pending_on_cpu(uint32_t cpu){
    lock();if(cpu>=online_cpus){unlock();return 0;}
    uint32_t n=0;for(uint32_t i=0;i<CHIMERA_DPC_MAX;++i)n+=queues[cpu][i].queued?1u:0u;
    unlock();return n;
}
extern "C" uint32_t chimera_dpc_pending(void){
    lock();uint32_t n=0;
    for(uint32_t cpu=0;cpu<online_cpus;++cpu)
        for(uint32_t i=0;i<CHIMERA_DPC_MAX;++i)n+=queues[cpu][i].queued?1u:0u;
    unlock();return n;
}
