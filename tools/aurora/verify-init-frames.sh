#!/usr/bin/env bash
set -Eeuo pipefail
DIR="${1:?Usage: verify-init-frames.sh FRAME_DIR}"
python3 - "$DIR" <<'PY'
import json,pathlib,sys
p=pathlib.Path(sys.argv[1]); m=json.loads((p/"manifest.json").read_text())
frames=sorted(p.glob("frame-*.png"))
if not frames or len(frames)!=m["count"]: raise SystemExit("frame sequence count mismatch")
for f in frames:
 b=f.read_bytes()
 if not b.startswith(b"\x89PNG\r\n\x1a\n"): raise SystemExit(f"invalid PNG: {f}")
print(f"[OK] verified {len(frames)} sequential PNG frames")
PY
