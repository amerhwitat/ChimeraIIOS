#include <cassert>
#include <cstdint>
#include "chimera/compat.h"
#include "chimera/syscall.h"

int main() {
    chimera_syscall_identity id{};

    // Linux x86-64 syscall ABI used by the native Koronos init payloads.
    assert(chimera_compat_recognize_syscall(
        CHM_ENTRY_X86_SYSCALL, 64u, 39u, &id) == 0);
    assert(id.os == CHM_OS_LINUX);
    assert(id.canonical == CHM_SYS_GETPID);

    assert(chimera_compat_recognize_syscall(
        CHM_ENTRY_X86_SYSCALL, 64u, 1u, &id) == 0);
    assert(id.canonical == CHM_SYS_WRITE);

    assert(chimera_compat_recognize_syscall(
        CHM_ENTRY_X86_SYSCALL, 64u, 2u, &id) == 0);
    assert(id.canonical == CHM_SYS_OPEN);
    assert(chimera_compat_recognize_syscall(
        CHM_ENTRY_X86_SYSCALL, 64u, 3u, &id) == 0);
    assert(id.canonical == CHM_SYS_CLOSE);
    assert(chimera_compat_recognize_syscall(
        CHM_ENTRY_X86_SYSCALL, 64u, 8u, &id) == 0);
    assert(id.canonical == CHM_SYS_SEEK);
    assert(chimera_compat_recognize_syscall(
        CHM_ENTRY_X86_SYSCALL, 64u, 257u, &id) == 0);
    assert(id.canonical == CHM_SYS_OPEN);
    assert(CHM_SYS_GETPID == 2 && CHM_SYS_READ == 8 && CHM_SYS_WRITE == 9);
    assert(CHM_SYS_OPEN == 17 && CHM_SYS_CLOSE == 18 && CHM_SYS_SEEK == 19);

    // Linux i386 INT 0x80 uses the legacy open/close/lseek numbers.
    assert(chimera_compat_recognize_syscall(
        CHM_ENTRY_X86_INT80, 32u, 5u, &id) == 0);
    assert(id.canonical == CHM_SYS_OPEN);
    assert(chimera_compat_recognize_syscall(
        CHM_ENTRY_X86_INT80, 32u, 6u, &id) == 0);
    assert(id.canonical == CHM_SYS_CLOSE);
    assert(chimera_compat_recognize_syscall(
        CHM_ENTRY_X86_INT80, 32u, 19u, &id) == 0);
    assert(id.canonical == CHM_SYS_SEEK);

    assert(chimera_compat_recognize_syscall(
        CHM_ENTRY_X86_SYSCALL, 64u, 24u, &id) == 0);
    assert(id.canonical == CHM_SYS_YIELD);

    assert(chimera_compat_recognize_syscall(
        CHM_ENTRY_X86_SYSCALL, 64u, 60u, &id) == 0);
    assert(id.canonical == CHM_SYS_EXIT);

    assert(chimera_compat_recognize_syscall(
        CHM_ENTRY_X86_SYSCALL, 64u, 231u, &id) == 0);
    assert(id.canonical == CHM_SYS_EXIT_GROUP);

    // Process creation, exec and mount are intentionally not mapped until
    // their native process/VFS implementations exist.
    assert(chimera_compat_recognize_syscall(
        CHM_ENTRY_X86_SYSCALL, 64u, 57u, &id) == 0);
    assert(id.canonical == 0xFFFFFFFFu);
    assert(chimera_compat_recognize_syscall(
        CHM_ENTRY_X86_SYSCALL, 64u, 59u, &id) == 0);
    assert(id.canonical == 0xFFFFFFFFu);
    assert(chimera_compat_recognize_syscall(
        CHM_ENTRY_X86_SYSCALL, 64u, 165u, &id) == 0);
    assert(id.canonical == 0xFFFFFFFFu);

    return 0;
}
