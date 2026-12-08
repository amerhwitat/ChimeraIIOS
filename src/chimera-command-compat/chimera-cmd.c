#define _POSIX_C_SOURCE 200809L

#include <errno.h>
#include <fcntl.h>
#include <limits.h>
#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include <string.h>
#include <sys/stat.h>
#include <sys/types.h>
#include <sys/utsname.h>
#include <unistd.h>

static int write_all_fd(int fd, const void *data, size_t len)
{
    const unsigned char *p = (const unsigned char *)data;

    while (len > 0) {
        ssize_t n = write(fd, p, len);

        if (n < 0) {
            if (errno == EINTR)
                continue;

            return -1;
        }

        if (n == 0)
            return -1;

        p += (size_t)n;
        len -= (size_t)n;
    }

    return 0;
}

#include <dirent.h>
#include <time.h>
#include <ctype.h>

extern char **environ;
/* sync(2) is XSI/legacy and not declared under strict POSIX feature macros. */
extern void sync(void);

static const char *progname(const char *s)
{
    const char *p = strrchr(s, '/');
    return p ? p + 1 : s;
}

static int cmd_pwd(void)
{
    size_t size = 256;

    for (;;) {
        char *buf = malloc(size);

        if (!buf) {
            fprintf(stderr, "pwd: out of memory\n");
            return 1;
        }

        if (getcwd(buf, size) != NULL) {
            puts(buf);
            free(buf);
            return 0;
        }

        int saved_errno = errno;
        free(buf);

        if (saved_errno != ERANGE) {
            errno = saved_errno;
            perror("pwd");
            return 1;
        }

        if (size > SIZE_MAX / 2) {
            fprintf(stderr, "pwd: path is too long\n");
            return 1;
        }

        size *= 2;
    }
}

static int cmd_echo(int argc, char **argv)
{
    for (int i = 1; i < argc; ++i) {
        if (i > 1)
            putchar(' ');
        fputs(argv[i], stdout);
    }

    putchar('\n');
    return 0;
}

static int cmd_ls(int argc, char **argv)
{
    const char *path = argc > 1 ? argv[1] : ".";

    DIR *d = opendir(path);
    if (!d) {
        perror(path);
        return 1;
    }

    struct dirent *e;

    while ((e = readdir(d)) != NULL) {
        if (!strcmp(e->d_name, ".") || !strcmp(e->d_name, ".."))
            continue;

        printf("%s\n", e->d_name);
    }

    closedir(d);
    return 0;
}

static int copy_file(const char *src, const char *dst)
{
    int in = open(src, O_RDONLY);
    if (in < 0) {
        perror(src);
        return 1;
    }

    struct stat st;

    if (fstat(in, &st) < 0) {
        perror(src);
        close(in);
        return 1;
    }

    int out = open(
        dst,
        O_WRONLY | O_CREAT | O_TRUNC,
        st.st_mode & 0777
    );

    if (out < 0) {
        perror(dst);
        close(in);
        return 1;
    }

    char buf[65536];
    ssize_t n;

    while ((n = read(in, buf, sizeof(buf))) > 0) {
        ssize_t off = 0;

        while (off < n) {
            ssize_t w = write(out, buf + off, (size_t)(n - off));

            if (w < 0) {
                perror(dst);
                close(in);
                close(out);
                return 1;
            }

            off += w;
        }
    }

    if (n < 0) {
        perror(src);
        close(in);
        close(out);
        return 1;
    }

    close(in);
    close(out);

    return 0;
}

static int cmd_cp(int argc, char **argv)
{
    if (argc != 3) {
        fprintf(stderr, "usage: cp SOURCE DEST\n");
        return 2;
    }

    if (!strcmp(argv[1], argv[2])) {
        fprintf(stderr, "cp: source and destination are the same file\n");
        return 1;
    }

    return copy_file(argv[1], argv[2]);
}

static int cmd_mv(int argc, char **argv)
{
    if (argc != 3) {
        fprintf(stderr, "usage: mv SOURCE DEST\n");
        return 2;
    }
    if (!strcmp(argv[1], argv[2])) {
        fprintf(stderr, "mv: source and destination are the same path\n");
        return 1;
    }
    if (rename(argv[1], argv[2]) == 0)
        return 0;
    if (errno == EXDEV) {
        if (copy_file(argv[1], argv[2]) == 0 && unlink(argv[1]) == 0)
            return 0;
    }
    fprintf(stderr, "mv: %s: %s\n", argv[1], strerror(errno));
    return 1;
}

static int cmd_touch(int argc, char **argv)
{
    if (argc < 2) {
        fprintf(stderr, "usage: touch FILE...\n");
        return 2;
    }

    int rc = 0;

    for (int i = 1; i < argc; ++i) {
        int fd = open(
            argv[i],
            O_WRONLY | O_CREAT,
            0666
        );

        if (fd < 0) {
            perror(argv[i]);
            rc = 1;
            continue;
        }

        close(fd);

    }

    return rc;
}

static int cmd_mkdir(int argc, char **argv)
{
    if (argc < 2) {
        fprintf(stderr, "usage: mkdir DIRECTORY...\n");
        return 2;
    }

    int rc = 0;

    for (int i = 1; i < argc; ++i) {
        if (mkdir(argv[i], 0777) < 0) {
            perror(argv[i]);
            rc = 1;
        }
    }

    return rc;
}

static int cmd_rm(int argc, char **argv)
{
    if (argc < 2) {
        fprintf(stderr, "usage: rm FILE...\n");
        return 2;
    }

    int rc = 0;

    for (int i = 1; i < argc; ++i) {
        if (unlink(argv[i]) < 0) {
            perror(argv[i]);
            rc = 1;
        }
    }

    return rc;
}

static int cmd_cat(int argc, char **argv)
{
    if (argc < 2) {
        fprintf(stderr, "usage: cat FILE...\n");
        return 1;
    }

    for (int i = 1; i < argc; ++i) {
        int input_fd = open(argv[i], O_RDONLY);

        if (input_fd < 0) {
            fprintf(stderr,
                    "cat: %s: %s\n",
                    argv[i],
                    strerror(errno));
            return 1;
        }

        unsigned char buf[8192];

        for (;;) {
            ssize_t n = read(input_fd, buf, sizeof(buf));

            if (n < 0) {
                if (errno == EINTR)
                    continue;

                fprintf(stderr,
                        "cat: %s: %s\n",
                        argv[i],
                        strerror(errno));

                close(input_fd);
                return 1;
            }

            if (n == 0)
                break;

            if (write_all_fd(STDOUT_FILENO,
                             buf,
                             (size_t)n) < 0) {
                fprintf(stderr,
                        "cat: write: %s\n",
                        strerror(errno));

                close(input_fd);
                return 1;
            }
        }

        if (close(input_fd) < 0) {
            fprintf(stderr,
                    "cat: %s: %s\n",
                    argv[i],
                    strerror(errno));
            return 1;
        }
    }

    return 0;
}

