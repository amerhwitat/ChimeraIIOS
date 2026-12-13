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
    print("  yield         report the bootstrap yield probe status\n");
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

__attribute__((noreturn)) static void repl(long pid) {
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
            print("yield: bootstrap single-task path; no context switch performed\n");
        } else if (token_eq(tok, len, "tsc")) {
            unsigned long lo = 0, hi = 0;
            __asm__ volatile("rdtsc" : "=a"(lo), "=d"(hi));
            print("tsc 0x");
            print_hex64(((unsigned long)hi << 32) | lo);
            print("\n");
        } else if (token_eq(tok, len, "clear")) {
            print("\x1b[2J\x1b[H");
        } else if (token_eq(tok, len, "exit")) {
            print("PID 1 cannot exit while it owns the Live session; use the system power controls.\n");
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

    print("LIVE: native console session banner\n");
    print("LIVE: ring-3 text console active (no graphical session)\n");
    print("LIVE: PID 1 resident; blocking console read is intentional, not a stale boot.\n");
    print("LIVE: type a command and press Enter.\n");

    repl(pid);
}
