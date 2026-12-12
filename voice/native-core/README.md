# Vendored VoiceConnect shared C++ core

Pinned upstream source branch: `feat/mobile-apk-ipa-rebuild-20261213`
Upstream source: https://github.com/amerhwitat/VoiceConnect-P2P
Integration snapshot commit: `f89e25dc655679f0d46b05a6d2ea834738abd096`

This snapshot contains the common JSON, discovery-cache, peer trust lifecycle and group-room moderation policy modules. It can be built independently with CMake 3.20+ and C++17.

Build:
```sh
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build --parallel
```

This is a source-level vendored core integration. It does not by itself connect an OS shell, native Koronos kernel, service manager, or communication transport to the library. The host application must wire the API into its authenticated signaling and media stack. The peer fingerprint field is not a cryptographic signature verification implementation.