static int cmd_clear(void)
{
    fputs("\033[2J\033[H", stdout);
    return 0;
}

static int cmd_whoami(void)
{
    const char *u = getenv("USER");

    if (u) {
        puts(u);
        return 0;
    }

    return system("id -un");
}

static int cmd_hostname(void)
{
    struct utsname info;

    if (uname(&info) < 0) {
        perror("hostname");
        return 1;
    }

    puts(info.nodename);
    return 0;
}

static int cmd_date(void)
{
    time_t now = time(NULL);
    struct tm *tmv = localtime(&now);

    if (!tmv) {
        perror("date");
        return 1;
    }

    char buf[128];

    if (!strftime(
            buf,
            sizeof(buf),
            "%a %b %d %H:%M:%S %Z %Y",
            tmv)) {
        return 1;
    }

    puts(buf);
    return 0;
}

static int cmd_true(void)
{
    return 0;
}

static int cmd_false(void)
{
    return 1;
}

/* ------------------------------------------------------------------------- */
/* Native core utilities (no shell-out, no external provider).               */
/* ------------------------------------------------------------------------- */

static int cmd_basename(int argc, char **argv)
{
    if (argc < 2 || argc > 3) {
        fprintf(stderr, "usage: basename PATH [SUFFIX]\n");
        return 2;
    }

    char *copy = strdup(argv[1]);
    if (!copy) {
        perror("basename");
        return 1;
    }

    size_t len = strlen(copy);
    while (len > 1 && copy[len - 1] == '/')
        copy[--len] = '\0';

    char *base = strrchr(copy, '/');
    base = base ? base + 1 : copy;
    if (len == 1 && copy[0] == '/')
        base = copy;

    if (argc == 3) {
        size_t blen = strlen(base), slen = strlen(argv[2]);
        if (slen < blen && !strcmp(base + blen - slen, argv[2]))
            base[blen - slen] = '\0';
    }

    puts(base);
    free(copy);
    return 0;
}

static int cmd_dirname(int argc, char **argv)
{
    if (argc != 2) {
        fprintf(stderr, "usage: dirname PATH\n");
        return 2;
    }

    char *copy = strdup(argv[1]);
    if (!copy) {
        perror("dirname");
        return 1;
    }

    size_t len = strlen(copy);
    while (len > 1 && copy[len - 1] == '/')
        copy[--len] = '\0';

    char *slash = strrchr(copy, '/');
    if (!slash) {
        puts(".");
        free(copy);
        return 0;
    }
    if (slash == copy) {
        puts("/");
        free(copy);
        return 0;
    }

    *slash = '\0';
    len = strlen(copy);
    while (len > 1 && copy[len - 1] == '/')
        copy[--len] = '\0';

    puts(copy);
    free(copy);
    return 0;
}

static int head_stream(FILE *f, long count)
{
    if (count <= 0)
        return 0;

    long lines = 0;
    int c;

    while ((c = fgetc(f)) != EOF) {
        if (fputc(c, stdout) == EOF)
            return 1;
        if (c == '\n' && ++lines >= count)
            break;
    }

    return ferror(f) ? 1 : 0;
}

static int cmd_head(int argc, char **argv)
{
    long count = 10;
    int i = 1;

    if (i < argc && !strcmp(argv[i], "-n")) {
        if (i + 1 >= argc) {
            fprintf(stderr, "head: option requires an argument -- 'n'\n");
            return 2;
        }
        count = strtol(argv[i + 1], NULL, 10);
        i += 2;
    } else if (i < argc && argv[i][0] == '-' && isdigit((unsigned char)argv[i][1])) {
        count = strtol(argv[i] + 1, NULL, 10);
        ++i;
    }
    if (count < 0)
        count = 0;

    if (i >= argc)
        return head_stream(stdin, count);

    int rc = 0;
    int multiple = (argc - i) > 1;

    for (; i < argc; ++i) {
        FILE *f = !strcmp(argv[i], "-") ? stdin : fopen(argv[i], "r");
        if (!f) {
            perror(argv[i]);
            rc = 1;
            continue;
        }
        if (multiple) {
            if (i > 1)
                putchar('\n');
            printf("==> %s <==\n", argv[i]);
        }
        if (head_stream(f, count))
            rc = 1;
        if (f != stdin)
            fclose(f);
    }

    return rc;
}

static char *slurp_stream(FILE *f, size_t *out_len)
{
    size_t cap = 8192, len = 0;
    char *buf = malloc(cap);

    if (!buf)
        return NULL;

    for (;;) {
        if (len == cap) {
            if (cap > SIZE_MAX / 2) {
                free(buf);
                return NULL;
            }
            cap *= 2;
            char *grown = realloc(buf, cap);
            if (!grown) {
                free(buf);
                return NULL;
            }
            buf = grown;
        }

        size_t want = cap - len;
        size_t got = fread(buf + len, 1, want, f);
        len += got;

        if (got < want) {
            if (ferror(f)) {
                free(buf);
                return NULL;
            }
            break;
        }
    }

    *out_len = len;
    return buf;
}

static int tail_stream(FILE *f, long count)
{
    if (count <= 0)
        return 0;

    size_t len = 0;
    char *buf = slurp_stream(f, &len);
    if (!buf)
        return 1;

    size_t start = len;
    long lines = 0;

    while (start > 0) {
        --start;
        if (buf[start] == '\n' && ++lines > count) {
            ++start;
            break;
        }
    }

    if (len)
        (void)fwrite(buf + start, 1, len - start, stdout);

    free(buf);
    return ferror(stdout) ? 1 : 0;
}

