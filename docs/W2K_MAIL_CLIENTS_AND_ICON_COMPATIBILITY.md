# Mail clients and Windows 2000 shell icon compatibility

## Open-source clients

The shared mail-client catalog lists Mozilla Thunderbird, GNOME Evolution, GNOME Geary, Claws Mail and KDE KMail, with Debian/Fedora/Arch package names, SPDX identifiers, upstream URLs and supported protocol notes. Thunderbird is the recommended default. Installation is explicit through `koronos-mail install <id>` or `koronos-mail install all`. The manager asks for confirmation before changing the system; `--dry-run` prints the package-manager invocation without executing it, and `--yes` skips the interactive prompt only when explicitly supplied.

`koronos-mail list` lists the catalog and `koronos-mail launch <id>` launches a client only when its executable is installed. The desktop launchers are discoverability entries, not proof of preinstallation.

## Outlook Express reference

The supplied W2K PDF names Outlook Express only as an Exchange-like mail-message drag source/target in a shell integration test. It does not contain Outlook/Outlook Express source code, an implementation, or an original application icon. The `outlook-express` profile is therefore an honest Thunderbird launcher alias for POP3, IMAP, SMTP and NNTP workflows, not Microsoft Outlook, Outlook Express, MAPI, Exchange, or a pixel-perfect UI clone. Shell drag-and-drop must be tested before compatibility is certified.

## Windows 2000 shell icon roles

The PDF contains textual references to placeholders such as `shortcut.bmp`; no embedded icon/bitmap images were extractable from the 18,531-page PDF. The icon-role map uses existing freedesktop icon names and theme fallbacks (Papirus, Adwaita, hicolor and Tango) for familiar Windows 2000 shell roles. It does not redistribute Microsoft-owned artwork. Missing icon-theme assets fall back to the desktop's generic application/folder icon.

## Koronos boundary

These are package-manager integrations for Linux-hosted root filesystems. Native Koronos needs a native GUI/runtime, networking, filesystem and package-provider port before the clients can be claimed as native Koronos applications.
