#!/bin/sh
# Early installer NIC wizard. This runs in the installer initramfs before
# package/source selection. It never changes the installed host configuration.
set -eu
ROOT=${CHIMERA_INSTALLER_ROOT:-/}
mkdir -p "$ROOT/etc/chimera" "$ROOT/run/chimera"
LOG="$ROOT/var/log/installer-network.log"
mkdir -p "$(dirname "$LOG")"
say(){ printf '%s\n' "$*" | tee -a "$LOG"; }
ask(){ printf '%s' "$1"; IFS= read -r REPLY || REPLY=""; }
say "[NET] Step 1/installer: discover network interfaces"
if [ ! -d /sys/class/net ]; then say "[NET] No sysfs network inventory; continue offline."; exit 0; fi
set -- 
for p in /sys/class/net/*; do
  [ -e "$p" ] || continue
  n=${p##*/}
  [ "$n" = lo ] && continue
  set -- "$@" "$n"
done
if [ "$#" -eq 0 ]; then say "[NET] No physical or virtual NIC detected. Offline installation remains available."; exit 0; fi
i=1
for n in "$@"; do
  mac="$(cat "/sys/class/net/$n/address" 2>/dev/null || echo unknown)"
  state="$(cat "/sys/class/net/$n/operstate" 2>/dev/null || echo unknown)"
  speed="$(cat "/sys/class/net/$n/speed" 2>/dev/null || echo unknown)"
  driver="unknown"; vendor="unknown"; device="unknown"
  if [ -e "/sys/class/net/$n/device/driver" ]; then driver="$(basename "$(readlink -f "/sys/class/net/$n/device/driver")")"; fi
  [ ! -r "/sys/class/net/$n/device/vendor" ] || vendor="$(cat "/sys/class/net/$n/device/vendor")"
  [ ! -r "/sys/class/net/$n/device/device" ] || device="$(cat "/sys/class/net/$n/device/device")"
  say "  $i) $n  MAC=$mac  link=$state  speed=\${speed}Mb/s  driver=$driver  PCI=$vendor:$device"
  i=$((i+1))
done
ask "Select interface number (Enter = first): "
choice=${REPLY:-1}
case "$choice" in ''|*[!0-9]*) choice=1;; esac
selected=""
i=1
for n in "$@"; do if [ "$i" -eq "$choice" ]; then selected="$n"; break; fi; i=$((i+1)); done
[ -n "$selected" ] || selected="$1"
say "[NET] Selected $selected"
ip link set "$selected" up 2>/dev/null || true
ask "Address mode: [D]HCP / [S]tatic / [O]ffline (default DHCP): "
mode=${REPLY:-D}
case "$mode" in
  [Ss])
    ask "IPv4 address/prefix (example 192.0.2.10/24): "; addr="$REPLY"
    ask "IPv4 gateway (blank for none): "; gw="$REPLY"
    ask "DNS server (blank for none): "; dns="$REPLY"
    case "$addr" in */*) ip addr replace "$addr" dev "$selected" 2>/dev/null || say "[NET] ERROR: static address rejected";; *) say "[NET] ERROR: prefix required; keeping interface unconfigured"; addr="";; esac
    if [ -n "$gw" ]; then ip route replace default via "$gw" dev "$selected" 2>/dev/null || say "[NET] WARNING: gateway route failed"; fi
    if [ -n "$dns" ]; then printf 'nameserver %s\n' "$dns" > "$ROOT/etc/resolv.conf"; fi
    ;;
  [Oo])
    addr=""; gw=""; dns=""
    say "[NET] Offline mode selected; local media installation remains available."
    ;;
  *)
    addr="dhcp"; gw=""; dns=""
    if command -v udhcpc >/dev/null 2>&1; then
      udhcpc -i "$selected" -q -n -t 5 -T 3 -s /bin/chimera-udhcpc-script.sh 2>&1 | tee -a "$LOG" || say "[NET] DHCP did not obtain a lease; retry or select static/offline."
    else
      say "[NET] udhcpc is unavailable; cannot request DHCP in this initramfs."
    fi
    ;;
esac
ask "Hostname (blank keeps chimera-installer): "
host=${REPLY:-chimera-installer}
case "$host" in *[!A-Za-z0-9.-]*|'') say "[NET] Invalid hostname; using chimera-installer"; host=chimera-installer;; esac
printf '%s\n' "$host" > "$ROOT/etc/hostname"
{
  printf 'interface=%s\n' "$selected"
  printf 'mode=%s\n' "$mode"
  printf 'address=%s\n' "${addr:-}"
  printf 'gateway=%s\n' "${gw:-}"
  printf 'dns=%s\n' "${dns:-}"
  printf 'hostname=%s\n' "$host"
} > "$ROOT/etc/chimera/installer-network.conf"
if command -v ip >/dev/null 2>&1; then
  ip -brief address show dev "$selected" 2>/dev/null | tee -a "$LOG" || true
  ip route show 2>/dev/null | tee -a "$LOG" || true
fi
if command -v ping >/dev/null 2>&1; then
  ping -c 1 -W 3 1.1.1.1 >/dev/null 2>&1 && say "[NET] IPv4 reachability probe succeeded" || say "[NET] IPv4 reachability probe unavailable or offline"
fi
if command -v nslookup >/dev/null 2>&1; then
  nslookup example.com >/dev/null 2>&1 && say "[NET] DNS probe succeeded" || say "[NET] DNS probe unavailable or offline"
fi
if [ -r "/sys/class/net/$selected/address" ]; then
  say "[NET] Final interface identity: $selected $(cat "/sys/class/net/$selected/address")"
fi
say "[NET] Network wizard finished. Configuration is recorded for the installer session."
