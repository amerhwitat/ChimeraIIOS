#!/usr/bin/env bash
set -Eeuo pipefail

ROOT="/usr/share/chimera"
INSTALLER="$ROOT/installer/chimera_installer.py"
PLAN_DIR="${XDG_RUNTIME_DIR:-/run}/chimera-installer"
PLAN="$PLAN_DIR/install-plan.json"
mkdir -p "$PLAN_DIR"

command -v python3 >/dev/null 2>&1 || {
  echo "[Aurora Installer] Python 3 is required."
  exit 1
}

choose_edition() {
  if command -v zenity >/dev/null 2>&1; then
    zenity --list --radiolist       --title="Chimera II OS Installer — Aurora"       --text="Choose the Chimera II OS edition"       --column="Select" --column="Edition" --column="Purpose"       TRUE desktop "Aurora Wayland Glass workstation"       FALSE server "Routing, services, storage and compute"       FALSE mobile "Mobile hardware profile"       FALSE edge "Edge / network / AI node"       FALSE iot "Constrained embedded / IoT"       FALSE cvel "Virtualized / experimental edition"       --height=420 --width=780
    return
  fi
  printf '%s\n' desktop
}

show_plan() {
  local edition="$1"
  installer_progress 35 "Installer" "Building installation plan"
  local -a plan_args=(--edition "$edition" --output "$PLAN")
  if [[ "$IPV6_ENABLED" == true ]]; then plan_args+=(--ipv6); fi
  python3 "$INSTALLER" "${plan_args[@]}" >"$PLAN_DIR/inventory.json"
  installer_progress 55 "Installer" "Installation plan ready"
  if command -v zenity >/dev/null 2>&1; then
    zenity --text-info --title="Chimera II OS Installation Plan"       --filename="$PLAN" --width=1000 --height=700
  else
    cat "$PLAN"
  fi
}

confirm_apply() {
  if command -v zenity >/dev/null 2>&1; then
    zenity --question       --title="Chimera II OS — Explicit Installation Confirmation"       --width=720       --text="The current installer contract requires explicit confirmation before destructive disk operations.\n\nThe current repository installer generates and reviews the installation plan; platform-specific disk/boot mutation remains a signed backend operation.\n\nContinue to create the reviewed plan?"
  else
    read -r -p "Create reviewed installation plan? [y/N] " answer
    [[ "$answer" =~ ^[Yy]$ ]]
  fi
}

# Aurora installer splash: reuse the same hardcoded Init.mp4 and progress
# contract as the desktop. Playback is non-blocking and optional.
PROGRESS_FILE="${CHIMERA_INSTALLER_PROGRESS_FILE:-/run/chimera/koronos-progress.state}"
mkdir -p "$(dirname "$PROGRESS_FILE")"
if [[ ! -s "$PROGRESS_FILE" ]]; then
  printf '0|Installer|Starting Aurora Installer\n' > "$PROGRESS_FILE"
fi

if [[ -x "$ROOT/aurora/aurora-init-splash.sh" ]]; then
  CHIMERA_INIT_VIDEO="${CHIMERA_INIT_VIDEO:-$ROOT/aurora/assets/init.mp4}" \
    CHIMERA_PROGRESS_FILE="$PROGRESS_FILE" \
    CHIMERA_SPLASH_MAX_SECONDS="${CHIMERA_SPLASH_MAX_SECONDS:-15}" \
    bash "$ROOT/aurora/aurora-init-splash.sh" >/tmp/aurora-installer-splash.log 2>&1 &
  SPLASH_PID=$!
else
  SPLASH_PID=""
fi

installer_progress(){
  local pct="$1" phase="$2" msg="$3"
  printf '%s|%s|%s\n' "$pct" "$phase" "$msg" > "$PROGRESS_FILE"
}

IPV6_ENABLED=false

choose_ipv6() {
  if command -v zenity >/dev/null 2>&1; then
    if zenity --question --title="Network setup" --text="Enable IPv6 for this installation? IPv4/DHCP remains enabled. This records an opt-in in the install plan; the platform network backend applies it after confirmation."; then
      IPV6_ENABLED=true
    fi
  else
    local answer=""
    read -r -p "Enable IPv6 as well as IPv4? [y/N] " answer || true
    [[ "$answer" =~ ^[Yy]$ ]] && IPV6_ENABLED=true
  fi
}