static int cmd_tail(int argc, char **argv)
{
    long count = 10;
    int i = 1;

    if (i < argc && !strcmp(argv[i], "-n")) {
        if (i + 1 >= argc) {
            fprintf(stderr, "tail: option requires an argument -- 'n'\n");
            return 2;
        }
        count = strtol(argv[i + 1], NULL, 10);
        i += 2;
    } else if (i < argc && argv[i][0] == '-' && isdigit((unsigned char)argv[i][1])) {
        count = strtol(argv[i] + 1, NULL, 10);
        ++i;
    }
    if (count < 0)
        count = 0;

    if (i >= argc)
        return tail_stream(stdin, count);

    int rc = 0;
    int multiple = (argc - i) > 1;

    for (; i < argc; ++i) {
        FILE *f = !strcmp(argv[i], "-") ? stdin : fopen(argv[i], "r");
        if (!f) {
            perror(argv[i]);
            rc = 1;
            continue;
        }
        if (multiple) {
            if (i > 1)
                putchar('\n');
            printf("==> %s <==\n", argv[i]);
        }
        if (tail_stream(f, count))
            rc = 1;
        if (f != stdin)
            fclose(f);
    }

    return rc;
}

struct wc_counts {
    unsigned long long lines;
    unsigned long long words;
    unsigned long long bytes;
};

static int wc_stream(FILE *f, struct wc_counts *out)
{
    int c, in_word = 0;

    while ((c = fgetc(f)) != EOF) {
        ++out->bytes;
        if (c == '\n')
            ++out->lines;
        if (isspace((unsigned char)c)) {
            in_word = 0;
        } else if (!in_word) {
            in_word = 1;
            ++out->words;
        }
    }

    return ferror(f) ? 1 : 0;
}

static int cmd_wc(int argc, char **argv)
{
    int show_lines = 0, show_words = 0, show_bytes = 0;
    int i = 1;

    for (; i < argc && argv[i][0] == '-' && argv[i][1]; ++i) {
        for (const char *p = argv[i] + 1; *p; ++p) {
            if (*p == 'l') show_lines = 1;
            else if (*p == 'w') show_words = 1;
            else if (*p == 'c') show_bytes = 1;
            else {
                fprintf(stderr, "wc: invalid option -- '%c'\n", *p);
                return 2;
            }
        }
    }

    if (!show_lines && !show_words && !show_bytes)
        show_lines = show_words = show_bytes = 1;

    int rc = 0;
    int files = argc - i;

    if (files == 0) {
        struct wc_counts total = {0, 0, 0};
        if (wc_stream(stdin, &total))
            rc = 1;
        if (show_lines) printf("%llu ", total.lines);
        if (show_words) printf("%llu ", total.words);
        if (show_bytes) printf("%llu", total.bytes);
        if (show_lines || show_words || show_bytes) putchar('\n');
        return rc;
    }

    struct wc_counts total = {0, 0, 0};

    for (; i < argc; ++i) {
        FILE *f = !strcmp(argv[i], "-") ? stdin : fopen(argv[i], "r");
        if (!f) {
            perror(argv[i]);
            rc = 1;
            continue;
        }
        struct wc_counts one = {0, 0, 0};
        if (wc_stream(f, &one))
            rc = 1;
        if (f != stdin)
            fclose(f);
        total.lines += one.lines;
        total.words += one.words;
        total.bytes += one.bytes;
        if (show_lines) printf("%llu ", one.lines);
        if (show_words) printf("%llu ", one.words);
        if (show_bytes) printf("%llu ", one.bytes);
        printf("%s\n", argv[i]);
    }

    if (files > 1) {
        if (show_lines) printf("%llu ", total.lines);
        if (show_words) printf("%llu ", total.words);
        if (show_bytes) printf("%llu ", total.bytes);
        printf("total\n");
    }

    return rc;
}

static int cmd_nl(int argc, char **argv)
{
    if (argc > 2) {
        fprintf(stderr, "usage: nl [FILE]\n");
        return 2;
    }

    FILE *f = (argc == 2 && strcmp(argv[1], "-")) ? fopen(argv[1], "r") : stdin;
    if (!f) {
        perror(argv[1]);
        return 1;
    }

    char *line = NULL;
    size_t cap = 0;
    ssize_t n;
    long number = 1;

    while ((n = getline(&line, &cap, f)) != -1) {
        printf("%6ld\t%s", number++, line);
        if (n > 0 && line[n - 1] != '\n')
            putchar('\n');
    }

    int read_error = ferror(f);
    free(line);
    if (f != stdin && fclose(f) != 0)
        read_error = 1;
    return read_error ? 1 : 0;
}

static int cmp_str(const void *a, const void *b)
{
    return strcmp(*(const char *const *)a, *(const char *const *)b);
}

static int cmd_sort(int argc, char **argv)
{
    int i = 1;
    while (i < argc && !strcmp(argv[i], "-"))
        ++i;

    FILE *f = (i < argc && strcmp(argv[i], "-")) ? fopen(argv[i], "r") : stdin;
    if (!f) {
        perror(argv[i]);
        return 1;
    }

    char **lines = NULL;
    size_t count = 0, cap = 0;
    char *line = NULL;
    size_t lcap = 0;
    ssize_t n;

    while ((n = getline(&line, &lcap, f)) != -1) {
        if (count == cap) {
            size_t ncap = cap ? cap * 2 : 64;
            char **grown = realloc(lines, ncap * sizeof(*grown));
            if (!grown) {
                free(line);
                free(lines);
                if (f != stdin) fclose(f);
                return 1;
            }
            lines = grown;
            cap = ncap;
        }
        char *dup = strdup(line);
        if (!dup) {
            free(line);
            free(lines);
            if (f != stdin) fclose(f);
            return 1;
        }
        size_t len = strlen(dup);
        if (len && dup[len - 1] == '\n')
            dup[len - 1] = '\0';
        lines[count++] = dup;
    }

    free(line);
    if (f != stdin)
        fclose(f);

    qsort(lines, count, sizeof(*lines), cmp_str);
    for (size_t k = 0; k < count; ++k) {
        puts(lines[k]);
        free(lines[k]);
    }
    free(lines);
    return 0;
}

