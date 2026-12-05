#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT"
bash -n packaging/voiceconnect/voiceconnect-p2p
bash -n tools/voiceconnect/install-desktop-integration.sh
node --check desktop/aurora-shell/assets/apps-voiceconnect.js
grep -Fq 'voiceconnect-p2p://open' desktop/aurora-shell/assets/apps-voiceconnect.js
grep -Fq 'Exec=/usr/local/bin/voiceconnect-p2p %u' packaging/voiceconnect/voiceconnect-p2p.desktop
grep -Fq 'PIN="6aacd40dbb2182d5b818b95ecf5717f611cbe2a1"' packaging/voiceconnect/voiceconnect-p2p
if grep -Eq 'local demo transport|simulated meter|const CONTACTS' desktop/aurora-shell/assets/apps-voiceconnect.js; then echo "Mock VoiceConnect UI must not be shipped." >&2; exit 1; fi
node -e 'const f=require("./config/fonts/free-fonts.json"); if(f.families.length!==39) process.exit(1); if(f.families.filter(x=>x.script==="Arabic").length!==24) process.exit(1);'
echo "VoiceConnect launcher and Arabic/English font integration: PASS"
