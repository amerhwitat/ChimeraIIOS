# Optional Arabic command aliases for POSIX-compatible interactive shells.
# Enable per user with CHIMERA_ARABIC_COMMANDS=1; canonical commands remain available.
[ "${CHIMERA_ARABIC_COMMANDS:-0}" = "1" ] || return 0 2>/dev/null || exit 0
alias 'عرض=ls --color=auto'
alias 'ملفات=find . -type f'
alias 'مجلدات=find . -type d'
alias 'نسخ=cp -i'
alias 'نقل=mv -i'
alias 'حذف=rm -i'
alias 'إنشاء_مجلد=mkdir -p'
alias 'مسار=pwd'
alias 'بحث=grep --color=auto'
alias 'عمليات=ps aux'
alias 'ذاكرة=free -h'
alias 'شبكة=ip'
alias 'مساعدة_عربية=printf "عرض=ls ملفات=find مجلدات=find نسخ=cp نقل=mv حذف=rm إنشاء_مجلد=mkdir مسار=pwd بحث=grep عمليات=ps ذاكرة=free شبكة=ip\\n"'
