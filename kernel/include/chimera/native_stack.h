#pragma once
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif

/* Native virtio-blk sector-persistence and supervisor-model test APIs.
 *
 * The block backend performs real virtqueue sector I/O. The superblock check
 * is a tiny test format, not a VFS. Child/reap accounting is synchronous test
 * data, not a scheduled process or production PID 1. Return 1 means skipped. */
int koronos_native_stack_selftest(void);
int koronos_install_recovery_selftest(void);
int koronos_native_block_init(void);
int koronos_native_block_read(uint32_t sector, uint8_t *buffer);
int koronos_native_block_write(uint32_t sector, const uint8_t *buffer);
void koronos_native_machine_reset(void);
uint32_t koronos_native_stack_block_sectors(void);
uint32_t koronos_native_stack_mounted(void);
uint32_t koronos_native_stack_reaped_pid(void);
uint32_t koronos_native_stack_reaped_status(void);
uint32_t koronos_native_stack_zombies_after_reap(void);

#ifdef __cplusplus
}
#endif
