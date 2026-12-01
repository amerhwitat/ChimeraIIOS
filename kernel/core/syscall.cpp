#include "chimera/syscall.h"
#include "chimera/user_entry.h"
#include "chimera/address_space.h"
#include "chimera/compat.h"
#include "chimera/scheduler.h"
#include "chimera/timer.h"
#include "chimera/initramfs_fs.h"
#include "chimera/console_input.h"
#include "chimera/pty.h"
#include "chimera/process_fd.h"

namespace {
static volatile uint32_t g_initialized = 0;
static volatile uint32_t g_dispatched = 0;
static volatile uint32_t g_translated = 0;
static volatile uint32_t g_rejected = 0;
static volatile uint32_t g_last_os = 0;
static volatile uint32_t g_last_entry = 0;
static volatile uint32_t g_last_number = 0;
static volatile uint32_t g_last_canonical = 0xFFFFFFFFu;

static uint64_t error_value() {
    return (uint64_t)(-(int64_t)CHIMERA_ENOSYS);
}
}

extern "C" int chimera_syscall_init(void) {
    if (koronos_pty_init()!=0 || chimera_process_fd_init()!=0) return -1;
    g_initialized = 1;
    return 0;
}

extern "C" int chimera_syscall_dispatch(uint32_t entry, uint32_t bitness, uint32_t number,
                                         const uint64_t *args, uint64_t *return_value) {
    if (!return_value) return -1;
    ++g_dispatched;

    chimera_syscall_identity id{};
    if (chimera_compat_recognize_syscall(entry, bitness, number, &id) != 0) {
        ++g_rejected;
        *return_value = error_value();
        return -1;
    }

    g_last_os = id.os;
    g_last_entry = id.entry;
    g_last_number = id.number;
    g_last_canonical = id.canonical;

    if (id.canonical != 0xFFFFFFFFu) ++g_translated;

    switch (id.canonical) {
        case CHM_SYS_GETPID:
            /* This compatibility dispatcher has no active process context.
             * The native ring-3 path resolves GETPID from the kernel-owned
             * active process record. Fail closed here rather than invent PID 1. */
            ++g_rejected;
            *return_value = error_value();
            return -1;
        case CHM_SYS_YIELD:
            chimera_sched_yield();
            *return_value = 0;
            return 0;
        case CHM_SYS_TIME_TICKS:
            *return_value = chimera_timer_now();
            return 0;
        case CHM_SYS_EXIT:
        case CHM_SYS_EXIT_GROUP:
            /* No process identity/teardown is available in this compatibility
             * dispatcher. Only the native process-bound entry may exit a task. */
            (void)args;
            ++g_rejected;
            *return_value = error_value();
            return -1;
        default:
            ++g_rejected;
            *return_value = error_value();
            return -1;
    }
}

extern "C" int chimera_syscall_get_snapshot(chimera_syscall_snapshot *out) {
    if (!out) return -1;
    out->abi = CHIMERA_SYSCALL_ABI;
    out->initialized = g_initialized;
    out->dispatched = g_dispatched;
    out->translated = g_translated;
    out->rejected = g_rejected;
    out->last_os = g_last_os;
    out->last_entry = g_last_entry;
    out->last_number = g_last_number;
    out->last_canonical = g_last_canonical;
    return 0;
}

