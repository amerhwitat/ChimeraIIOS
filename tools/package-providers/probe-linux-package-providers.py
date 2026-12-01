#!/usr/bin/env python3
"""Read-only Linux distro/package-manager/repository-config inventory for ChimeraIIOS."""
from __future__ import annotations

import glob
import json
import os
import platform
import shutil
from pathlib import Path

MANAGERS = {
    "apt": ["apt", "apt-get", "apt-cache"],
    "dpkg-database": ["dpkg"],
    "rpm-database": ["rpm"],
    "dnf": ["dnf", "dnf5", "yum"],
    "zypper": ["zypper"],
    "pacman": ["pacman"],
    "apk": ["apk"],
    "portage": ["emerge", "emaint", "equery"],
    "xbps": ["xbps-install", "xbps-query"],
    "eopkg": ["eopkg"],
    "slackware": ["installpkg", "upgradepkg", "slackpkg"],
    "nix": ["nix", "nix-env", "nix-channel"],
    "guix": ["guix"],
    "urpmi": ["urpmi", "urpmq"],
    "opkg": ["opkg"],
    "swupd": ["swupd"],
    "rpm-ostree": ["rpm-ostree"],
    "ostree": ["ostree"],
    "bootc": ["bootc"],
    "apt-rpm": ["apt-rpm"],
    "slackpkg": ["slackpkg", "slapt-get", "slapt-src"],
    "entropy": ["equo", "entropy"],
    "luet": ["luet"],
    "kiss": ["kiss"],
    "crux-pkgutils": ["pkgadd", "pkgrm", "pkginfo"],
    "tinycore": ["tce-load", "tce-status"],
    "aosc-oma": ["oma"],
    "lunar": ["lunar", "lin"],
    "gobo-compile": ["Compile"],
    "tazpkg": ["tazpkg"],
    "sorcery": ["sorcery"],
    "flatpak": ["flatpak"],
    "snap": ["snap"],
    "appimage": ["appimagetool", "appimage"],
    "brew": ["brew"],
    "conda": ["conda", "mamba"],
}

CONFIG_GLOBS = [
    "/etc/apt/sources.list", "/etc/apt/sources.list.d/*",
    "/etc/yum.repos.d/*.repo", "/etc/dnf/dnf.conf",
    "/etc/zypp/repos.d/*.repo", "/etc/zypp/zypp.conf",
    "/etc/pacman.conf", "/etc/pacman.d/mirrorlist",
    "/etc/apk/repositories", "/etc/apk/world",
    "/etc/portage/repos.conf/*", "/etc/portage/repos.conf",
    "/etc/xbps.d/*.conf", "/usr/share/xbps.d/*.conf",
    "/etc/eopkg/*", "/etc/slackpkg/mirrors",
    "/etc/nix/nix.conf", "/etc/guix/*",
    "/etc/urpmi/urpmi.cfg", "/etc/opkg/*.conf",
    "/etc/swupd/*", "/etc/tazpkg/*", "/etc/sorcery/*",
    "/etc/rpm-ostreed.conf", "/etc/ostree/remotes.d/*",
    "/etc/containers/registries.conf", "/etc/bootc/*",
    "/etc/apt/sources.list.d/*.sources", "/etc/slapt-get/slapt-sources",
    "/etc/luet/luet.yaml", "/etc/kiss/*", "/etc/pkgmk.conf",
    "/etc/sysconfig/lunar/*", "/var/lib/flatpak/repo/config",
    "/etc/flatpak/remotes.d/*", "/var/lib/flatpak/repo/config",
    "/etc/snap/snapcraft.yaml",
]

def read_os_release():
    data = {}
    for filename in ("/etc/os-release", "/usr/lib/os-release"):
        try:
            lines = Path(filename).read_text(encoding="utf-8", errors="replace").splitlines()
            for line in lines:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, value = line.split("=", 1)
                data[key] = value.strip().strip('"').strip("'")
            if data:
                return data
        except OSError:
            continue
    return data

def main():
    osr = read_os_release()
    detected = {}
    for manager, commands in MANAGERS.items():
        found = {cmd: shutil.which(cmd) for cmd in commands}
        found = {cmd: path for cmd, path in found.items() if path}
        if found:
            detected[manager] = found

    configs = []
    seen = set()
    for pattern in CONFIG_GLOBS:
        for item in glob.glob(pattern):
            path = str(Path(item))
            if path in seen or not Path(path).is_file():
                continue
            seen.add(path)
            try:
                st = Path(path).stat()
                configs.append({
                    "path": path,
                    "readable": os.access(path, os.R_OK),
                    "size_bytes": st.st_size,
                })
            except OSError:
                configs.append({"path": path, "readable": False})

    output = {
        "schema_version": 1,
        "mode": "read-only-probe",
        "os": {
            "id": osr.get("ID"),
            "id_like": osr.get("ID_LIKE", "").split(),
            "name": osr.get("NAME"),
            "pretty_name": osr.get("PRETTY_NAME"),
            "version_id": osr.get("VERSION_ID"),
            "version_codename": osr.get("VERSION_CODENAME"),
        },
        "architecture": {
            "machine": platform.machine(),
            "bits": platform.architecture()[0],
        },
        "package_managers": detected,
        "repository_configuration_files": sorted(configs, key=lambda x: x["path"]),
        "limitations": [
            "Presence of a command does not prove that its repositories are configured or reachable.",
            "Configuration paths are inventoried, not parsed or executed.",
            "No repository refresh, network access, key enrollment, package query or package transaction is performed.",
            "Universal application managers are reported separately from native system package managers.",
            "Image-based and transactional systems (rpm-ostree, OSTree, bootc) are reported separately from mutable RPM frontends.",
            "Detection is best-effort; manager presence does not establish supported adapter semantics or a usable repository.",
        ],
    }
    print(json.dumps(output, indent=2, sort_keys=True))

if __name__ == "__main__":
    main()
