#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
OUT="${CHIMERA_FONT_OUT:-$ROOT/build/fonts/ar-en}"
WORK="${CHIMERA_FONT_WORK:-${TMPDIR:-/tmp}/chimera-google-fonts}"
REV="4662aa00aa3cbe69de11428b65ead922c2ab9683"
SOURCE="https://github.com/google/fonts.git"

# Sparse checkout keeps the build reproducible and avoids cloning unrelated families.
if [[ ! -d "$WORK/.git" ]]; then
  rm -rf "$WORK"
  git clone --filter=blob:none --sparse --no-checkout "$SOURCE" "$WORK"
fi
git -C "$WORK" sparse-checkout set \
  ofl/notosansarabic ofl/notonaskharabic ofl/amiri \
  ofl/scheherazadenew ofl/notosans
git -C "$WORK" fetch --no-tags origin "$REV"
git -C "$WORK" checkout --detach "$REV"

rm -rf "$OUT"
mkdir -p "$OUT/fonts" "$OUT/licenses"
printf 'family\tfile\tlicense\tsource_revision\n' > "$OUT/font-manifest.tsv"
families=(notosansarabic notonaskharabic amiri scheherazadenew notosans)
for family in "${families[@]}"; do
  source_dir="$WORK/ofl/$family"
  [[ -d "$source_dir" ]] || { echo "Missing upstream family: $family" >&2; exit 1; }
  count=0
  while IFS= read -r -d '' font; do
    install -m 0644 "$font" "$OUT/fonts/$(basename "$font")"
    printf '%s\t%s\tOFL-1.1\t%s\n' "$family" "$(basename "$font")" "$REV" >> "$OUT/font-manifest.tsv"
    count=$((count + 1))
  done < <(find "$source_dir" -maxdepth 1 -type f \( -iname '*.ttf' -o -iname '*.otf' \) -print0)
  (( count > 0 )) || { echo "No font binaries found for $family" >&2; exit 1; }
  [[ -s "$source_dir/OFL.txt" ]] || { echo "Missing OFL license for $family" >&2; exit 1; }
  install -m 0644 "$source_dir/OFL.txt" "$OUT/licenses/$family-OFL.txt"
done
(cd "$OUT" && find fonts -type f -print0 | sort -z | xargs -0 sha256sum) > "$OUT/SHA256SUMS"
font_count=$(find "$OUT/fonts" -type f \( -iname '*.ttf' -o -iname '*.otf' \) | wc -l)
(( font_count >= 10 )) || { echo "Expected at least 10 font binaries, found $font_count" >&2; exit 1; }
printf 'Google Fonts revision: %s\nFont binaries: %s\nFamilies: %s\nLicense: SIL Open Font License 1.1\n' "$REV" "$font_count" "${families[*]}" > "$OUT/README.txt"
echo "Arabic/English font pack ready: $OUT ($font_count font files)"
