#!/usr/bin/env bash
set -Eeuo pipefail
CONFIG="${CHIMERA_INSTALLER_LOCALE_FILE:-/etc/chimera/installer-locale.conf}"
mkdir -p "$(dirname "$CONFIG")"
current="en"
[[ ! -r "$CONFIG" ]] || current="$(sed -n 's/^LANG=//p' "$CONFIG" | head -n1)"
if command -v zenity >/dev/null 2>&1; then
  selected="$(zenity --list --title="Language / اللغة" --text="Change installer language / تغيير لغة المثبّت" --column="Locale" --column="Language" en "English" ar "العربية" --width=560 --height=300)" || exit 0
else
  read -r -p "Language [en/ar] (current: $current): " selected
fi
[[ "$selected" == "ar" || "$selected" == "en" ]] || exit 2
printf 'LANG=%s\n' "$selected" > "$CONFIG"
if [[ "$selected" == "ar" ]]; then
  printf 'LANGUAGE=ar\nLC_MESSAGES=ar_JO.UTF-8\nDIRECTION=rtl\n'
else
  printf 'LANGUAGE=en\nLC_MESSAGES=en_US.UTF-8\nDIRECTION=ltr\n'
fi