static int cmd_uniq(int argc, char **argv)
{
    if (argc > 2) {
        fprintf(stderr, "usage: uniq [FILE]\n");
        return 2;
    }

    FILE *f = (argc == 2 && strcmp(argv[1], "-")) ? fopen(argv[1], "r") : stdin;
    if (!f) {
        perror(argv[1]);
        return 1;
    }

    char *line = NULL, *previous = NULL;
    size_t cap = 0;
    ssize_t n;
    int rc = 0;

    while ((n = getline(&line, &cap, f)) != -1) {
        if (previous && !strcmp(previous, line))
            continue;
        fputs(line, stdout);
        free(previous);
        previous = strdup(line);
        if (!previous) {
            rc = 1;
            break;
        }
    }

    int read_error = ferror(f);
    free(line);
    free(previous);
    if (f != stdin && fclose(f) != 0)
        read_error = 1;
    return rc || read_error ? 1 : 0;
}

static int cmd_tee(int argc, char **argv)
{
    int append = 0, i = 1;

    if (i < argc && !strcmp(argv[i], "-a")) {
        append = 1;
        ++i;
    }

    int fds[64];
    int file_count = 0;

    for (; i < argc && file_count < 64; ++i) {
        int fd = open(argv[i], O_WRONLY | O_CREAT | (append ? O_APPEND : O_TRUNC), 0644);
        if (fd < 0) {
            perror(argv[i]);
            for (int k = 0; k < file_count; ++k) close(fds[k]);
            return 1;
        }
        fds[file_count++] = fd;
    }

    char buf[8192];
    ssize_t n;
    int rc = 0;

    while ((n = read(STDIN_FILENO, buf, sizeof(buf))) > 0) {
        if (write_all_fd(STDOUT_FILENO, buf, (size_t)n) < 0) {
            rc = 1;
            break;
        }
        for (int k = 0; k < file_count; ++k) {
            if (write_all_fd(fds[k], buf, (size_t)n) < 0)
                rc = 1;
        }
    }
    if (n < 0) {
        perror("tee");
        rc = 1;
    }

    for (int k = 0; k < file_count; ++k)
        close(fds[k]);

    return rc;
}

static char *expand_set(const char *set)
{
    size_t cap = strlen(set) + 8;
    char *out = malloc(cap);
    if (!out)
        return NULL;

    size_t len = 0;

    for (const char *p = set; *p; ++p) {
        if (p[1] == '-' && p[2] && (unsigned char)p[0] < (unsigned char)p[2]) {
            for (unsigned int ch = (unsigned char)p[0];
                 ch <= (unsigned char)p[2]; ++ch) {
                if (len + 1 >= cap) {
                    char *grown = realloc(out, cap *= 2);
                    if (!grown) {
                        free(out);
                        return NULL;
                    }
                    out = grown;
                }
                out[len++] = (char)ch;
            }
            p += 2;
        } else {
            if (len + 1 >= cap) {
                char *grown = realloc(out, cap *= 2);
                if (!grown) {
                    free(out);
                    return NULL;
                }
                out = grown;
            }
            out[len++] = *p;
        }
    }

    out[len] = '\0';
    return out;
}

static int cmd_tr(int argc, char **argv)
{
    int delete_mode = 0, i = 1;

    if (i < argc && !strcmp(argv[i], "-d")) {
        delete_mode = 1;
        ++i;
    }

    if (delete_mode) {
        if (i != argc - 1) {
            fprintf(stderr, "usage: tr -d SET\n");
            return 2;
        }
        char *set = expand_set(argv[i]);
        if (!set) {
            perror("tr");
            return 1;
        }
        int c;
        while ((c = getchar()) != EOF) {
            if (c != 0 && !strchr(set, c))
                putchar(c);
        }
        free(set);
        return 0;
    }

    if (i != argc - 2) {
        fprintf(stderr, "usage: tr SET1 SET2\n");
        return 2;
    }

    char *from = expand_set(argv[i]);
    char *to = expand_set(argv[i + 1]);
    if (!from || !to) {
        free(from);
        free(to);
        perror("tr");
        return 1;
    }

    size_t to_len = strlen(to);

    if (to_len == 0) {
        fprintf(stderr, "tr: empty SET2\n");
        free(from);
        free(to);
        return 2;
    }

    int c;
    while ((c = getchar()) != EOF) {
        const char *found = (c != 0) ? strchr(from, c) : NULL;
        if (found) {
            size_t index = (size_t)(found - from);
            putchar(to[index < to_len ? index : to_len - 1]);
        } else {
            putchar(c);
        }
    }

    free(from);
    free(to);
    return 0;
}

struct cut_range {
    long low;
    long high;
};

static int cmd_cut(int argc, char **argv)
{
    char delim = '\t';
    const char *list = NULL;
    int i = 1;

    while (i < argc) {
        if (!strcmp(argv[i], "-d") && i + 1 < argc) {
            delim = argv[i + 1][0];
            i += 2;
        } else if (!strcmp(argv[i], "-f") && i + 1 < argc) {
            list = argv[i + 1];
            i += 2;
        } else {
            break;
        }
    }

    if (!list) {
        fprintf(stderr, "usage: cut -d CHAR -f LIST [FILE]\n");
        return 2;
    }

    struct cut_range ranges[64];
    int range_count = 0;
    const char *p = list;

    while (*p && range_count < 64) {
        long low = 0, high = 0;
        int has_low = 0, has_high = 0;

        while (*p >= '0' && *p <= '9') {
            low = low * 10 + (*p - '0');
            ++p;
            has_low = 1;
        }
        if (*p == '-') {
            ++p;
            while (*p >= '0' && *p <= '9') {
                high = high * 10 + (*p - '0');
                ++p;
                has_high = 1;
            }
            ranges[range_count].low = has_low ? low : 1;
            ranges[range_count].high = has_high ? high : LONG_MAX;
            ++range_count;
        } else if (has_low) {
            ranges[range_count].low = low;
            ranges[range_count].high = low;
            ++range_count;
        }

        if (*p == ',') {
            ++p;
        } else if (*p) {
            fprintf(stderr, "cut: invalid field list\n");
            return 2;
        }
    }

    FILE *f = (i < argc && strcmp(argv[i], "-")) ? fopen(argv[i], "r") : stdin;
    if (!f) {
        perror(argv[i]);
        return 1;
    }

    char *line = NULL;
    size_t cap = 0;
    ssize_t n;

    while ((n = getline(&line, &cap, f)) != -1) {
        size_t len = strlen(line);
        if (len && line[len - 1] == '\n')
            line[--len] = '\0';

        char *fields[1024];
        int field_count = 0;
        char *cursor = line;

        while (field_count < 1024) {
            fields[field_count++] = cursor;
            char *d = strchr(cursor, delim);
            if (!d)
                break;
            *d = '\0';
            cursor = d + 1;
        }

        int printed = 0;
        for (int k = 0; k < field_count; ++k) {
            int wanted = 0;
            for (int q = 0; q < range_count; ++q) {
                if ((long)(k + 1) >= ranges[q].low && (long)(k + 1) <= ranges[q].high) {
                    wanted = 1;
                    break;
                }
            }
            if (!wanted)
                continue;
            if (printed)
                putchar(delim);
            fputs(fields[k], stdout);
            printed = 1;
        }
        putchar('\n');
    }

    free(line);
    if (f != stdin)
        fclose(f);
    return 0;
}

