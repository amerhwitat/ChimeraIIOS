#include "chimera/pty.h"

namespace {
constexpr uint32_t PAIRS = KORONOS_PTY_MAX_PAIRS;
constexpr uint32_t CAP = KORONOS_PTY_BUFFER_CAPACITY;
constexpr uint32_t GEN_MASK = 0x07FFFFFFu;

struct Ring {
    uint8_t bytes[CAP];
    uint32_t head;
    uint32_t tail;
};
struct Pair {
    Ring master_to_slave;
    Ring slave_to_master;
    uint32_t generation;
    uint32_t owner[2];
    koronos_pty_winsize size;
    uint8_t used;
    uint8_t open[2];
};
Pair pairs[PAIRS];
uint32_t lock_word;

void lock() { while (__sync_lock_test_and_set(&lock_word, 1u)) {} }
void unlock() { __sync_lock_release(&lock_word); }

uint32_t make_handle(uint32_t index, uint32_t side, uint32_t generation) {
    return (generation << 5u) | (index << 1u) | side;
}
bool decode(uint32_t handle, uint32_t *index, uint32_t *side, uint32_t *generation) {
    if (!handle || !index || !side || !generation) return false;
    *side = handle & 1u;
    *index = (handle >> 1u) & 0x0Fu;
    *generation = handle >> 5u;
    return *index < PAIRS && *generation != 0u;
}
Pair *lookup(uint32_t handle, uint32_t caller, uint32_t *side_out) {
    uint32_t index=0, side=0, generation=0;
    if (!decode(handle,&index,&side,&generation)) return nullptr;
    Pair &p=pairs[index];
    if (!p.used || p.generation!=generation || !p.open[side]) return nullptr;
    if (!caller || p.owner[side]!=caller) return nullptr;
    if (side_out) *side_out=side;
    return &p;
}
uint32_t used(const Ring &r) { return r.head-r.tail; }
void reset_ring(Ring &r) { r.head=0; r.tail=0; }
}

extern "C" int koronos_pty_init(void) {
    lock();
    for (uint32_t i=0;i<PAIRS;i++) {
        Pair &p=pairs[i];
        p.used=0;
        p.open[0]=p.open[1]=0;
        p.owner[0]=p.owner[1]=0;
        p.generation=1;
        p.size={24,80,0,0};
        reset_ring(p.master_to_slave);
        reset_ring(p.slave_to_master);
    }
    unlock();
    return 0;
}

extern "C" int koronos_pty_create(uint32_t owner_pid,uint32_t *master,uint32_t *slave) {
    if (!owner_pid || !master || !slave) return -22;
    lock();
    for (uint32_t i=0;i<PAIRS;i++) {
        Pair &p=pairs[i];
        if (p.used) continue;
        if (!p.generation) p.generation=1;
        p.used=1;
        p.open[0]=p.open[1]=1;
        p.owner[0]=p.owner[1]=owner_pid;
        p.size={24,80,0,0};
        reset_ring(p.master_to_slave);
        reset_ring(p.slave_to_master);
        *master=make_handle(i,0,p.generation);
        *slave=make_handle(i,1,p.generation);
        unlock();
        return 0;
    }
    unlock();
    return -24;
}

extern "C" int koronos_pty_set_owner(uint32_t handle,uint32_t caller,uint32_t next_owner) {
    if (!next_owner) return -22;
    lock();
    uint32_t side=0;
    Pair *p=lookup(handle,caller,&side);
    if (!p) { unlock(); return -13; }
    p->owner[side]=next_owner;
    unlock();
    return 0;
}