extern "C" {
volatile uint64_t koronos_user_exit_code = 0;
}
extern "C" uint32_t koronos_target_active_pid(void);
extern "C" uint32_t koronos_target_validate_syscall_context(uint64_t user_rip);
namespace {
struct InitramfsFd { uint32_t node; uint64_t offset; uint8_t used; uint8_t writable; };
static InitramfsFd initramfs_fds[16];
static uint32_t initramfs_fd_owner = 0;
static void reset_initramfs_fds(uint32_t pid) {
    if (pid == initramfs_fd_owner) return;
    for (uint32_t i=0;i<16u;i++) initramfs_fds[i] = {};
    initramfs_fd_owner = pid;
}
static uint64_t active_cr3_root() {
    uint64_t root=0;
    __asm__ volatile("mov %%cr3, %0" : "=r"(root));
    return root & 0x000FFFFFFFFFF000ull;
}
static bool copy_user_path(uint64_t address, uint64_t root, char *out, uint32_t capacity) {
    if (!address || !root || !out || capacity<2u) return false;
    for (uint32_t i=0;i<capacity;i++) {
        if (koronos_address_space_validate_user_range(root,address+i,1u,0u)!=0) return false;
        const char c=*reinterpret_cast<const volatile char*>(address+i);
        out[i]=c;
        if (!c) return i>0u;
    }
    out[capacity-1u]=0;
    return false;
}
static bool path_equals(const char *left,const char *right) {
    if (!left || !right) return false;
    while (*left && *right) { if (*left++!=*right++) return false; }
    return *left==0 && *right==0;
}
static int open_pty_device(const char *path,uint64_t flags,uint32_t pid) {
    constexpr uint64_t O_ACCMODE=3u,O_NOCTTY=0x100u,O_CLOEXEC=0x80000u;
    const uint64_t allowed=O_ACCMODE|O_NOCTTY|O_CLOEXEC;
    if (path_equals(path,"/dev/ptmx")) {
        if ((flags&~allowed)!=0u || (flags&O_ACCMODE)!=2u) return -30;
        uint32_t fd=0,number=0;
        const int rc=chimera_process_pty_open_master(pid,&fd,&number);
        return rc==0 ? static_cast<int>(fd) : rc;
    }
    static const char prefix[]="/dev/pts/";
    uint32_t i=0;
    while (prefix[i] && path[i]==prefix[i]) ++i;
    if (prefix[i]) return -1;
    if (!path[i] || (flags&~allowed)!=0u || (flags&O_ACCMODE)!=2u) return -30;
    uint32_t number=0,digits=0;
    for (;path[i];++i) {
        if (path[i]<'0' || path[i]>'9') return -30;
        const uint32_t digit=static_cast<uint32_t>(path[i]-'0');
        if (number>(CHIMERA_PROCESS_PTY_MAX-1u-digit)/10u) return -2;
        number=number*10u+digit;
        ++digits;
    }
    if (!digits) return -30;
    uint32_t fd=0;
    const int rc=chimera_process_pty_open_slave(pid,number,&fd);
    return rc==0 ? static_cast<int>(fd) : rc;
}
static int open_initramfs_file(uint64_t path_address,uint64_t flags,uint64_t root,uint32_t pid) {
    /* The archive root is read-only. Only explicit O_CREAT under /tmp may
       allocate a writable RAM file; no disk formatting or writes are possible. */
    constexpr uint64_t O_ACCMODE=3u, O_CREAT=0x40u, O_EXCL=0x80u, O_CLOEXEC=0x80000u, O_NOCTTY=0x100u;
    if ((flags&~(O_ACCMODE|O_CREAT|O_EXCL|O_CLOEXEC|O_NOCTTY))!=0u) return -30;
    if ((flags&O_CREAT) && !(flags&O_EXCL)) return -30;
    const uint64_t access=flags&O_ACCMODE;
    char path[256] = {};
    if (!copy_user_path(path_address,root,path,sizeof(path))) return -14;
    reset_initramfs_fds(pid);
    const int pty_fd=open_pty_device(path,flags,pid);
    if (pty_fd!=-1) return pty_fd;
    uint32_t node=0;
    bool writable=false;
    if (flags&O_CREAT) {
        if (access!=1u || path[0]!='/' || path[1]!='t' ||
            path[2]!='m' || path[3]!='p' || path[4]!='/') return -30;
        if (koronos_tmpfs_create(path,&node)!=0) return -17;
        writable=true;
    } else {
        if (access!=0u) return -30;
        koronos_initramfs_stat st{};
        if (koronos_initramfs_lookup(path,&node)!=0 ||
            koronos_initramfs_stat_node(node,&st)!=0 || st.type!=2u) return -2;
    }
    for (uint32_t fd=3;fd<16u;fd++) if (!initramfs_fds[fd].used) {
        initramfs_fds[fd].node=node;
        initramfs_fds[fd].offset=0;
        initramfs_fds[fd].used=1;
        initramfs_fds[fd].writable=writable?1u:0u;
        return static_cast<int>(fd);
    }
    return -24;
}
static int64_t read_initramfs_file(uint64_t fd,uint64_t buffer,uint64_t length,uint64_t root,uint32_t pid) {
    if (fd<3u || fd>=16u || length>65536u) return -22;
    reset_initramfs_fds(pid);
    InitramfsFd &entry=initramfs_fds[fd];
    if (!entry.used || entry.writable) return -9;
    if (!length) return 0;
    if (!buffer || !root ||
        koronos_address_space_validate_user_range(root,buffer,length,1u)!=0) return -14;
    uint64_t count=0;
    if (koronos_initramfs_read(entry.node,entry.offset,
            reinterpret_cast<void*>(buffer),length,&count)!=0) return -5;
    entry.offset+=count;
    return static_cast<int64_t>(count);
}
static int close_initramfs_file(uint64_t fd,uint32_t pid) {
    if (fd<3u || fd>=16u) return -9;
    reset_initramfs_fds(pid);
    if (!initramfs_fds[fd].used) return -9;
    initramfs_fds[fd]={};
    return 0;
}
}
extern "C" int64_t koronos_console_write_user(uint64_t address, uint64_t length);
extern "C" void koronos_target_log(const char *message);
extern "C" void koronos_syscall_trace(const char *message);

