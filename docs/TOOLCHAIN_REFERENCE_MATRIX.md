# Compiler and language runtime reference matrix

Linux packaging and runtimes are implementation references, not proof that these runtimes already execute natively on Koronos.

| Language | Reference compiler/runtime | Linux reference packages | Koronos implementation target |
|---|---|---|---|
| C | GCC, Clang/LLVM | gcc, clang, binutils, make, cmake, ninja | Cross compiler, target sysroot, ELF ABI, crt0, linker scripts, libc and syscall bindings |
| C++ | G++, Clang++ | g++, clang, lld, libstdc++, libc++ | C++ ABI, exceptions/unwinding, RTTI, allocator, threads and standard library |
| Java | OpenJDK javac, HotSpot | OpenJDK JDK/runtime | Hosted JVM first; native target needs VM, GC, threading and JIT/AOT port |
| Perl | Perl 5 | perl, cpanminus | Interpreter, POSIX, process/filesystem/socket bindings and CPAN policy |
| Python | CPython | python3, venv, pip, setuptools | Interpreter, threads, mmap, signals, sockets, TLS and extension ABI |
| .NET | .NET SDK/CoreCLR, Mono | dotnet SDK/runtime, Mono where needed | Hosted runtime first; GC, JIT, threading, signals, sockets and native interop |

## Build layers
1. Host-native compiler packages with pinned versions.
2. Cross-toolchain targeting an explicit Koronos ELF ABI and target triple.
3. Target sysroot, headers, linker and startup objects.
4. Runtime and standard-library port with package manifests.
5. Reproducible builds, SBOM, license and dependency audit.
6. Compile/link smoke tests and execution tests on the claimed runtime.

Host compilation or execution is not native Koronos support. Report each runtime as hosted, compatibility, experimental-native, or native-verified.

## Upstream references
- GCC: https://gcc.gnu.org/
- LLVM/Clang: https://clang.llvm.org/
- OpenJDK: https://openjdk.org/
- Perl: https://www.perl.org/
- CPython: https://www.python.org/
- .NET: https://dotnet.microsoft.com/
- Mono: https://www.mono-project.com/
