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
grep -Fq 'No disk is erased by this step' "$SCRIPT"
echo "NIC-first, IPv4-first, plan-before-disk-write installer contract: PASS"
