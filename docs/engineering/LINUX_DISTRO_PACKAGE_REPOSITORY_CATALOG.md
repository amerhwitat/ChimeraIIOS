# Linux distribution and package-repository catalogue for ChimeraIIOS

Purpose: identify the running Linux distribution, installed package managers, configured repositories, package formats and repository metadata so ChimeraIIOS can route application/driver requests to the correct native provider.

Scope: this is a catalogue of major distribution families and repository ecosystems, not an assertion that every derivative, mirror, private repository or package has been enumerated. The target machine's configured repository files are authoritative. Discovery is read-only; it must never refresh, install, upgrade, remove packages or enroll keys without explicit approval.

## 1. Distribution families

| Family / distributions (examples) | Native package manager(s) | Package model | Repository metadata and configuration |
|---|---|---|---|
| Debian, Ubuntu, Mint, Pop!_OS, elementary, Zorin, Kali, Raspberry Pi OS, Devuan, MX, Deepin | APT + dpkg | .deb | InRelease or Release + Release.gpg; Packages and Sources indices; /etc/apt/sources.list, /etc/apt/sources.list.d/*.list and *.sources |
| Fedora, RHEL, CentOS Stream, Rocky, AlmaLinux, Oracle Linux, Amazon Linux | DNF (older yum) + RPM | .rpm | RPM-MD repodata/repomd.xml, primary/filelists/other, comps, modules; /etc/yum.repos.d/*.repo |
| openSUSE Leap/Tumbleweed, SUSE Linux Enterprise | Zypper/libzypp + RPM | .rpm | RPM-MD repodata/repomd.xml; /etc/zypp/repos.d/*.repo |
| Arch, EndeavourOS, Manjaro, Garuda, Artix | pacman/libalpm | .pkg.tar.zst | signed sync databases (.db, optional .files); /etc/pacman.conf, /etc/pacman.d/mirrorlist |
| Alpine, postmarketOS | apk-tools | .apk | APKINDEX.tar.gz; /etc/apk/repositories and /etc/apk/keys |
| Gentoo, Calculate | Portage/emerge | ebuild recipes, source/distfiles and optional binary packages | repository trees, profiles/repo_name, metadata, Manifest; /etc/portage/repos.conf |
| Void Linux | XBPS | .xbps | signed repository index; /etc/xbps.d/*.conf, /usr/share/xbps.d/*.conf |
| Solus | eopkg | .eopkg | eopkg repository index; /etc/eopkg and /var/lib/eopkg |
| Slackware, Salix, Slackel | pkgtools, slackpkg, sbopkg | .tgz/.txz and SlackBuild recipes | PACKAGES.TXT, CHECKSUMS.md5, FILELIST.TXT; /etc/slackpkg |
| NixOS and Nix on Linux | Nix | derivations, store paths/NAR | channels and flakes; /etc/nix/nix.conf and user channels |
| GNU Guix System / Guix on Linux | Guix | functional derivations/store objects | signed channels and substitutes; /etc/guix and user channels |
| Mageia | urpmi + RPM | .rpm | media_info metadata; /etc/urpmi/urpmi.cfg |
| PCLinuxOS | APT-RPM + RPM | .rpm (not Debian .deb) | RPM repository metadata; apt-rpm sources |
| OpenWrt | opkg (older) or apk (newer) | .ipk or .apk | Packages index or APKINDEX; /etc/opkg/*.conf or /etc/apk/repositories |
| Clear Linux (legacy; upstream discontinued) | swupd | bundle-based | versioned manifests/update server; /usr/share/defaults/swupd and /etc/swupd |
| Fedora Atomic / rpm-ostree systems | rpm-ostree + OSTree; DNF may exist in toolbox | image/deployment plus layered RPMs | OSTree refs/commits and RPM-MD source repos |
| Puppy derivatives | Puppy Package Manager (varies) | varies by derivative | derivative-specific database; identify underlying package format, do not infer from Puppy name |
| SliTaz | tazpkg | .tazpkg | packages.list and mirror metadata; /var/lib/tazpkg |
| Source Mage | Sorcery | source recipes/spells | grimoire trees; /etc/sorcery |
| Bedrock Linux | managers from each installed stratum | inherited | enumerate each stratum; not one repository ecosystem |

Derivatives share upstream packaging technologies but not necessarily release names, repository URLs, signing keys, architectures or policies. Parse ID, ID_LIKE, VERSION_ID and VERSION_CODENAME from /etc/os-release; never decide solely from a family guess.

## 2. Cross-distribution application delivery

| System | Role and trust model | ChimeraIIOS policy |
|---|---|---|
| Flatpak | Desktop apps, configured remotes, OSTree refs/commits | Optional app provider; verify remote URL, key, architecture, runtime and permissions |
| Snap | Application packages, Store assertions/channels | Optional where snapd is installed and supported |
| AppImage | Portable image; publisher download and variable signature/update metadata | Standalone artifact, require publisher provenance and hash/signature |
| Homebrew on Linux | Developer/CLI packages from formulae and taps | Optional user-space provider, not driver authority |
| Conda/Mamba | Language/scientific environments and channel repodata | Environment packages only; never kernel drivers |
| Cargo, npm/pnpm, pip, RubyGems, Maven, NuGet | Language-specific registries | Do not classify as system package/driver repositories |

Universal application formats are not interchangeable with native OS packages. Kernel modules, firmware, boot libraries, system services and hardware drivers must come from a compatible native repository or a separately verified ChimeraIIOS build.

## 3. Repository discovery and normalized records

1. Read os-release and machine architecture.
2. Enumerate installed manager executables independently of distro identity; containers, toolboxes and Bedrock strata can expose multiple managers.
3. Read known repository configuration paths. Preserve enabled state, URLs, suite/channel, components, architecture filters, GPG key references and priorities. Never execute shell fragments from repository files.
4. Ask each native manager in read-only mode for configured/enabled repositories and search results. Prefer its own library/CLI and dependency solver.
5. Record repository ID, origin, URL, suite/channel, architecture, signing-key fingerprint, metadata timestamp/digest and trust status.
6. Resolve packages against exact distribution release, architecture, libc/userspace ABI and kernel ABI. A matching package name is not enough.
7. For drivers, require kernel release/ABI match, module signing policy, firmware provenance and hardware PCI/USB modalias match.
8. Keep refresh, install, upgrade, removal and key enrollment as explicit approval-gated operations.

Normalized package record fields: provider_id, distro_id, release, architecture, name, version, epoch, release_tag, description, license, origin, repository_id, download_uri, checksum, signature_status, dependencies, provides, conflicts, kernel_abi, firmware and driver_modaliases.

## 4. ChimeraIIOS provider architecture

Use a provider registry, not a universal installer. Each adapter should expose identify(), list_repositories(), search(), show(), resolve() and verify_candidate(). Mutation methods must return a transaction plan and require explicit approval.

Native adapters to implement: APT/dpkg, DNF/RPM, Zypper/libzypp, pacman/libalpm, APK, Portage, XBPS, eopkg, Slackware pkgtools, Nix, Guix, urpmi, opkg and legacy swupd. Universal adapters: Flatpak, Snap and AppImage, kept separate from system providers.

Policy order: compatible native provider first; universal application provider second; source-build fallback last. Never silently mix foreign distribution repositories. Do not auto-install drivers or modify kernel/boot packages.

## 5. Official upstream catalogue entry points

These are project/package search entry points, not hard-coded mirror URLs. Configured repository files on the target remain authoritative.

- Debian: https://www.debian.org/distrib/packages ; repository format: https://wiki.debian.org/DebianRepository/Format
- Ubuntu: https://packages.ubuntu.com/
- Fedora: https://packages.fedoraproject.org/
- RHEL: https://access.redhat.com/downloads/content/rhel
- CentOS Stream: https://www.centos.org/centos-stream/
- Rocky Linux: https://rockylinux.org/
- AlmaLinux: https://almalinux.org/
- openSUSE: https://software.opensuse.org/ ; docs: https://doc.opensuse.org/
- Arch: https://archlinux.org/packages/ ; pacman comparison: https://wiki.archlinux.org/title/Pacman/Rosetta
- Manjaro: https://packages.manjaro.org/
- Alpine: https://pkgs.alpinelinux.org/ ; docs: https://wiki.alpinelinux.org/wiki/Repositories
- Gentoo: https://packages.gentoo.org/ ; repository docs: https://wiki.gentoo.org/wiki/Repository
- Void: https://voidlinux.org/packages/ ; docs: https://docs.voidlinux.org/xbps/repositories/
- Solus: https://getsol.us/articles/package-management/
- Slackware: https://www.slackware.com/ ; docs: https://docs.slackware.com/
- NixOS/nixpkgs: https://search.nixos.org/packages ; https://github.com/NixOS/nixpkgs
- GNU Guix: https://packages.guix.gnu.org/ ; https://guix.gnu.org/manual/
- Mageia: https://www.mageia.org/
- OpenWrt: https://openwrt.org/packages/start
- Flatpak/Flathub: https://flatpak.org/ ; https://flathub.org/
- Snap: https://snapcraft.io/store
- AppImage: https://appimage.org/

## 6. Security and compatibility acceptance

- Reject unverifiable repository metadata; require SHA-256 or stronger package hashes and native signature validation.
- Prevent downgrade/replay using signed metadata freshness and repository policy; report expired metadata.
- Treat repository metadata, package scripts, recipes and descriptions as untrusted data; never execute them during catalogue/search.
- Show signing-key fingerprints and provenance; require explicit trust enrollment.
- Sandbox package inspection and source builds. Do not run maintainer scripts during discovery.
- Verify architecture, glibc/musl, userspace ABI, kernel ABI, Secure Boot/module-signing constraints and firmware compatibility.
- Record SBOM/provenance and immutable hashes for downloaded or built artifacts.
- Maintain allow/deny policy and an audit log for every transaction.

## 7. Implementation status

This document is a catalogue and architecture contract, not evidence that every adapter, repository index, dependency solver, installation, rollback or driver installation exists. The companion tools/package-providers/probe-linux-package-providers.py performs local read-only identification of OS identity, installed managers and known repository configuration paths. It does not refresh repositories or install packages.

## References

- Debian repository layout, signed Release metadata, Packages and Sources: https://wiki.debian.org/DebianRepository/Format
- DNF repository configuration and metalink/mirrorlist/baseurl: https://dnf.readthedocs.io/en/latest/api_repos.html
- Arch pacman command comparison: https://wiki.archlinux.org/title/Pacman/Rosetta
- NixOS channels and flake branches: https://wiki.nixos.org/wiki/Channel_branches
- Package manager inventory: https://wiki.debian.org/PackageManagers


## 8. Additional distribution coverage and special operating models

The following projects broaden family coverage. These names are discovery hints, not proof that a particular release is maintained or that its repositories are enabled. Always trust the target's `os-release`, installed manager, configured sources and signature policy.

| Distribution / project examples | Likely provider / package model | Discovery and routing notes |
|---|---|---|
| Debian derivatives: antiX, Astra Linux, BunsenLabs, Devuan, Kali, Knoppix, MX Linux, Parrot, PureOS, Q4OS, SparkyLinux, Tails, Trisquel, Ubuntu flavours/derivatives (Kubuntu, Xubuntu, Lubuntu, Ubuntu MATE, Ubuntu Studio, Ubuntu Budgie, Ubuntu Cinnamon), elementary OS, KDE neon, Linux Mint, Pop!_OS, Zorin | APT + dpkg / .deb | Detect actual suite/codename and origin; Ubuntu PPAs are not automatically safe on Debian or another Ubuntu base. Tails and appliance-like images have special persistence/immutability rules. |
| Red Hat family and rebuilds: Amazon Linux, AlmaLinux, CentOS Stream, EuroLinux, Fedora, Oracle Linux, Rocky Linux, RHEL | DNF/YUM + RPM | Repository IDs, module streams, vendor subscriptions and release-version compatibility matter; do not mix RHEL clones or Fedora repos by package-name similarity. |
| Immutable Fedora derivatives: Bazzite, Bluefin, Fedora Silverblue/Kinoite, Universal Blue images | rpm-ostree / bootc / OSTree deployment; RPM layering varies | Prefer image/deployment updates and supported layering; do not treat the host as an ordinary mutable DNF machine. Toolbox/Distrobox managers belong to containers, not the host. |
| SUSE family: openSUSE Leap, Slowroll, Tumbleweed, SLES, MicroOS, Aeon, Kalpa | Zypper/libzypp + RPM; transactional systems may use transactional-update | Record product/release, repository priority, vendor and snapshot/transaction model. |
| Additional RPM ecosystems: ALT Linux, Mageia, OpenMandriva, PCLinuxOS, ROSA | RPM with urpmi, apt-rpm, DNF or distribution-specific frontends | RPM payload format does not imply interchangeable repository metadata, dependency policy or binary compatibility. |
| Arch derivatives: Arch, Artix, CachyOS, EndeavourOS, Garuda, Manjaro | pacman/libalpm; AUR helpers are third-party build frontends | Detect the actual sync databases and signing policy. AUR recipes are untrusted build scripts, not signed binary repositories. Manjaro repositories are not interchangeable with Arch stable. |
| Alpine derivatives and embedded systems: Alpine, postmarketOS, Wolfi, Chimera Linux, OpenWrt (newer releases) | apk-tools / .apk | Distinguish musl from glibc and distro release repositories. Chimera Linux is a separate Linux distribution, not this ChimeraIIOS project. OpenWrt has target/subtarget/ABI-specific feeds. |
| Gentoo family: Gentoo, Calculate Linux; related source/binary ecosystems include Funtoo (historical) | Portage/emerge, with optional binary packages | Profiles, USE flags, overlays and compiler flags affect ABI. Treat overlays as separate trust domains. |
| Source/build-oriented systems: CRUX, GoboLinux, Lunar Linux, Source Mage, Tiny Core Linux | pkgutils/ports, Compile, Lunar, Sorcery, or Tiny Core extensions | These are not interchangeable package databases; source recipes/extensions need dedicated adapters and provenance. |
| Binary package alternatives: MocaccinoOS, Sabayon (historical) | Luet or Entropy/equo/sisyphus depending on project/release | Verify current project status and actual installed tools before enabling an adapter. |
| Independent systems: AOSC OS, KISS Linux, Solus, Void Linux | oma/apt-like tooling, kiss, eopkg, XBPS respectively | Keep each repository format and dependency solver isolated; confirm current CLI/API from the installed release. |
| Appliance/container/cluster operating systems: Flatcar Container Linux, Fedora CoreOS, Talos Linux, Bottlerocket, RancherOS (historical), ChromeOS | Image/bundle/update-engine or vendor-managed model; may expose no general host package manager | Do not force a conventional package install. Use the OS image, extension, container or vendor update channel. ChromeOS's Gentoo-derived build internals do not make host ChromeOS an ordinary Portage target. |
| Multi-environment systems: Bedrock Linux, Qubes OS, Distrobox/toolbox hosts | One or more managers in strata, templates or containers | Report namespace/container/stratum and host separately. Never install a guest package into the host or infer a single global repo. |

### Provider capability levels

ChimeraIIOS must report a capability level per adapter rather than a binary “supported” flag:

- **L0 — identified:** executable and distribution identity found.
- **L1 — configured:** repository configuration parsed safely, with enabled/disabled state and origin.
- **L2 — queried:** native metadata/search is available in a read-only operation and repository signatures are validated.
- **L3 — resolved:** native dependency solver produced a plan for the exact target release, architecture and ABI.
- **L4 — installable:** transaction is explicitly approved, staged, verified and rollback strategy is defined.
- **L5 — driver-qualified:** hardware modalias, kernel ABI, module signing, firmware and boot/recovery impact have all passed a dedicated driver gate.

The current probe is L0 only. A path being inventoried is not L1; a package manager being installed is not evidence that its repositories are reachable. Driver support is never inferred from L0–L4 application support.

### Repository source and metadata adapters

Each adapter must preserve native metadata semantics. Examples include APT signed InRelease/Release plus Packages indexes; RPM-MD repomd.xml and referenced metadata; pacman signed sync databases; APKINDEX; XBPS repository indexes; Portage repository trees and Manifest; OSTree commits/refs; Nix/Guix channels and substitutes; Flatpak OSTree remotes; and Snap Store assertions/channels. Do not normalize away signature scope, freshness, architecture, repository priority, vendor, snapshot or rollback semantics.

### Linux source tree reference policy

Linux source is an architectural and compatibility reference, not a package repository for arbitrary ChimeraIIOS binaries. The currently pinned v7.2.2 reference commit is `52c36105f76e96b638152a42e735f2e7767ed946`; record the exact commit and license for every acquired source tree. Use upstream subsystem documentation and source paths to design clean-room drivers and interfaces. Do not copy Linux GPL implementation into separately licensed Koronos components without an explicit licensing decision. Acquiring the source tree does not mean it was built, booted or integrated into Koronos.
