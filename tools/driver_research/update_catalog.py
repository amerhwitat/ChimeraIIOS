#!/usr/bin/env python3
"""Refresh a provenance-only NIC source index from allowlisted public GitHub paths.

This tool downloads repository metadata only. It never downloads, builds, or executes
driver source, firmware, binaries, or install scripts.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import os
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

API = "https://api.github.com"
ALLOWLIST = {
    "torvalds/linux": {
        "license_policy": "per-file SPDX; inspect every file before reuse",
        "paths": [
            "drivers/net/ethernet/realtek",
            "drivers/net/ethernet/intel/e1000e",
            "drivers/net/ethernet/intel/igb",
            "drivers/net/ethernet/intel/igc",
            "drivers/net/ethernet/intel/ixgbe",
            "drivers/net/ethernet/intel/i40e",
            "drivers/net/vmxnet3",
            "drivers/net/ethernet/broadcom",
            "drivers/net/ethernet/atheros/alx",
            "drivers/net/virtio_net.c",
            "drivers/net/usb",
            "drivers/net/wireless/intel/iwlwifi",
            "drivers/net/wireless/ath",
            "drivers/net/wireless/realtek",
            "drivers/net/wireless/mediatek/mt76",
            "drivers/net/wireless/broadcom",
        ],
    },
    "microsoft/Windows-driver-samples": {
        "license_policy": "repository and per-file license review required",
        "paths": ["network"],
    },
}
REFERENCE_DOCS = [
    {"platform": "Windows", "url": "https://learn.microsoft.com/en-us/windows-hardware/manufacture/desktop/inbox-network-drivers"},
    {"platform": "Windows", "url": "https://learn.microsoft.com/en-us/windows-hardware/drivers/network/using-the-network-driver-design-guide"},
    {"platform": "macOS", "url": "https://developer.apple.com/documentation/NetworkingDriverKit"},
    {"platform": "macOS", "url": "https://developer.apple.com/documentation/PCIDriverKit"},
    {"platform": "Linux", "url": "https://docs.kernel.org/networking/"},
]


def api_json(url: str, timeout: int = 25) -> object:
    if not url.startswith(API + "/"):
        raise ValueError("only the GitHub API host is allowed")
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "ChimeraIIOS-DriverResearch/1",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    request = Request(url, headers=headers)
    for attempt in range(3):
        try:
            with urlopen(request, timeout=timeout) as response:
                return json.loads(response.read(8 * 1024 * 1024 + 1))
        except HTTPError as exc:
            if exc.code in (403, 429) and attempt < 2:
                time.sleep(2 ** attempt)
                continue
            raise
        except URLError:
            if attempt == 2:
                raise
            time.sleep(2 ** attempt)
    raise RuntimeError("GitHub API retries exhausted")


def collect() -> dict:
    records = []
    request_count = 0
    max_requests = 500
    max_records = 20000
    visited: set[str] = set()

    def walk(repository: str, commit_sha: str, path: str, license_policy: str, depth: int = 0) -> None:
        nonlocal request_count
        if path in visited or depth > 12 or len(records) >= max_records:
            return
        visited.add(path)
        request_count += 1
        if request_count > max_requests:
            records.append({"repository": repository, "commit": commit_sha,
                            "path": path, "status": "request-budget-exhausted"})
            return
        url = f"{API}/repos/{repository}/contents/{quote(path, safe='/')}?ref={commit_sha}"
        try:
            result = api_json(url)
        except HTTPError as exc:
            records.append({"repository": repository, "commit": commit_sha,
                            "path": path, "status": "unavailable", "http_status": exc.code})
            return
        items = result if isinstance(result, list) else [result]
        for item in items:
            kind = item.get("type")
            item_path = item.get("path")
            if not item_path:
                continue
            if kind == "dir":
                walk(repository, commit_sha, item_path, license_policy, depth + 1)
            elif kind == "file" and item.get("name", "").endswith((".c", ".h", ".S", ".rst", ".md")):
                records.append({
                    "repository": repository, "commit": commit_sha,
                    "path": item_path, "name": item.get("name"),
                    "blob_sha": item.get("sha"), "size": item.get("size"),
                    "html_url": item.get("html_url"),
                    "license_policy": license_policy,
                    "status": "metadata-only-review-required",
                })
                if len(records) >= max_records:
                    break

    for repository, spec in sorted(ALLOWLIST.items()):
        repo_meta = api_json(f"{API}/repos/{repository}")
        default_branch = repo_meta["default_branch"]
        commit = api_json(f"{API}/repos/{repository}/commits/{default_branch}")
        commit_sha = commit["sha"]
        for path in spec["paths"]:
            walk(repository, commit_sha, path, spec["license_policy"])

    return {
        "schema": "koronos-driver-research-index/v1",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "policy": {
            "metadata_only": True,
            "recursive_directory_walk": True,
            "max_requests": max_requests,
            "max_records": max_records,
            "allowlisted_sources_only": True,
            "never_execute_downloaded_content": True,
            "license_review_per_file": True,
            "no_binary_or_firmware_download": True,
            "human_approval_required_for_port_or_install": True,
        },
        "reference_docs": REFERENCE_DOCS,
        "sources": records,
    }

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("build/driver-research/catalog.json"))
    args = parser.parse_args(argv)
    catalog = collect()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(catalog, indent=2) + "\n", encoding="utf-8")
    print(f"Indexed {len(catalog['sources'])} metadata records into {args.output}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (HTTPError, URLError, TimeoutError, ValueError, KeyError) as error:
        print(f"driver research failed safely: {error}", file=sys.stderr)
        raise SystemExit(2)
