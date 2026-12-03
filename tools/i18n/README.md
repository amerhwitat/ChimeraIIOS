# Arabic command launchers

The canonical command names remain available. The reviewed registry in
`config/i18n/arabic-command-aliases.json` can be turned into executable UTF-8
launcher scripts during rootfs staging:

```sh
python3 tools/i18n/build_arabic_commands.py --destdir "$DESTDIR"
```

This writes only allowlisted wrappers under `$DESTDIR/usr/bin`. It does not
download, compile, overwrite canonical commands, or run arbitrary shell text.
Interactive shell aliases are separately opt-in via
`CHIMERA_ARABIC_COMMANDS=1`. Destructive Arabic commands retain interactive
confirmation (`rm -i`).
