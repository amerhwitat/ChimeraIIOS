#include "init_common.h"

/* Native Live target: an interactive ring-3 console session (REPL).
 *
 * This is a freestanding PID 1 payload, not a libc program. It never returns
 * to the kernel: `read(0)` blocks in the kernel's console ring until IRQ4
 * delivers a line, so an idle PID 1 consumes no CPU. */

#define LIVE_LINE_MAX 128

static void print(const char *s) {
    init_writestr(s);
}

static void print_uint(long value) {
    char buf[24];
    int i = 0;
    if (value < 0) {
        print("-");
        value = -value;
    }
    if (value == 0) {
        buf[i++] = '0';
    } else {
        while (value > 0 && i < (int)sizeof(buf)) {
            buf[i++] = (char)('0' + (value % 10));
            value /= 10;
        }
    }
    while (i > 0) {
        char c = buf[--i];
        (void)init_write(1, &c, 1);
    }
}

static void print_hex64(unsigned long value) {
    static const char digits[] = "0123456789abcdef";
    char buf[16];
    for (int i = 15; i >= 0; --i) {
        buf[15 - i] = digits[(value >> (i * 4)) & 0xFu];
    }
    (void)init_write(1, buf, 16);
}

static int token_eq(const char *tok, int len, const char *word) {
    int i = 0;
    while (word[i]) {
        if (i >= len || tok[i] != word[i]) return 0;
        ++i;
    }
    return i == len;
}

static void prompt(void) {
    print("koronos:/# ");
}

static void help(void) {
    print("commands:\n");
    print("  help          show this list\n");
    print("  echo TEXT     print TEXT\n");
    print("  pid           print this process id\n");
    print("  yield         yield the CPU once\n");
    print("  tsc           print the CPU timestamp counter (hex)\n");
    print("  clear         clear the console\n");
    print("  exit          terminate PID 1\n");
}

static void echo_args(const char *line, int used, int cmd_len) {
    int start = cmd_len;
    while (start < used && line[start] == ' ') ++start;
    if (start < used) {
        (void)init_write(1, line + start, used - start);
    }
    print("\n");
}

static int bytes_equal(const char *left,const char *right,long length) {
    for (long i=0;i<length;i++) if (left[i]!=right[i]) return 0;
    return 1;
}

static void make_pty_path(char *path,unsigned long number) {
    static const char prefix[]="/dev/pts/";
    int i=0;
    while (prefix[i]) { path[i]=prefix[i]; ++i; }
    if (number>=10u) path[i++]=(char)('0'+(number/10u));
    path[i++]=(char)('0'+(number%10u));
    path[i]=0;
}

/* Exercise the Linux open/ioctl/read/write/close ABI through actual ring-3
 * syscalls. This verifies the PTY master/slave device path and TTY line
 * discipline, but it does not spawn a child process or prove scheduler waits. */
