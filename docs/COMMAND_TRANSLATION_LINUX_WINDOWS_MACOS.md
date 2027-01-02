# Command Translation (Linux / Windows / macOS)

Best-effort command translation map for Chimera II OS terminal/tooling.

- Scope: common commands only; **not** a claim of perfect semantic/flag equivalence for every command.
- Unmapped commands should pass through unchanged.
- Source of truth: `system/terminal/command_translation.json`
- CLI translator: `python3 tools/terminal/command_translate.py "<command>" --from linux --to windows`

| Canonical | Linux | macOS (Mac OS X) | Windows | Notes |
|---|---|---|---|---|
| list_files | `ls` | `ls` | `dir` | List directory contents |
| change_dir | `cd` | `cd` | `cd` | Change directory |
| print_working_dir | `pwd` | `pwd` | `cd` | Print current directory |
| copy | `cp` | `cp` | `copy` | Copy files |
| copy_recursive | `cp -R` | `cp -R` | `xcopy /E /I` | Copy directories recursively |
| move | `mv` | `mv` | `move` | Move/rename |
| remove_file | `rm` | `rm` | `del` | Remove file |
| remove_dir | `rm -rf` | `rm -rf` | `rmdir /S /Q` | Remove directory tree |
| make_dir | `mkdir -p` | `mkdir -p` | `mkdir` | Create directory |
| cat | `cat` | `cat` | `type` | Print file contents |
| view_pager | `less` | `less` | `more` | Page through output |
| find_files | `find . -name` | `find . -name` | `dir /S /B` | Find files by name |
| search_text | `grep -R` | `grep -R` | `findstr /S /N` | Search text in files |
| clear_screen | `clear` | `clear` | `cls` | Clear terminal |
| echo | `echo` | `echo` | `echo` | Print text |
| env | `env` | `env` | `set` | Show environment variables |
| set_env | `export` | `export` | `set` | Set environment variable |
| which | `which` | `which` | `where` | Locate command |
| process_list | `ps aux` | `ps aux` | `tasklist` | List processes |
| kill_process | `kill` | `kill` | `taskkill /PID` | Terminate process by id |
| kill_process_force | `kill -9` | `kill -9` | `taskkill /F /PID` | Force terminate process |
| network_config | `ip addr` | `ifconfig` | `ipconfig` | Show network interfaces |
| network_routes | `ip route` | `netstat -rn` | `route print` | Show routes |
| ping | `ping -c 4` | `ping -c 4` | `ping -n 4` | Ping host |
| dns_lookup | `dig` | `dig` | `nslookup` | DNS lookup |
| curl | `curl` | `curl` | `curl` | HTTP transfer |
| download | `wget` | `curl -O` | `curl -O` | Download file |
| archive_extract | `unzip` | `unzip` | `tar -xf` | Extract archive |
| archive_create | `zip -r` | `zip -r` | `tar -a -c -f` | Create archive |
| tar_create | `tar -czf` | `tar -czf` | `tar -czf` | Create tar.gz |
| tar_extract | `tar -xzf` | `tar -xzf` | `tar -xzf` | Extract tar.gz |
| disk_usage | `du -sh` | `du -sh` | `dir /S` | Disk usage (approximate on Windows) |
| disk_free | `df -h` | `df -h` | `wmic logicaldisk get size,freespace,caption` | Free disk space |
| system_info | `uname -a` | `uname -a` | `ver` | System version/info |
| hostname | `hostname` | `hostname` | `hostname` | Host name |
| whoami | `whoami` | `whoami` | `whoami` | Current user |
| permissions | `chmod` | `chmod` | `icacls` | Change permissions/ACL |
| owner | `chown` | `chown` | `icacls /setowner` | Change owner |
| symlink | `ln -s` | `ln -s` | `mklink` | Create symbolic link |
| open_file | `xdg-open` | `open` | `start` | Open file/URL with default app |
| package_install | `apt-get install` | `brew install` | `winget install` | Install package (manager-specific) |
| package_search | `apt-cache search` | `brew search` | `winget search` | Search packages |
| service_list | `systemctl list-units --type=service` | `launchctl list` | `sc query` | List services |
| service_start | `systemctl start` | `launchctl start` | `sc start` | Start service |
| service_stop | `systemctl stop` | `launchctl stop` | `sc stop` | Stop service |
| reboot | `shutdown -r now` | `sudo shutdown -r now` | `shutdown /r /t 0` | Reboot system |
| shutdown | `shutdown -h now` | `sudo shutdown -h now` | `shutdown /s /t 0` | Shutdown system |
| sleep | `sleep` | `sleep` | `timeout /t` | Pause/sleep |
| date | `date` | `date` | `date /t` | Show date/time |
| tail | `tail -n 50` | `tail -n 50` | `powershell -Command Get-Content -Tail 50` | Show file tail |
| head | `head -n 50` | `head -n 50` | `powershell -Command Get-Content -TotalCount 50` | Show file head |
| touch | `touch` | `touch` | `type nul >` | Create empty file / update timestamp |
| list_drives | `lsblk` | `diskutil list` | `wmic logicaldisk get name` | List disks/drives |
| current_user_id | `id` | `id` | `whoami /all` | User identity details |
| text_replace | `sed -i` | `sed -i ''` | `powershell -Command (Get-Content f) -replace 'a','b' \| Set-Content f` | In-place text replace (syntax differs) |
| copy_clipboard | `xclip -selection clipboard` | `pbcopy` | `clip` | Copy stdin to clipboard |
| paste_clipboard | `xclip -selection clipboard -o` | `pbpaste` | `powershell -Command Get-Clipboard` | Paste clipboard |
| superuser | `sudo` | `sudo` | `runas /user:Administrator` | Elevate privileges |
| file_stat | `stat` | `stat` | `dir /Q` | File metadata |
| md5 | `md5sum` | `md5` | `certutil -hashfile` | Hash file (args differ) |
| sha256 | `sha256sum` | `shasum -a 256` | `certutil -hashfile` | Hash file SHA-256 (args differ) |
