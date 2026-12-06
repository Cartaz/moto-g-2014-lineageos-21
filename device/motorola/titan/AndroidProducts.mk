#
# Copyright (C) 2016 The CyanogenMod Project
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
# http://www.apache.org/licenses/LICENSE-2.0
#

PRODUCT_MAKEFILES := \
    $(LOCAL_DIR)/full_titan.mk \
    $(LOCAL_DIR)/lineage_titan.mk

COMMON_LUNCH_CHOICES := \
    lineage_titan-userdebug \
    lineage_titan-eng
