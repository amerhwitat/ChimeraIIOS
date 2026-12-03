#!/bin/sh
# BusyBox udhcpc lease hook for the installer initramfs.
set -eu
action=${1:-}
case "$action" in
  deconfig)
    [ -n "${interface:-}" ] && ip addr flush dev "$interface" scope global 2>/dev/null || true
    ;;
  bound|renew)
    [ -n "${interface:-}" ] || exit 1
    [ -n "${ip:-}" ] || exit 1
    prefix=24
    if [ -n "${subnet:-}" ]; then
      prefix="$(printf '%s\n' "$subnet" | awk -F. '{n=0; for(i=1;i<=4;i++){v=$i; while(v>0){n+=v%2; v=int(v/2)}} print n}')"
      case "$prefix" in ''|*[!0-9]*) prefix=24;; esac
    fi
    ip addr flush dev "$interface" scope global 2>/dev/null || true
    ip addr add "$ip/$prefix" dev "$interface"
    if [ -n "${router:-}" ]; then
      set -- $router
      ip route replace default via "$1" dev "$interface" 2>/dev/null || true
    fi
    if [ -n "${dns:-}" ]; then
      : > /etc/resolv.conf
      for server in $dns; do printf 'nameserver %s\n' "$server" >> /etc/resolv.conf; done
    fi
    [ -z "${hostname:-}" ] || echo "$hostname" > /etc/hostname
    ;;
esac
exit 0
