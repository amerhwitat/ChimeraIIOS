#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)"
DESTDIR="${DESTDIR:-}"
install -Dm755 "$ROOT/packaging/voiceconnect/voiceconnect-p2p" "$DESTDIR/usr/local/bin/voiceconnect-p2p"
install -Dm644 "$ROOT/packaging/voiceconnect/voiceconnect-p2p.desktop" "$DESTDIR/usr/share/applications/voiceconnect-p2p.desktop"
