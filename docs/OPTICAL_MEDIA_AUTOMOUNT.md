# Optical media auto-mount and desktop unmount

Newly attached CD/DVD media is detected by udev only when the device advertises
`ID_CDROM=1`. A systemd template service invokes the privileged helper and
mounts recognized filesystems under `/media/<volume-label>` (or a generated
optical-device name).

Mounts are read-only with `nosuid,nodev,noexec`. Unknown filesystems and
non-optical block devices are refused. The helper sanitizes volume labels to
one path component and verifies the source device before unmounting.

Desktop file-manager integration should expose a right-click **Unmount/Eject**
action that calls the helper with the exact device and mount path, then invokes
the platform's optical eject operation only after a successful unmount. Never
pass a user-supplied arbitrary path to a privileged shell. Unmount requires
authorization through the OS service/polkit policy.

## Installation paths

- Helper: `/usr/libexec/koronos-media-helper`
- udev rule: `/usr/lib/udev/rules.d/80-koronos-optical-media.rules`
- systemd unit: `/etc/systemd/system/koronos-optical-mount@.service`

These files define the integration contract. They must be installed by the OS
image build and tested with attach/detach events in QEMU/VMware. This commit
does not claim the package has already been installed in an ISO.