static int cmd_seq(int argc, char **argv)
{
    long first = 1, step = 1, last = 0;

    if (argc == 2) {
        last = strtol(argv[1], NULL, 10);
    } else if (argc == 3) {
        first = strtol(argv[1], NULL, 10);
        last = strtol(argv[2], NULL, 10);
    } else if (argc == 4) {
        first = strtol(argv[1], NULL, 10);
        step = strtol(argv[2], NULL, 10);
        last = strtol(argv[3], NULL, 10);
    } else {
        fprintf(stderr, "usage: seq [FIRST [STEP]] LAST\n");
        return 2;
    }

    if (step == 0) {
        fprintf(stderr, "seq: step must not be zero\n");
        return 2;
    }

    for (long value = first; step > 0 ? value <= last : value >= last; value += step) {
        printf("%ld\n", value);
        if (step > 0 && value > LONG_MAX - step)
            break;
        if (step < 0 && value < LONG_MIN - step)
            break;
    }

    return 0;
}

static int cmd_printf(int argc, char **argv)
{
    if (argc < 2) {
        fprintf(stderr, "usage: printf FORMAT [ARGUMENT...]\n");
        return 2;
    }

    const char *format = argv[1];
    int arg = 2;

    for (const char *p = format; *p; ++p) {
        if (*p == '\\') {
            ++p;
            switch (*p) {
                case 'n': putchar('\n'); break;
                case 't': putchar('\t'); break;
                case 'r': putchar('\r'); break;
                case '\\': putchar('\\'); break;
                case '0': putchar('\0'); break;
                case '\0': --p; break;
                default: putchar('\\'); putchar(*p); break;
            }
            continue;
        }

        if (*p != '%') {
            putchar(*p);
            continue;
        }

        ++p;
        if (*p == '%') {
            putchar('%');
            continue;
        }

        const char *value = arg < argc ? argv[arg++] : "";
        char *end = NULL;
        long number = strtol(value, &end, 10);
        if (end == value)
            number = 0;

        switch (*p) {
            case 's': fputs(value, stdout); break;
            case 'd':
            case 'i': printf("%ld", number); break;
            case 'u': printf("%lu", (unsigned long)number); break;
            case 'x': printf("%lx", (unsigned long)number); break;
            case 'c': putchar(value[0] ? value[0] : '\0'); break;
            case '\0': --p; break;
            default: putchar('%'); putchar(*p); break;
        }
    }

    return 0;
}

static int cmd_test(int argc, char **argv)
{
    int bracketed = !strcmp(progname(argv[0]), "[");
    int count = argc - 1;

    if (bracketed) {
        if (argc < 2 || strcmp(argv[argc - 1], "]")) {
            fprintf(stderr, "[: missing ']'\n");
            return 2;
        }
        --count;
    }

    char **arg = argv + 1;

    if (count == 0)
        return 1;

    if (count == 1)
        return arg[0][0] ? 0 : 1;

    if (count == 2) {
        const char *op = arg[0], *value = arg[1];
        struct stat st;

        if (!strcmp(op, "-z")) return value[0] ? 1 : 0;
        if (!strcmp(op, "-n")) return value[0] ? 0 : 1;
        if (!strcmp(op, "-e")) return access(value, F_OK) == 0 ? 0 : 1;
        if (!strcmp(op, "-f")) return (stat(value, &st) == 0 && S_ISREG(st.st_mode)) ? 0 : 1;
        if (!strcmp(op, "-d")) return (stat(value, &st) == 0 && S_ISDIR(st.st_mode)) ? 0 : 1;
        if (!strcmp(op, "-s")) return (stat(value, &st) == 0 && st.st_size > 0) ? 0 : 1;
        if (!strcmp(op, "!")) return value[0] ? 1 : 0;

        fprintf(stderr, "test: unary operator expected\n");
        return 2;
    }

    if (count == 3) {
        const char *left = arg[0], *op = arg[1], *right = arg[2];

        if (!strcmp(op, "=") || !strcmp(op, "==")) return strcmp(left, right) == 0 ? 0 : 1;
        if (!strcmp(op, "!=")) return strcmp(left, right) != 0 ? 0 : 1;

        long a = strtol(left, NULL, 10);
        long b = strtol(right, NULL, 10);

        if (!strcmp(op, "-eq")) return a == b ? 0 : 1;
        if (!strcmp(op, "-ne")) return a != b ? 0 : 1;
        if (!strcmp(op, "-lt")) return a < b ? 0 : 1;
        if (!strcmp(op, "-le")) return a <= b ? 0 : 1;
        if (!strcmp(op, "-gt")) return a > b ? 0 : 1;
        if (!strcmp(op, "-ge")) return a >= b ? 0 : 1;

        fprintf(stderr, "test: binary operator expected\n");
        return 2;
    }

    fprintf(stderr, "test: too many arguments\n");
    return 2;
}

static int cmd_env(int argc, char **argv)
{
    int i = 1;

    for (; i < argc; ++i) {
        char *eq = strchr(argv[i], '=');
        if (!eq || eq == argv[i])
            break;
        size_t name_len = (size_t)(eq - argv[i]);
        char *name = malloc(name_len + 1);
        if (!name) {
            perror("env");
            return 1;
        }
        memcpy(name, argv[i], name_len);
        name[name_len] = '\0';
        if (setenv(name, eq + 1, 1) != 0) {
            perror("env");
            free(name);
            return 1;
        }
        free(name);
    }

    if (i < argc) {
        execvp(argv[i], argv + i);
        perror("env");
        return 127;
    }

    for (char **entry = environ; entry && *entry; ++entry)
        puts(*entry);

    return 0;
}

