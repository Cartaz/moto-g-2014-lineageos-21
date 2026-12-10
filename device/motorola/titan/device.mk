#
# Copyright (C) 2016 The CyanogenMod Project
# Copyright (C) 2026 Moto G 2014 LineageOS 21 Bring-up
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
# http://www.apache.org/licenses/LICENSE-2.0
#

# Enable Android Go low-RAM defaults in msm8226-common (essential on 1 GB RAM)
GO_BUILD := true

# Proprietary setup
$(call inherit-product, vendor/motorola/titan/titan-vendor.mk)

# Overlay
DEVICE_PACKAGE_OVERLAYS += $(LOCAL_PATH)/overlay

# Audio (titan dual front stereo speakers)
PRODUCT_COPY_FILES += \
    $(LOCAL_PATH)/configs/audio_platform_info.xml:$(TARGET_COPY_OUT_VENDOR)/etc/audio_platform_info.xml \
    $(LOCAL_PATH)/configs/mixer_paths.xml:$(TARGET_COPY_OUT_VENDOR)/etc/mixer_paths.xml

# Target init script (imported by init.qcom.rc)
PRODUCT_PACKAGES += \
    init.target.rc

# Retrofit dynamic partitions: first-stage init mounts system, vendor, and metadata from super
PRODUCT_USE_DYNAMIC_PARTITIONS := true
PRODUCT_RETROFIT_DYNAMIC_PARTITIONS := true

PRODUCT_COPY_FILES += \
    $(LOCAL_PATH)/rootdir/etc/fstab.qcom:$(TARGET_COPY_OUT_RAMDISK)/fstab.qcom

# Sensors (Bosch BST daemon used by titan)
PRODUCT_PACKAGES += \
    sensord

# Wi-Fi calibration (verified byte-identical to live WIFI-FIXED device)
PRODUCT_COPY_FILES += \
    $(LOCAL_PATH)/wifi/WCNSS_qcom_wlan_nv.bin:system/etc/firmware/wlan/prima/WCNSS_qcom_wlan_nv.bin

# Preserve user's custom ChargeGuard battery limiter (40-60%)
PRODUCT_COPY_FILES += \
    $(LOCAL_PATH)/chargeguard/chargeguard.sh:system/etc/chargeguard.sh \
    $(LOCAL_PATH)/chargeguard/chargeguard.rc:system/etc/init/chargeguard.rc

# Inherit from msm8226-common
$(call inherit-product, device/motorola/msm8226-common/msm8226.mk)

# Strip oversized/unneeded packages to keep system.img lean
PRODUCT_PACKAGES += \
    RemovePackages

# Bring-up diagnostics (userdebug): periodic state dump to /data/local/tmp/bringup
ifneq ($(TARGET_BUILD_VARIANT),user)
PRODUCT_COPY_FILES += \
    $(LOCAL_PATH)/rootdir/bin/titan_bringup_dump.sh:$(TARGET_COPY_OUT_VENDOR)/bin/titan_bringup_dump.sh \
    $(LOCAL_PATH)/rootdir/etc/init.titan.bringup.rc:$(TARGET_COPY_OUT_VENDOR)/etc/init/init.titan.bringup.rc
PRODUCT_SYSTEM_PROPERTIES += persist.adb.trace_mask=all
endif

# dex2oat-Xmx is lowered in init.target.rc (see there).

# Wi-Fi: factory NV symlink required by the prima driver
PRODUCT_PACKAGES += \
    WCNSS_qcom_wlan_factory_nv.bin_vendor

# Bluetooth: pronto answers the vendor LE_ADV_FILTER (APCF) command with a
# bogus opcode, which aborts the Gd HCI layer. Skip vendor capabilities.
PRODUCT_VENDOR_PROPERTIES += \
    bluetooth.core.le.vendor_capabilities.enabled=false

# RIL: stub for libmdmcutback (qcril dependency) and qcril shim
PRODUCT_PACKAGES += \
    libqsap_sdk \
    libshims_ril