extern "C" int64_t koronos_pty_read(uint32_t handle,uint32_t caller,void *buffer,uint64_t length) {
    if (!buffer && length) return -22;
    if (length>CAP) length=CAP;
    lock();
    uint32_t side=0;
    Pair *p=lookup(handle,caller,&side);
    if (!p) { unlock(); return -9; }
    if (!length) { unlock(); return 0; }
    Ring &r=(side==0)?p->slave_to_master:p->master_to_slave;
    uint32_t available=used(r);
    if (!available) {
        const bool peer_open=p->open[side^1u]!=0;
        unlock();
        return peer_open ? -11 : -5;
    }
    uint32_t count=available<length?available:static_cast<uint32_t>(length);
    uint8_t *dst=static_cast<uint8_t*>(buffer);
    for (uint32_t i=0;i<count;i++) dst[i]=r.bytes[(r.tail+i)%CAP];
    r.tail+=count;
    unlock();
    return static_cast<int64_t>(count);
}

extern "C" int64_t koronos_pty_write(uint32_t handle,uint32_t caller,const void *buffer,uint64_t length) {
    if (!buffer && length) return -22;
    if (length>CAP) length=CAP;
    lock();
    uint32_t side=0;
    Pair *p=lookup(handle,caller,&side);
    if (!p) { unlock(); return -9; }
    if (!p->open[side^1u]) { unlock(); return -32; }
    if (!length) { unlock(); return 0; }
    Ring &r=(side==0)?p->master_to_slave:p->slave_to_master;
    uint32_t free_space=CAP-used(r);
    if (!free_space) { unlock(); return -11; }
    uint32_t count=free_space<length?free_space:static_cast<uint32_t>(length);
    const uint8_t *src=static_cast<const uint8_t*>(buffer);
    for (uint32_t i=0;i<count;i++) r.bytes[(r.head+i)%CAP]=src[i];
    r.head+=count;
    unlock();
    return static_cast<int64_t>(count);
}

extern "C" int koronos_pty_close(uint32_t handle,uint32_t caller) {
    lock();
    uint32_t index=0,side=0,generation=0;
    if (!decode(handle,&index,&side,&generation)) { unlock(); return -9; }
    Pair &p=pairs[index];
    if (!p.used || p.generation!=generation || !p.open[side]) { unlock(); return -9; }
    if (!caller || p.owner[side]!=caller) { unlock(); return -13; }
    p.open[side]=0;
    p.owner[side]=0;
    if (!p.open[0] && !p.open[1]) {
        p.used=0;
        p.generation=(p.generation+1u)&GEN_MASK;
        if (!p.generation) p.generation=1;
        reset_ring(p.master_to_slave);
        reset_ring(p.slave_to_master);
    }
    unlock();
    return 0;
}

extern "C" int koronos_pty_set_winsize(uint32_t handle,uint32_t caller,const koronos_pty_winsize *size) {
    if (!size || !size->rows || !size->columns) return -22;
    lock();
    uint32_t side=0;
    Pair *p=lookup(handle,caller,&side);
    if (!p) { unlock(); return -9; }
    if (side!=0) { unlock(); return -13; }
    p->size=*size;
    unlock();
    return 0;
}

extern "C" int koronos_pty_get_winsize(uint32_t handle,uint32_t caller,koronos_pty_winsize *size) {
    if (!size) return -22;
    lock();
    Pair *p=lookup(handle,caller,nullptr);
    if (!p) { unlock(); return -9; }
    *size=p->size;
    unlock();
    return 0;
}

extern "C" uint32_t koronos_pty_readable(uint32_t handle,uint32_t caller) {
    lock();
    uint32_t side=0;
    Pair *p=lookup(handle,caller,&side);
    uint32_t n=p?used((side==0)?p->slave_to_master:p->master_to_slave):0u;
    unlock();
    return n;
}
extern "C" uint32_t koronos_pty_writable(uint32_t handle,uint32_t caller) {
    lock();
    uint32_t side=0;
    Pair *p=lookup(handle,caller,&side);
    uint32_t n=(p && p->open[side^1u])?CAP-used((side==0)?p->master_to_slave:p->slave_to_master):0u;
    unlock();
    return n;
}