static void koronos_syscall_trace_u64(const char *label, uint64_t value) {
    static const char digits[] = "0123456789ABCDEF";
    char message[64];
    uint32_t used = 0;
    while (label && *label && used < sizeof(message) - 17u)
        message[used++] = *label++;
    for (int shift = 60; shift >= 0; shift -= 4)
        message[used++] = digits[(value >> shift) & 0xFu];
    message[used] = 0;
    koronos_syscall_trace(message);
}

extern "C" uint64_t koronos_syscall_user_dispatch(const koronos_user_syscall_frame *frame) {
    if (!frame) return static_cast<uint64_t>(-22ll);
    /* Temporary acceptance diagnostics: distinguish a failed INT 0x80 return
     * from a native SYSCALL context/dispatch failure without manufacturing
     * any userspace readiness marker. */
    koronos_syscall_trace("[SYSC] entered native user syscall dispatcher");
    /* SYSCALL does not preserve caller CS. It may serve the active process,
     * but it cannot produce the CPL3 acceptance acknowledgement. That proof
     * is emitted only by the DPL3 INT 0x80 gate after checking saved CS.RPL. */
    if (!koronos_target_validate_syscall_context(frame->rcx)) {
        koronos_syscall_trace("[SYSC] rejected user syscall context (RIP/CR3/PID mismatch)");
        return static_cast<uint64_t>(-38ll);
    }
    koronos_syscall_trace("[SYSC] accepted user syscall context");

    /* Octavian's init is linked against musl and enters through the Linux
     * x86-64 syscall ABI. Translate the raw Linux syscall number into the
     * stable Chimera semantic ABI before dispatch. Do not interpret Linux
     * syscall 1 (write) as native CHM_SYS_EXIT (also 1). */
    chimera_syscall_identity identity{};
    if (chimera_compat_recognize_syscall(
            CHM_ENTRY_X86_SYSCALL, 64u,
            static_cast<uint32_t>(frame->rax), &identity) != 0 ||
        identity.canonical == 0xFFFFFFFFu) {
        koronos_syscall_trace("[SYSC] rejected unknown Linux syscall number");
        return static_cast<uint64_t>(-38ll);
    }

    koronos_syscall_trace("[SYSC] Linux syscall translated");
    switch (identity.canonical) {
        case CHM_SYS_GETPID: {
            /* PID comes from the active kernel-owned process record. Never
             * fabricate PID 1 when no target process is actually running. */
            const uint32_t pid = koronos_target_active_pid();
            if (!pid) {
                koronos_syscall_trace("[SYSC] GETPID rejected: active process PID missing");
                return static_cast<uint64_t>(-38ll);
            }
            return static_cast<uint64_t>(pid);
        }
        case CHM_SYS_YIELD:
            // The bootstrap user entry is single-process until the scheduler owns
            // address-space context switches; yielding is currently a safe no-op.
            return 0;
        case CHM_SYS_TIME_TICKS:
            return chimera_timer_now();
        case CHM_SYS_OPEN: {
            const uint64_t raw=frame->rax;
            const uint64_t path=(raw==257u)?frame->rsi:frame->rdi;
            const uint64_t flags=(raw==257u)?frame->rdx:frame->rsi;
            if (raw==257u && static_cast<int64_t>(frame->rdi)!=-100ll)
                return static_cast<uint64_t>(-38ll); // AT_FDCWD only
            const int fd=open_initramfs_file(path,flags,active_cr3_root(),koronos_target_active_pid());
            return static_cast<uint64_t>(static_cast<int64_t>(fd));
        }
        case CHM_SYS_CLOSE: {
            const uint32_t pid=koronos_target_active_pid();
            const uint64_t fd=frame->rdi;
            if (fd>=CHIMERA_PROCESS_FD_MAX && fd>=CHIMERA_PROCESS_FD_FIRST_PTY)
                return static_cast<uint64_t>(-9ll);
            const int rc=fd>=CHIMERA_PROCESS_FD_FIRST_PTY
                ? chimera_process_fd_close(pid,static_cast<uint32_t>(fd))
                : close_initramfs_file(fd,pid);
            return static_cast<uint64_t>(static_cast<int64_t>(rc));
        }
        case CHM_SYS_READ: {
            /* fd 0 is the kernel-owned console. This blocks (HLT) until IRQ4
             * delivers a line, so an idle PID 1 consumes no CPU. */
            if (frame->rdi == 0u)
                return static_cast<uint64_t>(
                    koronos_console_read_user(frame->rsi, frame->rdx));
            if (frame->rdi>=CHIMERA_PROCESS_FD_FIRST_PTY) {
                if (frame->rdi>=CHIMERA_PROCESS_FD_MAX) return static_cast<uint64_t>(-9ll);
                const uint64_t root=active_cr3_root();
                if (frame->rdx>4096u) return static_cast<uint64_t>(-22ll);
                if (!frame->rdx) return 0;
                if (!root || koronos_address_space_validate_user_range(root,frame->rsi,frame->rdx,1u)!=0)
                    return static_cast<uint64_t>(-14ll);
                return static_cast<uint64_t>(chimera_process_fd_read(
                    koronos_target_active_pid(),static_cast<uint32_t>(frame->rdi),
                    reinterpret_cast<void*>(frame->rsi),frame->rdx));
            }
            const int64_t count=read_initramfs_file(frame->rdi,frame->rsi,frame->rdx,
                active_cr3_root(),koronos_target_active_pid());
            return static_cast<uint64_t>(count);
        }
        case CHM_SYS_WRITE: {
            const uint64_t fd=frame->rdi, address=frame->rsi, length=frame->rdx;
            const uint32_t pid=koronos_target_active_pid();
            if (fd<=2u) {
                if (length>4096u) return static_cast<uint64_t>(-22ll);
                return static_cast<uint64_t>(koronos_console_write_user(address,length));
            }
            if (length>4096u) return static_cast<uint64_t>(-22ll);
            if (!length) return 0;
            if (fd>=CHIMERA_PROCESS_FD_FIRST_PTY) {
                if (fd>=CHIMERA_PROCESS_FD_MAX) return static_cast<uint64_t>(-9ll);
                const uint64_t root=active_cr3_root();
                if (!root || koronos_address_space_validate_user_range(root,address,length,0u)!=0)
                    return static_cast<uint64_t>(-14ll);
                return static_cast<uint64_t>(chimera_process_fd_write(pid,
                    static_cast<uint32_t>(fd),reinterpret_cast<const void*>(address),length));
            }
            if (fd>=16u) return static_cast<uint64_t>(-22ll);
            reset_initramfs_fds(pid);
            InitramfsFd &entry=initramfs_fds[fd];
            const uint64_t root=active_cr3_root();
            if (!entry.used || !entry.writable) return static_cast<uint64_t>(-9ll);
            if (!root || koronos_address_space_validate_user_range(root,address,length,0u)!=0)
                return static_cast<uint64_t>(-14ll);
            uint64_t written=0;
            if (koronos_tmpfs_write(entry.node,entry.offset,
                    reinterpret_cast<const void*>(address),length,&written)!=0)
                return static_cast<uint64_t>(-5ll);
            entry.offset+=written;
            return written;
        }
        /* PTY ioctl support is intentionally explicit: these four requests
           are wired to process-owned PTY descriptors. Unknown TTY requests
           fail closed until the complete POSIX termios/session ABI exists. */
        case CHM_SYS_IOCTL: {
            constexpr uint64_t TIOCGPTN=0x80045430u;
            constexpr uint64_t TIOCSPTLCK=0x40045431u;
            constexpr uint64_t TIOCGWINSZ=0x5413u;
            constexpr uint64_t TIOCSWINSZ=0x5414u;
            const uint32_t pid=koronos_target_active_pid();
            const uint64_t fd=frame->rdi,request=frame->rsi,arg=frame->rdx;
            const uint64_t root=active_cr3_root();
            if (fd<CHIMERA_PROCESS_FD_FIRST_PTY || fd>=CHIMERA_PROCESS_FD_MAX)
                return static_cast<uint64_t>(-25ll);
            if (request==TIOCGPTN) {
                if (!root || koronos_address_space_validate_user_range(root,arg,sizeof(uint32_t),1u)!=0)
                    return static_cast<uint64_t>(-14ll);
                uint32_t number=0;
                const int rc=chimera_process_fd_pty_number(pid,static_cast<uint32_t>(fd),&number);
                if (rc!=0) return static_cast<uint64_t>(static_cast<int64_t>(rc));
                *reinterpret_cast<volatile uint32_t*>(arg)=number;
                return 0;
            }
            if (request==TIOCSPTLCK) {
                if (!root || koronos_address_space_validate_user_range(root,arg,sizeof(uint32_t),0u)!=0)
                    return static_cast<uint64_t>(-14ll);
                const uint32_t locked=*reinterpret_cast<const volatile uint32_t*>(arg);
                const int rc=chimera_process_fd_pty_unlock(pid,static_cast<uint32_t>(fd),locked);
                return static_cast<uint64_t>(static_cast<int64_t>(rc));
            }
            if (request==TIOCGWINSZ) {
                if (!root || koronos_address_space_validate_user_range(root,arg,sizeof(koronos_pty_winsize),1u)!=0)
                    return static_cast<uint64_t>(-14ll);
                koronos_pty_winsize size{};
                const int rc=chimera_process_fd_get_winsize(pid,static_cast<uint32_t>(fd),&size);
                if (rc!=0) return static_cast<uint64_t>(static_cast<int64_t>(rc));
                volatile koronos_pty_winsize *out=reinterpret_cast<volatile koronos_pty_winsize*>(arg);
                out->rows=size.rows; out->columns=size.columns;
                out->pixel_width=size.pixel_width; out->pixel_height=size.pixel_height;
                return 0;
            }
            if (request==TIOCSWINSZ) {
                if (!root || koronos_address_space_validate_user_range(root,arg,sizeof(koronos_pty_winsize),0u)!=0)
                    return static_cast<uint64_t>(-14ll);
                const volatile koronos_pty_winsize *in=reinterpret_cast<const volatile koronos_pty_winsize*>(arg);
                const koronos_pty_winsize size{in->rows,in->columns,in->pixel_width,in->pixel_height};
                const int rc=chimera_process_fd_set_winsize(pid,static_cast<uint32_t>(fd),&size);
                return static_cast<uint64_t>(static_cast<int64_t>(rc));
            }
            return static_cast<uint64_t>(-25ll);
        }
        case CHM_SYS_EXIT:
        case CHM_SYS_EXIT_GROUP:
            (void)chimera_process_fd_close_all(koronos_target_active_pid());
            reset_initramfs_fds(0u);
            koronos_user_exit_code = frame->rdi & 0xFFu;
            koronos_syscall_trace("[SYSC] userspace exit syscall received");
            return KORONOS_USER_SYSCALL_EXIT_SENTINEL;
        default:
            return static_cast<uint64_t>(-38ll);
    }
}
