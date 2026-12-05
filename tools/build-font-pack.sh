#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
OUT="${CHIMERA_FONT_OUT:-$ROOT/build/fonts}"
TARGET="${CHIMERA_FONT_TARGET:-$(uname -m)}"
WORK="${CHIMERA_FONT_WORK:-${TMPDIR:-/tmp}/chimera-fonts}"

usage() {
  cat <<'HELP'
Usage: tools/build-font-pack.sh [--help]

Build a redistributable font pack for Chimera II OS.
Every upstream repository MUST have an explicit immutable tag or commit pin.
Set the matching CHIMERA_FONT_<ID>_REV environment variable before running.

Supported pins:
  CHIMERA_FONT_DEJAVU_REV
  CHIMERA_FONT_NOTO_LATIN_REV
  CHIMERA_FONT_NOTO_ARABIC_REV
  CHIMERA_FONT_GOOGLE_FONTS_REV
  CHIMERA_FONT_NOTO_HEBREW_REV
  CHIMERA_FONT_NOTO_INDIC_REV
  CHIMERA_FONT_NOTO_CJK_REV
  CHIMERA_FONT_NOTO_EMOJI_REV
  CHIMERA_FONT_LIBERATION_REV
  CHIMERA_FONT_FREEFONT_REV
  CHIMERA_FONT_UNIFONT_REV
  CHIMERA_FONT_TEXGYRE_REV

The script copies font files and upstream license/attribution material,
records exact source commits, and writes SHA256SUMS for copied files.
No unpinned or proprietary font source is downloaded.
HELP
}

case "${1:-}" in
  --help|-h) usage; exit 0 ;;
  "") ;;
  *) echo "Unknown option: $1" >&2; usage >&2; exit 2 ;;
esac

mkdir -p "$OUT/$TARGET" "$WORK"
rm -f "$OUT/$TARGET/SHA256SUMS" "$OUT/$TARGET/revisions.txt" "$OUT/$TARGET/font-manifest.tsv"
cat > "$OUT/$TARGET/FONT-POLICY.txt" <<'POLICY'
Chimera II OS font redistribution policy:
- Include only approved open-source font projects with verified licenses.
- Require immutable upstream tag/commit pins for reproducible builds.
- Preserve upstream license, copyright, and attribution files.
- Hash every copied font file; verify hashes before release.
- Never bundle proprietary fonts or fonts with unclear redistribution terms.
POLICY

fetch() {
  local id="$1" url="$2" rev_var="$3" rev="${!rev_var:-}"
  [[ -n "$rev" ]] || { echo "SKIP $id: $rev_var is not pinned" >&2; return 1; }
  local src="$WORK/$id"
  if [[ ! -d "$src/.git" ]]; then
    git clone --filter=blob:none "$url" "$src"
  fi
  git -C "$src" fetch --tags --prune origin
  git -C "$src" checkout --detach "$rev"
  printf '%s %s\n' "$id" "$(git -C "$src" rev-parse HEAD)" >> "$OUT/$TARGET/revisions.txt"
  printf '%s\n' "$src"
}

copy_fonts() {
  local id="$1" src="$2" dst="$OUT/$TARGET/$id"
  local count=0
  mkdir -p "$dst/licenses"
  while IFS= read -r -d '' f; do
    install -Dm644 "$f" "$dst/$(basename "$f")"
    sha256sum "$dst/$(basename "$f")" >> "$OUT/$TARGET/SHA256SUMS"
    printf '%s\t%s\n' "$id" "$dst/$(basename "$f")" >> "$OUT/$TARGET/font-manifest.tsv"
    count=$((count + 1))
  done < <(find "$src" -type f \( -iname '*.ttf' -o -iname '*.otf' -o -iname '*.woff' -o -iname '*.woff2' \) -print0)
  while IFS= read -r -d '' f; do
    install -Dm644 "$f" "$dst/licenses/$(basename "$(dirname "$f")")-$(basename "$f")"
  done < <(find "$src" -type f \( -iname 'OFL.txt' -o -iname 'LICENSE' -o -iname 'LICENSE.txt' -o -iname 'COPYING' -o -iname 'COPYRIGHT' \) -print0)
  if (( count == 0 )); then
    echo "ERROR: $id was pinned but contained no supported font files" >&2
    return 1
  fi
  printf '%s: %d font files\n' "$id" "$count"
}

configured=0
for spec in \
  "dejavu|https://github.com/dejavu-fonts/dejavu-fonts|CHIMERA_FONT_DEJAVU_REV" \
  "noto-latin|https://github.com/notofonts/latin|CHIMERA_FONT_NOTO_LATIN_REV" \
  "noto-arabic|https://github.com/notofonts/arabic|CHIMERA_FONT_NOTO_ARABIC_REV" \
  "google-fonts|https://github.com/google/fonts|CHIMERA_FONT_GOOGLE_FONTS_REV" \
  "noto-hebrew|https://github.com/notofonts/hebrew|CHIMERA_FONT_NOTO_HEBREW_REV" \
  "noto-indic|https://github.com/notofonts/indic|CHIMERA_FONT_NOTO_INDIC_REV" \
  "noto-cjk|https://github.com/notofonts/noto-cjk|CHIMERA_FONT_NOTO_CJK_REV" \
  "noto-emoji|https://github.com/googlefonts/noto-emoji|CHIMERA_FONT_NOTO_EMOJI_REV" \
  "liberation|https://github.com/liberationfonts/liberation-fonts|CHIMERA_FONT_LIBERATION_REV" \
  "freefont|https://git.savannah.gnu.org/git/freefont.git|CHIMERA_FONT_FREEFONT_REV" \
  "unifont|https://github.com/gnu-unifont/unifont|CHIMERA_FONT_UNIFONT_REV" \
  "texgyre|https://github.com/Font-Repository/tex-gyre|CHIMERA_FONT_TEXGYRE_REV"; do
  IFS='|' read -r id url var <<< "$spec"
  if [[ -n "${!var:-}" ]]; then
    configured=$((configured + 1))
    src="$(fetch "$id" "$url" "$var")"
    copy_fonts "$id" "$src"
  fi
done

if (( configured == 0 )); then
  echo "ERROR: no font sources configured; set at least one immutable CHIMERA_FONT_*_REV pin" >&2
  exit 1
fi

if [[ ! -s "$OUT/$TARGET/SHA256SUMS" ]]; then
  echo "ERROR: no fonts were packaged" >&2
  exit 1
fi
echo "Font pack prepared: $OUT/$TARGET"
echo "Review licenses in $OUT/$TARGET/*/licenses before redistributing."
