#!/usr/bin/env python3
import json
import os
import subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "foreign-source")
os.makedirs(OUT, exist_ok=True)

# Linux v7.2.2 source commit. Its top-level Makefile declares
# VERSION=7, PATCHLEVEL=2, SUBLEVEL=2.
LINUX_V7_2_2_REVISION = "52c36105f76e96b638152a42e735f2e7767ed946"

SOURCES = [
    ("linux", "https://github.com/torvalds/linux.git"),
    ("windows-driver-samples", "https://github.com/microsoft/Windows-driver-samples.git"),
    ("windows-rust-driver-samples", "https://github.com/microsoft/Windows-rust-driver-samples.git"),
]


def configure_windows_driver_sample_checkout(git_dir):
    # One INF declares a working-tree-encoding that does not match its blob.
    # Override only this local checkout attribute; never alter the Git object.
    info = os.path.join(git_dir, "info")
    os.makedirs(info, exist_ok=True)
    with open(os.path.join(info, "attributes"), "w", encoding="utf-8") as f:
        f.write("network/netadaptercx/netvadapter/km/netvadapter.inf -working-tree-encoding\n")


def checkout_pinned_linux(dst):
    subprocess.run(
        ["git", "-C", dst, "fetch", "--depth=1", "origin", LINUX_V7_2_2_REVISION],
        check=True,
    )
    subprocess.run(
        ["git", "-C", dst, "checkout", "--detach", LINUX_V7_2_2_REVISION],
        check=True,
    )
    revision = subprocess.check_output(
        ["git", "-C", dst, "rev-parse", "HEAD"], text=True
    ).strip()
    if revision != LINUX_V7_2_2_REVISION:
        raise RuntimeError(f"Linux source pin mismatch: {revision}")
    return revision


rows = []
for name, url in SOURCES:
    dst = os.path.join(OUT, name)
    git_dir = os.path.join(dst, ".git")

    if not os.path.isdir(git_dir):
        clone = ["git", "clone", "--depth=1", "--filter=blob:none"]
        if name in ("linux", "windows-driver-samples"):
            clone.append("--no-checkout")
        clone.extend([url, dst])
        subprocess.run(clone, check=True)
        git_dir = os.path.join(dst, ".git")

    if name == "linux":
        revision = checkout_pinned_linux(dst)
        row = {
            "name": name,
            "url": url,
            "version": "7.2.2",
            "requested_ref": LINUX_V7_2_2_REVISION,
            "revision": revision,
            "license": "GPL-2.0-only",
            "mode": "source-reference",
        }
    else:
        if name == "windows-driver-samples":
            configure_windows_driver_sample_checkout(git_dir)
        subprocess.run(["git", "-C", dst, "fetch", "--depth=1", "origin"], check=False)
        subprocess.run(["git", "-C", dst, "reset", "--hard", "origin/HEAD"], check=False)
        if name == "windows-driver-samples":
            subprocess.run(["git", "-C", dst, "checkout", "-f", "HEAD"], check=False)
        revision = subprocess.check_output(
            ["git", "-C", dst, "rev-parse", "HEAD"], text=True
        ).strip()
        row = {"name": name, "url": url, "revision": revision, "mode": "source-reference"}

    rows.append(row)

# Apple DriverKit is an SDK/API reference and is not redistributed by this script.
rows.append({
    "name": "apple-driverkit",
    "url": "https://developer.apple.com/documentation/driverkit",
    "mode": "reference-only",
    "reason": "Apple SDK, signing and entitlement requirements",
})
rows.append({
    "name": "apple-system-extensions",
    "url": "https://developer.apple.com/documentation/SystemExtensions",
    "mode": "reference-only",
    "reason": "Apple SDK, signing and entitlement requirements",
})

with open(os.path.join(ROOT, "manifests", "acquired-driver-sources.json"), "w", encoding="utf-8") as f:
    json.dump({"schema": "chimera-acquired-driver-sources-v1", "sources": rows}, f, indent=2)
print(json.dumps({"acquired": len(rows), "linux_revision": LINUX_V7_2_2_REVISION}))
