#!/usr/bin/env bash
# Download the full CJ source fonts into ttf/source/.
#
# Only needed to change the CJ character set (make_cj_charsets.py, then
# make_cj_ttf.py). A normal build uses the committed subsets in ttf/ and does
# not need these. They total about 60 MB and are deliberately not committed.
#
# Run from the repo root:  bash scripts/fetch_source_fonts.sh
set -euo pipefail

DEST="ttf/source"
ARK_VERSION="2026.02.27"
mkdir -p "$DEST"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

curl -fsSL -o "$DEST/NotoSansSC[wght].ttf" \
  "https://raw.githubusercontent.com/google/fonts/main/ofl/notosanssc/NotoSansSC%5Bwght%5D.ttf"
curl -fsSL -o "$DEST/NotoSansJP[wght].ttf" \
  "https://raw.githubusercontent.com/google/fonts/main/ofl/notosansjp/NotoSansJP%5Bwght%5D.ttf"
curl -fsSL -o "$DEST/Cubic_11.ttf" \
  "https://raw.githubusercontent.com/ACh-K/Cubic-11/main/fonts/ttf/Cubic_11.ttf"
curl -fsSL -o "$TMP/ark12.zip" \
  "https://github.com/TakWolf/ark-pixel-font/releases/download/${ARK_VERSION}/ark-pixel-font-12px-proportional-ttf-v${ARK_VERSION}.zip"
unzip -o -q -j "$TMP/ark12.zip" \
  "ark-pixel-12px-proportional-zh_cn.ttf" "ark-pixel-12px-proportional-ja.ttf" -d "$DEST"

echo "Downloaded into $DEST:"
ls -l "$DEST"
echo
echo "SHA-256 (compare with scripts/source_fonts.sha256 to see whether upstream changed):"
(cd "$DEST" && sha256sum *.ttf)
