#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)"
SCRIPT="$ROOT/installer/gui/aurora-installer.sh"
bash -n "$SCRIPT"
grep -Fq 'configure_network_first()' "$SCRIPT"
network_line="$(grep -n '^configure_network_first$' "$SCRIPT" | tail -1 | cut -d: -f1)"
edition_line="$(grep -n '^edition="$(choose_edition)"' "$SCRIPT" | cut -d: -f1)"
[[ -n "$network_line" && -n "$edition_line" && "$network_line" -lt "$edition_line" ]]
grep -Fq 'nmcli device connect' "$SCRIPT"
grep -Fq 'IPv4/DHCP is the initial network path' "$SCRIPT"
ipv6_line="$(grep -n '^choose_ipv6
echo "NIC-first, IPv4-default/IPv6-opt-in, plan-before-disk-write installer contract: PASS"
 "$SCRIPT" | tail -1 | cut -d: -f1)"
[[ -n "$ipv6_line" && "$network_line" -lt "$ipv6_line" && "$ipv6_line" -lt "$edition_line" ]]
grep -Fq 'if [[ "$IPV6_ENABLED" == true ]]; then plan_args+=(--ipv6); fi' "$SCRIPT"
grep -Fq 'No disk is erased by this step' "$SCRIPT"
echo "NIC-first, IPv4-first, plan-before-disk-write installer contract: PASS"
