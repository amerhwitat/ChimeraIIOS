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
    uint8_t edit_buffer[CAP];
    uint32_t edit_length;
    uint32_t termios_flags;
    uint8_t erase_char;
    uint8_t kill_char;
    uint8_t eof_char;
    uint8_t intr_char;
    uint8_t eol_char;
    uint8_t eof_pending;
    uint8_t pending_signal;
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
void reset_line_state(Pair &p) {
    p.edit_length=0;
    p.termios_flags=0;
    p.erase_char=0x7Fu;
    p.kill_char=0x15u;
    p.eof_char=0x04u;
    p.intr_char=0x03u;
    p.eol_char='\\n';
    p.eof_pending=0;
    p.pending_signal=0;
}
void ring_push(Ring &r,uint8_t value) {
    r.bytes[r.head%CAP]=value;
    ++r.head;
}
uint32_t ring_free(const Ring &r) { return CAP-used(r); }
void flush_edit(Pair &p) {
    for(uint32_t i=0;i<p.edit_length;i++) ring_push(p.master_to_slave,p.edit_buffer[i]);
    p.edit_length=0;
}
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
        reset_line_state(p);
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
        reset_line_state(p);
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
        if (side==1u && p->eof_pending) {
            p->eof_pending=0;
            unlock();
            return 0;
        }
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
    const uint8_t *src=static_cast<const uint8_t*>(buffer);
    if (side==0u && (p->termios_flags&KORONOS_TTY_ICANON)) {
        uint32_t accepted=0;
        Ring &echo=p->slave_to_master;
        while (accepted<length) {
            const uint8_t ch=src[accepted];
            const bool do_echo=(p->termios_flags&KORONOS_TTY_ECHO)!=0;
            uint32_t echo_need=0;
            if (ch==p->erase_char && p->edit_length) echo_need=do_echo?3u:0u;
            else if (ch==p->kill_char) echo_need=do_echo?1u:0u;
            else if (ch==p->intr_char && (p->termios_flags&KORONOS_TTY_ISIG)) echo_need=do_echo?3u:0u;
            else if (ch==p->eof_char) echo_need=0u;
            else echo_need=do_echo?1u:0u;
            if (ring_free(echo)<echo_need) break;

            if (ch==p->erase_char) {
                if (p->edit_length) {
                    --p->edit_length;
                    if (do_echo) { ring_push(echo,'\\b'); ring_push(echo,' '); ring_push(echo,'\\b'); }
                }
                ++accepted;
                continue;
            }
            if (ch==p->kill_char) {
                p->edit_length=0;
                if (do_echo) ring_push(echo,'\\n');
                ++accepted;
                continue;
            }
            if (ch==p->intr_char && (p->termios_flags&KORONOS_TTY_ISIG)) {
                p->edit_length=0;
                p->pending_signal=KORONOS_TTY_SIGINT;
                if (do_echo) { ring_push(echo,'^'); ring_push(echo,'C'); ring_push(echo,'\\n'); }
                ++accepted;
                continue;
            }
            if (ch==p->eof_char) {
                if (p->edit_length) {
                    if (ring_free(p->master_to_slave)<p->edit_length) break;
                    flush_edit(*p);
                } else {
                    p->eof_pending=1;
                }
                ++accepted;
                continue;
            }
            if (p->edit_length>=CAP) break;
            const bool end_line=(ch==p->eol_char || ch=='\\n');
            if (end_line && ring_free(p->master_to_slave)<p->edit_length+1u) break;
            p->edit_buffer[p->edit_length++]=ch;
            if (do_echo) ring_push(echo,ch);
            if (end_line) flush_edit(*p);
            ++accepted;
        }
        unlock();
        return accepted ? static_cast<int64_t>(accepted) : -11;
    }
    Ring &r=(side==0)?p->master_to_slave:p->slave_to_master;
    uint32_t free_space=CAP-used(r);
    if (!free_space) { unlock(); return -11; }
    uint32_t count=free_space<length?free_space:static_cast<uint32_t>(length);
    for (uint32_t i=0;i<count;i++) ring_push(r,src[i]);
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
        reset_line_state(p);
    }
    unlock();
    return 0;
}

extern "C" int koronos_pty_set_termios(uint32_t handle,uint32_t caller,const koronos_pty_termios *termios) {
    constexpr uint32_t VALID_FLAGS=KORONOS_TTY_ICANON|KORONOS_TTY_ECHO|KORONOS_TTY_ISIG;
    if (!termios || (termios->flags&~VALID_FLAGS)!=0u ||
        !termios->erase_char || !termios->kill_char || !termios->eof_char ||
        !termios->intr_char || !termios->eol_char) return -22;
    lock();
    uint32_t side=0;
    Pair *p=lookup(handle,caller,&side);
    if (!p) { unlock(); return -9; }
    if (side!=0u) { unlock(); return -13; }
    if (p->edit_length) { unlock(); return -16; }
    p->termios_flags=termios->flags;
    p->erase_char=termios->erase_char;
    p->kill_char=termios->kill_char;
    p->eof_char=termios->eof_char;
    p->intr_char=termios->intr_char;
    p->eol_char=termios->eol_char;
    p->eof_pending=0;
    p->pending_signal=0;
    unlock();
    return 0;
}

extern "C" int koronos_pty_get_termios(uint32_t handle,uint32_t caller,koronos_pty_termios *termios) {
    if (!termios) return -22;
    lock();
    Pair *p=lookup(handle,caller,nullptr);
    if (!p) { unlock(); return -9; }
    termios->flags=p->termios_flags;
    termios->erase_char=p->erase_char;
    termios->kill_char=p->kill_char;
    termios->eof_char=p->eof_char;
    termios->intr_char=p->intr_char;
    termios->eol_char=p->eol_char;
    unlock();
    return 0;
}

extern "C" int koronos_pty_take_signal(uint32_t handle,uint32_t caller) {
    lock();
    uint32_t side=0;
    Pair *p=lookup(handle,caller,&side);
    if (!p) { unlock(); return -9; }
    if (side!=0u) { unlock(); return -13; }
    const uint32_t signal=p->pending_signal;
    p->pending_signal=0;
    unlock();
    return static_cast<int>(signal);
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
    if (p && side==1u && p->eof_pending && n==0u) n=1u;
    unlock();
    return n;
}
extern "C" uint32_t koronos_pty_writable(uint32_t handle,uint32_t caller) {
    lock();
    uint32_t side=0;
    Pair *p=lookup(handle,caller,&side);
    uint32_t n=0;
    if (p && p->open[side^1u]) {
        if (side==0u && (p->termios_flags&KORONOS_TTY_ICANON)) {
            n=CAP-p->edit_length;
            if (p->termios_flags&KORONOS_TTY_ECHO) {
                const uint32_t echo_free=ring_free(p->slave_to_master);
                if (n>echo_free) n=echo_free;
            }
        } else {
            n=ring_free((side==0u)?p->master_to_slave:p->slave_to_master);
        }
    }
    unlock();
    return n;
}
