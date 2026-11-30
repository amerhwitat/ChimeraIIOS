#define _POSIX_C_SOURCE 200809L
#include <errno.h>
#include <limits.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <sys/utsname.h>
#include <unistd.h>

#ifndef PATH_MAX
#define PATH_MAX 4096
#endif
#ifndef NAME_MAX
#define NAME_MAX 255
#endif

typedef enum {
    FMT_UNKNOWN, FMT_SCRIPT, FMT_ELF, FMT_PE, FMT_DOS, FMT_MACHO, FMT_WASM
} binary_format;

typedef struct {
    binary_format format;
    uint16_t machine;
    unsigned bits;
    int little_endian;
    int native;
    int universal;
    char architecture[32];
} binary_info;

static uint16_t u16(const unsigned char *p, int little)
{
    return little ? (uint16_t)((uint16_t)p[0] | ((uint16_t)p[1] << 8))
                  : (uint16_t)(((uint16_t)p[0] << 8) | (uint16_t)p[1]);
}
static uint32_t u32(const unsigned char *p, int little)
{
    return little ? ((uint32_t)p[0] | ((uint32_t)p[1] << 8) |
                     ((uint32_t)p[2] << 16) | ((uint32_t)p[3] << 24))
                  : (((uint32_t)p[0] << 24) | ((uint32_t)p[1] << 16) |
                     ((uint32_t)p[2] << 8) | (uint32_t)p[3]);
}
static const char *elf_arch(uint16_t machine)
{
    switch (machine) {
    case 3: return "x86";
    case 8: return "MIPS";
    case 20: return "PowerPC";
    case 21: return "PowerPC64";
    case 40: return "ARM";
    case 62: return "x86-64";
    case 183: return "AArch64";
    case 243: return "RISC-V";
    case 258: return "LoongArch";
    default: return "unknown";
    }
}
static const char *pe_arch(uint16_t machine)
{
    switch (machine) {
    case 0x014c: return "x86";
    case 0x8664: return "x86-64";
    case 0x01c0: return "ARM";
    case 0x01c4: return "ARMv7";
    case 0xaa64: return "AArch64";
    case 0x5064: return "RISC-V64";
    case 0x5032: return "RISC-V32";
    case 0x6264: return "LoongArch64";
    default: return "unknown";
    }
}
static const char *macho_arch(uint32_t cpu)
{
    switch (cpu) {
    case 7: return "x86";
    case 0x01000007: return "x86-64";
    case 12: return "ARM";
    case 0x0100000c: return "AArch64";
    case 0x01000012: return "PowerPC64";
    default: return "unknown";
    }
}
static int host_elf_match(unsigned bits, uint16_t machine)
{
    struct utsname u;
    if (uname(&u) != 0) return 0;
    if (!strcmp(u.machine, "x86_64") || !strcmp(u.machine, "amd64"))
        return bits == 64 && machine == 62;
    if (!strcmp(u.machine, "i386") || !strcmp(u.machine, "i486") ||
        !strcmp(u.machine, "i586") || !strcmp(u.machine, "i686"))
        return bits == 32 && machine == 3;
    if (!strcmp(u.machine, "aarch64") || !strcmp(u.machine, "arm64"))
        return bits == 64 && machine == 183;
    if (!strcmp(u.machine, "armv7l"))
        return bits == 32 && machine == 40;
    if (!strcmp(u.machine, "riscv64"))
        return bits == 64 && machine == 243;
    if (!strcmp(u.machine, "ppc64le"))
        return bits == 64 && machine == 21;
    if (!strcmp(u.machine, "s390x"))
        return bits == 64 && machine == 22;
    return 0;
}
static int inspect_binary(const char *path, binary_info *out)
{
    unsigned char head[64];
    FILE *f;
    size_t n;
    struct stat st;
    memset(out, 0, sizeof(*out));
    out->format = FMT_UNKNOWN;
    strcpy(out->architecture, "unknown");
    if (stat(path, &st) != 0 || !S_ISREG(st.st_mode)) return -1;
    f = fopen(path, "rb");
    if (!f) return -1;
    n = fread(head, 1, sizeof(head), f);
    if (n >= 2 && head[0] == '#' && head[1] == '!') {
        out->format = FMT_SCRIPT;
        strcpy(out->architecture, "interpreter");
        fclose(f);
        return 0;
    }
    if (n >= 20 && memcmp(head, "\x7f" "ELF", 4) == 0) {
        if ((head[4] != 1 && head[4] != 2) ||
            (head[5] != 1 && head[5] != 2)) {
            fclose(f); return -2;
        }
        out->format = FMT_ELF;
        out->bits = head[4] == 1 ? 32u : 64u;
        out->little_endian = head[5] == 1;
        out->machine = u16(head + 18, out->little_endian);
        snprintf(out->architecture, sizeof(out->architecture), "%s",
                 elf_arch(out->machine));
        out->native = host_elf_match(out->bits, out->machine);
        fclose(f);
        return 0;
    }
    if (n >= 64 && head[0] == 'M' && head[1] == 'Z') {
        uint32_t offset = u32(head + 0x3c, 1);
        unsigned char pe[24];
        if (offset <= 1024u * 1024u && (uint64_t)offset + 24u <= (uint64_t)st.st_size &&
            fseek(f, (long)offset, SEEK_SET) == 0 &&
            fread(pe, 1, sizeof(pe), f) == sizeof(pe) &&
            memcmp(pe, "PE\0\0", 4) == 0) {
            out->format = FMT_PE;
            out->machine = u16(pe + 4, 1);
            snprintf(out->architecture, sizeof(out->architecture), "%s",
                     pe_arch(out->machine));
        } else {
            out->format = FMT_DOS;
            strcpy(out->architecture, "x86 real-mode/ DOS");
        }
        fclose(f);
        return 0;
    }
    if (n >= 8) {
        int little = 0, fat = 0;
        uint32_t cpu = 0;
        if (!memcmp(head, "\xfe\xed\xfa\xce", 4) ||
            !memcmp(head, "\xfe\xed\xfa\xcf", 4)) {
            little = 0;
            out->bits = head[3] == 0xcf ? 64u : 32u;
        } else if (!memcmp(head, "\xce\xfa\xed\xfe", 4) ||
                   !memcmp(head, "\xcf\xfa\xed\xfe", 4)) {
            little = 1;
            out->bits = head[0] == 0xcf ? 64u : 32u;
        } else if (!memcmp(head, "\xca\xfe\xba\xbe", 4) ||
                   !memcmp(head, "\xca\xfe\xba\xbf", 4)) {
            little = 0; fat = 1;
        } else if (!memcmp(head, "\xbe\xba\xfe\xca", 4) ||
                   !memcmp(head, "\xbf\xba\xfe\xca", 4)) {
            little = 1; fat = 1;
        }
        if (little || fat || !memcmp(head, "\xfe\xed\xfa\xce", 4) ||
            !memcmp(head, "\xfe\xed\xfa\xcf", 4)) {
            out->format = FMT_MACHO;
            out->little_endian = little;
            if (fat) {
                out->universal = 1;
                strcpy(out->architecture, "universal");
            } else {
                cpu = u32(head + 4, little);
                out->machine = (uint16_t)(cpu & 0xffffu);
                snprintf(out->architecture, sizeof(out->architecture), "%s",
                         macho_arch(cpu));
            }
            fclose(f);
            return 0;
        }
    }
    if (n >= 4 && memcmp(head, "\0asm", 4) == 0) {
        out->format = FMT_WASM;
        strcpy(out->architecture, "WebAssembly");
        fclose(f);
        return 0;
    }
    fclose(f);
    return 0;
}
static const char *format_name(binary_format f)
{
    switch (f) {
    case FMT_SCRIPT: return "script";
    case FMT_ELF: return "ELF";
    case FMT_PE: return "PE/COFF";
    case FMT_DOS: return "DOS MZ";
    case FMT_MACHO: return "Mach-O";
    case FMT_WASM: return "WebAssembly";
    default: return "unknown";
    }
}
static int command_exists(const char *name)
{
    if (!name || !*name) return 0;
    if (strchr(name, '/')) return access(name, X_OK) == 0;
    const char *env = getenv("PATH");
    char *copy = strdup(env ? env : "/usr/bin:/bin");
    char *save = NULL, *part;
    int found = 0;
    if (!copy) return 0;
    for (part = strtok_r(copy, ":", &save); part;
         part = strtok_r(NULL, ":", &save)) {
        char candidate[PATH_MAX];
        if (!*part) part = ".";
        if (snprintf(candidate, sizeof(candidate), "%s/%s", part, name) < (int)sizeof(candidate) &&
            access(candidate, X_OK) == 0) {
            found = 1; break;
        }
    }
    free(copy);
    return found;
}
static char *resolve_program(const char *name)
{
    if (!name || !*name) return NULL;
    if (strchr(name, '/')) {
        if (access(name, R_OK) == 0) return strdup(name);
        return NULL;
    }
    const char *env = getenv("PATH");
    char *copy = strdup(env ? env : "/usr/bin:/bin");
    char *save = NULL, *part;
    char *result = NULL;
    if (!copy) return NULL;
    for (part = strtok_r(copy, ":", &save); part;
         part = strtok_r(NULL, ":", &save)) {
        char candidate[PATH_MAX];
        if (!*part) part = ".";
        if (snprintf(candidate, sizeof(candidate), "%s/%s", part, name) < (int)sizeof(candidate) &&
            access(candidate, X_OK) == 0) {
            result = strdup(candidate); break;
        }
    }
    free(copy);
    return result;
}
static const char *provider(const char *environment, const char *a, const char *b)
{
    const char *configured = getenv(environment);
    if (configured && *configured && command_exists(configured)) return configured;
    if (a && command_exists(a)) return a;
    if (b && command_exists(b)) return b;
    return NULL;
}
static void exec_native(const char *program, int argc, char **argv)
{
    char **args = calloc((size_t)argc + 1u, sizeof(*args));
    if (!args) { perror("chimera-run: calloc"); exit(126); }
    args[0] = (char *)program;
    for (int i = 1; i < argc; ++i) args[i] = argv[i];
    args[argc] = NULL;
    execv(program, args);
    perror("chimera-run: exec");
    exit(errno == ENOENT ? 127 : 126);
}
static void exec_provider(const char *tool, const char *prefix,
                          const char *program, int argc, char **argv)
{
    char **args = calloc((size_t)argc + 4u, sizeof(*args));
    int n = 0;
    if (!args) { perror("chimera-run: calloc"); exit(126); }
    args[n++] = (char *)tool;
    if (prefix) args[n++] = (char *)prefix;
    args[n++] = (char *)program;
    for (int i = 1; i < argc; ++i) args[n++] = argv[i];
    args[n] = NULL;
    execvp(tool, args);
    perror("chimera-run: compatibility provider");
    exit(errno == ENOENT ? 127 : 126);
}
static int safe_dos_text(const char *s)
{
    for (; *s; ++s) {
        unsigned char c = (unsigned char)*s;
        if (c < 32 || c == '"' || c == '&' || c == '|' || c == '<' ||
            c == '>' || c == '^' || c == '%' || c == '!' || c == ';')
            return 0;
    }
    return 1;
}
static void exec_dos(const char *tool, const char *program, int argc, char **argv)
{
    char directory[PATH_MAX], base[NAME_MAX + 1], mount_cmd[PATH_MAX + 64];
    char dos_cmd[4096];
    const char *slash = strrchr(program, '/');
    if (slash) {
        size_t n = (size_t)(slash - program);
        if (n == 0) strcpy(directory, "/");
        else if (n >= sizeof(directory)) { fprintf(stderr, "chimera-run: DOS path too long\n"); exit(126); }
        else { memcpy(directory, program, n); directory[n] = 0; }
        snprintf(base, sizeof(base), "%s", slash + 1);
    } else {
        if (!getcwd(directory, sizeof(directory))) { perror("chimera-run: getcwd"); exit(126); }
        snprintf(base, sizeof(base), "%s", program);
    }
    if (!safe_dos_text(directory) || !safe_dos_text(base)) {
        fprintf(stderr, "chimera-run: unsafe DOS path rejected\n"); exit(2);
    }
    if (snprintf(mount_cmd, sizeof(mount_cmd), "mount c \"%s\"%s", directory,
                 getenv("CHIMERA_DOS_WRITABLE") && !strcmp(getenv("CHIMERA_DOS_WRITABLE"), "1") ? "" : " -ro")
        >= (int)sizeof(mount_cmd)) { fprintf(stderr, "chimera-run: DOS mount path too long\n"); exit(126); }
    if (snprintf(dos_cmd, sizeof(dos_cmd), "\"%s\"", base) >= (int)sizeof(dos_cmd)) {
        fprintf(stderr, "chimera-run: DOS command too long\n"); exit(126);
    }
    for (int i = 1; i < argc; ++i) {
        char part[512];
        if (!safe_dos_text(argv[i]) || strlen(argv[i]) > 480u) {
            fprintf(stderr, "chimera-run: unsafe DOS argument rejected\n"); exit(2);
        }
        snprintf(part, sizeof(part), " \"%s\"", argv[i]);
        if (strlen(dos_cmd) + strlen(part) + 1u >= sizeof(dos_cmd)) {
            fprintf(stderr, "chimera-run: DOS argument list too long\n"); exit(126);
        }
        strcat(dos_cmd, part);
    }
    char *args[] = {(char *)tool, "-c", mount_cmd, "-c", "c:",
                    "-c", dos_cmd, "-c", "exit", NULL};
    execvp(tool, args);
    perror("chimera-run: DOS emulator");
    exit(errno == ENOENT ? 127 : 126);
}
static void usage(void)
{
    puts("usage: chimera-run [--mode auto|native|compat] PROGRAM [ARG...]");
    puts("       chimera-run --inspect FILE");
}
int main(int argc, char **argv)
{
    const char *mode = "auto";
    int first = 1;
    if (argc > 2 && !strcmp(argv[1], "--mode")) {
        mode = argv[2]; first = 3;
    }
    if (strcmp(mode, "auto") && strcmp(mode, "native") && strcmp(mode, "compat")) {
        fprintf(stderr, "chimera-run: invalid mode: %s\n", mode); return 2;
    }
    if (argc > first && !strcmp(argv[first], "--inspect")) {
        if (argc != first + 2) { usage(); return 2; }
        char *file = resolve_program(argv[first + 1]);
        binary_info info;
        if (!file || inspect_binary(file, &info) != 0) {
            fprintf(stderr, "chimera-run: cannot inspect: %s\n", argv[first + 1]);
            free(file); return 127;
        }
        printf("format=%s architecture=%s", format_name(info.format), info.architecture);
        if (info.bits) printf(" bits=%u", info.bits);
        if (info.machine) printf(" machine=%u", info.machine);
        printf(" execution=%s\n", info.native || info.format == FMT_SCRIPT ? "native" : "compatibility-required");
        free(file);
        return info.format == FMT_UNKNOWN ? 1 : 0;
    }
    if (argc <= first) { usage(); return 2; }
    char *file = resolve_program(argv[first]);
    if (!file) { fprintf(stderr, "chimera-run: command not found: %s\n", argv[first]); return 127; }
    binary_info info;
    if (inspect_binary(file, &info) != 0) {
        fprintf(stderr, "chimera-run: unreadable or invalid executable: %s\n", file);
        free(file); return 126;
    }
    if (info.format == FMT_SCRIPT || (info.format == FMT_ELF && info.native)) {
        if (access(file, X_OK) != 0) { fprintf(stderr, "chimera-run: not executable: %s\n", file); free(file); return 126; }
        exec_native(file, argc - first, &argv[first]);
    }
    if (!strcmp(mode, "native")) {
        fprintf(stderr, "chimera-run: %s is not native (%s, %s)\n",
                file, format_name(info.format), info.architecture);
        free(file); return 126;
    }
    switch (info.format) {
    case FMT_ELF: {
        const char *qemu = NULL;
        switch (info.machine) {
        case 183: qemu = "qemu-aarch64"; break;
        case 40: qemu = "qemu-arm"; break;
        case 3: qemu = "qemu-i386"; break;
        case 243: qemu = "qemu-riscv64"; break;
        case 21: qemu = "qemu-ppc64le"; break;
        case 8: qemu = "qemu-mips"; break;
        default: break;
        }
        if (qemu && command_exists(qemu)) exec_provider(qemu, NULL, file, argc - first, &argv[first]);
        break;
    }
    case FMT_PE: {
        const char *wine = provider("CHIMERA_WINDOWS_RUNTIME", "wine", "wine64");
        if (wine) exec_provider(wine, NULL, file, argc - first, &argv[first]);
        break;
    }
    case FMT_MACHO: {
        const char *darling = provider("CHIMERA_MACOS_RUNTIME", "darling", NULL);
        if (darling) exec_provider(darling, "shell", file, argc - first, &argv[first]);
        break;
    }
    case FMT_WASM: {
        const char *wasm = provider("CHIMERA_WASM_RUNTIME", "wasmtime", "wasmer");
        if (wasm) exec_provider(wasm, "run", file, argc - first, &argv[first]);
        break;
    }
    case FMT_DOS: {
        const char *dos = provider("CHIMERA_DOS_RUNTIME", "dosbox-x", "dosbox");
        if (dos) exec_dos(dos, file, argc - first, &argv[first]);
        break;
    }
    default:
        break;
    }
    fprintf(stderr, "chimera-run: no installed compatibility provider for %s (%s)\n",
            format_name(info.format), info.architecture);
    free(file);
    return 126;
}
