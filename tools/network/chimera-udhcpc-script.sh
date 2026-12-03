#!/bin/sh
# BusyBox udhcpc lease hook for the minimal live/recovery initramfs.
set -eu
iface=${interface:-}
[ -n "$iface" ] || exit 1
case "$iface" in *[!A-Za-z0-9_.:-]*) exit 1;; esac
case "${1:-}" in
  deconfig)
    ip -4 addr flush dev "$iface" 2>/dev/null || true
    ip -4 route del default dev "$iface" 2>/dev/null || true
    ;;
  bound|renew)
    [ -n "${ip:-}" ] || exit 1
    mask=${subnet:-}
    [ -n "$mask" ] || exit 1
    prefix=$(printf '%s\n' "$mask" | awk -F. '
      NF != 4 { exit 1 }
      {
        bits=0; zero=0; valid=1
        for (i=1;i<=4;i++) {
          n=$i+0
          if (n<0 || n>255) valid=0
          for (j=0;j<8;j++) {
            bit=int(n/128)
            if (bit) { if (zero) valid=0; bits++ } else zero=1
            n=(n*2)%256
          }
        }
        if (valid) print bits; else exit 1
      }') || exit 1
    ip -4 addr replace "$ip/$prefix" dev "$iface"
    if [ -n "${router:-}" ]; then
      oldifs=$IFS; IFS=,
      set -- $router
      IFS=$oldifs
      [ -z "${1:-}" ] || ip -4 route replace default via "$1" dev "$iface"
    fi
    if [ -n "${dns:-}" ]; then
      : > /etc/resolv.conf
      oldifs=$IFS; IFS=,
      for server in $dns; do
        case "$server" in *[!0-9.]*) continue;; esac
        [ -z "$server" ] || printf 'nameserver %s\n' "$server" >> /etc/resolv.conf
      done
      IFS=$oldifs
    fi
    ;;
  *) exit 0;;
esac
