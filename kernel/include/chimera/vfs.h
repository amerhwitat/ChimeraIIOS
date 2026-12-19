#pragma once
#include "chimera/initramfs_fs.h"
#ifdef __cplusplus
extern "C" {
#endif
#define KORONOS_VFS_ABI 1u
typedef koronos_initramfs_stat koronos_vfs_stat;
typedef koronos_initramfs_dirent koronos_vfs_dirent;
int koronos_vfs_mount_initramfs(const void *archive,uint64_t size);
int koronos_vfs_lookup(const char *path,uint32_t *node_id);
int koronos_vfs_stat_node(uint32_t node_id,koronos_vfs_stat *out);
int koronos_vfs_read(uint32_t node_id,uint64_t offset,void *buffer,uint64_t length,uint64_t *bytes_read);
int koronos_vfs_readdir(uint32_t directory_id,uint32_t index,koronos_vfs_dirent *out);
void koronos_vfs_unmount(void);
#ifdef __cplusplus
}
#endif
