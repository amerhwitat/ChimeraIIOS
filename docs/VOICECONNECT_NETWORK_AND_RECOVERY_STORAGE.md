# VoiceConnect, Network Manager, and Live/Recovery Media

## VoiceConnect peer-to-peer

The desktop client uses browser WebRTC for one-to-one peer sessions:
- Audio/video media is carried directly peer-to-peer and protected by WebRTC DTLS-SRTP.
- Chat uses a WebRTC data channel.
- If no signaling service is configured, peers can exchange offer/answer SDP manually.
- The optional Node.js WebSocket relay exchanges peer presence and SDP/ICE signaling only; it does not carry media.
- The relay binds to loopback by default. For remote clients, set a strong `CHIMERA_SIGNAL_TOKEN`, expose it only through a TLS/WSS reverse proxy, and configure a STUN/TURN ICE server. A shared token is not an identity system.
- TURN is configurable through the VoiceConnect ICE settings; a public TURN service and its credentials are not supplied by the OS.
- This release path is one-to-one. Group calling, screen sharing, account identity, and a managed public rendezvous service are not claimed.

On Debian-family hosts, install Node.js and the `node-ws` package (or run `npm install --omit=dev` in the signaling directory). The OS image enables `chimera-signaling.service` on loopback by default. Check it with `systemctl status chimera-signaling`; before exposing the relay through a remote TLS/WSS reverse proxy, set a unique strong `CHIMERA_SIGNAL_TOKEN` in `/etc/chimera/signaling.env` and keep the backend bound to loopback.

## IPv4/IPv6 network manager

The CLI helper supports both NetworkManager profiles and a minimal live/recovery fallback:

```sh
chimera-netctl.sh status
chimera-netctl.sh auto eth0
chimera-netctl.sh dhcp4 eth0
chimera-netctl.sh dhcp6 eth0
chimera-netctl.sh static4 eth0 192.0.2.10/24 192.0.2.1 1.1.1.1,9.9.9.9
chimera-netctl.sh static6 eth0 2001:db8::10/64 2001:db8::1 2606:4700:4700::1111
```

When NetworkManager is present, the helper reuses the active profile (including an already-connected Wi-Fi profile) or creates an autoconnect Ethernet profile; the desktop network-manager launcher opens the graphical connection editor. For Wi-Fi, connect to the SSID in the GUI first, then apply static or dynamic IP settings to that active profile. In the minimal initramfs, DHCPv4 uses `udhcpc` or `dhclient`, IPv6 uses DHCPv6 where available and router-advertisement/SLAAC otherwise, and static settings are runtime-only. Recovery/live settings are not silently promised to persist after reboot.

## Live and recovery disk/ISO mounting

The mount manager is read-only by default and never formats or repairs media:

```sh
chimera-live-mounts.sh auto
chimera-live-mounts.sh list
chimera-live-mounts.sh mount-device /dev/sda2 /mnt/data ro
chimera-live-mounts.sh mount-device /dev/sda2 /mnt/data rw
chimera-live-mounts.sh mount-iso /mnt/data/rescue.iso /media/rescue
chimera-live-mounts.sh umount /media/rescue
```

Supported filesystem drivers are mounted under `/mnt/<name>`; optical media and ISO images are mounted under `/media/<name>`. The live and recovery initramfs run discovery at startup and poll block-device signatures for newly attached USB/optical devices. The Debian hosted image enables the corresponding systemd mount and hotplug-watcher units.

Unknown filesystems are skipped. LUKS volumes are not unlocked, LVM volume groups are not activated, and RAID arrays are not assembled automatically. These operations require explicit support and separate recovery tests. Mounting a filesystem is not evidence that its contents are healthy.

The recovery console exposes `mount-auto`, `mount-list`, `mount-device`, `mount-iso`, `umount-media`, and `netctl` commands. Runtime boundary: these shell helpers are staged and contract-tested, but their execution inside a freestanding native Koronos session is not yet proven. Native Koronos still lacks a production-accepted VFS, shell/command runtime, and complete storage/network driver stack; therefore do not claim native Live/Recovery mounting or networking until those kernel/userland gates and QEMU hardware tests pass. The LinuxKoronos live ISO is a Debian-hosted adapter using the Debian Linux kernel, not a freestanding native Koronos kernel release.