static int cmd_printenv(int argc, char **argv)
{
    if (argc == 1) {
        for (char **entry = environ; entry && *entry; ++entry)
            puts(*entry);
        return 0;
    }

    int rc = 0;
    for (int i = 1; i < argc; ++i) {
        const char *value = getenv(argv[i]);
        if (value) {
            puts(value);
        } else {
            rc = 1;
        }
    }

    return rc;
}

static int cmd_uname(int argc, char **argv)
{
    struct utsname info;

    if (uname(&info) < 0) {
        perror("uname");
        return 1;
    }

    if (argc == 1) {
        puts(info.sysname);
        return 0;
    }

    int rc = 0, printed = 0;

    for (int i = 1; i < argc; ++i) {
        if (argv[i][0] != '-') {
            fprintf(stderr, "uname: invalid option -- '%s'\n", argv[i]);
            return 2;
        }
        for (const char *p = argv[i] + 1; *p; ++p) {
            const char *value = NULL;
            switch (*p) {
                case 's': value = info.sysname; break;
                case 'n': value = info.nodename; break;
                case 'r': value = info.release; break;
                case 'm': value = info.machine; break;
                case 'a':
                    printf("%s %s %s %s %s\n", info.sysname, info.nodename,
                           info.release, info.version, info.machine);
                    return 0;
                default:
                    fprintf(stderr, "uname: invalid option -- '%c'\n", *p);
                    rc = 2;
                    continue;
            }
            if (printed++)
                putchar(' ');
            fputs(value, stdout);
        }
    }

    if (printed)
        putchar('\n');

    return rc;
}

static int cmd_arch(int argc, char **argv)
{
    (void)argc;
    (void)argv;

    struct utsname info;
    if (uname(&info) < 0) {
        perror("arch");
        return 1;
    }
    puts(info.machine);
    return 0;
}

static int cmd_id(int argc, char **argv)
{
    (void)argc;
    (void)argv;

    printf("uid=%lu gid=%lu\n", (unsigned long)getuid(), (unsigned long)getgid());
    return 0;
}

static int cmd_logname(int argc, char **argv)
{
    (void)argc;
    (void)argv;

    const char *name = getenv("LOGNAME");
    if (name && *name) {
        puts(name);
        return 0;
    }

    name = getlogin();
    if (name && *name) {
        puts(name);
        return 0;
    }

    name = getenv("USER");
    if (name && *name) {
        puts(name);
        return 0;
    }

    fprintf(stderr, "logname: no login name\n");
    return 1;
}

static int cmd_tty(int argc, char **argv)
{
    (void)argc;
    (void)argv;

    char *name = ttyname(STDIN_FILENO);
    if (!name) {
        puts("not a tty");
        return 1;
    }
    puts(name);
    return 0;
}

static int cmd_nproc(int argc, char **argv)
{
    (void)argc;
    (void)argv;

    long count = sysconf(_SC_NPROCESSORS_ONLN);
    if (count < 1)
        count = 1;
    printf("%ld\n", count);
    return 0;
}

static int cmd_sleep(int argc, char **argv)
{
    if (argc != 2) {
        fprintf(stderr, "usage: sleep SECONDS\n");
        return 2;
    }

    char *end = NULL;
    double seconds = strtod(argv[1], &end);
    if (end == argv[1] || seconds < 0.0) {
        fprintf(stderr, "sleep: invalid time interval '%s'\n", argv[1]);
        return 2;
    }

    struct timespec request;
    request.tv_sec = (time_t)seconds;
    request.tv_nsec = (long)((seconds - (double)request.tv_sec) * 1e9);

    while (nanosleep(&request, &request) != 0) {
        if (errno != EINTR) {
            perror("sleep");
            return 1;
        }
    }

    return 0;
}

static int cmd_yes(int argc, char **argv)
{
    const char *text = argc > 1 ? argv[1] : "y";

    for (;;) {
        if (puts(text) == EOF)
            return 1;
    }
}

static int cmd_ln(int argc, char **argv)
{
    int symbolic = 0, i = 1;

    if (i < argc && !strcmp(argv[i], "-s")) {
        symbolic = 1;
        ++i;
    }

    if (argc - i != 2) {
        fprintf(stderr, "usage: ln [-s] TARGET LINK\n");
        return 2;
    }

    int rc = symbolic ? symlink(argv[i], argv[i + 1]) : link(argv[i], argv[i + 1]);
    if (rc < 0) {
        perror("ln");
        return 1;
    }

    return 0;
}

static int cmd_unlink(int argc, char **argv)
{
    if (argc != 2) {
        fprintf(stderr, "usage: unlink FILE\n");
        return 2;
    }
    if (unlink(argv[1]) < 0) {
        perror("unlink");
        return 1;
    }
    return 0;
}

static int cmd_rmdir(int argc, char **argv)
{
    if (argc < 2) {
        fprintf(stderr, "usage: rmdir DIRECTORY...\n");
        return 2;
    }

    int rc = 0;
    for (int i = 1; i < argc; ++i) {
        if (rmdir(argv[i]) < 0) {
            perror(argv[i]);
            rc = 1;
        }
    }
    return rc;
}

static int cmd_realpath(int argc, char **argv)
{
    if (argc != 2) {
        fprintf(stderr, "usage: realpath PATH\n");
        return 2;
    }

    char *resolved = realpath(argv[1], NULL);
    if (!resolved) {
        perror("realpath");
        return 1;
    }
    puts(resolved);
    free(resolved);
    return 0;
}

static int cmd_readlink(int argc, char **argv)
{
    if (argc != 2) {
        fprintf(stderr, "usage: readlink PATH\n");
        return 2;
    }

    char buf[4096];
    ssize_t n = readlink(argv[1], buf, sizeof(buf) - 1);
    if (n < 0) {
        perror("readlink");
        return 1;
    }
    buf[n] = '\0';
    puts(buf);
    return 0;
}

static int cmd_mktemp(int argc, char **argv)
{
    int directory = 0, i = 1;

    if (i < argc && (!strcmp(argv[i], "-d") || !strcmp(argv[i], "--directory"))) {
        directory = 1;
        ++i;
    }

    const char *pattern = i < argc ? argv[i] : "tmp.XXXXXX";

    char *template = strdup(pattern);
    if (!template) {
        perror("mktemp");
        return 1;
    }

    size_t len = strlen(template);
    if (len < 6 || strcmp(template + len - 6, "XXXXXX")) {
        fprintf(stderr, "mktemp: template must end in XXXXXX\n");
        free(template);
        return 2;
    }

    if (directory) {
        if (!mkdtemp(template)) {
            perror("mktemp");
            free(template);
            return 1;
        }
    } else {
        int fd = mkstemp(template);
        if (fd < 0) {
            perror("mktemp");
            free(template);
            return 1;
        }
        close(fd);
    }

    puts(template);
    free(template);
    return 0;
}