configure_network_first() {
  installer_progress 12 "Network setup" "Detecting network adapters before installation"
  if ! command -v nmcli >/dev/null 2>&1; then
    if command -v nm-connection-editor >/dev/null 2>&1; then
      nm-connection-editor || true
    elif command -v nmtui >/dev/null 2>&1; then
      nmtui connect || true
    else
      echo "[Aurora Installer] NetworkManager tools unavailable; continuing in offline-capable mode."
    fi
    return 0
  fi

  nmcli networking on >/dev/null 2>&1 || true
  local -a devices=()
  mapfile -t devices < <(nmcli -t -f DEVICE,TYPE,STATE device status 2>/dev/null |
    awk -F: '$2 == "ethernet" || $2 == "wifi" { print $1 "|" $2 "|" $3 }')
  if (( ${#devices[@]} == 0 )); then
    if command -v zenity >/dev/null 2>&1; then
      zenity --info --title="Network setup" --text="No Ethernet or Wi-Fi adapter is currently exposed. You can continue offline and configure networking later." || true
    fi
    return 0
  fi

  local selected=""
  if command -v zenity >/dev/null 2>&1; then
    local -a rows=()
    local index=0 device type state
    for entry in "${devices[@]}"; do
      IFS='|' read -r device type state <<< "$entry"
      if (( index == 0 )); then rows+=(TRUE "$device" "$type" "$state")
      else rows+=(FALSE "$device" "$type" "$state"); fi
      index=$((index+1))
    done
    selected="$(zenity --list --radiolist --title="Network setup first" \
      --text="Select the adapter to configure before continuing. IPv4/DHCP is the initial network path; IPv6 remains opt-in." \
      --column="Select" --column="Adapter" --column="Type" --column="State" "${rows[@]}" \
      --width=760 --height=420)" || selected=""
  elif command -v nmtui >/dev/null 2>&1; then
    nmtui connect || true
    return 0
  else
    selected="${devices[0]%%|*}"
  fi

  [[ -n "$selected" ]] || return 0
  local kind
  kind="$(nmcli -t -f DEVICE,TYPE device status | awk -F: -v d="$selected" '$1 == d { print $2; exit }')"
  if [[ "$kind" == "ethernet" ]]; then
    nmcli device connect "$selected" >/dev/null 2>&1 || {
      echo "[Aurora Installer] Ethernet activation failed for $selected; continuing with diagnostics available."
    }
  elif [[ "$kind" == "wifi" ]]; then
    if command -v nmtui >/dev/null 2>&1; then
      nmtui connect || true
    elif command -v nm-connection-editor >/dev/null 2>&1; then
      nm-connection-editor || true
    else
      echo "[Aurora Installer] Wi-Fi needs an interactive secure connection UI (nmtui or nm-connection-editor). No password is collected by this script."
    fi
  fi
  installer_progress 20 "Network setup" "Adapter selection completed; offline installation remains available"
}

installer_progress 8 "Installer" "Detecting hardware"
configure_network_first
choose_ipv6
edition="$(choose_edition)" || {
  [[ -n "${SPLASH_PID:-}" ]] && kill "$SPLASH_PID" 2>/dev/null || true
  exit 0
}
[[ -n "$edition" ]] || exit 0

show_plan "$edition" || {
  if command -v zenity >/dev/null 2>&1; then
    zenity --error --text="Unable to generate the Chimera installation plan."
  fi
  exit 1
}

if confirm_apply; then
  installer_progress 82 "Installer" "Reviewed plan confirmed"
  if command -v zenity >/dev/null 2>&1; then
    zenity --info --title="Chimera II OS Installer"       --text="Installation plan saved to:\n$PLAN\n\nNo disk is erased by this step. The reviewed plan is ready for the signed platform installer backend."
  else
    printf '\nPlan saved: %s\nNo disk was modified.\n' "$PLAN"
  fi
fi


installer_progress 100 "Installer" "Aurora Installer ready"
if [[ -n "${SPLASH_PID:-}" ]]; then
  kill "$SPLASH_PID" 2>/dev/null || true
  wait "$SPLASH_PID" 2>/dev/null || true
fi
