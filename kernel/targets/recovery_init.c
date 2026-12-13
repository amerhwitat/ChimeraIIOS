#include "init_common.h"

/* Native Recovery target: interactive, read-only diagnostics in ring 3.
 * No filesystem repair or boot-record write is claimed or attempted here. */

#define RECOVERY_LINE_MAX 128

static void print(const char *s) { init_writestr(s); }

static int command_is(const char *line, int length, const char *word) {
    int i = 0;
    while (word[i]) {
        if (i >= length || line[i] != word[i]) return 0;
        ++i;
    }
    return i == length;
}

static void help(void) {
    print("Recovery commands:\n");
    print("  help    show this help\n");
    print("  status  show recovery runtime capabilities\n");
    print("  check   verify the ring-3 syscall/console path\n");
    print("  quit    remain in the recovery session\n");
}

static void status(void) {
    print("RECOVERY STATUS: native PID 1 active in ring 3\n");
    print("RECOVERY STATUS: validated read-only CPIO root available\n");
    print("RECOVERY STATUS: RAM-backed temporary workspace available\n");
    print("RECOVERY STATUS: block-device repair backend unavailable\n");
    print("RECOVERY STATUS: no disk or boot record has been modified\n");
}

__attribute__((noreturn, used)) void _start(void) {
    char line[RECOVERY_LINE_MAX];

    init_int80();
    const long pid = init_getpid();
    if (pid <= 0) init_exit(1);
    init_emit_readiness(pid);

    print("\nCHIMERA NATIVE RECOVERY\n");
    print("Read-only diagnostics session; repair operations are disabled.\n");
    print("Type 'help' for commands.\n");
    status();

    for (;;) {
        print("koronos-recovery> ");
        long count = init_read(0, line, (long)sizeof(line));
        if (count < 0) {
            print("\nRECOVERY: console read failed; PID 1 remains resident\n");
            init_pid1_wait();
        }
        if (count == 0) continue;

        int length = (int)count;
        while (length > 0 &&
               (line[length - 1] == '\n' || line[length - 1] == '\r' ||
                line[length - 1] == ' ' || line[length - 1] == '\t')) --length;
        int start = 0;
        while (start < length && (line[start] == ' ' || line[start] == '\t')) ++start;
        if (start == length) continue;

        const char *command = line + start;
        const int command_length = length - start;
        if (command_is(command, command_length, "help")) {
            help();
        } else if (command_is(command, command_length, "status")) {
            status();
        } else if (command_is(command, command_length, "check")) {
            const long check_pid = init_getpid();
            if (check_pid == pid) {
                print("RECOVERY CHECK: GETPID and ring-3 console syscall path OK\n");
            } else {
                print("RECOVERY CHECK: PID mismatch; diagnostics remain read-only\n");
            }
        } else if (command_is(command, command_length, "quit")) {
            print("RECOVERY: PID 1 remains active; use the boot menu to leave this session\n");
        } else {
            print("RECOVERY: unknown command; type 'help'\n");
        }
    }
}
