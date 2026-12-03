#!/usr/bin/env python3
"""Refresh a provenance-first NIC driver research catalog from GitHub.

This tool retrieves upstream commit metadata only. It does not download,
compile, install, bind, or trust driver code. Every result remains a candidate
until license, source, HAL ABI, security, and hardware qualification reviews.
"""
from __future__ import annotations
import argparse
import json
import re
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

API = "https://api.github.com"
SOURCES = (
    {"id":"linux-e1000e","driver":"e1000e","repo":"torvalds/linux","path":"drivers/net/ethernet/intel/e1000e","pci_vendors":["8086"]},
    {"id":"linux-igb","driver":"igb","repo":"torvalds/linux","path":"drivers/net/ethernet/intel/igb","pci_vendors":["8086"]},
    {"id":"linux-igc","driver":"igc","repo":"torvalds/linux","path":"drivers/net/ethernet/intel/igc","pci_vendors":["8086"]},
    {"id":"linux-ixgbe","driver":"ixgbe","repo":"torvalds/linux","path":"drivers/net/ethernet/intel/ixgbe","pci_vendors":["8086"]},
    {"id":"linux-i40e","driver":"i40e","repo":"torvalds/linux","path":"drivers/net/ethernet/intel/i40e","pci_vendors":["8086"]},
    {"id":"linux-ice","driver":"ice","repo":"torvalds/linux","path":"drivers/net/ethernet/intel/ice","pci_vendors":["8086"]},
    {"id":"linux-r8169","driver":"r8169","repo":"torvalds/linux","path":"drivers/net/ethernet/realtek/r8169","pci_vendors":["10ec"]},
    {"id":"linux-tg3","driver":"tg3","repo":"torvalds/linux","path":"drivers/net/ethernet/broadcom/tg3","pci_vendors":["14e4"]},
    {"id":"linux-virtio-net","driver":"virtio_net","repo":"torvalds/linux","path":"drivers/net/virtio_net.c","pci_vendors":["1af4"]},
    {"id":"linux-vmxnet3","driver":"vmxnet3","repo":"torvalds/linux","path":"drivers/net/vmxnet3","pci_vendors":["15ad"]}
)

def github_json(path: str) -> object:
    url = API + path
    request = urllib.request.Request(url, headers={
        "Accept":"application/vnd.github+json",
        "User-Agent":"Koronos-Driver-Catalog-Research/1",
        "X-GitHub-Api-Version":"2022-11-28"
    })
    with urllib.request.urlopen(request, timeout=20) as response:
        final = urllib.parse.urlparse(response.geturl())
        if final.scheme != "https" or final.hostname != "api.github.com":
            raise ValueError("GitHub API redirected outside the pinned API origin")
        return json.loads(response.read().decode("utf-8"))

def research_source(source: dict, fetch=github_json) -> dict:
    query = urllib.parse.urlencode({"path":source["path"],"per_page":1})
    commits = fetch(f"/repos/{source['repo']}/commits?{query}")
    if not isinstance(commits, list) or not commits:
        raise ValueError(f"No upstream commit metadata for {source['id']}")
    commit = commits[0]
    sha = str(commit.get("sha", ""))
    if not re.fullmatch(r"[0-9a-fA-F]{40}", sha):
        raise ValueError(f"Invalid immutable commit SHA for {source['id']}")
    details = commit.get("commit", {})
    author = details.get("author", {})
    return {
        **source,
        "upstream_commit":sha.lower(),
        "commit_date":author.get("date"),
        "commit_message":str(details.get("message","")).splitlines()[0][:240],
        "immutable_source_url":f"https://github.com/{source['repo']}/tree/{sha}/{source['path']}",
        "declared_license":"GPL-2.0-only; verify file-level SPDX and exceptions",
        "koronos_status":"reference-only-not-ported",
        "qualification":"not-tested",
        "model_review":{"rnn":"not-configured","llm":"not-configured"},
        "ranking_status":"awaiting-reviewed-model-provider"
    }

def build_catalog(fetch=github_json) -> dict:
    entries=[]
    failures=[]
    for source in SOURCES:
        try:
            entries.append(research_source(source, fetch))
        except Exception as exc:
            failures.append({"source":source["id"],"error":str(exc)[:300]})
    return {
        "schema":"KORONOS-DRIVER-RESEARCH-CATALOG-1",
        "generated_at":datetime.now(timezone.utc).isoformat(),
        "policy":{
            "internet_research":"GitHub API metadata only; curated upstream allowlist",
            "trust":"untrusted research candidates until independent signature/license/security review",
            "installation":"never performed by this tool",
            "model_authority":"RNN/LLM output may rank and summarize only; never approve or install"
        },
        "sources":entries,
        "failures":failures
    }

def main() -> int:
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",default="drivers/research-catalog.json")
    args=parser.parse_args()
    catalog=build_catalog()
    target=Path(args.output)
    target.parent.mkdir(parents=True,exist_ok=True)
    target.write_text(json.dumps(catalog,indent=2,sort_keys=True)+"\n",encoding="utf-8")
    print(json.dumps({"output":str(target),"sources":len(catalog["sources"]),
                      "failures":len(catalog["failures"]),
                      "status":"candidate-metadata-only"},indent=2))
    return 0 if catalog["sources"] else 1

if __name__=="__main__":
    raise SystemExit(main())
