#!/usr/bin/env bash
# Melon StudioFX — build the live USB image.
#
# Runs on Debian 13 (trixie) as root: on GitHub Actions (see .github/workflows/build.yml) or in a
# Debian 13 VM / container (privileged, because live-build mounts /proc etc. inside its chroot).
#
#   sudo ./build.sh                 # everything: components, live-build, .img with persistence
#   sudo ./build.sh --skip-components   # reuse components/out (already built)
#
# Environment (all optional):
#   MELON_PEDAL_REF     branch/tag/commit of rmenes/melon_pedal   (default: the repo's default branch)
#   MELON_PLUGINS_REF   branch/tag/commit of rmenes/melon_plugins (default: default branch)
#   MODHOST_REF         branch/tag/commit of mod-audio/mod-host   (default: default branch)
#   DATA_SIZE_MIB       size of the persistence partition in the image (default 1024; grows at first boot)
#   JOBS                parallel compile jobs (default: number of CPUs)
#
# Output: out/melon-studiofx-<version>-amd64.img  (flash to a USB stick)
#         out/melon-studiofx-<version>-amd64.iso  (for virtual machines; no persistence)
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
VERSION="$(cat "$HERE/VERSION")"
WORK="$HERE/work"
OUT="$HERE/out"
SKIP_COMPONENTS=0
[ "${1:-}" = "--skip-components" ] && SKIP_COMPONENTS=1

[ "$(id -u)" -eq 0 ] || { echo "Run as root (sudo ./build.sh)"; exit 1; }
command -v lb >/dev/null || { echo "live-build missing: apt install live-build"; exit 1; }

echo "== Melon StudioFX $VERSION"

# 1. Melon components: mod-host + Melon Plugins (LV2, x86-64) + the pedal software
if [ "$SKIP_COMPONENTS" -eq 0 ]; then
    "$HERE/scripts/build-components.sh"
fi
[ -f "$HERE/components/out/manifest.txt" ] || { echo "components/out is empty: run without --skip-components"; exit 1; }

# 2. live-build config tree
rm -rf "$WORK"
mkdir -p "$WORK" "$OUT"
cd "$WORK"
lb config \
    --mode debian \
    --distribution trixie \
    --architectures amd64 \
    --archive-areas "main contrib non-free non-free-firmware" \
    --linux-flavours rt-amd64 \
    --binary-images iso-hybrid \
    --bootloaders "syslinux,grub-efi" \
    --debian-installer none \
    --apt-recommends false \
    --firmware-chroot true \
    --firmware-binary false \
    --security true \
    --updates true \
    --memtest none \
    --image-name melon-studiofx \
    --iso-volume "MELON_STUDIOFX" \
    --iso-application "Melon StudioFX $VERSION" \
    --iso-publisher "Melon Audio" \
    --bootappend-live "boot=live components quiet persistence persistence-label=melon-data username=melon user-fullname=Melon hostname=melon-studiofx locales=en_US.UTF-8 keyboard-layouts=us user-default-groups=audio,video,render,input,plugdev,netdev,bluetooth,melon-media threadirqs"

# our config overlay: package lists, hooks, files for the image
cp -a "$HERE/live/." config/

# the Melon components go into the image as files
"$HERE/scripts/stage-melon.sh" "$HERE/components/out" config/includes.chroot
echo "$VERSION" > config/includes.chroot/etc/melon-studiofx-version

# 3. build the ISO
lb build 2>&1 | tee "$OUT/lb-build.log"
ISO="$(ls -1 "$WORK"/melon-studiofx*.iso | head -1)"
[ -f "$ISO" ] || { echo "live-build produced no ISO (see out/lb-build.log)"; exit 1; }

# 4. .iso for VMs and .img with the persistence partition for USB sticks
cp "$ISO" "$OUT/melon-studiofx-$VERSION-amd64.iso"
"$HERE/scripts/make-image.sh" "$ISO" "$OUT/melon-studiofx-$VERSION-amd64.img" "${DATA_SIZE_MIB:-1024}"
cp "$HERE/components/out/manifest.txt" "$OUT/melon-studiofx-$VERSION-manifest.txt"

cd "$OUT"
sha256sum melon-studiofx-"$VERSION"-amd64.* > "melon-studiofx-$VERSION-SHA256SUMS"
ls -lh "$OUT"
echo "== Done: flash out/melon-studiofx-$VERSION-amd64.img to a USB stick (balenaEtcher or Rufus in DD mode)"
