# VoiceConnect desktop integration

This integration launches the maintained Electron/WebRTC client from
[amerhwitat/test](https://github.com/amerhwitat/test/tree/main/voiceconnect-p2p).
It does not substitute a mock call panel or claim that the hosted LinuxKoronos
process adapter is a bare-metal OS.

## Runtime requirements

- Linux desktop session with a working audio/video stack.
- Git, npm, and Node.js 24 or newer.
- Network access on first launch to fetch the pinned source and npm dependencies.
- Camera and microphone permission granted by the user when requested.

The launcher pins upstream commit `c323bdfc8081fd608ea09d8d92707699310c9545`, performs a sparse checkout of
`voiceconnect-p2p`, installs the lockfile dependencies, and starts Electron.
The user data and peer records remain in Electron's per-user application data.
The first launch may take several minutes while Electron is downloaded.

## Install into a staged root filesystem

```sh
DESTDIR=/path/to/rootfs tools/voiceconnect/install-desktop-integration.sh
```

The desktop entry invokes `/usr/local/bin/voiceconnect-p2p`. The GUI shell's
VoiceConnect panel opens the `voiceconnect-p2p://open` protocol handler; the
desktop entry is the native launch path.

This is an optional network-fetched application, not a claim that its runtime
dependencies are embedded in the ISO. For offline installations, pre-stage a
verified platform package and its dependency closure.
