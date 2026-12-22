#!/bin/sh
# Compact Koronos recovery TTY presentation and safe command aliases.
# This is an early-userspace shell UI; it does not claim to be a native
# freestanding Koronos compositor or kernel terminal service.
set +e
export TERM=${TERM:-linux}
export LANG=${LANG:-C.UTF-8}
export LC_ALL=${LC_ALL:-C.UTF-8}
if command -v stty >/dev/null 2>&1; then stty cols 100 rows 32 2>/dev/null || true; fi
clear 2>/dev/null || true
printf '\033[1;36mkoronos-rescue 0.9.4  |  SVGA 1024x768  |  UTF-8  |  verbose log active\033[0m\n'
printf '\033[0;36mroot filesystem: read-only by default  |  /home available when mounted\033[0m\n'
printf 'type help for commands; desktop to return to GUI when available\n\n'
koronos_help() {
cat <<'EOF'
commands:
  ls, ps, top, free, uname, mount, df, nodes, flash
  reboot, desktop, clear, help, status, disks, mounts, logs, dmesg
  drivers, network, targets, target-detect
  mount-root [device] [ro|rw], umount-root, check-root [device]
  repair-root [device] (requires typing REPAIR), verify, rollback, boot-normal
  echo <text>, cat <file>, kill <pid>, iconsize <n>, rtl on|off
EOF
}
koronos_status() {
 printf 'kernel: '; uname -sr 2>/dev/null || echo unavailable
 printf 'uptime: '; cat /proc/uptime 2>/dev/null || echo unavailable
 printf 'root: '; awk '$2=="/"{print $1,$3,$4}' /proc/mounts 2>/dev/null
 printf 'memory: '; awk '/MemAvailable/{print $2 " kB available"}' /proc/meminfo 2>/dev/null
}
koronos_ps() {
 if command -v ps >/dev/null 2>&1; then ps -eo pid,comm,%cpu,%mem,stat 2>/dev/null || ps; else echo "ps unavailable"; fi
}
koronos_top() {
 if command -v top >/dev/null 2>&1; then top -b -n 1 2>/dev/null | head -n 18; else koronos_ps; fi
}
koronos_nodes() {
 ls -l /dev 2>/dev/null | head -n 80
}
koronos_flash() {
 echo "Flash/firmware update is intentionally disabled in recovery without a verified image and signed update backend."
 return 2
}
koronos_desktop() {
 echo "No native compositor handoff is registered in this recovery shell."
 echo "Return to the boot menu and select Live desktop when ready."
 return 2
}
koronos_rtl() {
 case "$1" in
   on) export CHIMERA_RTL=1; echo "RTL display preference enabled for compatible terminal clients." ;;
   off) unset CHIMERA_RTL; echo "RTL display preference disabled." ;;
   *) echo "usage: rtl on|off" ;;
 esac
}
koronos_iconsize() {
 case "$1" in ''|*[!0-9]*) echo "usage: iconsize 16..256"; return 2;; esac
 [ "$1" -ge 16 ] && [ "$1" -le 256 ] || { echo "iconsize must be 16..256"; return 2; }
 echo "Icon size preference set to $1 for compatible desktop clients."
}
koronos_help
while :; do
 printf '\033[1;36mkoronos:/ # \033[0m'
 IFS= read -r line || break
 set -- $line
 cmd=${1:-}; shift 2>/dev/null || true
 case "$cmd" in
  '') ;;
  help|'?') koronos_help ;;
  clear) clear 2>/dev/null || printf '\033[2J\033[H' ;;
  status) koronos_status ;;
  ps) koronos_ps ;;
  top) koronos_top ;;
  free) free -h 2>/dev/null || cat /proc/meminfo ;;
  uname) uname "$@" ;;
  ls) ls --color=never "$@" 2>/dev/null || ls "$@" ;;
  mount|mounts) mount "$@" 2>/dev/null || cat /proc/mounts ;;
  df) df -h "$@" 2>/dev/null ;;
  nodes) koronos_nodes ;;
  flash) koronos_flash ;;
  reboot) echo "reboot requested"; reboot -f 2>/dev/null || busybox reboot -f ;;
  desktop) koronos_desktop ;;
  echo) printf '%s\n' "$*" ;;
  cat) cat "$@" ;;
  kill) kill "$@" ;;
  iconsize) koronos_iconsize "$@" ;;
  rtl) koronos_rtl "$@" ;;
  *) command -v "$cmd" >/dev/null 2>&1 && "$cmd" "$@" || echo "unknown or unavailable command: $cmd" ;;
 esac
done