static int cmd_stat(int argc, char **argv)
{
    if (argc != 2) {
        fprintf(stderr, "usage: stat FILE\n");
        return 2;
    }

    struct stat st;
    if (stat(argv[1], &st) < 0) {
        perror("stat");
        return 1;
    }

    printf("File: %s\n", argv[1]);
    printf("Size: %lld\n", (long long)st.st_size);
    printf("Mode: %04o\n", (unsigned)(st.st_mode & 07777));
    printf("Uid: %lu\n", (unsigned long)st.st_uid);
    printf("Gid: %lu\n", (unsigned long)st.st_gid);
    printf("Mtime: %lld\n", (long long)st.st_mtime);
    return 0;
}

static int cmd_sync(int argc, char **argv)
{
    (void)argc;
    (void)argv;
    sync();
    return 0;
}

static int cmd_uptime(int argc, char **argv)
{
    (void)argc;
    (void)argv;

    struct timespec now;
    if (clock_gettime(CLOCK_MONOTONIC, &now) != 0) {
        perror("uptime");
        return 1;
    }
    printf("up %lld seconds\n", (long long)now.tv_sec);
    return 0;
}

static int cmd_expr(int argc, char **argv)
{
    if (argc != 4) {
        fprintf(stderr, "usage: expr LEFT OP RIGHT\n");
        return 2;
    }

    char *end_left = NULL, *end_right = NULL;
    long left = strtol(argv[1], &end_left, 10);
    long right = strtol(argv[3], &end_right, 10);

    if (!end_left || *end_left || !end_right || *end_right) {
        fprintf(stderr, "expr: non-integer operand\n");
        return 2;
    }

    const char *op = argv[2];
    long result = 0;

    if (!strcmp(op, "+")) {
        result = left + right;
    } else if (!strcmp(op, "-")) {
        result = left - right;
    } else if (!strcmp(op, "*")) {
        result = left * right;
    } else if (!strcmp(op, "/")) {
        if (right == 0) {
            fprintf(stderr, "expr: division by zero\n");
            return 2;
        }
        result = left / right;
    } else if (!strcmp(op, "%")) {
        if (right == 0) {
            fprintf(stderr, "expr: division by zero\n");
            return 2;
        }
        result = left % right;
    } else {
        fprintf(stderr, "expr: unknown operator '%s'\n", op);
        return 2;
    }

    printf("%ld\n", result);
    return result ? 0 : 1;
}

static int cmd_chimera_native(void)
{
    puts("Chimera II native command runtime");
    puts("ABI: native");
    puts("Status: operational");
    return 0;
}


static int parse_long_arg(const char *text, long *value)
{
    char *end = NULL;
    errno = 0;
    long parsed = strtol(text, &end, 10);
    if (errno || !end || *end) return -1;
    *value = parsed;
    return 0;
}

static int cmd_which(int argc, char **argv)
{
    if (argc < 2) { fprintf(stderr, "usage: which COMMAND...\n"); return 2; }
    const char *path = getenv("PATH");
    if (!path) path = "/bin:/usr/bin";
    int rc = 0;
    for (int i = 1; i < argc; ++i) {
        int found = 0;
        const char *part = path;
        while (!found) {
            const char *end = strchr(part, ':');
            size_t dirlen = end ? (size_t)(end - part) : strlen(part);
            char candidate[PATH_MAX];
            const char *dir = part;
            if (dirlen == 0) { dir = "."; dirlen = 1; }
            int n = snprintf(candidate, sizeof(candidate), "%.*s/%s",
                             (int)dirlen, dir, argv[i]);
            if (n > 0 && (size_t)n < sizeof(candidate) &&
                access(candidate, X_OK) == 0) {
                puts(candidate);
                found = 1;
            }
            if (!end) break;
            part = end + 1;
        }
        if (!found) rc = 1;
    }
    return rc;
}

static int cmd_fold(int argc, char **argv)
{
    long width = 80;
    int i = 1;
    if (i + 1 < argc && !strcmp(argv[i], "-w")) {
        if (parse_long_arg(argv[i + 1], &width) != 0 || width < 1 || width > 1000000) {
            fprintf(stderr, "fold: invalid width\n");
            return 2;
        }
        i += 2;
    }
    int rc = 0;
    int files = i < argc ? argc - i : 1;
    for (int fidx = 0; fidx < files; ++fidx) {
        FILE *input = i < argc ? fopen(argv[i + fidx], "rb") : stdin;
        if (!input) { perror(argv[i + fidx]); rc = 1; continue; }
        long column = 0;
        int ch;
        while ((ch = fgetc(input)) != EOF) {
            if (ch == '\n') {
                if (putchar(ch) == EOF) rc = 1;
                column = 0;
                continue;
            }
            if (column >= width) {
                if (putchar('\n') == EOF) rc = 1;
                column = 0;
            }
            if (putchar(ch) == EOF) rc = 1;
            ++column;
        }
        if (ferror(input)) rc = 1;
        if (input != stdin) fclose(input);
    }
    return rc || ferror(stdout) ? 1 : 0;
}

static int cmd_cmp(int argc, char **argv)
{
    if (argc != 3) { fprintf(stderr, "usage: cmp FILE1 FILE2\n"); return 2; }
    FILE *left = fopen(argv[1], "rb");
    if (!left) { perror(argv[1]); return 2; }
    FILE *right = fopen(argv[2], "rb");
    if (!right) { perror(argv[2]); fclose(left); return 2; }
    unsigned long long offset = 1;
    int rc = 0;
    for (;;) {
        int a = fgetc(left), b = fgetc(right);
        if (a != b) {
            if (a == EOF || b == EOF)
                printf("cmp: files differ at byte %llu (EOF)\n", offset);
            else
                printf("cmp: files differ at byte %llu\n", offset);
            rc = 1;
            break;
        }
        if (a == EOF) break;
        ++offset;
    }
    if (ferror(left) || ferror(right)) rc = 2;
    fclose(left);
    fclose(right);
    return rc;
}

