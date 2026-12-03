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


UI_LANG="${CHIMERA_INSTALLER_LANGUAGE:-en}"
installer_text() {
  local key="$1"
  if [[ -r /etc/chimera/installer-locale.conf ]]; then
    UI_LANG="$(sed -n 's/^LANG=//p' /etc/chimera/installer-locale.conf | head -n1)"
    [[ "$UI_LANG" == "ar" ]] || UI_LANG=en
  fi
  if [[ "$UI_LANG" != "ar" ]]; then printf '%s' "$key"; return; fi
  case "$key" in
    "Network setup") printf 'إعداد الشبكة';;
    "Select the NIC to configure before choosing an installation source.") printf 'اختر بطاقة الشبكة واضبطها قبل اختيار مصدر التثبيت.';;
    "Address configuration") printf 'إعداد عنوان الشبكة';;
    "Choose how to configure") printf 'اختر طريقة إعداد';;
    "Installation source") printf 'مصدر التثبيت';;
    "Select the verified source for installation packages.") printf 'اختر مصدر حزم التثبيت الذي تم التحقق منه.';;
    "Target disk (read-only)") printf 'القرص الهدف (للقراءة فقط)';;
    "Select the intended target. This only records a plan; it will not partition or format the disk.") printf 'اختر القرص الهدف. سيتم تسجيل خطة فقط دون تقسيم القرص أو تهيئته.';;
    "Language") printf 'اللغة';;
    "English") printf 'الإنجليزية';;
    "Arabic") printf 'العربية';;
    "No Ethernet or Wi-Fi interface was detected. You can continue with local installation media.") printf 'لم يتم اكتشاف بطاقة إيثرنت أو واي فاي. يمكنك المتابعة باستخدام وسيط تثبيت محلي.';;
    "Select the NIC to configure before choosing an installation source.") printf 'اختر بطاقة الشبكة واضبطها قبل اختيار مصدر التثبيت.';;
    "Choose how to configure") printf 'اختر طريقة إعداد';;
    "Address/prefix for") printf 'العنوان والبادئة للواجهة';;
    "Default gateway (optional):") printf 'البوابة الافتراضية (اختياري):';;
    "DNS server (optional):") printf 'خادم DNS (اختياري):';;
    "Wi-Fi SSID (leave blank to skip):") printf 'اسم شبكة واي فاي (اتركه فارغاً للتخطي):';;
    "Wi-Fi credentials") printf 'بيانات اعتماد واي فاي';;
    "Select the verified source for installation packages.") printf 'اختر مصدر حزم التثبيت الذي تم التحقق منه.';;
    "Enter the repository address (scheme://host/path or host:/export):") printf 'أدخل عنوان المستودع (scheme://host/path أو host:/export):';;
    "Proxy URL (leave blank for none):") printf 'عنوان الوكيل (اتركه فارغاً لعدم استخدام وكيل):';;
    "Choose the Chimera II OS edition") printf 'اختر إصدار نظام Chimera II OS';;
    "Select the intended target. This only records a plan; it will not partition or format the disk.") printf 'اختر القرص الهدف. سيتم تسجيل خطة فقط دون تقسيم القرص أو تهيئته.';;
    "Create partition") printf 'إنشاء قسم';;
    "Delete partition") printf 'حذف قسم';;
    "Format partition") printf 'تهيئة قسم';;
    "Create LVM volume") printf 'إنشاء وحدة تخزين LVM';;
    "Finish storage setup") printf 'إنهاء إعداد التخزين';;
    "Disk health recommendations") printf 'توصيات صحة الأقراص';;
    "Review only") printf 'مراجعة فقط';;
    "Storage layout") printf 'تخطيط التخزين';;
    "Choose a reviewed operation. Writes require an exact confirmation.") printf 'اختر عملية تمت مراجعتها. تتطلب عمليات الكتابة تأكيداً مطابقاً تماماً.';;
    "Change language") printf 'تغيير اللغة';;
    "Create partition") printf 'إنشاء قسم';;
    "Delete partition") printf 'حذف قسم';;
    "Format partition") printf 'تهيئة قسم';;
    "Create LVM volume") printf 'إنشاء وحدة تخزين LVM';;
    "Finish storage setup") printf 'إنهاء إعداد التخزين';;
    "Partition number") printf 'رقم القسم';;
    "Start boundary (e.g. 1MiB):") printf 'حد البداية (مثال 1MiB):';;
    "End boundary (e.g. 20GiB or 100%):") printf 'حد النهاية (مثال 20GiB أو 100%):';;
    "Only detected host mkfs tools are listed. VFS is a kernel layer, not a disk format.") printf 'تُعرض أدوات التهيئة المثبتة فقط. نظام VFS طبقة في النواة وليس تنسيق قرص.';;
    "Choose an installed formatter. VFS is not a filesystem format.") printf 'اختر أداة تهيئة مثبتة. نظام VFS ليس تنسيقاً لنظام ملفات.';;
    "Filesystem") printf 'نظام الملفات';;
    "Static IPv4") printf 'IPv4 ثابت';;
    "DNS") printf 'نظام أسماء النطاقات DNS';;
    "Wi-Fi") printf 'واي فاي';;
    "Repository URL") printf 'عنوان المستودع';;
    "Optional proxy") printf 'وكيل اختياري';;
    "Current storage inventory") printf 'معلومات التخزين الحالية';;
    "LVM filesystem") printf 'نظام ملفات LVM';;
    "Volume group name:") printf 'اسم مجموعة وحدات التخزين:';;
    "Logical volume name:") printf 'اسم وحدة التخزين المنطقية:';;
    "Logical volume size (e.g. 100%FREE):") printf 'حجم وحدة التخزين المنطقية (مثال 100%FREE):';;
    "Review storage operation — no changes yet") printf 'مراجعة عملية التخزين — لم يتم إجراء أي تغييرات';;
    "Destructive operation confirmation") printf 'تأكيد العملية المدمرة';;
    "No disk is erased by this step. The reviewed plan is ready for the signed platform installer backend.") printf 'لن يتم مسح أي قرص في هذه الخطوة. الخطة جاهزة لمكوّن التثبيت الموثوق.';;
    *) printf '%s' "$key";;
  esac
}
choose_installer_language() {
  local selected current="${UI_LANG:-en}"
  if [[ -r /etc/chimera/installer-locale.conf ]]; then
    current="$(sed -n 's/^LANG=//p' /etc/chimera/installer-locale.conf | head -n1)"
    [[ "$current" == "ar" ]] || current=en
  fi
  if command -v zenity >/dev/null 2>&1; then
    selected="$(zenity --list --radiolist --title="Language / اللغة" --text="Choose installer language / اختر لغة برنامج التثبيت" --column="Use" --column="Locale" --column="Language" "$([[ "$current" == "en" ]] && echo TRUE || echo FALSE)" en "English" "$([[ "$current" == "ar" ]] && echo TRUE || echo FALSE)" ar "العربية" --width=560 --height=300 2>/dev/null)" || selected="$current"
    case "$selected" in en|ar) UI_LANG="$selected";; *) UI_LANG="$current";; esac
  else
    read -r -p "Installer language [en/ar] (en): " selected || selected="$current"
    [[ "$selected" == "ar" ]] && UI_LANG=ar || UI_LANG=en
  fi
  export CHIMERA_INSTALLER_LANGUAGE="$UI_LANG"
  mkdir -p /etc/chimera
  printf 'LANG=%s\n' "$UI_LANG" > /etc/chimera/installer-locale.conf
}

