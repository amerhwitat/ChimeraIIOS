#!/usr/bin/env bash
set -Eeuo pipefail
DIR="${1:?Usage: verify-init-frames.sh FRAME_DIR}"
python3 - "$DIR" <<'PY'
import json,pathlib,sys
p=pathlib.Path(sys.argv[1]); m=json.loads((p/"manifest.json").read_text())
frames=sorted(p.glob("frame-*.png"))
expected=(int(m.get("width",0)),int(m.get("height",0)))
if expected[0] <= 0 or expected[1] <= 0: raise SystemExit("invalid frame dimensions in manifest")
if not frames or len(frames)!=m["count"]: raise SystemExit("frame sequence count mismatch")
for f in frames:
 b=f.read_bytes()
 if not b.startswith(b"\x89PNG\r\n\x1a\n"): raise SystemExit(f"invalid PNG: {f}")
 if len(b)<24: raise SystemExit(f"truncated PNG: {f}")
 import struct
 w,h=struct.unpack(">II",b[16:24])
 if (w,h)!=expected: raise SystemExit(f"expected {expected[0]}x{expected[1]} frame, got {w}x{h}: {f}")
print(f"[OK] verified {len(frames)} sequential PNG frames")
PY
