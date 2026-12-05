#!/usr/bin/env bash
set -euo pipefail
OUT="${1:-${FONT_OUT:-${TMPDIR:-/tmp}/chimera-fonts-ar-en}}"
WORK="${FONT_WORK:-${TMPDIR:-/tmp}/google-fonts-ar-en}"
REV="4662aa00aa3cbe69de11428b65ead922c2ab9683"
SOURCE="https://github.com/google/fonts.git"
FAMILIES=(notosansarabic notonaskharabic amiri scheherazadenew ibmplexsansarabic cairo tajawal mada reemkufi readexpro almarai harmattan markazitext lateef arefruqaa changa elmessiri jomhuria lemonada mirza rakkas baloobhaijaan2 alexandria rubik inter roboto sourcesans3 opensans firasans ibmplexsans lato montserrat merriweather notoserif sourcecodepro jetbrainsmono firacode inconsolata robotomono)
if [[ ! -d "$WORK/.git" ]]; then
  rm -rf "$WORK"
  git clone --filter=blob:none --sparse --no-checkout "$SOURCE" "$WORK"
fi
git -C "$WORK" sparse-checkout set "${FAMILIES[@]/#/ofl/}"
git -C "$WORK" fetch --no-tags origin "$REV"
git -C "$WORK" checkout --detach "$REV"
rm -rf "$OUT"
mkdir -p "$OUT/fonts" "$OUT/licenses"
printf 'family\tfile\tlicense\tsource_revision\n' > "$OUT/font-manifest.tsv"
for family in "${FAMILIES[@]}"; do
  source_dir="$WORK/ofl/$family"
  [[ -d "$source_dir" && -s "$source_dir/OFL.txt" ]] || { echo "Missing licensed font family: $family" >&2; exit 1; }
  count=0
  while IFS= read -r -d '' font; do
    relative="${font#"$source_dir"/}"
    filename="$family-${relative//\//-}"
    install -m 0644 "$font" "$OUT/fonts/$filename"
    printf '%s\t%s\tOFL-1.1\t%s\n' "$family" "$filename" "$REV" >> "$OUT/font-manifest.tsv"
    count=$((count+1))
  done < <(find "$source_dir" -type f \( -iname '*.ttf' -o -iname '*.otf' \) -print0)
  (( count > 0 )) || { echo "No font binaries found: $family" >&2; exit 1; }
  install -m 0644 "$source_dir/OFL.txt" "$OUT/licenses/$family-OFL.txt"
done
(cd "$OUT" && find fonts -type f -print0 | sort -z | xargs -0 sha256sum) > "$OUT/SHA256SUMS"
(( $(find "$OUT/fonts" -type f | wc -l) >= 180 )) || { echo "Insufficient font binaries in curated pack" >&2; exit 1; }
echo "Pinned SIL OFL Arabic/Latin font pack: $OUT"
