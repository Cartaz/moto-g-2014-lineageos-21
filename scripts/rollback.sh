#!/usr/bin/env bash
# Full rollback script: restores Moto G 2014 (titan) to exact pre-optimization state.
set -euo pipefail
ADB="${ADB:-/home/francesco/Android/Sdk/platform-tools/adb}"

"$ADB" root
"$ADB" wait-for-device

echo "=== Restoring /system/build.prop and removing titan_opt init files ==="
"$ADB" shell "blockdev --setrw /dev/block/mmcblk0p36 && mount -o rw,remount /"
"$ADB" push backups/original/system_build.prop /system/build.prop
"$ADB" shell "
chmod 0644 /system/build.prop
chown root:root /system/build.prop
rm -f /system/etc/titan_opt.sh /system/etc/init/99-titan-opt.rc
sync
mount -o ro,remount /
"

echo "=== Re-enabling disabled system packages ==="
"$ADB" shell '
for pkg in \
  com.stevesoltys.seedvault \
  com.android.localtransport \
  com.android.wallpaperbackup \
  com.android.sharedstoragebackup \
  com.android.calllogbackup \
  com.android.printspooler \
  com.android.bips \
  com.android.printservice.recommendation \
  com.android.dreams.basic \
  com.android.dreams.phototable \
  com.android.egg \
  com.dsi.ant.server \
  com.android.wallpaper.livepicker \
  com.android.bookmarkprovider \
  com.android.managedprovisioning \
  com.android.dynsystem \
  com.android.se \
  com.android.smspush \
  com.android.stk \
  com.android.simappdialog \
  com.android.carrierdefaultapp \
  com.android.ons \
  com.android.cellbroadcastreceiver \
  com.android.mms.service \
  com.android.providers.blockednumber \
  com.qualcomm.qcrilmsgtunnel \
  com.android.carrierconfig; do
  pm enable "$pkg" >/dev/null 2>&1 || true
done
setprop persist.radio.noril 0
device_config delete activity_manager max_cached_processes 2>/dev/null || true
device_config delete runtime_native usap_pool_size_max 2>/dev/null || true
settings delete global activity_manager_constants 2>/dev/null || true
settings put global window_animation_scale 1.0
settings put global transition_animation_scale 1.0
settings put global animator_duration_scale 1.0
settings put global wifi_networks_available_notification_on 1
settings put global wifi_wakeup_enabled 1
settings put secure sysui_qs_tiles "wifi,bt,nfc,dnd,flashlight,rotation,battery,cell,airplane,location,caffeine,screenrecord,hotspot"
setprop persist.traced.enable 1
setprop persist.sys.qc.sub.rdump.on 1
setprop persist.sys.io.scheduler noop
'

echo "Rollback complete. Reboot the phone (adb reboot) to fully restore original state."
