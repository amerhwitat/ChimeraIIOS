# Optional HTTP and mail server profiles

This package provides Apache HTTP Server, Postfix SMTP, Dovecot IMAP/POP3 and Apache James as an ASF Java mail-server option.

## Commands

```sh
chimera-server-stack list
chimera-server-stack status
sudo chimera-server-stack install web --dry-run
sudo chimera-server-stack install web
sudo chimera-server-stack install mail
sudo chimera-server-stack enable web
sudo chimera-server-stack disable mail
```

Installation is explicit. The manager itself does not enable services or alter firewall rules. **Distribution package post-install scripts can have their own service-start policy**, so inspect the target distro behavior during installation. Do not expose SMTP/IMAP publicly until TLS, authenticated submission, anti-relay policy, SPF, DKIM, DMARC and reverse DNS are configured.

The shipped Apache, Postfix and Dovecot examples bind to loopback only and are examples, not automatically installed configurations. Apache James is discoverable in the ASF catalog and must be installed from an individually verified official release.

Debian, Fedora and Arch package names are reference metadata. Their ELF binaries and kernel modules are not Koronos-native. Native Koronos ports require the native ABI/runtime, service supervision, privilege separation, networking, and security qualification.
