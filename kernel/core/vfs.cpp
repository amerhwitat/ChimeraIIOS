#include "chimera/vfs.h"
extern "C" int koronos_vfs_mount_initramfs(const void *archive,uint64_t size){return koronos_initramfs_mount(archive,size);}
extern "C" int koronos_vfs_lookup(const char *path,uint32_t *id){return koronos_initramfs_lookup(path,id);}
extern "C" int koronos_vfs_stat_node(uint32_t id,koronos_vfs_stat *out){return koronos_initramfs_stat_node(id,out);}
extern "C" int koronos_vfs_read(uint32_t id,uint64_t offset,void *buffer,uint64_t length,uint64_t *read_count){return koronos_initramfs_read(id,offset,buffer,length,read_count);}
extern "C" int koronos_vfs_readdir(uint32_t id,uint32_t index,koronos_vfs_dirent *out){return koronos_initramfs_readdir(id,index,out);}
extern "C" void koronos_vfs_unmount(void){koronos_initramfs_unmount();}
