#include "chimera/process_fd.h"

namespace {
constexpr uint32_t MAX_PROCESSES=128u;
constexpr uint32_t MAX_FDS=CHIMERA_PROCESS_FD_MAX;
struct FdEntry { uint32_t handle; uint8_t used; uint8_t pair_index; uint8_t side; };
struct ProcessFds { uint32_t pid; uint8_t used; FdEntry fds[MAX_FDS]; };
struct PtyPair {
    uint32_t owner_pid;
    uint32_t master_handle;
    uint32_t slave_handle;
    uint8_t used;
    uint8_t master_open;
    uint8_t slave_open;
    uint8_t locked;
    uint8_t slave_claimed;
};
ProcessFds processes[MAX_PROCESSES];
PtyPair pairs[CHIMERA_PROCESS_PTY_MAX];
uint32_t lock_word;

void lock() { while (__sync_lock_test_and_set(&lock_word,1u)) {} }
void unlock() { __sync_lock_release(&lock_word); }

ProcessFds *find_process(uint32_t pid,bool create) {
    if (!pid) return nullptr;
    ProcessFds *free_slot=nullptr;
    for (uint32_t i=0;i<MAX_PROCESSES;i++) {
        if (processes[i].used && processes[i].pid==pid) return &processes[i];
        if (!processes[i].used && !free_slot) free_slot=&processes[i];
    }
    if (!create || !free_slot) return nullptr;
    *free_slot={};
    free_slot->used=1;
    free_slot->pid=pid;
    return free_slot;
}
int allocate_fd(ProcessFds &process,uint32_t *fd) {
    if (!fd) return -22;
    for (uint32_t i=CHIMERA_PROCESS_FD_FIRST_PTY;i<MAX_FDS;i++) {
        if (!process.fds[i].used) { *fd=i; return 0; }
    }
    return -24;
}
int lookup_fd(uint32_t pid,uint32_t fd,ProcessFds **process,FdEntry **entry) {
    if (fd<CHIMERA_PROCESS_FD_FIRST_PTY || fd>=MAX_FDS) return -9;
    ProcessFds *p=find_process(pid,false);
    if (!p || !p->fds[fd].used) return -9;
    if (process) *process=p;
    if (entry) *entry=&p->fds[fd];
    return 0;
}
int close_locked(uint32_t pid,uint32_t fd,uint32_t *handle,uint32_t *pair_index,uint32_t *side,uint32_t *extra_handle) {
    FdEntry *entry=nullptr;
    const int rc=lookup_fd(pid,fd,nullptr,&entry);
    if (rc!=0) return rc;
    *handle=entry->handle;
    *pair_index=entry->pair_index;
    *side=entry->side;
    entry->used=0;
    entry->handle=0;
    PtyPair &pair=pairs[*pair_index];
    if (*side==0u) {
        pair.master_open=0;
        if (!pair.slave_claimed && pair.slave_open) {
            if (extra_handle) *extra_handle=pair.slave_handle;
            pair.slave_open=0;
        }
    } else pair.slave_open=0;
    if (!pair.master_open && !pair.slave_open) pair={};
    return 0;
}
}

extern "C" int chimera_process_fd_init(void) {
    lock();
    for (uint32_t i=0;i<MAX_PROCESSES;i++) processes[i]={};
    for (uint32_t i=0;i<CHIMERA_PROCESS_PTY_MAX;i++) pairs[i]={};
    unlock();
    return 0;
}

extern "C" int chimera_process_pty_open_master(uint32_t pid,uint32_t *fd,uint32_t *number) {
    if (!pid || !fd || !number) return -22;
    lock();
    ProcessFds *process=find_process(pid,true);
    if (!process) { unlock(); return -24; }
    uint32_t descriptor=0;
    int rc=allocate_fd(*process,&descriptor);
    if (rc!=0) { unlock(); return rc; }
    uint32_t index=CHIMERA_PROCESS_PTY_MAX;
    for (uint32_t i=0;i<CHIMERA_PROCESS_PTY_MAX;i++) if (!pairs[i].used) { index=i; break; }
    if (index==CHIMERA_PROCESS_PTY_MAX) { unlock(); return -24; }
    uint32_t master=0,slave=0;
    rc=koronos_pty_create(pid,&master,&slave);
    if (rc!=0) { unlock(); return rc; }
    const koronos_pty_termios defaults{
        KORONOS_TTY_ICANON|KORONOS_TTY_ECHO|KORONOS_TTY_ISIG,
        0x7Fu,0x15u,0x04u,0x03u,'\n'
    };
    rc=koronos_pty_set_termios(master,pid,&defaults);
    if (rc!=0) {
        (void)koronos_pty_close(master,pid);
        (void)koronos_pty_close(slave,pid);
        unlock();
        return rc;
    }
    pairs[index]={pid,master,slave,1u,1u,1u,1u,0u};
    process->fds[descriptor]={master,1u,static_cast<uint8_t>(index),0u};
    *fd=descriptor;
    *number=index;
    unlock();
    return 0;
}

