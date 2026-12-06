#
# Copyright (C) 2014-2016 The CyanogenMod Project
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
# http://www.apache.org/licenses/LICENSE-2.0
#

$(call inherit-product, $(SRC_TARGET_DIR)/product/full_base_telephony.mk)
$(call inherit-product, device/motorola/titan/device.mk)

PRODUCT_DEVICE := titan
# Shipped with Android 4.4.4 (keeps legacy non-isolated linker config for old blobs)
PRODUCT_SHIPPING_API_LEVEL := 19
PRODUCT_NAME := full_titan
PRODUCT_BRAND := motorola
PRODUCT_MODEL := Moto G 2014
PRODUCT_MANUFACTURER := motorola
