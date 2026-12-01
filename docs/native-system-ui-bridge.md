# Native desktop system UI bridge

This is a versioned contract for native Koronos/Aurora integration. The browser shell does not have permission to inspect or signal OS processes, change display modes, load kernel drivers, or persist files in protected OS paths. A UI without this bridge must show an unavailable state, never synthetic process/device results.

Expose a capability-checked object as `window.ChimeraNative.system` only inside the trusted local desktop shell. Each method returns a Promise and must authenticate the requesting session.

## Required methods

- `listProcesses({sort, includeCompatibility})` → `{provider, timestamp, processes:[{pid,ppid,name,state,cpu_percent,memory_percent,mode,executable,uid,can_signal}]}`
- `launchTerminalCommand({command,requireInstalled:true})` → permit only allowlisted monitor commands such as `top` and `htop` after executable detection; never pass arbitrary shell text.
- `launchBrowser({browserId,requireInstalled:true,verifyExecutable:true})` → resolve only IDs in `desktop/browsers/registry.json`, verify installed package ownership and executable path, launch in a per-user sandbox, and return a structured error when unavailable. Do not invoke a shell or accept arbitrary command strings.
- `processAction({pid,action,requirePrivilege:true})` where action is status, stop, continue, restart or kill. Restart must be rejected for processes without a registered service manager unit.
- `signalProcessTree({pid,signal:"TERM"|"KILL",requirePrivilege:true})` → enumerate descendants from a stable process snapshot, revalidate PID/start-time identity before signalling, send TERM first, wait bounded grace, then require a second explicit confirmation for KILL.
- `systemMetrics()` → CPU topology/usage, memory/swap, load, storage, network, temperatures, uptime, service health and boot mode, each with source and timestamp.
- `selectExecutionProfile({profile,requireRebootIfKernelChange:true})` → report actual CPU/kernel/runtime capability. Never change live physical CPU word size.
- `selectVectorProfile({profile,verifyCpuFeatures:true})` → validate SSE/AVX/AVX-512 or scalable SVE/RVV support, OSXSAVE/XCR0/context-save requirements and kernel state management; vector width is not CPU word size.
- `listDisplayModes()` and `setDisplayMode({modeId})` → use compositor/DRM/KMS validation, retain known-good mode and rollback on failed modeset.
- `listWallpapers()`, `importWallpaper({name,mimeType,size,file})`, `setWallpaper({id,output,workspace,fit})` → validate/decode in sandbox, preserve original, record license/source metadata.
- `listInstalledTerminals()`, `listInstalledShells()`, `setDefaultTerminal({id})`, `setDefaultShell({id})` → detect installed binaries and validate launch environment before switching.
- `importWallpaper` must stage files, enforce size/type quotas, and never execute image content.

## Security requirements

- UI cannot signal PID 1, kernel threads, protected system services or another user's process without explicit policy.
- Process identity must include PID plus process start-time/token to avoid PID-reuse races.
- Process-tree actions require a confirmation dialog listing affected processes.
- Service restart/stop must go through the service manager; do not emulate restart by killing an arbitrary PID.
- Compatibility mode is a process property (ABI/emulator/container), not inferred from its name.
- Display mode changes require a timed rollback confirmation.
- Driver install requires signature, licence and exact kernel-ABI compatibility validation, staged installation, and rollback.
- All mutations require an auditable actor, action, target, result and timestamp.
- No browser-only fallback may claim native system state.
