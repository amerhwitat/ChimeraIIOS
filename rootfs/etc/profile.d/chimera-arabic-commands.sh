# Optional Arabic command aliases for POSIX-compatible interactive shells.
# UTF-8 locale is preserved; canonical command names remain available.
if [ "${CHIMERA_UTF8_SHELL:-1}" = "1" ]; then
  export LANG="${LANG:-C.UTF-8}"
  export LC_CTYPE="${LC_CTYPE:-C.UTF-8}"
fi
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
alias 'عرض_مخفي=ls -la'
alias 'إنشاء_ملف=touch'
alias 'قراءة=cat'
alias 'أول_الأسطر=head'
alias 'آخر_الأسطر=tail'
alias 'عدد_الأسطر=wc -l'
alias 'فرز=sort'
alias 'تاريخ=date'
alias 'هوية=id'
alias 'مستخدم=whoami'
alias 'اسم_الجهاز=hostname'
alias 'مساحة_الأقراص=df -h'
alias 'الأقراص=lsblk'
alias 'المنافذ=ss -tulpn'
alias 'اتصال=ping -c 4'
alias 'ضغط=tar -czf'
alias 'فك_ضغط=tar -xzf'
alias 'مساعدة_عربية=printf "الأوامر العربية: عرض ملفات مجلدات نسخ نقل حذف إنشاء_مجلد مسار بحث عمليات ذاكرة شبكة عرض_مخفي إنشاء_ملف قراءة أول_الأسطر آخر_الأسطر عدد_الأسطر فرز تاريخ هوية مستخدم اسم_الجهاز مساحة_الأقراص الأقراص المنافذ اتصال ضغط فك_ضغط\\n"'
