#!/usr/bin/env bash
# Turns the live ISO into a USB-stick image with a persistence partition "melon-data" after it.
#
#   scripts/make-image.sh <live.iso> <out.img> [data size in MiB, default 1024]
#
# Layout of the .img (flash it whole to a stick):
#   the ISO (hybrid: boots on BIOS and UEFI) | ~1 MiB gap | melon-data (ext4, live-boot persistence)
# melon-data holds persistence.conf (/data, /home and /var/lib/bluetooth survive reboots). At first boot,
# melon-studiofx-data grows it to fill the stick.
# No root and no loop devices needed: the ext4 file system is made in a file (mke2fs -d) and copied in.
set -euo pipefail

ISO="$1"
IMG="$2"
SIZE_MIB="${3:-1024}"
HERE="$(cd "$(dirname "$0")/.." && pwd)"
MIB=$((1024 * 1024))

cp "$ISO" "$IMG"
iso_bytes="$(stat -c %s "$IMG")"
start_mib=$(( (iso_bytes + MIB - 1) / MIB + 1 ))
truncate -s $(( (start_mib + SIZE_MIB) * MIB )) "$IMG"
start_lba=$(( start_mib * 2048 ))
size_lba=$(( SIZE_MIB * 2048 ))

label="$(sfdisk --dump "$IMG" 2>/dev/null | awk '/^label:/ {print $2}')"
echo "partition table: ${label:-none}, data partition at ${start_mib} MiB, ${SIZE_MIB} MiB"
case "$label" in
    dos)
        # Write the MBR entry directly: the hybrid ISO's own entries overlap on purpose (ISO + EFI image),
        # which partitioning tools refuse to touch. Take the first free entry of the four.
        python3 - "$IMG" "$start_lba" "$size_lba" <<'PY'
import struct, sys
img, start, size = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
with open(img, "r+b") as f:
    f.seek(0)
    mbr = bytearray(f.read(512))
    assert mbr[510:512] == b"\x55\xaa", "no MBR signature"
    for i in range(4):
        off = 446 + 16 * i
        if mbr[off + 4] == 0:
            # status, CHS start (unused: LBA), type 0x83 Linux, CHS end, LBA start, sectors
            mbr[off:off + 16] = bytes([0x00, 0xFE, 0xFF, 0xFF, 0x83, 0xFE, 0xFF, 0xFF]) + struct.pack("<II", start, size)
            break
    else:
        sys.exit("no free MBR partition entry")
    f.seek(0)
    f.write(mbr)
print(f"MBR entry {i + 1}: start {start}, {size} sectors")
PY
        ;;
    gpt)
        sfdisk --relocate gpt-bak-std "$IMG"
        echo "start=$start_lba, size=$size_lba, type=0FC63DAF-8483-4772-8E79-3D69D8477DE4, name=melon-data" \
            | sfdisk --append --force --no-reread --no-tell-kernel "$IMG"
        ;;
    *)
        echo "unexpected partition table '$label' in $ISO"; exit 1 ;;
esac

# the ext4 file system, filled from a staging folder
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
mkdir -p "$TMP/root/data" "$TMP/root/home" "$TMP/root/var/lib/bluetooth"
cp "$HERE/image/persistence.conf" "$TMP/root/persistence.conf"
truncate -s "${SIZE_MIB}M" "$TMP/data.ext4"
mkfs.ext4 -q -F -L melon-data -d "$TMP/root" -E root_owner=0:0 "$TMP/data.ext4"
dd if="$TMP/data.ext4" of="$IMG" bs=1M seek="$start_mib" conv=notrunc status=none

sfdisk -l "$IMG" || true
echo "image ready: $IMG ($(du -h --apparent-size "$IMG" | cut -f1))"
