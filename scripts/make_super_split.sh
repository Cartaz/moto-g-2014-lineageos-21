#!/usr/bin/env bash
# Build the retrofit "super" split images for titan (super_system.img for the
# stock system partition, super_cache.img for cache) from the built system and
# vendor images, plus an empty ext4 metadata partition, for flashing with the
# Motorola bootloader's fastboot:
#   fastboot flash boot boot.img
#   fastboot flash system super_system.img
#   fastboot flash cache  super_cache.img
# Layout matches the OTA's dynamic_partitions_op_list (group titan_dynamic_partitions).
set -euo pipefail

SRC="${LOS21_SRC:-/home/francesco/android/lineage-21.0}"
OUT="${1:-/home/francesco/android/work_super}"
H="$SRC/out/host/linux-x86/bin"
P="$SRC/out/target/product/titan"

mkdir -p "$OUT/split" "$OUT/tmp"
export TMPDIR="$OUT/tmp"  # lpmake stages images in TMPDIR; /tmp is a small tmpfs
rm -f "$OUT/metadata.img" "$OUT"/split/*.img
truncate -s 16777216 "$OUT/metadata.img"
MKE2FS_CONFIG="$SRC/system/extras/ext4_utils/mke2fs.conf" \
  "$H/mke2fs" -t ext4 -b 4096 -L metadata -q "$OUT/metadata.img"

# logical size from the sparse header (block size * total blocks)
blocks() { python3 -c 'import struct,sys; h=open(sys.argv[1],"rb").read(28); m,_,_,_,_,bs,tb=struct.unpack("<I4H2I",h[:20]); assert m==0xed26ff3a; print(bs*tb)' "$1"; }
SYS_SIZE=$(blocks "$P/system.img")
VEN_SIZE=$(blocks "$P/vendor.img")

"$H/lpmake" --metadata-size 65536 --metadata-slots 2 --super-name system \
  --device=system:1157627904 --device=cache:560070656 \
  --group=titan_dynamic_partitions:1713504256 \
  --partition=system:readonly:"$SYS_SIZE":titan_dynamic_partitions --image=system="$P/system.img" \
  --partition=vendor:readonly:"$VEN_SIZE":titan_dynamic_partitions --image=vendor="$P/vendor.img" \
  --partition=metadata:none:16777216:titan_dynamic_partitions --image=metadata="$OUT/metadata.img" \
  --sparse --output="$OUT/split"

ls -l "$OUT/split"
