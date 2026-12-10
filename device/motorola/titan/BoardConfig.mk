#
# Copyright (C) 2014-2016 The CyanogenMod Project
# Copyright (C) 2026 Moto G 2014 LineageOS 21 Bring-up
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
# http://www.apache.org/licenses/LICENSE-2.0
#

# Retrofit dynamic partitions: Motorola bootloader requires signed GPT tables,
# so super spans the stock system (1157627904 B) + cache (560070656 B) = 1717698560 B.
TARGET_MSM8226_DYNAMIC_PARTITIONS := true
TARGET_RECOVERY_FSTAB := device/motorola/titan/rootdir/etc/fstab.qcom

# Inherit from common msm8226-common
-include device/motorola/msm8226-common/BoardConfigCommon.mk

DEVICE_PATH := device/motorola/titan

# Architecture: Moto G 2014 uses Cortex-A7 (MSM8226), not Krait
TARGET_CPU_VARIANT := cortex-a7
TARGET_CPU_VARIANT_RUNTIME := cortex-a7

# Assert
TARGET_OTA_ASSERT_DEVICE := titan,titan_umts,titan_udstv,titan_umtsds,titan_retaildsds,XT1068,XT1064,XT1063,XT1069

# Board
TARGET_BOARD_INFO_FILE := $(DEVICE_PATH)/board-info.txt

# Camera
BOARD_GLOBAL_CFLAGS += -DCAMERA_VENDOR_L_COMPAT

# Kernel
TARGET_KERNEL_CONFIG := titan_defconfig

# Init
TARGET_INIT_VENDOR_LIB := libinit_titan
TARGET_RECOVERY_DEVICE_MODULES := libinit_titan

# Partitions (exact byte sizes verified from /proc/partitions on titan XT1068)
BOARD_BOOTIMAGE_PARTITION_SIZE := 10444800
ifeq ($(MSM8226_BUILD_RECOVERY),true)
# Fastboot-booted recovery only, never flashed to the 10 MB partition
BOARD_RECOVERYIMAGE_PARTITION_SIZE := 67108864
else
BOARD_RECOVERYIMAGE_PARTITION_SIZE := 10526720
endif
BOARD_USERDATAIMAGE_PARTITION_SIZE := 5912772608 # 5912788992 - 16384
BOARD_CACHEIMAGE_PARTITION_SIZE := 560070656

# Super: system (1157627904) + cache (560070656) = 1717698560 (1.60 GiB), metadata in system.
BOARD_SUPER_PARTITION_SIZE := 1717698560
BOARD_SUPER_PARTITION_METADATA_DEVICE := system
BOARD_SUPER_PARTITION_BLOCK_DEVICES := system cache
BOARD_SUPER_PARTITION_SYSTEM_DEVICE_SIZE := 1157627904
BOARD_SUPER_PARTITION_CACHE_DEVICE_SIZE := 560070656
BOARD_SUPER_PARTITION_GROUPS := titan_dynamic_partitions
BOARD_TITAN_DYNAMIC_PARTITIONS_PARTITION_LIST := system vendor
# Super minus 4 MiB for liblp metadata
BOARD_TITAN_DYNAMIC_PARTITIONS_SIZE := 1713504256
BOARD_SUPER_EMPTY_PARTITIONS := metadata:titan_dynamic_partitions:16777216
# Group 1713504256 - metadata 16777216 = 1696727040, minus 8 MiB slack:
# vendor 120 MiB (125829120), system 1562509312 (~1490 MiB).
BOARD_VENDORIMAGE_PARTITION_SIZE := 125829120
BOARD_SYSTEMIMAGE_PARTITION_SIZE := 1562509312

# Tell first-stage init & ueventd where retrofit super lives
BOARD_KERNEL_CMDLINE += androidboot.super_partition=system androidboot.boot_devices=msm_sdcc.1

# SELinux
BOARD_SEPOLICY_DIRS += $(DEVICE_PATH)/sepolicy

# Properties
TARGET_SYSTEM_PROP += $(DEVICE_PATH)/system.prop

# Proprietary vendor config
-include vendor/motorola/titan/BoardConfigVendor.mk

# Shims
TARGET_LD_SHIM_LIBS += /vendor/lib/libril-qc-qmi-1.so|libshims_ril.so
