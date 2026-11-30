#pragma once
#include <stdint.h>
#include "pty.h"

#ifdef __cplusplus
extern "C" {
#endif

#define CHIMERA_PROCESS_FD_ABI 1u
#define CHIMERA_PROCESS_FD_MAX 32u
#define CHIMERA_PROCESS_FD_FIRST_PTY 16u
#define CHIMERA_PROCESS_PTY_MAX 16u

int chimera_process_fd_init(void);
int chimera_process_pty_open_master(uint32_t pid, uint32_t *fd, uint32_t *pty_number);
int chimera_process_pty_open_slave(uint32_t pid, uint32_t pty_number, uint32_t *fd);
int chimera_process_fd_get_pty(uint32_t pid, uint32_t fd, uint32_t *handle);
int64_t chimera_process_fd_read(uint32_t pid, uint32_t fd, void *buffer, uint64_t length);
int64_t chimera_process_fd_write(uint32_t pid, uint32_t fd, const void *buffer, uint64_t length);
int chimera_process_fd_close(uint32_t pid, uint32_t fd);
int chimera_process_fd_close_all(uint32_t pid);
int chimera_process_fd_pty_number(uint32_t pid, uint32_t fd, uint32_t *pty_number);
int chimera_process_fd_pty_unlock(uint32_t pid, uint32_t fd, uint32_t locked);
int chimera_process_fd_get_winsize(uint32_t pid, uint32_t fd, koronos_pty_winsize *size);
int chimera_process_fd_set_winsize(uint32_t pid, uint32_t fd, const koronos_pty_winsize *size);
int chimera_process_fd_get_termios(uint32_t pid, uint32_t fd, koronos_pty_termios *termios);
int chimera_process_fd_set_termios(uint32_t pid, uint32_t fd, const koronos_pty_termios *termios);

#ifdef __cplusplus
}
#endif
