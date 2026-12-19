# W2K shell architecture port notes

**Status: architecture analysis and integration contract; not a claim of a completed native shell port.**

## 1. What the supplied file contains

The uploaded `W2K-ASM.txt` is approximately 27.8 MB (about 921,000 lines). It is a heterogeneous source/text collection, not a single buildable assembly project. It includes architecture-specific assembly such as Alpha and PowerPC support, Windows-era x86/driver snippets (including VFLAT.ASM), shell architecture notes, API/interface descriptions, debugging material, keyboard tables, and other documentation.

The file is useful as a behavioral and architectural reference. It is not a coherent source tree with a common build system, dependency set, license manifest, or target ABI. Individual fragments cannot safely be concatenated and compiled as one module. In particular, legacy Alpha/PPC/16-bit code and direct VxD/VFlat framebuffer access are not portable to the current x86-64/ARM64 Koronos targets.

**Implementation rule:** reimplement the described behavior against Koronos-owned interfaces. Do not copy or link proprietary Windows shell, driver, or SDK implementation code. Retain attribution and licensing review for any separately imported third-party component.

## 2. Useful architectural patterns extracted

### Shell browser and namespace/view separation

The reference describes a shell browser that owns navigation chrome (menus, toolbar, status, optional tree pane), while namespace providers describe objects and a view renders the current provider. Its important design principle is separation of:
- namespace enumeration and identity;
- view creation/rendering;
- navigation history and selection;
- command routing and status reporting.

**Koronos mapping:** define a stable `NamespaceProvider` interface and a separate `ShellView` interface. Providers expose opaque item IDs, parent/child enumeration, metadata, capabilities, and asynchronous change streams. Views render list/grid/tree/search results without owning filesystem policy. The same browser frame can host local files, removable media, network shares, settings, and application catalogs.

### Drag/drop and taskbar behavior

The reference describes drag sources/targets, data formats, drag thresholds, hover activation of taskbar windows, Start-target shortcut creation, auto-scroll and context-menu behavior.

**Koronos mapping:** use a typed `TransferOffer` with advertised MIME-like formats and explicit Copy/Move/Link actions. Require a drag threshold; show the permitted action; use hover dwell before activating a target window; auto-scroll a scrollable view near its edge; and create a shortcut only after an explicit drop on a launcher/desktop target. File operations must be atomic where possible and report partial failure. Never infer destructive Move from an ambiguous drop.

### Change notifications

The reference explains that changes must be delivered to all views of affected namespace objects, and notes the importance of process boundaries and shared-state safety.

**Koronos mapping:** use a brokered event service with per-session subscriptions, bounded queues, sequence numbers, coalescing for repeated updates, and rescan-on-overflow. Never use process-global mutable pointers or trust a client-supplied object address. Notifications are hints; the provider remains authoritative.

### Search pane and query providers

The reference describes a reusable search pane and a query object model with parameters, data sources and result views.

**Koronos mapping:** define a provider-neutral query schema (query text, filters, sort, paging, cancellation token) and return stable item IDs plus typed metadata. Search providers run out-of-process or behind a capability boundary. The UI can reuse the same result view for local files, settings, apps, and remote sources.

### Display and VFLAT.ASM

The file's VFLAT.ASM section lists historical VGA/SVGA modes, including 800x600, and discusses direct video-memory access under a Windows VxD model. This is a useful historical mode inventory, not a driver to port.

**Koronos mapping:** request 800x600 as a compatibility/fallback display mode through the current firmware/framebuffer/graphics backend. Query actual supported modes and pixel formats; use a mapped framebuffer or GPU API owned by the active display backend. Enforce foreground-session ownership and never let a background process write the scanout buffer directly.

## 3. Shared interface contract

Keep the common shell contract independent of any one operating system:

| Interface | Responsibility | Required properties |
|---|---|---|
| `NamespaceProvider` | Enumerate and resolve objects | Stable IDs, capabilities, paging, cancellation |
| `ShellView` | Render provider results | List/grid/tree/search, selection, accessibility |
| `CommandRouter` | Execute shell verbs | Capability checks, typed arguments, result status |
| `TransferBroker` | Drag/drop and clipboard | Advertised formats, explicit Copy/Move/Link, safe fallback |
| `ChangeBroker` | Publish object changes | Session isolation, bounded queues, rescan on overflow |
| `QueryProvider` | Search and filtering | Typed filters, paging, cancellation, provider isolation |
| `WindowService` | Focus, z-order, activation | Session-scoped window IDs; no stale handles |
| `DisplayBackend` | Modes and presentation | Mode discovery, 800x600 fallback, format/stride validation |

All cross-process messages must be versioned, bounded, validated, and independent of pointer-sized ABI assumptions. No COM, registry, VxD, or Windows binary compatibility is implied by these interfaces.

## 4. Repository integration notes

ChimeraIIOS: use the existing Aurora event schema and surface contract as the native event/presentation boundary. Keep the platform adapters (GTK/Qt/Win32/AppKit) separate from the common namespace and transfer services.


## 5. Existing visual assets discovered

The repository artwork already includes Aurora and Marine SVG wallpapers and a sliced desktop icon collection. The Octavian icon manifest records two 1536x1024 source sheets and generated 120x120 PNG tiles, with per-file hashes. These are repository assets, not images found in the user's ChatGPT Library. The wallpaper catalog currently distinguishes remote prototype entries from bundled SVG artwork; production ISO packaging must include local assets and verify hashes.

Use the existing assets rather than generating replacement artwork in this pass. Preserve source-sheet attribution/provenance and validate every referenced icon path at build time.

## 6. Implementation and acceptance sequence

1. Land this interface contract and add unit tests for message validation and stable item IDs.
2. Implement a read-only filesystem namespace provider first; add settings and app providers only after provider isolation is tested.
3. Implement list/grid views with paging, keyboard focus, large/small icon sizes, and vertical/horizontal overflow.
4. Add safe drag/drop with explicit Copy/Move/Link, hover activation, auto-scroll, and persistent shortcut placement.
5. Add a session-scoped change broker and search provider API.
6. Connect the shell to the real compositor/session manager. A browser screenshot is not native evidence.
7. Test on each OS target: 800x600 fallback, actual framebuffer format/stride, input/focus, overflow, click semantics, drag/drop, process isolation, RTL/BiDi, reboot persistence, and recovery fallback.
8. Build and boot the exact ISO commit in BIOS and UEFI Live/Recovery/Installer paths before publishing a release.

Do not mark a feature complete because it appears in a profile/catalog or browser preview. Record implementation commit, test command, result, target hardware/emulator, and evidence artifact for each acceptance item.