extern "C" int chimera_process_pty_open_slave(uint32_t pid,uint32_t number,uint32_t *fd) {
    if (!pid || !fd || number>=CHIMERA_PROCESS_PTY_MAX) return -22;
    lock();
    ProcessFds *process=find_process(pid,true);
    if (!process) { unlock(); return -24; }
    PtyPair &pair=pairs[number];
    if (!pair.used || pair.owner_pid!=pid || !pair.master_open || !pair.slave_open || pair.locked || pair.slave_claimed) {
        unlock();
        return -2;
    }
    uint32_t descriptor=0;
    const int rc=allocate_fd(*process,&descriptor);
    if (rc!=0) { unlock(); return rc; }
    pair.slave_claimed=1;
    process->fds[descriptor]={pair.slave_handle,1u,static_cast<uint8_t>(number),1u};
    *fd=descriptor;
    unlock();
    return 0;
}

extern "C" int chimera_process_fd_get_pty(uint32_t pid,uint32_t fd,uint32_t *handle) {
    if (!handle) return -22;
    lock();
    FdEntry *entry=nullptr;
    const int rc=lookup_fd(pid,fd,nullptr,&entry);
    if (rc==0) *handle=entry->handle;
    unlock();
    return rc;
}

extern "C" int64_t chimera_process_fd_read(uint32_t pid,uint32_t fd,void *buffer,uint64_t length) {
    uint32_t handle=0;
    const int rc=chimera_process_fd_get_pty(pid,fd,&handle);
    return rc==0 ? koronos_pty_read(handle,pid,buffer,length) : rc;
}
extern "C" int64_t chimera_process_fd_write(uint32_t pid,uint32_t fd,const void *buffer,uint64_t length) {
    uint32_t handle=0;
    const int rc=chimera_process_fd_get_pty(pid,fd,&handle);
    return rc==0 ? koronos_pty_write(handle,pid,buffer,length) : rc;
}

extern "C" int chimera_process_fd_close(uint32_t pid,uint32_t fd) {
    lock();
    uint32_t handle=0,pair_index=0,side=0,extra_handle=0;
    const int rc=close_locked(pid,fd,&handle,&pair_index,&side,&extra_handle);
    unlock();
    if (rc!=0) return rc;
    if (extra_handle) (void)koronos_pty_close(extra_handle,pid);
    return koronos_pty_close(handle,pid);
}

extern "C" int chimera_process_fd_close_all(uint32_t pid) {
    if (!pid) return -22;
    int closed=0;
    for (uint32_t fd=CHIMERA_PROCESS_FD_FIRST_PTY;fd<MAX_FDS;fd++) {
        const int rc=chimera_process_fd_close(pid,fd);
        if (rc==0) ++closed;
    }
    lock();
    ProcessFds *process=find_process(pid,false);
    if (process) *process={};
    unlock();
    return closed;
}

extern "C" int chimera_process_fd_pty_number(uint32_t pid,uint32_t fd,uint32_t *number) {
    if (!number) return -22;
    lock();
    FdEntry *entry=nullptr;
    const int rc=lookup_fd(pid,fd,nullptr,&entry);
    if (rc==0 && entry->side!=0u) { unlock(); return -25; }
    if (rc==0) *number=entry->pair_index;
    unlock();
    return rc;
}

extern "C" int chimera_process_fd_pty_unlock(uint32_t pid,uint32_t fd,uint32_t locked) {
    lock();
    FdEntry *entry=nullptr;
    const int rc=lookup_fd(pid,fd,nullptr,&entry);
    if (rc!=0) { unlock(); return rc; }
    if (entry->side!=0u) { unlock(); return -25; }
    pairs[entry->pair_index].locked=locked?1u:0u;
    unlock();
    return 0;
}

extern "C" int chimera_process_fd_get_winsize(uint32_t pid,uint32_t fd,koronos_pty_winsize *size) {
    uint32_t handle=0;
    const int rc=chimera_process_fd_get_pty(pid,fd,&handle);
    return rc==0 ? koronos_pty_get_winsize(handle,pid,size) : rc;
}
extern "C" int chimera_process_fd_set_winsize(uint32_t pid,uint32_t fd,const koronos_pty_winsize *size) {
    lock();
    FdEntry *entry=nullptr;
    const int rc=lookup_fd(pid,fd,nullptr,&entry);
    if (rc!=0) { unlock(); return rc; }
    const uint32_t master=pairs[entry->pair_index].master_handle;
    unlock();
    return koronos_pty_set_winsize(master,pid,size);
}
extern "C" int chimera_process_fd_get_termios(uint32_t pid,uint32_t fd,koronos_pty_termios *termios) {
    uint32_t handle=0;
    const int rc=chimera_process_fd_get_pty(pid,fd,&handle);
    return rc==0 ? koronos_pty_get_termios(handle,pid,termios) : rc;
}
extern "C" int chimera_process_fd_set_termios(uint32_t pid,uint32_t fd,const koronos_pty_termios *termios) {
    lock();
    FdEntry *entry=nullptr;
    const int rc=lookup_fd(pid,fd,nullptr,&entry);
    if (rc!=0) { unlock(); return rc; }
    const uint32_t master=pairs[entry->pair_index].master_handle;
    unlock();
    return koronos_pty_set_termios(master,pid,termios);
}
