# Optional Arabic command vocabulary for POSIX-compatible interactive shells.
# Enable per user with CHIMERA_ARABIC_COMMANDS=1; canonical commands remain available.
[ "${CHIMERA_ARABIC_COMMANDS:-0}" = "1" ] || return 0 2>/dev/null || exit 0
عرض() { command ls --color=auto "$@"; }
ملفات() { command find "${1:-.}" -type f; }
مجلدات() { command find "${1:-.}" -type d; }
نسخ() { command cp -i "$@"; }
نقل() { command mv -i "$@"; }
حذف() { command rm -i "$@"; }
إنشاء_مجلد() { command mkdir -p "$@"; }
مسار() { command pwd "$@"; }
بحث() { command grep --color=auto "$@"; }
عمليات() { command ps aux "$@"; }
ذاكرة() { command free -h "$@"; }
شبكة() { command ip "$@"; }
مساعدة_عربية() {
  printf '%s\n' 'عرض=ls ملفات=find -type f مجلدات=find -type d نسخ=cp -i نقل=mv -i حذف=rm -i إنشاء_مجلد=mkdir -p مسار=pwd بحث=grep عمليات=ps ذاكرة=free شبكة=ip'
}