int main(int argc, char **argv)
{
    const char *cmd = progname(argv[0]);

    if (!strcmp(cmd, "chimera-cmd"))
        return cmd_chimera_native();

    if (!strcmp(cmd, "pwd"))
        return cmd_pwd();

    if (!strcmp(cmd, "echo"))
        return cmd_echo(argc, argv);

    if (!strcmp(cmd, "ls"))
        return cmd_ls(argc, argv);

    if (!strcmp(cmd, "cp"))
        return cmd_cp(argc, argv);

    if (!strcmp(cmd, "mv"))
        return cmd_mv(argc, argv);

    if (!strcmp(cmd, "touch"))
        return cmd_touch(argc, argv);

    if (!strcmp(cmd, "mkdir"))
        return cmd_mkdir(argc, argv);

    if (!strcmp(cmd, "rm"))
        return cmd_rm(argc, argv);

    if (!strcmp(cmd, "cat"))
        return cmd_cat(argc, argv);

    if (!strcmp(cmd, "clear"))
        return cmd_clear();

    if (!strcmp(cmd, "whoami"))
        return cmd_whoami();

    if (!strcmp(cmd, "hostname"))
        return cmd_hostname();

    if (!strcmp(cmd, "date"))
        return cmd_date();

    if (!strcmp(cmd, "true"))
        return cmd_true();

    if (!strcmp(cmd, "false"))
        return cmd_false();

    if (!strcmp(cmd, "basename"))
        return cmd_basename(argc, argv);

    if (!strcmp(cmd, "dirname"))
        return cmd_dirname(argc, argv);

    if (!strcmp(cmd, "head"))
        return cmd_head(argc, argv);

    if (!strcmp(cmd, "tail"))
        return cmd_tail(argc, argv);

    if (!strcmp(cmd, "wc"))
        return cmd_wc(argc, argv);

    if (!strcmp(cmd, "nl"))
        return cmd_nl(argc, argv);

    if (!strcmp(cmd, "sort"))
        return cmd_sort(argc, argv);

    if (!strcmp(cmd, "uniq"))
        return cmd_uniq(argc, argv);

    if (!strcmp(cmd, "tee"))
        return cmd_tee(argc, argv);

    if (!strcmp(cmd, "tr"))
        return cmd_tr(argc, argv);

    if (!strcmp(cmd, "cut"))
        return cmd_cut(argc, argv);

    if (!strcmp(cmd, "seq"))
        return cmd_seq(argc, argv);

    if (!strcmp(cmd, "printf"))
        return cmd_printf(argc, argv);

    if (!strcmp(cmd, "test") || !strcmp(cmd, "["))
        return cmd_test(argc, argv);

    if (!strcmp(cmd, "env"))
        return cmd_env(argc, argv);

    if (!strcmp(cmd, "printenv"))
        return cmd_printenv(argc, argv);

    if (!strcmp(cmd, "uname"))
        return cmd_uname(argc, argv);

    if (!strcmp(cmd, "arch"))
        return cmd_arch(argc, argv);

    if (!strcmp(cmd, "id"))
        return cmd_id(argc, argv);

    if (!strcmp(cmd, "logname"))
        return cmd_logname(argc, argv);

    if (!strcmp(cmd, "tty"))
        return cmd_tty(argc, argv);

    if (!strcmp(cmd, "nproc"))
        return cmd_nproc(argc, argv);

    if (!strcmp(cmd, "sleep"))
        return cmd_sleep(argc, argv);

    if (!strcmp(cmd, "yes"))
        return cmd_yes(argc, argv);

    if (!strcmp(cmd, "ln"))
        return cmd_ln(argc, argv);

    if (!strcmp(cmd, "unlink"))
        return cmd_unlink(argc, argv);

    if (!strcmp(cmd, "rmdir"))
        return cmd_rmdir(argc, argv);

    if (!strcmp(cmd, "realpath"))
        return cmd_realpath(argc, argv);

    if (!strcmp(cmd, "readlink"))
        return cmd_readlink(argc, argv);

    if (!strcmp(cmd, "mktemp"))
        return cmd_mktemp(argc, argv);

    if (!strcmp(cmd, "stat"))
        return cmd_stat(argc, argv);

    if (!strcmp(cmd, "sync"))
        return cmd_sync(argc, argv);

    if (!strcmp(cmd, "uptime"))
        return cmd_uptime(argc, argv);

    if (!strcmp(cmd, "expr"))
        return cmd_expr(argc, argv);

    if (!strcmp(cmd, "cmp"))
        return cmd_cmp(argc, argv);

    if (!strcmp(cmd, "fold"))
        return cmd_fold(argc, argv);

    if (!strcmp(cmd, "which"))
        return cmd_which(argc, argv);

    /* Route unknown command names through the shared runtime dispatcher.
       Preserve argv exactly and never parse command text through a shell. */
    if (getenv("CHIMERA_DISABLE_COMPAT") == NULL) {
        const char *mode = getenv("CHIMERA_COMMAND_MODE");
        if (mode == NULL || (strcmp(mode, "native") != 0 &&
                             strcmp(mode, "compat") != 0 &&
                             strcmp(mode, "auto") != 0))
            mode = "auto";

        char **run_argv = calloc((size_t)argc + 4, sizeof(*run_argv));
        if (run_argv == NULL) {
            fprintf(stderr, "chimera-cmd: out of memory while dispatching '%s'\n", cmd);
            return 1;
        }
        char self_path[PATH_MAX];
        ssize_t self_len = readlink("/proc/self/exe", self_path, sizeof(self_path) - 1);
        if (self_len > 0 && (size_t)self_len < sizeof(self_path)) {
            self_path[self_len] = '\0';
            (void)setenv("CHIMERA_SHIM_BINARY", self_path, 1);
        }
        run_argv[0] = (char *)"chimera-run";
        run_argv[1] = (char *)"--mode";
        run_argv[2] = (char *)mode;
        run_argv[3] = (char *)cmd;
        for (int i = 1; i < argc; ++i)
            run_argv[i + 3] = argv[i];
        run_argv[argc + 3] = NULL;
        execvp(run_argv[0], run_argv);
        int saved_errno = errno;
        free(run_argv);
        if (saved_errno != ENOENT) {
            errno = saved_errno;
            perror("chimera-cmd: chimera-run");
            return 126;
        }
    }

    fprintf(
        stderr,
        "chimera-cmd: native implementation unavailable for '%s'\n",
        cmd
    );
    return 127;
}
