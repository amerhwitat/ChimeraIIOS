from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_live_mount_manager_is_read_only_by_default_and_confined():
    source = (ROOT / "tools/storage/chimera-live-mounts.sh").read_text(encoding="utf-8")
    assert 'mode=${3:-ro}' in source
    assert 'case "$mode" in ro|rw)' in source
    assert 'case "$t" in /mnt/*|/media/*)' in source
    assert '[ ! -L "$t" ]' in source
    assert "direct child of /mnt or /media" in source
    assert 'mount -o loop,ro,nodev,nosuid,noexec' in source
    assert 'mount_device "$dev" "$target" ro' in source
    assert 'crypto_LUKS|LVM2_member|linux_raid_member' in source


def test_recovery_console_exposes_disk_iso_and_network_controls():
    source = (ROOT / "tools/boot/chimera-recovery-console.sh").read_text(encoding="utf-8")
    for command in ("mount-auto", "mount-device", "mount-iso", "umount-media", "netctl"):
        assert command in source


def test_live_and_recovery_initramfs_bundle_and_run_the_helpers():
    source = (ROOT / "tools/build-live-boot-binaries.sh").read_text(encoding="utf-8")
    assert "tools/storage/chimera-live-mounts.sh" in source
    assert "tools/network/chimera-netctl.sh" in source
    assert source.count("/bin/chimera-live-mounts.sh auto") >= 2


def test_network_manager_supports_dhcp_and_static_ipv4_ipv6():
    source = (ROOT / "tools/network/chimera-netctl.sh").read_text(encoding="utf-8")
    for token in ("dhcp4", "dhcp6", "static4", "static6", "accept_ra", "ip -4 addr replace", "ip -6 addr replace"):
        assert token in source
    assert "udhcpc" in source
    assert "dhclient -6" in source
    assert '-lt 10' in source and "attempt=$((attempt+1))" in source
    assert "nmcli connection modify" in source
    assert "connection.autoconnect yes" in source
    assert "chimera-udhcpc-script.sh" in source

def test_busybox_dhcp_hook_configures_address_route_and_dns():
    hook = (ROOT / "tools/network/chimera-udhcpc-script.sh").read_text(encoding="utf-8")
    assert 'case "${1:-}" in' in hook
    assert "ip -4 addr replace" in hook
    assert '[ -n "$mask" ] || exit 1' in hook
    assert "ip -4 route replace default via" in hook
    assert "nameserver %s" in hook
    builder = (ROOT / "tools/build-live-boot-binaries.sh").read_text(encoding="utf-8")
    assert "udhcpc" in builder and "chimera-udhcpc-script.sh" in builder

def test_live_recovery_hotplug_watcher_rescans_when_block_signatures_change():
    watcher = (ROOT / "tools/storage/chimera-live-mounts-watch.sh").read_text(encoding="utf-8")
    assert "blkid" in watcher
    assert "while :" in watcher
    assert "sleep 5" in watcher
    assert '"$MOUNT_TOOL" auto' in watcher
    builder = (ROOT / "tools/build-live-boot-binaries.sh").read_text(encoding="utf-8")
    assert "chimera-live-mounts-watch.sh" in builder
