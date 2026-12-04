#!/usr/bin/env bash
# Builds the Melon parts of the image on Debian 13 (x86-64) and collects them in components/out:
#
#   components/out/bin/mod-host           LV2 host (github.com/mod-audio/mod-host)
#   components/out/lv2/*.lv2              every Melon Plugin, LV2, generic x86-64 (runs on old CPUs too)
#   components/out/melon_pedal/software   the pedal software: melon-pedald, system services, tools
#   components/out/manifest.txt           which commits went in
#
# Run as root on Debian 13 (it installs the build tools with apt), or in a debian:trixie container.
# Env: MELON_PEDAL_REF, MELON_PLUGINS_REF, MODHOST_REF (default: each repo's default branch), JOBS.
set -euo pipefail

HERE="$(cd "$(dirname "$0")/.." && pwd)"
SRC="$HERE/components/src"
OUT="$HERE/components/out"
JOBS="${JOBS:-$(nproc)}"

echo "== Build tools"
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y -qq --no-install-recommends \
    git ca-certificates curl build-essential pkg-config cmake ninja-build python3 file \
    libjack-jackd2-dev liblilv-dev lv2-dev libreadline-dev libfftw3-dev \
    libasound2-dev libx11-dev libxcomposite-dev libxcursor-dev libxext-dev libxinerama-dev \
    libxrandr-dev libxrender-dev libfreetype-dev libfontconfig-dev libgl-dev libcurl4-openssl-dev

# clone <url> <dir> [ref]: shallow clone of the default branch, or of a branch/tag/commit
clone() {
    local url="$1" dir="$2" ref="${3:-}"
    rm -rf "$dir"
    if [ -z "$ref" ]; then
        git clone --depth 1 "$url" "$dir"
    else
        git init -q "$dir"
        git -C "$dir" remote add origin "$url"
        git -C "$dir" fetch -q --depth 1 origin "$ref"
        git -C "$dir" checkout -q FETCH_HEAD
    fi
}

mkdir -p "$SRC"
rm -rf "$OUT"
mkdir -p "$OUT/bin" "$OUT/lv2" "$OUT/melon_pedal"

echo "== mod-host"
clone https://github.com/mod-audio/mod-host.git "$SRC/mod-host" "${MODHOST_REF:-}"
make -C "$SRC/mod-host" -j"$JOBS"
install -m 755 "$SRC/mod-host/mod-host" "$OUT/bin/mod-host"

echo "== Melon Plugins (LV2)"
clone https://github.com/rmenes/melon_plugins.git "$SRC/melon_plugins" "${MELON_PLUGINS_REF:-}"
# no -march flags: generic x86-64, so the plugins also run on old laptops
cmake -S "$SRC/melon_plugins" -B "$SRC/melon_plugins/build" -G Ninja \
      -DCMAKE_BUILD_TYPE=Release -DMELON_FORMATS=LV2
cmake --build "$SRC/melon_plugins/build" -j"$JOBS"
cp -R "$SRC"/melon_plugins/build/plugins/*/*_artefacts/Release/LV2/*.lv2 "$OUT/lv2/"
n="$(ls -1d "$OUT"/lv2/*.lv2 | wc -l)"
[ "$n" -gt 0 ] || { echo "no LV2 bundles were built"; exit 1; }
file "$OUT"/lv2/*.lv2/*.so | grep -v -q "x86-64" && { echo "a plugin is not x86-64"; exit 1; } || true

echo "== Melon Pedal software"
clone https://github.com/rmenes/melon_pedal.git "$SRC/melon_pedal" "${MELON_PEDAL_REF:-}"
mkdir -p "$OUT/melon_pedal/software"
for d in melon-pedald system tools; do
    cp -R "$SRC/melon_pedal/software/$d" "$OUT/melon_pedal/software/"
done
rm -rf "$OUT/melon_pedal/software/tools/dsp_estimate"   # desktop-only C++ harness

echo "== fonts for the GUI (Melon branding: Fredoka + Barlow Semi Condensed, SIL OFL)"
mkdir -p "$OUT/fonts"
GF=https://raw.githubusercontent.com/google/fonts/main/ofl
font() { curl -fsSL --retry 3 "$1" -o "$OUT/fonts/$2" || { rm -f "$OUT/fonts/$2"; echo "   could not download $2 (DejaVu is used instead)"; }; }
font "$GF/fredoka/Fredoka%5Bwdth%2Cwght%5D.ttf" Fredoka-Variable.ttf
font "$GF/fredoka/OFL.txt" OFL-Fredoka.txt
for w in Medium SemiBold Bold; do font "$GF/barlowsemicondensed/BarlowSemiCondensed-$w.ttf" "BarlowSemiCondensed-$w.ttf"; done
font "$GF/barlowsemicondensed/OFL.txt" OFL-Barlow.txt

{
    echo "Melon StudioFX $(cat "$HERE/VERSION") components, built $(date -u +%Y-%m-%dT%H:%MZ)"
    echo "mod-host       $(git -C "$SRC/mod-host" rev-parse HEAD)"
    echo "melon_plugins  $(git -C "$SRC/melon_plugins" rev-parse HEAD)"
    echo "melon_pedal    $(git -C "$SRC/melon_pedal" rev-parse HEAD)"
    echo "LV2 bundles    $n: $(cd "$OUT/lv2" && ls -1d *.lv2 | tr '\n' ' ')"
} > "$OUT/manifest.txt"
cat "$OUT/manifest.txt"