static int pty_fd_selftest(void) {
    print("[PTY] stage=ptmx-open\\n");
    const long O_RDWR=2;
    const long O_NOCTTY=0x100;
    const long TIOCGPTN=0x80045430;
    const long TIOCSPTLCK=0x40045431;
    const long TIOCGWINSZ=0x5413;
    const long TIOCSWINSZ=0x5414;
    long master=init_syscall3(2,(long)"/dev/ptmx",O_RDWR|O_NOCTTY,0);
    if (master<16) return -1;
    print("[PTY] stage=master-open\\n");

    unsigned int number=0;
    unsigned int unlocked=0;
    if (init_syscall3(16,master,TIOCGPTN,(long)&number)!=0 ||
        init_syscall3(16,master,TIOCSPTLCK,(long)&unlocked)!=0) {
        (void)init_syscall3(3,master,0,0);
        return -2;
    }
    print("[PTY] stage=slave-unlocked\\n");

    char path[20];
    make_pty_path(path,number);
    long slave=init_syscall3(2,(long)path,O_RDWR|O_NOCTTY,0);
    if (slave<16) {
        (void)init_syscall3(3,master,0,0);
        return -3;
    }
    print("[PTY] stage=slave-open\\n");

    static const char input[]="koronos-pty\n";
    char input_buffer[32]={0};
    char echo_buffer[32]={0};
    if (init_write(master,input,(long)(sizeof(input)-1))!=(long)(sizeof(input)-1) ||
        init_read(slave,input_buffer,(long)sizeof(input_buffer))!=(long)(sizeof(input)-1) ||
        !bytes_equal(input_buffer,input,(long)(sizeof(input)-1)) ||
        init_read(master,echo_buffer,(long)sizeof(echo_buffer))!=(long)(sizeof(input)-1) ||
        !bytes_equal(echo_buffer,input,(long)(sizeof(input)-1))) {
        (void)init_syscall3(3,slave,0,0);
        (void)init_syscall3(3,master,0,0);
        return -4;
    }
    print("[PTY] stage=canonical-input-echo\\n");

    static const char output[]="pty-output";
    char output_buffer[32]={0};
    if (init_write(slave,output,(long)(sizeof(output)-1))!=(long)(sizeof(output)-1) ||
        init_read(master,output_buffer,(long)sizeof(output_buffer))!=(long)(sizeof(output)-1) ||
        !bytes_equal(output_buffer,output,(long)(sizeof(output)-1))) {
        (void)init_syscall3(3,slave,0,0);
        (void)init_syscall3(3,master,0,0);
        return -5;
    }
    print("[PTY] stage=slave-output\\n");

    struct winsize { unsigned short rows,columns,xpixel,ypixel; };
    struct winsize size={40,120,0,0},actual={0,0,0,0};
    if (init_syscall3(16,master,TIOCSWINSZ,(long)&size)!=0 ||
        init_syscall3(16,slave,TIOCGWINSZ,(long)&actual)!=0 ||
        actual.rows!=40 || actual.columns!=120) {
        (void)init_syscall3(3,slave,0,0);
        (void)init_syscall3(3,master,0,0);
        return -6;
    }
    print("[PTY] stage=window-size\\n");
    if (init_syscall3(3,slave,0,0)!=0 || init_syscall3(3,master,0,0)!=0)
        return -7;
    print("[PTY] stage=close\\n");
    return 0;
}

static void repl(long pid) {
    char line[LIVE_LINE_MAX];
    for (;;) {
        prompt();
        long n = init_read(0, line, (long)sizeof(line));
        if (n < 0) {
            print("read error\n");
            continue;
        }
        int used = (int)n;
        /* Trim trailing spaces. */
        while (used > 0 && (line[used - 1] == ' ')) --used;
        if (used == 0) continue;

        /* Find the first token. */
        int start = 0;
        while (start < used && line[start] == ' ') ++start;
        int end = start;
        while (end < used && line[end] != ' ') ++end;
        const char *tok = line + start;
        int len = end - start;

        if (token_eq(tok, len, "help")) {
            help();
        } else if (token_eq(tok, len, "echo")) {
            echo_args(line, used, end);
        } else if (token_eq(tok, len, "pid")) {
            print("pid ");
            print_uint(pid);
            print("\n");
        } else if (token_eq(tok, len, "yield")) {
            init_yield();
            print("yield returned\n");
        } else if (token_eq(tok, len, "tsc")) {
            unsigned long lo = 0, hi = 0;
            __asm__ volatile("rdtsc" : "=a"(lo), "=d"(hi));
            print("tsc 0x");
            print_hex64(((unsigned long)hi << 32) | lo);
            print("\n");
        } else if (token_eq(tok, len, "clear")) {
            print("\x1b[2J\x1b[H");
        } else if (token_eq(tok, len, "exit")) {
            print("PID 1 exiting\n");
            init_exit(0);
        } else {
            print("unknown command: ");
            (void)init_write(1, tok, len);
            print(" (try 'help')\n");
        }
    }
}

__attribute__((noreturn, used)) void _start(void) {
    init_int80(); /* Prove the DPL3 INT 0x80 gate before the SYSCALL ABI. */

    const long pid = init_getpid();
    if (pid <= 0) init_exit(1);

    init_emit_readiness(pid);

    const int pty_result=pty_fd_selftest();
    if (pty_result!=0) {
        print("[PTY] PTY_FD_SELFTEST FAIL code=");
        print_uint(pty_result);
        print("\n");
        init_exit(2);
    }
    print("[PTY] PTY_FD_SELFTEST PASS\n");
    print("LIVE: native console session banner\n");
    print("LIVE: ring-3 text console active (no graphical session)\n");

    repl(pid);
    init_exit(0);
}
