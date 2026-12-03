# Live/recovery storage and dual-stack network tools

## Storage discovery and mount points

The live and recovery initramfs bundles `/bin/chimera-live-mounts.sh`. It scans block devices visible through `/dev` (including SATA/SCSI, virtio, NVMe, MMC and USB mass-storage devices), probes filesystem types with `blkid`, and mounts supported filesystems read-only by default:

- Disk partitions and supported data filesystems: `/mnt/<device>`
- Optical media and filesystem images: `/media/<device-or-image>`
- ISO/UDF image files discovered on mounted data volumes: `/media/<image-name>`

Recovery console commands:

```sh
mount-auto
mount-list
mount-device /dev/sda2 /mnt/data ro
mount-device /dev/sda2 /mnt/data rw
mount-iso /mnt/data/rescue.iso /media/rescue
umount-media /mnt/data
```

Automatic discovery never formats, repairs, decrypts or activates LVM/RAID members. Unsupported and encrypted containers are reported but left untouched. Read-write mounting is an explicit operator choice. Live and Recovery start a small watcher that polls block-device filesystem signatures every five seconds and rescans when USB or optical media changes; the hosted LinuxKoronos image enables the same watcher with systemd. `mount-auto` remains available for an immediate manual rescan.

## Network manager

The shared `chimera-netctl.sh` command is included in Live/Recovery and packaged for the hosted LinuxKoronos adapter. It supports:

```sh
chimera-netctl.sh status
chimera-netctl.sh auto eth0
chimera-netctl.sh dhcp4 eth0
chimera-netctl.sh dhcp6 eth0
chimera-netctl.sh static4 eth0 192.0.2.20/24 192.0.2.1 1.1.1.1,2606:4700:4700::1111
chimera-netctl.sh static6 eth0 2001:db8::20/64 2001:db8::1 2606:4700:4700::1111
```

When NetworkManager is installed, profiles are created/updated and persisted through `nmcli`; the desktop package also provides the graphical `nm-connection-editor` launcher for wired and wireless IPv4/IPv6 settings. In the minimal initramfs, DHCPv4 uses BusyBox `udhcpc` or `dhclient`; IPv6 uses DHCPv6 where available or router-advertisement/SLAAC with a global-address check. Static fallback mode uses `iproute2` and writes a Chimera network profile under `/etc/chimera/network`.

The authenticated Chimera Web Console exposes the same modes through `POST /api/network/configure`. It validates interface identity, mode, address family, gateway and DNS values, invokes only the allow-listed helper, and audits each change. It does not provide arbitrary command execution.

## Runtime boundary

These utilities operate on Linux-hosted Live/Recovery userspace. They do not imply that the freestanding Koronos kernel already has a production block-device VFS, filesystem drivers, native TCP/IP stack, or NetworkManager-compatible service ABI. Native Koronos acceptance still requires independent driver, filesystem, networking, hotplug, and QEMU/physical-device tests.
