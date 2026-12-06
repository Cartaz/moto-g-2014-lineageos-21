LOCAL_PATH := $(call my-dir)

# Strip heavy optional packages so Android 14 fits comfortably in system and uses less RAM
include $(CLEAR_VARS)
LOCAL_MODULE := RemovePackages
LOCAL_MODULE_CLASS := APPS
LOCAL_MODULE_TAGS := optional
LOCAL_OVERRIDES_PACKAGES := \
    NotoSerifCJK-Regular.ttc \
    Seedvault \
    ThemePicker \
    Eleven
LOCAL_UNINSTALLABLE_MODULE := true
LOCAL_CERTIFICATE := PRESIGNED
LOCAL_SRC_FILES := /dev/null
include $(BUILD_PREBUILT)
