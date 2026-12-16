#pragma once
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif

#define KORONOS_PTY_ABI 2u
#define KORONOS_PTY_MAX_PAIRS 16u
#define KORONOS_PTY_BUFFER_CAPACITY 4096u

#define KORONOS_TTY_ICANON 0x01u
#define KORONOS_TTY_ECHO   0x02u
#define KORONOS_TTY_ISIG   0x04u
#define KORONOS_TTY_SIGINT 2u

typedef struct koronos_pty_termios {
    uint32_t flags;
    uint8_t erase_char;
    uint8_t kill_char;
    uint8_t eof_char;
    uint8_t intr_char;
    uint8_t eol_char;
} koronos_pty_termios;

typedef struct koronos_pty_winsize {
    uint16_t rows;
    uint16_t columns;
    uint16_t pixel_width;
    uint16_t pixel_height;
} koronos_pty_winsize;

/* PTY operations are nonblocking. Raw byte-stream mode is the default.
 * ICANON buffers master input until EOL; ECHO sends local echo to the master.
 * ISIG exposes SIGINT through koronos_pty_take_signal(), but no process signal
 * is delivered yet. Scheduler-integrated blocking reads/poll remain future work. */
int koronos_pty_init(void);
int koronos_pty_create(uint32_t owner_pid, uint32_t *master_handle,
                       uint32_t *slave_handle);
int koronos_pty_set_owner(uint32_t handle, uint32_t caller_pid,
                          uint32_t new_owner_pid);
int64_t koronos_pty_read(uint32_t handle, uint32_t caller_pid,
                         void *buffer, uint64_t length);
int64_t koronos_pty_write(uint32_t handle, uint32_t caller_pid,
                          const void *buffer, uint64_t length);
int koronos_pty_close(uint32_t handle, uint32_t caller_pid);
int koronos_pty_set_winsize(uint32_t master_handle, uint32_t caller_pid,
                            const koronos_pty_winsize *size);
int koronos_pty_set_termios(uint32_t master_handle, uint32_t caller_pid,
                            const koronos_pty_termios *termios);
int koronos_pty_get_termios(uint32_t handle, uint32_t caller_pid,
                            koronos_pty_termios *termios);
/* Returns 0 when no event is pending, or a KORONOS_TTY_* signal number. */
int koronos_pty_take_signal(uint32_t master_handle, uint32_t caller_pid);
int koronos_pty_get_winsize(uint32_t handle, uint32_t caller_pid,
                            koronos_pty_winsize *size);
uint32_t koronos_pty_readable(uint32_t handle, uint32_t caller_pid);
uint32_t koronos_pty_writable(uint32_t handle, uint32_t caller_pid);

#ifdef __cplusplus
}
#endif
