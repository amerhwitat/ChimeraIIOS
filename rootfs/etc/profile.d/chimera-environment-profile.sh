# Source the validated Chimera user-session environment profile.
# Values are JSON-decoded and shell-quoted by Python; only the explicit allowlist
# is exported. This does not modify systemd services or already-running processes.
_chimera_env_profile=/var/lib/chimera/environment-profile.json
if [ -r "$_chimera_env_profile" ] && command -v python3 >/dev/null 2>&1; then
  eval "$(python3 - "$_chimera_env_profile" <<'PY'
import json, shlex, sys
allowed = {"LANG", "LC_ALL", "TZ", "EDITOR", "VISUAL", "PAGER",
           "CHIMERA_DESKTOP_PROFILE", "CHIMERA_TERMINAL", "CHIMERA_SHELL"}
try:
    with open(sys.argv[1], encoding="utf-8") as f:
        values = json.load(f).get("variables", {})
    for key, value in values.items():
        if key in allowed and isinstance(value, str) and len(value) <= 512 and not any(c in value for c in "\r\n\0"):
            print("export " + key + "=" + shlex.quote(value))
except (OSError, ValueError, TypeError):
    pass
PY
)"
fi
unset _chimera_env_profile
