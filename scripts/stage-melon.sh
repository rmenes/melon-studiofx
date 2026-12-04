#!/usr/bin/env bash
# Copies the built Melon components into live-build's includes.chroot (= files of the image),
# turning the Melon Pedal's systemd units into StudioFX ones (user melon, fixed paths).
#
#   scripts/stage-melon.sh <components/out> <config/includes.chroot>
set -euo pipefail

COMP="$1"
ROOT="$2"
SYS="$COMP/melon_pedal/software/system"
USER_NAME=melon
PEDALD_DIR=/opt/melon/melon-pedald
MODHOST=/usr/local/bin/mod-host

install -d "$ROOT/usr/local/bin" "$ROOT/usr/lib/lv2" "$ROOT/opt/melon/tools" "$ROOT/opt/melon/system" \
           "$ROOT/usr/local/lib/melon-pedal" "$ROOT/etc/melon-pedal/audio.d" "$ROOT/etc/udev/rules.d" \
           "$ROOT/etc/systemd/system"

# LV2 host and plugins (melon-pedald and mod-host both look in /usr/lib/lv2)
install -m 755 "$COMP/bin/mod-host" "$ROOT$MODHOST"
cp -R "$COMP"/lv2/*.lv2 "$ROOT/usr/lib/lv2/"

# controller and benchmark
cp -R "$COMP/melon_pedal/software/melon-pedald" "$ROOT$PEDALD_DIR"
rm -rf "$ROOT$PEDALD_DIR/tests"
cp "$COMP/melon_pedal/software/tools/dsp_bench.py" "$COMP"/melon_pedal/software/tools/variants*.json "$ROOT/opt/melon/tools/"

# audio interface selection, JACK start, CPU governor (same files as the pedal's install.sh)
install -m 755 "$SYS/start-jack.sh" "$SYS/cpu-performance.sh" "$ROOT/usr/local/lib/melon-pedal/"
install -m 755 "$SYS/melon-audio.py" "$ROOT/usr/local/lib/melon-pedal/melon-audio"
cp "$SYS"/audio.d/*.conf "$ROOT/etc/melon-pedal/audio.d/"
install -m 644 "$SYS/90-melon-audio.rules" "$ROOT/etc/udev/rules.d/"

# NAM / IR import from a USB stick: the installer runs in the chroot hook
install -m 755 "$SYS/setup-usb-import.sh" "$ROOT/opt/melon/system/"

# systemd units: placeholders -> StudioFX values
for u in melon-jack melon-modhost melon-pedald; do
    sed -e "s#__USER__#$USER_NAME#" -e "s#__MODHOST__#$MODHOST#" -e "s#__PEDALD_DIR__#$PEDALD_DIR#" \
        "$SYS/$u.service" > "$ROOT/etc/systemd/system/$u.service"
    # CPUAffinity comes from the melon-cpu-affinity generator (the pedal's "2 3" needs 4 cores)
    sed -i '/^CPUAffinity=/d' "$ROOT/etc/systemd/system/$u.service"
done
cp "$SYS/melon-pedal.target" "$ROOT/etc/systemd/system/"

# GUI fonts (Melon branding): served by the status page and installed for the whole system
if compgen -G "$COMP/fonts/*.ttf" >/dev/null; then
    install -d "$ROOT/usr/local/lib/melon-studiofx/status/fonts" "$ROOT/usr/share/fonts/truetype/melon"
    cp "$COMP"/fonts/* "$ROOT/usr/local/lib/melon-studiofx/status/fonts/"
    cp "$COMP"/fonts/*.ttf "$ROOT/usr/share/fonts/truetype/melon/"
fi

install -d "$ROOT/usr/share/doc/melon-studiofx"
cp "$COMP/manifest.txt" "$ROOT/usr/share/doc/melon-studiofx/components.txt"
echo "staged Melon components into $ROOT"
