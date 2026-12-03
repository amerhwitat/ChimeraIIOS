#!/bin/sh
# Minimal live/recovery network manager with explicit IPv4 and IPv6 modes.
set -eu
say(){ printf '%s\n' "$*"; }
die(){ say "[NET] ERROR: $*" >&2; exit 2; }
need_root(){ [ "$(id -u 2>/dev/null || echo 1)" = 0 ] || die "root privileges required"; }
valid_iface(){ case "$1" in ''|lo|*[!A-Za-z0-9_.:-]*) return 1;; esac; [ -d "/sys/class/net/$1" ]; }
valid_addr(){ case "$1" in ''|*[!0-9A-Fa-f:.%/]*) return 1;; esac; }
valid_gateway(){ case "$1" in ''|*[!0-9A-Fa-f:.%]*) return 1;; esac; }
show_status(){
  say "== Interfaces =="
  ip -brief address 2>/dev/null || ip addr 2>/dev/null || true
  say "== IPv4 routes =="; ip -4 route 2>/dev/null || true
  say "== IPv6 routes =="; ip -6 route 2>/dev/null || true
  say "== DNS =="; cat /etc/resolv.conf 2>/dev/null || true
}
bring_up(){ valid_iface "$1" || die "unknown interface: $1"; ip link set "$1" up; }
nm_profile(){
  iface=$1; profile="chimera-$iface"
  if ! command -v nmcli >/dev/null 2>&1; then return 1; fi
  # Reuse the active profile so IPv4/IPv6 changes also work on Wi-Fi.
  active=$(nmcli -g GENERAL.CONNECTION device show "$iface" 2>/dev/null | sed -n '1p' || true)
  if [ -n "$active" ] && [ "$active" != "--" ]; then
    printf '%s' "$active"
    return 0
  fi
  kind=$(nmcli -g GENERAL.TYPE device show "$iface" 2>/dev/null | sed -n '1p' || true)
  case "$kind" in
    ethernet)
      if ! nmcli -t -f NAME connection show 2>/dev/null | grep -Fxq "$profile"; then
        nmcli connection add type ethernet ifname "$iface" con-name "$profile" connection.autoconnect yes >/dev/null
      fi
      printf '%s' "$profile"
      ;;
    wifi) die "Wi-Fi has no active connection profile; connect it with the desktop network manager first";;
    *) die "no active NetworkManager profile for $iface (device type: ${kind:-unknown})";;
  esac
}
dhcp4(){
  iface=$1
  if command -v nmcli >/dev/null 2>&1; then
    profile=$(nm_profile "$iface") || die "could not create NetworkManager profile"
    nmcli connection modify "$profile" ipv4.method auto connection.autoconnect yes
    nmcli connection up "$profile" ifname "$iface"
    return $?
  fi
  if command -v udhcpc >/dev/null 2>&1; then
    if [ -x /bin/chimera-udhcpc-script.sh ]; then udhcpc -i "$iface" -q -n -t 5 -T 3 -s /bin/chimera-udhcpc-script.sh; else udhcpc -i "$iface" -q -n -t 5 -T 3; fi
    return $?
  fi
  if command -v dhclient >/dev/null 2>&1; then dhclient -4 "$iface"; return $?; fi
  die "no DHCPv4 client found (install BusyBox udhcpc or dhclient)"
}
dhcp6(){
  iface=$1
  if [ -w "/proc/sys/net/ipv6/conf/$iface/accept_ra" ]; then echo 2 > "/proc/sys/net/ipv6/conf/$iface/accept_ra"; fi
  if command -v nmcli >/dev/null 2>&1; then
    profile=$(nm_profile "$iface") || die "could not create NetworkManager profile"
    nmcli connection modify "$profile" ipv6.method auto connection.autoconnect yes
    nmcli connection up "$profile" ifname "$iface"
    return $?
  fi
  if command -v dhclient >/dev/null 2>&1; then dhclient -6 "$iface" && return 0; fi
  # SLAAC is kernel/router-advertisement driven; allow router advertisements time to arrive.
  attempt=0
  while [ "$attempt" -lt 10 ]; do
    if ip -6 addr show dev "$iface" scope global | grep -q 'inet6 '; then return 0; fi
    attempt=$((attempt+1)); sleep 1
  done
  die "no global IPv6 address received via SLAAC and no DHCPv6 client is installed"
}
static(){
  iface=$1; family=$2; cidr=$3; gateway=${4:-}; dns=${5:-}
  valid_iface "$iface" || die "unknown interface: $iface"
  valid_addr "$cidr" || die "invalid address/prefix syntax"
  [ -z "$gateway" ] || valid_gateway "$gateway" || die "invalid gateway syntax"
  bring_up "$iface"
  case "$family" in
    4) case "$cidr" in */*) ;; *) die "IPv4 address must include prefix, e.g. 192.0.2.10/24";; esac ;;
    6) case "$cidr" in */*) ;; *) die "IPv6 address must include prefix, e.g. 2001:db8::10/64";; esac ;;
    *) die "address family must be 4 or 6";;
  esac
  case "$dns" in *[!0-9A-Fa-f:.,%]*) die "DNS list contains invalid characters";; esac
  dns4=""; dns6=""
  oldifs=$IFS; IFS=,
  for server in $dns; do
    [ -n "$server" ] || continue
    case "$server" in *:*) dns6="${dns6:+$dns6,}$server";; *) dns4="${dns4:+$dns4,}$server";; esac
  done
  IFS=$oldifs
  if command -v nmcli >/dev/null 2>&1; then
    profile=$(nm_profile "$iface") || die "could not create NetworkManager profile"
    if [ "$family" = 4 ]; then
      nmcli connection modify "$profile" ipv4.method manual ipv4.addresses "$cidr" connection.autoconnect yes
      if [ -n "$gateway" ]; then nmcli connection modify "$profile" ipv4.gateway "$gateway"; else nmcli connection modify "$profile" ipv4.gateway ""; fi
    else
      nmcli connection modify "$profile" ipv6.method manual ipv6.addresses "$cidr" connection.autoconnect yes
      if [ -n "$gateway" ]; then nmcli connection modify "$profile" ipv6.gateway "$gateway"; else nmcli connection modify "$profile" ipv6.gateway ""; fi
    fi
    [ -z "$dns4" ] || nmcli connection modify "$profile" ipv4.dns "$dns4"
    [ -z "$dns6" ] || nmcli connection modify "$profile" ipv6.dns "$dns6"
    nmcli connection up "$profile" ifname "$iface"
  else
    if [ "$family" = 4 ]; then
      ip -4 addr replace "$cidr" dev "$iface"
      [ -z "$gateway" ] || ip -4 route replace default via "$gateway" dev "$iface"
    else
      ip -6 addr replace "$cidr" dev "$iface"
      [ -z "$gateway" ] || ip -6 route replace default via "$gateway" dev "$iface"
    fi
  fi
  if [ -n "$dns" ] && ! command -v nmcli >/dev/null 2>&1; then
    : > /etc/resolv.conf
    oldifs=$IFS; IFS=,
    for server in $dns; do [ -n "$server" ] && printf 'nameserver %s\n' "$server" >> /etc/resolv.conf; done
    IFS=$oldifs
  fi
  mkdir -p /etc/chimera/network
  printf 'interface=%s\nfamily=%s\naddress=%s\ngateway=%s\ndns=%s\n' "$iface" "$family" "$cidr" "$gateway" "$dns" > "/etc/chimera/network/$iface.conf"
  say "[NET] Static IPv$family configured on $iface"
}
case "${1:-help}" in
  status|list) show_status;;
  dhcp4|dhcp6|auto)
    need_root; [ "$#" -ge 2 ] || die "usage: $0 dhcp4|dhcp6|auto INTERFACE"
    iface=$2; valid_iface "$iface" || die "unknown interface: $iface"; bring_up "$iface"
    case "$1" in
      dhcp4) dhcp4 "$iface";;
      dhcp6) dhcp6 "$iface";;
      auto)
        if command -v nmcli >/dev/null 2>&1; then
          profile=$(nm_profile "$iface") || die "could not create NetworkManager profile"
          nmcli connection modify "$profile" ipv4.method auto ipv6.method auto connection.autoconnect yes
          nmcli connection up "$profile" ifname "$iface"
        else
          dhcp4 "$iface" || say "[NET] DHCPv4 failed"
          dhcp6 "$iface" || say "[NET] DHCPv6/SLAAC unavailable"
        fi;;
    esac
    show_status;;
  static4|static6)
    need_root; [ "$#" -ge 3 ] && [ "$#" -le 5 ] || die "usage: $0 static4|static6 INTERFACE ADDRESS/PREFIX [GATEWAY] [DNS[,DNS...]]"
    family=4; [ "$1" = static6 ] && family=6
    static "$2" "$family" "$3" "${4:-}" "${5:-}"; show_status;;
  up) need_root; [ "$#" -eq 2 ] || die "usage: $0 up INTERFACE"; bring_up "$2";;
  help|-h|--help)
    say "Usage: chimera-netctl.sh status | dhcp4|dhcp6|auto IFACE | static4|static6 IFACE CIDR [GATEWAY] [DNS[,DNS...]] | up IFACE"
    ;;
  *) die "unknown command: $1";;
esac
