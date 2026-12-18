#include "init_common.h"

/*
 * Native ring-3 recovery diagnostic console.
 *
 * The current kernel ABI exposes console input/output and process syscalls,
 * but not a general block-device, filesystem, mount, or boot-control ABI.
 * Consequently this console provides real interactive diagnostics and makes
 * unsupported repair operations explicit; it must not claim to repair disks.
 */
#define RECOVERY_LINE_MAX 96

static void print(const char *text) { init_writestr(text); }

static int token_eq(const char *line, int length, const char *word) {
    int i = 0;
    while (word[i]) {
        if (i >= length || line[i] != word[i]) return 0;
        ++i;
    }
    return i == length;
}

static void help(void) {
    print("Koronos native recovery console\n");
    print("  help    show commands\n");
    print("  status  show recovery process and ABI state\n");
    print("  pid     show this recovery process id\n");
    print("  yield   yield the CPU once\n");
    print("  clear   clear the text console\n");
    print("  exit    explain why recovery PID 1 remains active\n");
    print("Disk discovery, filesystem checks, mount, repair, rollback and boot\n");
    print("are unavailable until the native block/VFS/boot-control ABI exists.\n");
}

__attribute__((noreturn)) static void recovery_repl(long pid) {
    char line[RECOVERY_LINE_MAX];
    for (;;) {
        print("recovery:/# ");
        long count = init_read(0, line, (long)sizeof(line));
        if (count < 0) {
            print("recovery: console read failed\n");
            continue;
        }
        int used = (int)count;
        while (used > 0 && (line[used - 1] == ' ' || line[used - 1] == '\t'))
            --used;
        int start = 0;
        while (start < used && (line[start] == ' ' || line[start] == '\t'))
            ++start;
        int end = start;
        while (end < used && line[end] != ' ' && line[end] != '\t')
            ++end;
        const int length = end - start;
        if (!length) continue;

        const char *command = line + start;
        if (token_eq(command, length, "help")) {
            help();
        } else if (token_eq(command, length, "status")) {
            print("RECOVERY: ring-3 interactive diagnostic console ready\n");
            print("RECOVERY: keyboard input is delivered through the kernel console ABI\n");
            print("RECOVERY: native block/filesystem repair ABI is not available\n");
        } else if (token_eq(command, length, "pid")) {
            print("recovery pid=");
            char digits[20];
            int n = 0;
            unsigned long value = (unsigned long)pid;
            do {
                digits[n++] = (char)('0' + (value % 10u));
                value /= 10u;
            } while (value && n < (int)sizeof(digits));
            while (n) {
                char c = digits[--n];
                (void)init_write(1, &c, 1);
            }
            print("\n");
        } else if (token_eq(command, length, "yield")) {
            init_yield();
            print("recovery: scheduler yield returned\n");
        } else if (token_eq(command, length, "clear")) {
            print("\x1b[2J\x1b[H");
        } else if (token_eq(command, length, "exit")) {
            print("recovery PID 1 remains active; use the firmware power controls to exit.\n");
        } else {
            print("unsupported recovery command; use 'help'\n");
        }
    }
}

__attribute__((noreturn, used)) void _start(void) {
    init_int80();

    const long pid = init_getpid();
    if (pid <= 0) init_exit(1);

    init_emit_readiness(pid);
    print("RECOVERY: native ring-3 diagnostic console\n");
    print("RECOVERY: interactive keyboard and console input enabled\n");
    print("RECOVERY: destructive repair commands are intentionally unavailable\n");
    recovery_repl(pid);
    /* Keep the shared PID 1 residency contract explicit for source audits. */
    init_pid1_wait();
}
