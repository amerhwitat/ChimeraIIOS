# Optional HTTP and mail server profiles

Provides opt-in Apache HTTP Server, Postfix SMTP and Dovecot IMAP/POP3 roles. Apache James is catalogued as the ASF Java mail-server option.

Commands:
```sh
chimera-server-stack list
chimera-server-stack status
sudo chimera-server-stack install web --dry-run
sudo chimera-server-stack install web
sudo chimera-server-stack install mail
sudo chimera-server-stack enable web
sudo chimera-server-stack disable mail
```

Install does not enable services or alter firewall rules. Package post-install scripts may have distro-specific behavior. Configure TLS, DNS, authenticated submission, anti-relay, SPF, DKIM, DMARC and reverse DNS before public mail delivery.

Debian, Fedora and Arch package names are references only. Their binaries are not copied into Koronos. A native Koronos port requires its own ABI/runtime, service supervision, privilege separation, networking and security qualification.
