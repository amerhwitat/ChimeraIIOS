#include "init_common.h"

/* Native Installer target.
 *
 * The current native kernel does not expose a block-device backend. Keep the
 * installer strictly report-only in that configuration, but leave PID 1 in
 * a usable ring-3 console instead of printing a one-shot scheduler probe and
 * then silently spinning forever. No command below writes to storage.
 */

#define INSTALLER_LINE_MAX 96

static void print(const char *s) {
    init_writestr(s);
}

static int command_is(const char *line, int length, const char *word) {
    int i = 0;
    while (word[i]) {
        if (i >= length || line[i] != word[i]) return 0;
        ++i;
    }
    return i == length;
}

static void print_help(void) {
    print("Installer commands:\n");
    print("  help    show this help\n");
    print("  status  show detected installer capabilities\n");
    print("  install explain why installation is currently disabled\n");
    print("  quit    return to the installer prompt (PID 1 stays active)\n");
}

static void print_status(void) {
    print("INSTALLER STATUS: native PID 1 is active in ring 3\n");
    print("INSTALLER STATUS: validated read-only CPIO root is mounted\n");
    print("INSTALLER STATUS: writable temporary space is RAM-backed\n");
    print("INSTALLER STATUS: block-device backend unavailable\n");
    print("INSTALLER STATUS: installation disabled; no disk writes permitted\n");
}

static __attribute__((noreturn)) void repl(void) {
    char line[INSTALLER_LINE_MAX];

    print("\nCHIMERA NATIVE INSTALLER\n");
    print("This session is report-only until a block-device backend is available.\n");
    print("Type 'help' for commands.\n");

    for (;;) {
        print("koronos-installer> ");
        long count = init_read(0, line, (long)sizeof(line));
        if (count < 0) {
            print("\nINSTALLER: console read unavailable; keeping PID 1 resident\n");
            init_pid1_wait();
        }
        if (count == 0) continue;

        int length = (int)count;
        while (length > 0 &&
               (line[length - 1] == '\n' || line[length - 1] == '\r' ||
                line[length - 1] == ' ' || line[length - 1] == '\t')) {
            --length;
        }
        int start = 0;
        while (start < length && (line[start] == ' ' || line[start] == '\t')) ++start;
        if (start == length) continue;

        const char *command = line + start;
        int command_length = length - start;
        if (command_is(command, command_length, "help")) {
            print_help();
        } else if (command_is(command, command_length, "status")) {
            print_status();
        } else if (command_is(command, command_length, "install")) {
            print("INSTALLER: refused safely; no block-device backend is registered\n");
            print("INSTALLER: no partition, filesystem, boot record, or disk was modified\n");
        } else if (command_is(command, command_length, "quit")) {
            print("INSTALLER: PID 1 remains active; use the boot menu to leave this session\n");
        } else {
            print("INSTALLER: unknown command; type 'help'\n");
        }
    }
}

__attribute__((noreturn, used)) void _start(void) {
    init_int80();

    const long pid = init_getpid();
    if (pid <= 0) init_exit(1);

    init_emit_readiness(pid);
    print_status();
    repl();
}