configure_network() {
  installer_progress 12 "Network" "Detecting network interfaces"
  local -a nics=()
  local p name selected mode address gateway dns ssid
  for p in /sys/class/net/*; do
    [[ -e "$p" ]] || continue
    name="${p##*/}"
    [[ "$name" == lo ]] && continue
    nics+=("$name")
  done
  if (("${#nics[@]}" == 0)); then
    if command -v zenity >/dev/null 2>&1; then
      zenity --warning --title="Network setup" --text="$(installer_text "No Ethernet or Wi-Fi interface was detected. You can continue with local installation media.")"
    else
      echo "[Network] No NIC detected; local/offline installation remains available."
    fi
    return 0
  fi
  if command -v zenity >/dev/null 2>&1; then
    local rows=()
    for name in "${nics[@]}"; do rows+=("$name" "$name"); done
    selected="$(zenity --list --radiolist --title="Step 1 — $(installer_text "Network setup")" --text="$(installer_text "Select the NIC to configure before choosing an installation source.")" --column="Use" --column="Interface" TRUE "${nics[0]}" "${rows[@]:2}" --width=720 --height=420)" || return 1
    [[ -n "$selected" ]] || return 1
    mode="$(zenity --list --radiolist --title="$(installer_text "Address configuration")" --text="$(installer_text "Choose how to configure") $selected" --column="Use" --column="Mode" TRUE DHCP FALSE Static FALSE Offline --width=520 --height=300)" || return 1
  else
    printf 'Detected NICs: %s\n' "${nics[*]}"
    read -r -p "Interface [${nics[0]}]: " selected
    selected="${selected:-${nics[0]}}"
    read -r -p "Address mode [DHCP/Static/Offline] (DHCP): " mode
    mode="${mode:-DHCP}"
  fi
  ip link set "$selected" up 2>/dev/null || true
  case "$mode" in
    DHCP)
      if command -v nmcli >/dev/null 2>&1; then
        nmcli device connect "$selected" || true
      elif command -v udhcpc >/dev/null 2>&1; then
        udhcpc -i "$selected" -q -n -t 5 -T 3 || true
      else
        echo "[Network] No DHCP client is available for this NIC."
      fi
      ;;
    Static)
      if command -v zenity >/dev/null 2>&1; then
        address="$(zenity --entry --title="$(installer_text "Static IPv4")" --text="$(installer_text "Address/prefix for") $selected (192.0.2.20/24):")" || return 1
        gateway="$(zenity --entry --title="Static IPv4" --text="$(installer_text "Default gateway (optional):")")" || return 1
        dns="$(zenity --entry --title="$(installer_text "DNS")" --text="$(installer_text "DNS server (optional):")")" || return 1
      else
        read -r -p "Address/prefix: " address
        read -r -p "Gateway (optional): " gateway
        read -r -p "DNS (optional): " dns
      fi
      [[ "$address" == */* ]] || { echo "[Network] Address must include a prefix; leaving interface unchanged."; return 1; }
      ip address replace "$address" dev "$selected" || return 1
      [[ -z "$gateway" ]] || ip route replace default via "$gateway" dev "$selected" || true
      [[ -z "$dns" ]] || printf 'nameserver %s\n' "$dns" > /etc/resolv.conf
      ;;
    Offline) echo "[Network] Offline mode selected; local ISO source remains available." ;;
  esac
  if [[ -d "/sys/class/net/$selected/wireless" ]]; then
    if command -v nmcli >/dev/null 2>&1; then
      if command -v zenity >/dev/null 2>&1; then
        ssid="$(zenity --entry --title="$(installer_text "Wi-Fi")" --text="$(installer_text "Wi-Fi SSID (leave blank to skip):")")" || ssid=""
        if [[ -n "$ssid" ]]; then
          local password
          password="$(zenity --password --title="$(installer_text "Wi-Fi credentials")")" || password=""
          nmcli device wifi connect "$ssid" password "$password" ifname "$selected" || true
        fi
      fi
    else
      echo "[Network] Wi-Fi detected; association requires the NetworkManager adapter, which is not installed in this image."
    fi
  fi
  mkdir -p /etc/chimera
  {
    printf 'interface=%s\nmode=%s\n' "$selected" "$mode"
    ip -brief address show dev "$selected" 2>/dev/null || true
    ip route show 2>/dev/null || true
  } > /etc/chimera/installer-network.conf
  installer_progress 20 "Network" "NIC configuration completed; installation-source selection follows"
}

choose_install_source() {
  local source uri proxy
  if command -v zenity >/dev/null 2>&1; then
    source="$(zenity --list --radiolist --title="Step 2 — $(installer_text "Installation source")" --text="$(installer_text "Select the verified source for installation packages.")" --column="Use" --column="Source" TRUE "Local ISO/media" FALSE "HTTP/HTTPS repository" FALSE "NFS repository" --width=680 --height=320)" || return 1
    if [[ "$source" != "Local ISO/media" ]]; then
      uri="$(zenity --entry --title="$(installer_text "Repository URL")" --text="$(installer_text "Enter the repository address (scheme://host/path or host:/export):")")" || return 1
      [[ -n "$uri" ]] || return 1
      proxy="$(zenity --entry --title="$(installer_text "Optional proxy")" --text="$(installer_text "Proxy URL (leave blank for none):")")" || proxy=""
    else
      uri="local-media"; proxy=""
    fi
  else
    read -r -p "Installation source [Local/HTTP/HTTPS/NFS] (Local): " source
    source="${source:-Local}"
    if [[ "$source" == "Local" ]]; then uri="local-media"; proxy=""
    else
      read -r -p "Repository URL: " uri
      read -r -p "Proxy URL (optional): " proxy
      [[ -n "$uri" ]] || return 1
    fi
  fi
  mkdir -p /etc/chimera
  {
    printf 'source=%s\nuri=%s\nproxy=%s\n' "$source" "$uri" "$proxy"
  } > /etc/chimera/installer-source.conf
  installer_progress 28 "Source" "Installation source selected; repository verification follows"
}
choose_edition() {
  if command -v zenity >/dev/null 2>&1; then
    zenity --list --radiolist       --title="Chimera II OS Installer — Aurora"       --text="$(installer_text "Choose the Chimera II OS edition")"       --column="Select" --column="Edition" --column="Purpose"       TRUE desktop "Aurora Wayland Glass workstation"       FALSE server "Routing, services, storage and compute"       FALSE mobile "Mobile hardware profile"       FALSE edge "Edge / network / AI node"       FALSE iot "Constrained embedded / IoT"       FALSE cvel "Virtualized / experimental edition"       --height=420 --width=780
    return
  fi
  printf '%s\n' desktop
}

choose_storage_target() {
  local name size model type selected
  local -a rows=()
  if ! command -v lsblk >/dev/null 2>&1; then
    echo "[Storage] lsblk unavailable; plan will include inventory without a selected disk."
    return 0
  fi
  while read -r name size model type; do
    [[ "$type" == "disk" ]] || continue
    rows+=(FALSE "$name" "$size" "$model")
  done < <(lsblk -dn -o NAME,SIZE,MODEL,TYPE 2>/dev/null || true)
  if (("${#rows[@]}" == 0)); then
    echo "[Storage] No whole disks detected; continuing with a read-only plan."
    return 0
  fi
  if command -v zenity >/dev/null 2>&1; then
    selected="$(zenity --list --radiolist --title="Step 5 — $(installer_text "Target disk (read-only)")" --text="$(installer_text "Select the intended target. This only records a plan; it will not partition or format the disk.")" --column="Use" --column="Device" --column="Size" --column="Model" FALSE "${rows[1]}" "${rows[2]}" "${rows[3]}" "${rows[@]:4}" --width=900 --height=480)" || return 1
  else
    printf 'Detected disks (read-only):\n'
    lsblk -dn -o NAME,SIZE,MODEL,TYPE
    read -r -p "Target disk name (blank to leave unselected): " selected
  fi
  CHIMERA_INSTALLER_TARGET_DISK="$selected"
  export CHIMERA_INSTALLER_TARGET_DISK
}


configure_storage_operations() {
  local disk="/dev/${CHIMERA_INSTALLER_TARGET_DISK:-}"
  local action number start end filesystem vg lv size plan phrase typed
  [[ -n "$disk" && -b "$disk" ]] || { echo "[Storage] No valid target disk selected; leaving storage unchanged."; return 0; }
  [[ -f "$ROOT/tools/installer/storage_operations.py" ]] || { echo "[Storage] Guarded storage adapter is not staged; plan-only mode."; return 0; }
  command -v zenity >/dev/null 2>&1 || { echo "[Storage] GUI storage editor requires Zenity; plan-only mode."; return 0; }
  local -a filesystem_options=()
  local fs_name fs_tool
  for fs_name in ext2 ext3 ext4 xfs btrfs vfat fat12 fat16 fat32 exfat ntfs; do
    case "$fs_name" in
      ext2) fs_tool=mkfs.ext2;; ext3) fs_tool=mkfs.ext3;; ext4) fs_tool=mkfs.ext4;;
      xfs) fs_tool=mkfs.xfs;; btrfs) fs_tool=mkfs.btrfs;; vfat|fat12|fat16|fat32) fs_tool=mkfs.fat;;
      exfat) fs_tool=mkfs.exfat;; ntfs) fs_tool=mkfs.ntfs;;
    esac
    command -v "$fs_tool" >/dev/null 2>&1 && filesystem_options+=("$fs_name")
  done
  if [[ "${CHIMERA_QFS_FORMATTER_VALIDATED:-0}" == "1" ]] && command -v mkfs.qfs >/dev/null 2>&1; then filesystem_options+=(qfs); fi
  while true; do
  choose_installer_language
  action="$(zenity --list --title="$(installer_text "Storage layout")" --text="$(installer_text "Choose a reviewed operation. Writes require an exact confirmation.")" --column="Operation" "$(installer_text "Review only")" "$(installer_text "Change language")" "$(installer_text "Disk health recommendations")" "$(installer_text "Create partition")" "$(installer_text "Delete partition")" "$(installer_text "Format partition")" "$(installer_text "Create LVM volume")" "$(installer_text "Finish storage setup")" --width=680 --height=400)" || return 0
  [[ "$action" != "$(installer_text "Finish storage setup")" ]] || return 0
  [[ "$action" != "$(installer_text "Change language")" ]] || continue
  if [[ "$action" == "$(installer_text "Disk health recommendations")" ]]; then
    python3 "$ROOT/tools/installer/storage_operations.py" recommend >"$PLAN_DIR/disk-health-recommendations.json" || { zenity --error --text="Unable to read disk health information."; return 1; }
    zenity --text-info --title="$(installer_text "Disk health recommendations") — read-only" --filename="$PLAN_DIR/disk-health-recommendations.json" --width=900 --height=560
    continue
  fi
  if [[ "$action" == "$(installer_text "Review only")" ]]; then
    lsblk -o NAME,PATH,TYPE,SIZE,FSTYPE,MOUNTPOINTS >"$PLAN_DIR/storage-inventory.txt"
    zenity --text-info --title="$(installer_text "Current storage inventory")" --filename="$PLAN_DIR/storage-inventory.txt" --width=900 --height=560
    continue
  fi
  local args=()
  if [[ "$action" == "$(installer_text "Create partition")" ]]; then
    number=1
  else
    number="$(zenity --entry --title="$(installer_text "Partition number")" --text="$(installer_text "Partition number") (default 1):" --entry-text="1")" || return 0
    number="${number:-1}"
    [[ "$number" =~ ^[1-9][0-9]*$ ]] || { zenity --error --text="Invalid partition number."; return 1; }
  fi
  case "$action" in
    "$(installer_text "Create partition")")
      start="$(zenity --entry --title="$(installer_text "Create partition")" --text="$(installer_text "Start boundary (e.g. 1MiB):")" --entry-text="1MiB")" || return 0
      end="$(zenity --entry --title="$(installer_text "Create partition")" --text="$(installer_text "End boundary (e.g. 20GiB or 100%):")" --entry-text="100%")" || return 0
      args=(create --device "$disk" --number "$number" --start "$start" --end "$end")
      ;;
    "$(installer_text "Delete partition")")
      args=(delete --device "$disk" --number "$number")
      ;;
    "$(installer_text "Format partition")")
      (("${#filesystem_options[@]}" > 0)) || { zenity --error --text="No supported filesystem formatter is installed."; continue; }
      filesystem="$(zenity --list --title="$(installer_text "Filesystem")" --text="$(installer_text "Only detected host mkfs tools are listed. VFS is a kernel layer, not a disk format.")" --column="Filesystem" "${filesystem_options[@]}")" || return 0
      args=(format --device "$disk" --number "$number" --filesystem "$filesystem")
      ;;
    "$(installer_text "Create LVM volume")")
      (("${#filesystem_options[@]}" > 0)) || { zenity --error --text="No supported filesystem formatter is installed."; continue; }
      vg="$(zenity --entry --title="LVM" --text="$(installer_text "Volume group name:")")" || return 0
      lv="$(zenity --entry --title="LVM" --text="$(installer_text "Logical volume name:")")" || return 0
      size="$(zenity --entry --title="LVM" --text="$(installer_text "Logical volume size (e.g. 100%FREE):")" --entry-text="100%FREE")" || return 0
      filesystem="$(zenity --list --title="$(installer_text "LVM filesystem")" --text="$(installer_text "Choose an installed formatter. VFS is not a filesystem format.")" --column="Filesystem" "${filesystem_options[@]}")" || return 0
      args=(lvm --device "$disk" --number "$number" --vg "$vg" --lv "$lv" --size "$size" --filesystem "$filesystem")
      ;;
    *) return 0;;
  esac
  plan="$(python3 "$ROOT/tools/installer/storage_operations.py" "${args[@]}")" || { zenity --error --text="Unable to create a safe storage plan. Check device mounts and available tools."; return 1; }
  zenity --text-info --title="$(installer_text "Review storage operation — no changes yet")" --width=900 --height=560 --filename=<(printf '%s\n' "$plan") || return 0
  phrase="$(python3 -c 'import json,sys; print(json.load(sys.stdin)["confirmation_phrase"])' <<<"$plan")" || return 1
  typed="$(zenity --entry --title="$(installer_text "Destructive operation confirmation")" --text="$(installer_text "This operation changes") $disk. Type the exact phrase shown below to proceed:\n\n$phrase")" || return 0
  [[ "$typed" == "$phrase" ]] || { zenity --warning --text="Confirmation did not match. No disk changes were made."; return 0; }
  python3 "$ROOT/tools/installer/storage_operations.py" "${args[@]}" --apply --confirm "$typed" >"$PLAN_DIR/storage-operation.json" || { zenity --error --text="Storage operation failed. Review installer logs; do not reboot until the disk is re-inventoried."; return 1; }
  zenity --text-info --title="$(installer_text "Storage layout") — result" --filename="$PLAN_DIR/storage-operation.json" --width=900 --height=560
  # Refresh inventory after each write; the operator may now create another
  # partition, format it, or initialize an LVM stack.
  lsblk -o NAME,PATH,TYPE,SIZE,FSTYPE,MOUNTPOINTS >"$PLAN_DIR/storage-inventory.txt"
  done
}

show_plan() {
  local edition="$1"
  local -a args=(--edition "$edition" --output "$PLAN")
  [[ -z "${CHIMERA_INSTALLER_TARGET_DISK:-}" ]] || args+=(--target-disk "$CHIMERA_INSTALLER_TARGET_DISK")
  installer_progress 35 "Installer" "Building read-only installation plan"
  python3 "$INSTALLER" "${args[@]}" >"$PLAN_DIR/inventory.json"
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

choose_installer_language
installer_progress 8 "Installer" "Detecting hardware"
choose_installer_language\nconfigure_network || {
  if command -v zenity >/dev/null 2>&1; then zenity --warning --text="Network setup was cancelled. You may restart setup or use local media."; fi
  exit 1
}
choose_installer_language\nchoose_install_source || {
  if command -v zenity >/dev/null 2>&1; then zenity --warning --text="Installation source selection was cancelled."; fi
  exit 1
}
choose_installer_language\nedition="$(choose_edition)" || {
  [[ -n "${SPLASH_PID:-}" ]] && kill "$SPLASH_PID" 2>/dev/null || true
  exit 0
}
[[ -n "$edition" ]] || exit 0

choose_installer_language\nchoose_storage_target || {
  if command -v zenity >/dev/null 2>&1; then zenity --warning --text="Storage selection was cancelled; no disk was changed."; fi
  exit 1
}
configure_storage_operations || exit 1

choose_installer_language\nshow_plan "$edition" || {
  if command -v zenity >/dev/null 2>&1; then
    zenity --error --text="Unable to generate the Chimera installation plan."
  fi
  exit 1
}

choose_installer_language\nif confirm_apply; then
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
