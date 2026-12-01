#!/usr/bin/env python3
import json
from pathlib import Path

PIN = "52c36105f76e96b638152a42e735f2e7767ed946"
manifest = json.loads(Path("drivers/manifests/acquired-driver-sources.json").read_text())
assert manifest["schema"] == "chimera-acquired-driver-sources-v1"
linux = next(item for item in manifest["sources"] if item["name"] == "linux")
assert linux["version"] == "7.2.2"
assert linux["requested_ref"] == PIN
assert linux["revision"] == PIN
assert linux["license"] == "GPL-2.0-only"
assert linux["mode"] == "source-reference"
print("PASS: Linux v7.2.2 source catalog is pinned to", PIN)
