#!/usr/bin/env bash
set -euo pipefail

ROOTFS="${AOSP_UBUNTU22_ROOTFS:-/home/francesco/android/ubuntu22-rootfs}"
if [ ! -f "$ROOTFS/etc/os-release" ]; then
  echo "ERROR: Ubuntu 22.04 rootfs not found at $ROOTFS" >&2
  exit 1
fi

WORKDIR="${PWD}"
exec bwrap \
  --bind "$ROOTFS" / \
  --dev /dev \
  --proc /proc \
  --ro-bind /sys /sys \
  --bind /tmp /tmp \
  --bind /home/francesco /home/francesco \
  --ro-bind /etc/resolv.conf /etc/resolv.conf \
  --setenv HOME /home/francesco \
  --setenv USER francesco \
  --setenv LANG en_US.UTF-8 \
  --setenv LC_ALL en_US.UTF-8 \
  --setenv PATH "/home/francesco/.local/bin:/usr/lib/ccache:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin" \
  --setenv USE_CCACHE 1 \
  --setenv CCACHE_EXEC /usr/bin/ccache \
  --setenv CCACHE_DIR /home/francesco/android/ccache \
  --chdir "$WORKDIR" \
  "$@"
