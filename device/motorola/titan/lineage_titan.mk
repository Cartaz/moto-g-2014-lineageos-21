# Bring-up: no adb authorization prompt (lineage common.mk would force ro.adb.secure=1)
WITH_ADB_INSECURE := true

$(call inherit-product, device/motorola/titan/full_titan.mk)

# Inherit common LineageOS phone config
$(call inherit-product, vendor/lineage/config/common_full_phone.mk)

PRODUCT_RELEASE_NAME := Moto G 2014
PRODUCT_NAME := lineage_titan

PRODUCT_GMS_CLIENTID_BASE := android-motorola

# Keep adb root enabled in userdebug during bring-up
PRODUCT_NOT_DEBUGGABLE_IN_USERDEBUG :=
