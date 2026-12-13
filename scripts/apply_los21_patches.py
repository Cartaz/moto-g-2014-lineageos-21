#!/usr/bin/env python3
"""Apply idempotent Linux 3.4 + retrofit dynamic partition patches to LineageOS-UL 21.0
and sync device/motorola/titan into the build tree."""

import os
import shutil
import subprocess
import sys
from pathlib import Path

PROJ = Path(__file__).resolve().parent.parent
SRC = Path(os.environ.get("LOS21_SRC", "/home/francesco/android/lineage-21.0"))
MOTO_PATCHES = PROJ / "work" / "refs" / "moto-legacy-patches"


def run(cmd, cwd=None, check=True):
    return subprocess.run(cmd, cwd=cwd, check=check, text=True, capture_output=True)


def apply_git_patch(repo_rel: str, patch_path: Path, applied_if=None):
    repo_dir = SRC / repo_rel
    # A later patch of the series may rewrite this one's hunks, so the reverse
    # check alone can't detect it: (file, text) present means already applied.
    if applied_if and applied_if[1] in (repo_dir / applied_if[0]).read_text():
        print(f"  [SKIP]    {repo_rel}: {patch_path.name} (already applied)")
        return
    # Check if already applied (reverse check succeeds)
    rev = run(["git", "apply", "--reverse", "--check", str(patch_path)], cwd=repo_dir, check=False)
    if rev.returncode == 0:
        print(f"  [SKIP]    {repo_rel}: {patch_path.name} (already applied)")
        return
    chk = run(["git", "apply", "--check", str(patch_path)], cwd=repo_dir, check=False)
    if chk.returncode != 0:
        raise RuntimeError(f"Patch failed check: {repo_rel} <- {patch_path.name}\n{chk.stderr}")
    run(["git", "apply", str(patch_path)], cwd=repo_dir)
    print(f"  [APPLIED] {repo_rel}: {patch_path.name}")


def patch_file(path: Path, marker: str, target: str, replacement: str, label: str):
    txt = path.read_text()
    if marker in txt:
        print(f"  [SKIP]    {label} (already applied)")
        return
    if target not in txt:
        raise RuntimeError(f"Target not found for {label} in {path}:\n{target[:200]}")
    path.write_text(txt.replace(target, replacement, 1))
    print(f"  [PATCHED] {label}")


def main():
    if not (SRC / "build/make/core/Makefile").exists():
        sys.exit(f"ERROR: LineageOS 21 tree not found at {SRC}")

    print("=== 1. Syncing device/motorola/titan ===")
    dst_titan = SRC / "device/motorola/titan"
    if dst_titan.exists():
        shutil.rmtree(dst_titan)
    shutil.copytree(PROJ / "device/motorola/titan", dst_titan)
    print(f"  [SYNCED]  {dst_titan}")

    print("=== 2. Adapting msm8226-common, titan-vendor, and titan_defconfig ===")
    patch_file(
        SRC / "device/motorola/msm8226-common/BoardConfigCommon.mk",
        "TARGET_KERNEL_CLANG_VERSION := r487747c",
        "TARGET_KERNEL_CLANG_VERSION := r563880c",
        "TARGET_KERNEL_CLANG_VERSION := r487747c",
        "msm8226-common: clang version r487747c for LOS 21",
    )

    titan_vendor = SRC / "vendor/motorola/titan/titan-vendor.mk"
    tv_txt = titan_vendor.read_text()
    if ":system/vendor/" in tv_txt:
        titan_vendor.write_text(tv_txt.replace(":system/vendor/", ":$(TARGET_COPY_OUT_VENDOR)/"))
        print("  [PATCHED] vendor/motorola/titan/titan-vendor.mk (:$(TARGET_COPY_OUT_VENDOR)/)")
    else:
        print("  [SKIP]    vendor/motorola/titan/titan-vendor.mk (already updated)")

    titan_defconfig = SRC / "kernel/motorola/msm8226/arch/arm/configs/titan_defconfig"
    td_txt = titan_defconfig.read_text()
    if "CONFIG_IKCONFIG_PROC=y" not in td_txt:
        assert "CONFIG_IKCONFIG=y\n" in td_txt
        titan_defconfig.write_text(
            td_txt.replace("CONFIG_IKCONFIG=y\n", "CONFIG_IKCONFIG=y\nCONFIG_IKCONFIG_PROC=y\n", 1)
        )
        print("  [PATCHED] kernel titan_defconfig (+CONFIG_IKCONFIG_PROC=y)")
    else:
        print("  [SKIP]    kernel titan_defconfig (already has CONFIG_IKCONFIG_PROC=y)")

    # Disable Android.bp/Android.mk of unrelated devices inside vendor/motorola/
    for sub in sorted((SRC / "vendor/motorola").iterdir()):
        if not sub.is_dir() or sub.name in ("titan", "msm8226-common", "qcom-common"):
            continue
        for mf in ("Android.bp", "Android.mk"):
            p = sub / mf
            if p.exists():
                p.rename(sub / f"{mf}.disabled")

    # Rename colliding unused AOSP wifihal_qcom_defaults so LineageOS-UL qcom-caf libwifi-hal-qcom resolves cleanly
    patch_file(
        SRC / "hardware/qcom/wlan/Android.bp",
        'name: "libwifi-hal-qcom-aosp-unused",',
        'wifihal_qcom_defaults {\n    name: "libwifi-hal-qcom",',
        'wifihal_qcom_defaults {\n    name: "libwifi-hal-qcom-aosp-unused",',
        "hardware/qcom/wlan/Android.bp (avoid colliding with qcom-caf libwifi-hal-qcom)",
    )

    # Remove duplicate libcnefeatureconfig (LineageOS-UL provides external/connectivity/cnefeatureconfig)
    compat_bp = SRC / "device/motorola/msm8226-common/compat/Android.bp"
    cb_txt = compat_bp.read_text()
    cut = cb_txt.find("// libcneapiclient")
    if cut != -1:
        compat_bp.write_text(cb_txt[:cut])
        print("  [PATCHED] msm8226-common/compat/Android.bp (drop duplicate libcnefeatureconfig)")

    # Align msm8226-common Lights HAL (HIDL 2.0 + lights.msm8226) and WiFi HAL (HIDL 1.6) to LineageOS-UL 21.0
    patch_file(
        SRC / "device/motorola/msm8226-common/msm8226.mk",
        "android.hardware.light@2.0-service",
        "# Lights\nPRODUCT_PACKAGES += \\\n    android.hardware.light-service.lineage",
        "# Lights\nPRODUCT_PACKAGES += \\\n    android.hardware.light@2.0-impl \\\n    android.hardware.light@2.0-service \\\n    lights.msm8226",
        "msm8226.mk (Lights HAL -> light@2.0 + lights.msm8226)",
    )
    patch_file(
        SRC / "device/motorola/msm8226-common/msm8226.mk",
        "android.hardware.wifi@1.0-service",
        "# WiFi HAL\nPRODUCT_PACKAGES += \\\n    android.hardware.wifi-service",
        "# WiFi HAL (HIDL 1.6 for LineageOS-UL legacy libhardware_legacy)\nPRODUCT_PACKAGES += \\\n    android.hardware.wifi@1.0-service",
        "msm8226.mk (WiFi HAL -> HIDL 1.6)",
    )
    patch_file(
        SRC / "device/motorola/msm8226-common/manifest.xml",
        "<name>android.hardware.light</name>",
        "</manifest>",
        """    <hal format="hidl">
        <name>android.hardware.light</name>
        <transport>hwbinder</transport>
        <version>2.0</version>
        <interface>
            <name>ILight</name>
            <instance>default</instance>
        </interface>
    </hal>
</manifest>""",
        "msm8226-common/manifest.xml (+android.hardware.light@2.0)",
    )
    patch_file(
        SRC / "device/motorola/msm8226-common/liblight/Android.mk",
        "libhardware_headers",
        "LOCAL_SHARED_LIBRARIES := liblog",
        "LOCAL_SHARED_LIBRARIES := liblog\nLOCAL_HEADER_LIBRARIES := libhardware_headers",
        "msm8226-common/liblight/Android.mk (+libhardware_headers)",
    )
    bst_opts = SRC / "device/motorola/msm8226-common/libsensors/bst/tools/options.mk"
    bo_txt = bst_opts.read_text()
    idx = bo_txt.find("\ninstall:\n")
    if idx != -1:
        bst_opts.write_text(bo_txt[:idx] + "\n")
        print("  [PATCHED] libsensors/bst/tools/options.mk (drop legacy standalone install: target)")

    se_fc = SRC / "device/motorola/msm8226-common/sepolicy-vendor/file_contexts"
    if "tee_service_contexts_file" in se_fc.read_text():
        se_fc.write_text("".join(l for l in se_fc.read_text().splitlines(True) if "tee_service_contexts_file" not in l))
        print("  [PATCHED] sepolicy-vendor/file_contexts (drop Android 15+ tee_service_contexts_file)")

    # Align lineage-sdk UserContentObserver to LineageOS-UL frameworks/base IUserSwitchObserver(int)
    patch_file(
        SRC / "lineage-sdk/lineage/lib/main/java/org/lineageos/platform/internal/common/UserContentObserver.java",
        "public void onBeforeUserSwitching(int newUserId) {",
        "        @Override\n        public void onBeforeUserSwitching(int newUserId, IRemoteCallback reply)\n                throws RemoteException {\n        }",
        "        @Override\n        public void onBeforeUserSwitching(int newUserId) {\n        }",
        "lineage-sdk UserContentObserver (IUserSwitchObserver.onBeforeUserSwitching(int))",
    )

    # Align Trebuchet & Settings to LineageOS-UL frameworks/base (May 2026 vs Dec 2026 API drift)
    patch_file(
        SRC / "packages/apps/Trebuchet/quickstep/src/com/android/quickstep/SystemUiProxy.java",
        "// Not present in LineageOS-UL ISystemUiProxy",
        """    @Override
    public void onKeyEvent(int keycode) {
        if (mSystemUiProxy != null) {
            try {
                mSystemUiProxy.onKeyEvent(keycode);
            } catch (RemoteException e) {
                Log.w(TAG, "Failed call onKeyEvent", e);
            }
        }
    }""",
        """    public void onKeyEvent(int keycode) {
        // Not present in LineageOS-UL ISystemUiProxy
    }""",
        "Trebuchet SystemUiProxy (ISystemUiProxy.onKeyEvent)",
    )
    patch_file(
        SRC / "packages/apps/Trebuchet/quickstep/src/com/android/quickstep/QuickstepProcessInitializer.java",
        "ImageDecoder listener skipped",
        """        ImageDecoder.setDefaultProcessListener(
                new LauncherProcessImageListener(maxMemoryBytes, allowedMimeTypes));""",
        """        // ImageDecoder.setDefaultProcessListener not in LineageOS-UL frameworks/base
        Log.d(TAG, "ImageDecoder listener skipped (limit=" + maxMemoryBytes + ", mimes=" + allowedMimeTypes.size() + ")");""",
        "Trebuchet QuickstepProcessInitializer (ImageDecoder)",
    )
    patch_file(
        SRC / "packages/apps/Settings/src/com/android/settings/Utils.java",
        """    public static boolean isProtectedPackage(
            @NonNull Context context, @NonNull String packageName) {
        return false;
    }""",
        """    public static boolean isProtectedPackage(
            @NonNull Context context, @NonNull String packageName) {
        final List<String> protectedPackageNames = Arrays.asList(context.getResources()
                .getStringArray(com.android.internal.R.array
                        .config_biometric_protected_package_names));
        return protectedPackageNames != null && protectedPackageNames.contains(packageName);
    }""",
        """    public static boolean isProtectedPackage(
            @NonNull Context context, @NonNull String packageName) {
        return false;
    }""",
        "Settings Utils (isProtectedPackage)",
    )
    patch_file(
        SRC / "packages/apps/Settings/src/com/android/settings/applications/specialaccess/deviceadmin/DeviceAdminAdd.java",
        "mDeviceAdmin.loadDescription(getPackageManager())",
        "mDeviceAdmin.loadDescriptionSafe(getPackageManager())",
        "mDeviceAdmin.loadDescription(getPackageManager())",
        "Settings DeviceAdminAdd (loadDescription)",
    )
    patch_file(
        SRC / "packages/apps/Settings/src/com/android/settings/applications/specialaccess/deviceadmin/DeviceAdminListItem.java",
        "mInfo.loadDescription(pm)",
        "mInfo.loadDescriptionSafe(pm)",
        "mInfo.loadDescription(pm)",
        "Settings DeviceAdminListItem (loadDescription)",
    )
    patch_file(
        SRC / "packages/apps/Settings/src/com/android/settings/password/BiometricFragment.java",
        "                .setReceiveSystemEvents(true);",
        "                .setReceiveSystemEvents(true)\n                .setClassNameIfItIsConfirmDeviceCredentialActivity();",
        "                .setReceiveSystemEvents(true);",
        "Settings BiometricFragment (drop setClassNameIfItIsConfirmDeviceCredentialActivity)",
    )
    patch_file(
        SRC / "packages/modules/IntentResolver/java/src/com/android/intentresolver/IntentForwarderActivity.java",
        "                    () -> getPackageManager().resolveActivityAsUser(intent, flags, userId));\n        }\n\n        @Override\n        @Nullable\n        public CompletableFuture<ResolveInfo> resolveActivityAsUser(Intent intent, int flags,",
        "                    () -> getPackageManager().resolveActivityAsUser(intent,\n                            resolvedType, flags, userId));",
        "                    () -> getPackageManager().resolveActivityAsUser(intent, flags, userId));",
        "IntentResolver IntentForwarderActivity (resolveActivityAsUser 3-arg)",
    )

    print("=== 3. Applying clean upstream Moto-Legacy patches ===")
    clean_patches = [
        ("art", "art/0001-jit-Fall-back-to-ashmem-for-the-private-region-witho.patch"),
        ("bionic", "bionic/0004-libc-Fall-back-to-epoll_pwait-without-epoll_pwait2.patch"),
        ("system/apex", "system/apex/0001-Disable-O_DIRECT-for-old-kernels.patch"),
        ("build/make", "build/make/0002-releasetools-Build-full-non-A-B-OTAs-without-a-recov.patch"),
        ("build/make", "build/make/0003-core-Pass-the-cache-size-to-non-A-B-OTAs-without-a-c.patch"),
        ("build/make", "build/make/0007-dex_preopt_config-Pass-WITH_DEXPREOPT_BOOT_IMG_AND_S.patch"),
        ("build/make", "build/make/0008-dex_preopt_odex_install-Skip-the-uses-libraries-chec.patch"),
        ("build/make", "build/make/0009-dex_preopt_odex_install-Honor-WITH_DEXPREOPT_BOOT_IM.patch",
         ("core/dex_preopt_odex_install.mk", "ifeq (true,$(WITH_DEXPREOPT_BOOT_IMG_AND_SYSTEM_SERVER_ONLY))")),
        ("build/make", "build/make/0010-dex_preopt_odex_install-Preopt-the-speed-apps-with-t.patch"),
        ("build/make", "build/make/0012-check_partition_sizes-Allow-non-A-B-retrofit-dynamic.patch"),
    ]
    for repo_rel, p_rel, *applied_if in clean_patches:
        apply_git_patch(repo_rel, MOTO_PATCHES / p_rel, *applied_if)

    print("=== 4. Applying Android 14 adapted Linux 3.4 & retrofit-super patches ===")

    # 4a. bionic: fstat() O_PATH emulation for Linux < 3.6
    fstat_cpp = SRC / "bionic/libc/bionic/fstat.cpp"
    if not fstat_cpp.exists():
        fstat_cpp.write_text(
            '''/*
 * Copyright (C) 2026 The LineageOS Project
 *
 * SPDX-License-Identifier: Apache-2.0
 */

#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <sys/stat.h>

#include "private/FdPath.h"

#if !defined(__LP64__)

extern "C" int __fstat64(int, struct stat64*);

// Linux < 3.6 can't fstat() O_PATH file descriptors (EBADF). Emulate it
// through /proc/self/fd like fchmod() does, as realpath() and others rely
// on it.
int fstat64(int fd, struct stat64* st) {
  int saved_errno = errno;
  int result = __fstat64(fd, st);
  if (result == 0 || errno != EBADF) {
    return result;
  }

  int fd_flag = fcntl(fd, F_GETFL);
  if (fd_flag == -1 || (fd_flag & O_PATH) == 0) {
    errno = EBADF;
    return -1;
  }

  errno = saved_errno;
  return stat64(FdPath(fd).c_str(), st);
}
__strong_alias(fstat, fstat64);

#endif
'''
        )
        print("  [CREATED] bionic/libc/bionic/fstat.cpp")
    else:
        print("  [SKIP]    bionic/libc/bionic/fstat.cpp (exists)")

    patch_file(
        SRC / "bionic/libc/Android.bp",
        '"bionic/fstat.cpp",',
        '        "bionic/fchmod.cpp",\n        "bionic/fchmodat.cpp",',
        '        "bionic/fchmod.cpp",\n        "bionic/fstat.cpp",\n        "bionic/fchmodat.cpp",',
        "bionic/libc/Android.bp (+fstat.cpp)",
    )
    patch_file(
        SRC / "bionic/libc/SYSCALLS.TXT",
        "int __fstat64:fstat64(int, struct stat*) lp32",
        "int fstat64|fstat:fstat64(int, struct stat*) lp32",
        "int __fstat64:fstat64(int, struct stat*) lp32",
        "bionic/libc/SYSCALLS.TXT (__fstat64 lp32)",
    )

    # 4b. system/core: tombstoned O_TMPFILE fallback for Linux < 3.11
    tomb = SRC / "system/core/debuggerd/tombstoned/tombstoned.cpp"
    patch_file(
        tomb,
        "static bool g_no_tmpfile",
        "static InterceptManager* intercept_manager;\n",
        "static InterceptManager* intercept_manager;\n\n// Set when the kernel lacks O_TMPFILE (Linux < 3.11).\nstatic bool g_no_tmpfile = false;\n",
        "tombstoned: g_no_tmpfile flag",
    )
    patch_file(
        tomb,
        "Linux < 3.11 has no O_TMPFILE",
        '    result.fd.reset(openat(dir_fd_, ".", O_WRONLY | O_APPEND | O_TMPFILE | O_CLOEXEC, 0660));\n    if (result.fd == -1) {',
        '''    result.fd.reset(openat(dir_fd_, ".", O_WRONLY | O_APPEND | O_TMPFILE | O_CLOEXEC, 0660));
    if (result.fd == -1 && (errno == EOPNOTSUPP || errno == EISDIR || errno == EINVAL)) {
      // Linux < 3.11 has no O_TMPFILE: use a named temporary file, which
      // rename_tombstone_fd() renames into place instead of linking it.
      static unsigned tmp_counter = 0;
      g_no_tmpfile = true;
      std::string name = StringPrintf(".tmp_%s%u", file_name_prefix_.c_str(), tmp_counter++);
      unlinkat(dir_fd_, name.c_str(), 0);
      result.fd.reset(openat(dir_fd_, name.c_str(),
                             O_WRONLY | O_APPEND | O_CREAT | O_EXCL | O_CLOEXEC, 0660));
    }
    if (result.fd == -1) {''',
        "tombstoned: create_temporary_file fallback",
    )
    patch_file(
        tomb,
        "if (g_no_tmpfile)",
        '  std::string fd_path = StringPrintf("/proc/self/fd/%d", fd.get());\n  rc = linkat(AT_FDCWD, fd_path.c_str(), dirfd.get(), path.c_str(), AT_SYMLINK_FOLLOW);',
        '''  std::string fd_path = StringPrintf("/proc/self/fd/%d", fd.get());
  if (g_no_tmpfile) {
    // Named temporary file (no O_TMPFILE): move it into place.
    char tmp_path[PATH_MAX];
    ssize_t len = readlink(fd_path.c_str(), tmp_path, sizeof(tmp_path) - 1);
    if (len == -1) {
      PLOG(ERROR) << "failed to resolve temporary tombstone for " << path;
      return false;
    }
    tmp_path[len] = '\\0';
    if (renameat(AT_FDCWD, tmp_path, dirfd.get(), path.c_str()) != 0) {
      PLOG(ERROR) << "failed to rename tombstone to " << path;
      return false;
    }
    return true;
  }
  rc = linkat(AT_FDCWD, fd_path.c_str(), dirfd.get(), path.c_str(), AT_SYMLINK_FOLLOW);''',
        "tombstoned: rename_tombstone_fd fallback",
    )

    # 4c. build/make/core/Makefile: TARGET_NO_RECOVERY + BOARD_SUPER_EMPTY_PARTITIONS
    mk = SRC / "build/make/core/Makefile"
    patch_file(
        mk,
        "$(if $(filter true,$(TARGET_NO_RECOVERY)),$(TARGET_RECOVERY_FSTAB))",
        "    ifeq ($(recovery_fstab),)\n      build_ota_package := false\n    endif",
        "    ifeq ($(recovery_fstab)$(if $(filter true,$(TARGET_NO_RECOVERY)),$(TARGET_RECOVERY_FSTAB)),)\n      build_ota_package := false\n    endif",
        "build/make/core/Makefile: allow OTA with TARGET_NO_RECOVERY",
    )
    patch_file(
        mk,
        "$(filter $(PRODUCT_OUT)/install/%,$(ALL_DEFAULT_INSTALLED_MODULES))",
        "$(BUILT_TARGET_FILES_DIR): $(updater_dep)\n",
        "$(BUILT_TARGET_FILES_DIR): $(updater_dep)\nifeq ($(TARGET_NO_RECOVERY),true)\n$(BUILT_TARGET_FILES_DIR): $(TARGET_RECOVERY_FSTAB) \\\n    $(filter $(PRODUCT_OUT)/install/%,$(ALL_DEFAULT_INSTALLED_MODULES))\nendif\n",
        "build/make/core/Makefile: target-files deps for TARGET_NO_RECOVERY",
    )
    patch_file(
        mk,
        "$(zip_root)/META/recovery.fstab",
        "\t$(hide) cp $(INSTALLED_MISC_INFO_TARGET) $(zip_root)/META/misc_info.txt\n",
        """\t$(hide) cp $(INSTALLED_MISC_INFO_TARGET) $(zip_root)/META/misc_info.txt
ifeq ($(TARGET_NO_RECOVERY),true)
ifneq ($(TARGET_RECOVERY_FSTAB),)
\t@# Without a recovery image, keep the fstab for non-A/B OTA packages.
\t$(hide) cp $(TARGET_RECOVERY_FSTAB) $(zip_root)/META/recovery.fstab
endif
\t@# Keep OTA install helpers (backuptool) when recovery image is omitted.
\t$(hide) $(call package_files-copy-root, \\
\t    $(PRODUCT_OUT)/install,$(zip_root)/INSTALL)
endif
""",
        "build/make/core/Makefile: copy META/recovery.fstab and INSTALL/",
    )
    patch_file(
        mk,
        "super_empty_partitions=$(BOARD_SUPER_EMPTY_PARTITIONS)",
        "  $(if $(filter true,$(TARGET_USERIMAGES_SPARSE_EXT_DISABLED)), \\",
        "  $(if $(BOARD_SUPER_EMPTY_PARTITIONS), \\\n    echo \"super_empty_partitions=$(BOARD_SUPER_EMPTY_PARTITIONS)\" >> $(1))\n  $(if $(filter true,$(TARGET_USERIMAGES_SPARSE_EXT_DISABLED)), \\",
        "build/make/core/Makefile: dump super_empty_partitions",
    )

    # 4d. build/make/tools/releasetools/common.py: META/recovery.fstab + empty writable logical partitions
    cpy = SRC / "build/make/tools/releasetools/common.py"
    patch_file(
        cpy,
        "META/recovery.fstab",
        "    return LoadRecoveryFSTab(\n        read_helper, info_dict['fstab_version'], recovery_fstab_path)\n\n  return None\n",
        """    return LoadRecoveryFSTab(
        read_helper, info_dict['fstab_version'], recovery_fstab_path)

  # Devices without a recovery image keep it in META for non-A/B OTAs.
  if DoesInputFileContain(input_file, 'META/recovery.fstab'):
    return LoadRecoveryFSTab(
        read_helper, info_dict['fstab_version'], 'META/recovery.fstab')

  return None
""",
        "releasetools/common.py: load META/recovery.fstab",
    )
    patch_file(
        cpy,
        "self._empty_partitions = []",
        """    if source_info_dict is None:
      self._remove_all_before_apply = True
      source_info_dict = {}

    block_diff_dict = collections.OrderedDict(""",
        """    if source_info_dict is None:
      self._remove_all_before_apply = True
      source_info_dict = {}

    self._empty_partitions = []
    if self._remove_all_before_apply:
      for entry in shlex.split(info_dict.get(
              "super_empty_partitions", "").strip()):
        name, group, size = entry.split(":")
        self._empty_partitions.append((name, group, int(size)))

    block_diff_dict = collections.OrderedDict(""",
        "releasetools/common.py: parse super_empty_partitions",
    )
    patch_file(
        cpy,
        "Zero the start of empty partition",
        """    else:
      script.AppendExtra('assert(update_dynamic_partitions('
                        'package_extract_file("dynamic_partitions_op_list")));')

    if write_verify_script:""",
        """    else:
      script.AppendExtra('assert(update_dynamic_partitions('
                        'package_extract_file("dynamic_partitions_op_list")));')

    for name, _, _ in self._empty_partitions:
      script.Comment('Zero the start of empty partition %s' % name)
      zero = ('concat("dd if=/dev/zero of=", map_partition("%s"), '
              '" bs=1048576 count=1")' % name)
      script.AppendExtra(
          '(run_program("/system/bin/sh", "-c", %s) == 0 || '
          'run_program("/sbin/sh", "-c", %s) == 0 || '
          'ui_print("Warning: could not zero %s"));' % (zero, zero, name))
      script.AppendExtra('unmap_partition("%s");' % name)

    if write_verify_script:""",
        "releasetools/common.py: zero empty logical partitions in OTA script",
    )
    patch_file(
        cpy,
        "append('add %s %s writable' % (name, group))",
        """    for p, u in self._partition_updates.items():
      if u.src_group and u.tgt_group and u.src_group != u.tgt_group:
        comment('Move partition %s from default to %s' %
                (p, u.tgt_group))
        append('move %s %s' % (p, u.tgt_group))


def GetBootImageBuildProp""",
        """    for p, u in self._partition_updates.items():
      if u.src_group and u.tgt_group and u.src_group != u.tgt_group:
        comment('Move partition %s from default to %s' %
                (p, u.tgt_group))
        append('move %s %s' % (p, u.tgt_group))

    for name, group, size in self._empty_partitions:
      comment('Add empty partition %s to group %s' % (name, group))
      append('add %s %s writable' % (name, group))
      append('resize %s %d' % (name, size))


def GetBootImageBuildProp""",
        "releasetools/common.py: add empty logical partitions as writable",
    )

    # 4e. build/soong: OnlyPreoptBootImageAndSystemServer + SpeedApps + keep skipped dex compressed
    patch_file(
        SRC / "build/soong/dexpreopt/config.go",
        "OnlyPreoptBootImageAndSystemServer bool",
        "\tOnlyPreoptArtBootImage bool // only preopt jars in the ART boot image\n",
        "\tOnlyPreoptArtBootImage bool // only preopt jars in the ART boot image\n\tOnlyPreoptBootImageAndSystemServer bool // only preopt boot images, system_server, and speed apps\n",
        "build/soong/dexpreopt/config.go",
    )
    patch_file(
        SRC / "build/soong/dexpreopt/dexpreopt.go",
        "global.OnlyPreoptBootImageAndSystemServer",
        "\tif global.OnlyPreoptArtBootImage {\n\t\treturn true\n\t}\n\n\treturn false",
        """\tif global.OnlyPreoptArtBootImage {
\t\treturn true
\t}

\tif global.OnlyPreoptBootImageAndSystemServer &&
\t\t!global.AllSystemServerJars(ctx).ContainsJar(module.Name) &&
\t\t!android.InList(module.Name, global.SpeedApps) {
\t\treturn true
\t}

\treturn false""",
        "build/soong/dexpreopt/dexpreopt.go",
    )
    patch_file(
        SRC / "build/soong/java/java.go",
        "global.OnlyPreoptBootImageAndSystemServer",
        "\t// Store uncompressed dex files that are preopted on /system.\n\tif !dexpreopter.dexpreoptDisabled(ctx, libName) && (ctx.Host() || !dexpreopter.odexOnSystemOther(ctx, libName, dexpreopter.installPath)) {\n\t\treturn true\n\t}",
        """\t// Store uncompressed dex files that are preopted on /system.
\tglobal := dexpreopt.GetGlobalConfig(ctx)
\tif !dexpreopter.dexpreoptDisabled(ctx, libName) && !global.DisablePreopt &&
\t\t!(global.OnlyPreoptBootImageAndSystemServer &&
\t\t\t!global.AllSystemServerJars(ctx).ContainsJar(libName) &&
\t\t\t!android.InList(libName, global.SpeedApps)) &&
\t\t(ctx.Host() || !dexpreopter.odexOnSystemOther(ctx, libName, dexpreopter.installPath)) {
\t\treturn true
\t}""",
        "build/soong/java/java.go",
    )

    # ContactsProvider security fix (2025) uses SQLiteTokenizer.OPTION_CHECK_BRACKETS,
    # absent from LineageOS-UL frameworks/base: do the bracket check locally.
    patch_file(
        SRC / "packages/providers/ContactsProvider/src/com/android/providers/contacts/util/SelectionBuilder.java",
        "checkBalancedBrackets(",
        "            SQLiteTokenizer.tokenize(clause, SQLiteTokenizer.OPTION_CHECK_BRACKETS, null);\n            mWhereClauses.add(clause);\n        }\n        return this;\n    }\n",
        """            SQLiteTokenizer.tokenize(clause, SQLiteTokenizer.OPTION_NONE, t -> {});
            checkBalancedBrackets(clause);
            mWhereClauses.add(clause);
        }
        return this;
    }

    private static void checkBalancedBrackets(String sql) {
        int depth = 0;
        char quote = 0;
        for (int i = 0; i < sql.length(); i++) {
            final char ch = sql.charAt(i);
            if (quote != 0) {
                if (ch == quote) quote = 0;
            } else if (ch == '\\'' || ch == '"' || ch == '`') {
                quote = ch;
            } else if (ch == '[') {
                quote = ']';
            } else if (ch == '(') {
                depth++;
            } else if (ch == ')') {
                if (--depth < 0) throw new IllegalArgumentException("Unbalanced brackets in '" + sql + "'");
            }
        }
        if (depth != 0 || quote != 0) {
            throw new IllegalArgumentException("Unbalanced brackets in '" + sql + "'");
        }
    }
""",
        "ContactsProvider SelectionBuilder bracket check",
    )

    # packages/services/Mms passes callingUser through IMms, but LineageOS-UL
    # frameworks/base IMms.aidl has no such parameter: derive it from Binder instead.
    mms = SRC / "packages/services/Mms/src/com/android/mms/service/MmsService.java"
    txt = mms.read_text()
    if "LOS21-UL: callingUser from Binder" not in txt:
        import re
        n = 0
        for name in ("sendMessage", "downloadMessage", "importMultimediaMessage",
                     "addMultimediaMessageDraft"):
            pat = re.compile(r"(public \w+ " + name + r"\()([^)]*?)int callingUser,\s*([^)]*\)[^{;]*\{\n)")
            txt, k = pat.subn(lambda m: m.group(1) + m.group(2) + m.group(3)
                              + "            // LOS21-UL: callingUser from Binder\n"
                              + "            final int callingUser = android.os.Binder.getCallingUserHandle().getIdentifier();\n",
                              txt, count=1)
            n += k
        if n != 4:
            raise RuntimeError(f"MmsService callingUser patch matched {n}/4 methods")
        mms.write_text(txt)
        print("  [PATCHED] MmsService IMms callingUser")
    else:
        print("  [SKIP]    MmsService IMms callingUser (already applied)")

    # Duplicate sysprops rejected by post_process_props: keep one definition each.
    # (go_defaults_common.prop owns heapgrowthlimit/kill_heaviest_task, titan owns
    # vc_call_vol_steps, main.mk/lineage own ro.secure/ro.adb.secure -> WITH_ADB_INSECURE)
    common = SRC / "device/motorola/msm8226-common"
    for rel, line in (("msm8226.mk", "    dalvik.vm.heapgrowthlimit=96m \\\n"),
                      ("msm8226.mk", "    ro.lmk.kill_heaviest_task=false \\\n"),
                      ("msm8226.mk", "    ro.secure=0 \\\n"),
                      ("msm8226.mk", "    ro.adb.secure=0 \\\n"),
                      ("system.prop", "ro.config.vc_call_vol_steps=7\n")):
        f = common / rel
        txt = f.read_text()
        if line in txt:
            f.write_text(txt.replace(line, "", 1))
            print(f"  [PATCHED] {rel}: drop duplicate {line.split('=')[0].strip()}")
        else:
            print(f"  [SKIP]    {rel}: {line.split('=')[0].strip()} (already dropped)")

    # light@2.0 HIDL (served by android.hardware.light@2.0-service, still used by
    # LightsService's native fallback) is absent from the A14 framework matrices.
    patch_file(
        SRC / "device/motorola/msm8226-common/framework_compatibility_matrix.xml",
        "<name>android.hardware.light</name>",
        "</compatibility-matrix>",
        """    <hal format="hidl" optional="true">
        <name>android.hardware.light</name>
        <version>2.0</version>
        <interface>
            <name>ILight</name>
            <instance>default</instance>
        </interface>
    </hal>
</compatibility-matrix>""",
        "framework_compatibility_matrix.xml (+ light@2.0)",
    )

    # Moto-Legacy build/make 0013 emits "add <part> <group> writable" for empty
    # logical partitions (metadata); teach the updater's op parser that 3rd arg.
    patch_file(
        SRC / "bootable/recovery/updater/updater_runtime_dynamic_partitions.cpp",
        "LOS21-UL: optional writable",
        """bool PerformOpAdd(const OpParameters& params) {
  if (!params.ExpectArgSize(2)) return false;
  const auto& partition_name_suffix = AddSlotSuffix(params.arg(0));
  const auto& group_name_suffix = AddSlotSuffix(params.arg(1));

  if (params.builder->AddPartition(partition_name_suffix, group_name_suffix,
                                   LP_PARTITION_ATTR_READONLY) == nullptr) {""",
        """bool PerformOpAdd(const OpParameters& params) {
  // LOS21-UL: optional writable 3rd argument (empty partitions such as metadata).
  const bool writable = params.tokens.size() == 4 && params.arg(2) == "writable";
  if (!writable && !params.ExpectArgSize(2)) return false;
  const auto& partition_name_suffix = AddSlotSuffix(params.arg(0));
  const auto& group_name_suffix = AddSlotSuffix(params.arg(1));

  if (params.builder->AddPartition(partition_name_suffix, group_name_suffix,
                                   writable ? LP_PARTITION_ATTR_NONE
                                            : LP_PARTITION_ATTR_READONLY) == nullptr) {""",
        "updater: add op accepts 'writable'",
    )

    # Camera HAL is disabled (TARGET_HAS_CAMERA unset), but mm-qcamera-daemon still
    # starts and crash-loops (libmot_sensorlistener needs the missing shim).
    patch_file(
        SRC / "device/motorola/msm8226-common/rootdir/etc/init.qcom.rc",
        "    # LOS21-UL: camera disabled",
        "service qcamerasvr /vendor/bin/mm-qcamera-daemon\n    class late_start\n",
        "service qcamerasvr /vendor/bin/mm-qcamera-daemon\n    class late_start\n    # LOS21-UL: camera disabled\n    disabled\n",
        "init.qcom.rc (qcamerasvr disabled)",
    )

    # msm8226-common's rc files (written for Android 16, whose adbd only has the
    # AIO FunctionFS path) force A14 adbd onto the legacy blocking path, whose USB
    # read/write threads hang on this kernel (device stays "offline"). The kernel
    # carries the f_fs AIO backport, so keep A14's default nonblocking path.
    for rc in ("init.debug.adb.rc", "init.qcom.usb.rc"):
        f = SRC / "device/motorola/msm8226-common/rootdir/etc" / rc
        txt = f.read_text()
        new = "".join(l for l in txt.splitlines(keepends=True)
                      if not any(k in l for k in ("setprop sys.usb.ffs.aio_compat 1",
                                                  "setprop persist.adb.nonblocking_ffs 0",
                                                  "setprop ro.adb.nonblocking_ffs 0",
                                                  "# This kernel lacks async I/O on FunctionFS",
                                                  "# (init.qcom.usb.rc only does it on init")))
        if new != txt:
            f.write_text(new)
            print(f"  [PATCHED] {rc}: keep adbd on the AIO FunctionFS path")
        else:
            print(f"  [SKIP]    {rc}: adbd AIO path (already applied)")

    # keystore2: Linux 3.4 binder has no TXN_SECURITY_CTX, so calling_sid is
    # always None and every permission check fails (system_server dies in
    # LockSettingsService). Fall back to getpidcon(calling pid), as in Moto-Legacy's
    # system/security 0001 (adapted to the A14 code).
    ks = SRC / "system/security/keystore2/src/utils.rs"
    txt = ks.read_text()
    if "fn with_caller_context" not in txt:
        old_sid = """calling_sid
                .ok_or_else(Error::sys)
                .context(ks_err!("Cannot check permission without calling_sid."))?"""
        if txt.count(old_sid) != 3 or txt.count("ThreadState::with_calling_sid(|calling_sid| {") != 3:
            raise RuntimeError("keystore2 utils.rs: unexpected layout")
        txt = txt.replace(old_sid, "calling_sid")
        txt = txt.replace("ThreadState::with_calling_sid(|calling_sid| {", "with_caller_context(|calling_sid| {")
        helper = """pub const UNDEFINED_NOT_AFTER: i64 = 253402300799000i64;

/// Calls `f` with the SELinux context of the binder caller. Kernels without
/// binder security contexts (Linux < 4.20, no TXN_SECURITY_CTX) never send it:
/// look it up by the calling pid there, like servicemanager does.
fn with_caller_context<T>(
    f: impl FnOnce(&std::ffi::CStr) -> anyhow::Result<T>,
) -> anyhow::Result<T> {
    ThreadState::with_calling_sid(|calling_sid| match calling_sid {
        Some(sid) => f(sid),
        None => {
            let context = keystore2_selinux::getpidcon(ThreadState::get_calling_pid())
                .context(ks_err!("Cannot check permission without calling_sid."))?;
            f(&context)
        }
    })
}
"""
        txt = txt.replace("pub const UNDEFINED_NOT_AFTER: i64 = 253402300799000i64;\n", helper, 1)
        ks.write_text(txt)
        print("  [PATCHED] keystore2 utils.rs: getpidcon fallback without calling_sid")
    else:
        print("  [SKIP]    keystore2 getpidcon fallback (already applied)")

    # A14's wpa_supplicant only serves the AIDL ISupplicant; the HIDL interface
    # lines leave servicemanager unable to start it (Wi-Fi never comes up).
    patch_file(
        SRC / "device/motorola/msm8226-common/rootdir/etc/init.qcom.rc",
        "    # LOS21-UL: AIDL supplicant",
        "    interface android.hardware.wifi.supplicant@1.0::ISupplicant default\n"
        "    interface android.hardware.wifi.supplicant@1.1::ISupplicant default\n"
        "    interface android.hardware.wifi.supplicant@1.2::ISupplicant default\n",
        "    # LOS21-UL: AIDL supplicant\n"
        "    interface aidl android.hardware.wifi.supplicant.ISupplicant/default\n",
        "init.qcom.rc (wpa_supplicant AIDL interface)",
    )

    # prima is built in, so its static ieee80211_channel arrays survive a
    # driver unload/reload (every Wi-Fi off/on on A14). The previous session's
    # regulatory flags (e.g. DISABLED on ch 10-13 while world-roaming) end up
    # in orig_flags at the next wiphy_register and can never be cleared, so
    # those channels stay unusable until reboot. Reset them on every init.
    patch_file(
        SRC / "kernel/motorola/msm8226/drivers/staging/prima/CORE/HDD/src/wlan_hdd_cfg80211.c",
        "LOS21-UL: reset static channel state",
        "   wiphy->bands[IEEE80211_BAND_2GHZ] = &wlan_hdd_band_2_4_GHZ;\n",
        "   /* LOS21-UL: reset static channel state left by a previous load */\n"
        "   {\n"
        "       struct { struct ieee80211_channel *ch; int n; } tbl[] = {\n"
        "           { hdd_channels_2_4_GHZ, ARRAY_SIZE(hdd_channels_2_4_GHZ) },\n"
        "           { hdd_social_channels_2_4_GHZ, ARRAY_SIZE(hdd_social_channels_2_4_GHZ) },\n"
        "           { hdd_channels_5_GHZ, ARRAY_SIZE(hdd_channels_5_GHZ) },\n"
        "       };\n"
        "       int t, c;\n"
        "       for (t = 0; t < ARRAY_SIZE(tbl); t++)\n"
        "           for (c = 0; c < tbl[t].n; c++) {\n"
        "               tbl[t].ch[c].flags = 0;\n"
        "               tbl[t].ch[c].max_antenna_gain = 0;\n"
        "               tbl[t].ch[c].max_power = 30;\n"
        "               tbl[t].ch[c].beacon_found = false;\n"
        "           }\n"
        "   }\n"
        "   wiphy->bands[IEEE80211_BAND_2GHZ] = &wlan_hdd_band_2_4_GHZ;\n",
        "prima: reset static channel flags on driver load",
    )

    # prima (kernel 3.4) only enables PMF when connect carries
    # NL80211_MFP_REQUIRED; with an MFPC RSNE but no REQUIRED it rejects
    # PMF-capable APs ("we don't need PMF connection eventhough both parties
    # are capable"). wpa_supplicant upgrades optional PMF to required for such
    # APs, except when the driver does BSS selection, which prima advertises.
    # Old drivers can't signal "optional" (no MFP_OPTIONAL), so upgrade there.
    patch_file(
        SRC / "external/wpa_supplicant_8/wpa_supplicant/wpa_supplicant.c",
        "LOS21-UL: legacy drivers need MFP required",
        "\t\tif (!wpas_driver_bss_selection(wpa_s) && rsn &&\n"
        "\t\t    wpa_parse_wpa_ie(rsn, 2 + rsn[1], &ie) == 0 &&\n",
        "\t\t/* LOS21-UL: legacy drivers need MFP required */\n"
        "\t\tif ((!wpas_driver_bss_selection(wpa_s) ||\n"
        "\t\t     !(wpa_s->drv_flags & WPA_DRIVER_FLAGS_MFP_OPTIONAL)) &&\n"
        "\t\t    rsn &&\n"
        "\t\t    wpa_parse_wpa_ie(rsn, 2 + rsn[1], &ie) == 0 &&\n",
        "wpa_supplicant: require MFP on legacy BSS-selection drivers",
    )

    # Boot stalls ~5.5 min: keymaster@4.1 (and then vold/init) block in
    # getrandom() until the nonblocking pool is initialized, which on this 3.4
    # kernel takes minutes of interrupt entropy. The 3.4 hwrng core never feeds
    # the pool, so credit an initial read of the MSM PRNG at probe time (what
    # newer kernels do via add_hwgenerator_randomness).
    K = SRC / "kernel/motorola/msm8226"
    patch_file(
        K / "drivers/char/random.c",
        "LOS21-UL: hwrng seeding",
        "EXPORT_SYMBOL(add_device_randomness);\n",
        "EXPORT_SYMBOL(add_device_randomness);\n"
        "\n"
        "/* LOS21-UL: hwrng seeding - mix and credit hardware RNG output */\n"
        "void add_hwgenerator_randomness(const char *buffer, size_t count,\n"
        "\t\t\t\tsize_t entropy)\n"
        "{\n"
        "\tmix_pool_bytes(&input_pool, buffer, count, NULL);\n"
        "\tcredit_entropy_bits(&input_pool, entropy);\n"
        "\tmix_pool_bytes(&nonblocking_pool, buffer, count, NULL);\n"
        "\tcredit_entropy_bits(&nonblocking_pool, entropy);\n"
        "}\n"
        "EXPORT_SYMBOL_GPL(add_hwgenerator_randomness);\n",
        "random: add add_hwgenerator_randomness",
    )
    patch_file(
        K / "include/linux/random.h",
        "add_hwgenerator_randomness",
        "extern void add_device_randomness(const void *, unsigned int);\n",
        "extern void add_device_randomness(const void *, unsigned int);\n"
        "extern void add_hwgenerator_randomness(const char *buffer, size_t count,\n"
        "\t\t\t\t       size_t entropy);\n",
        "random.h: declare add_hwgenerator_randomness",
    )
    patch_file(
        K / "drivers/char/hw_random/msm_rng.c",
        "LOS21-UL: seed entropy pool",
        "\terror = hwrng_register(&msm_rng);\n"
        "\tif (error) {\n"
        "\t\tdev_err(&pdev->dev, \"failed to register hwrng\\n\");\n"
        "\t\terror = -EPERM;\n"
        "\t\tgoto rollback_clk;\n"
        "\t}\n",
        "\terror = hwrng_register(&msm_rng);\n"
        "\tif (error) {\n"
        "\t\tdev_err(&pdev->dev, \"failed to register hwrng\\n\");\n"
        "\t\terror = -EPERM;\n"
        "\t\tgoto rollback_clk;\n"
        "\t}\n"
        "\t/* LOS21-UL: seed entropy pool so getrandom() doesn't block boot */\n"
        "\t{\n"
        "\t\tu32 seed[16];\n"
        "\t\tint i, got = 0;\n"
        "\t\tfor (i = 0; i < 8 && got < sizeof(seed); i++)\n"
        "\t\t\tgot += msm_rng_read(&msm_rng, (u8 *)seed + got,\n"
        "\t\t\t\t\t     sizeof(seed) - got, false);\n"
        "\t\tif (got > 0)\n"
        "\t\t\tadd_hwgenerator_randomness((const char *)seed, got, got * 4);\n"
        "\t\tmemset(seed, 0, sizeof(seed));\n"
        "\t}\n",
        "msm_rng: seed entropy pool at probe",
    )
    patch_file(
        K / "drivers/char/hw_random/msm_rng.c",
        "#include <linux/random.h>",
        "#include <linux/hw_random.h>\n",
        "#include <linux/hw_random.h>\n#include <linux/random.h>\n",
        "msm_rng: include random.h",
    )

    print("=== HWC: cache-based MDP comp first ===")
    # HWC2On1Adapter marks geometry changed on nearly every frame, which made
    # the HWC always pick load-based comp: the static bottom layers (wallpaper,
    # launcher) got the MDP pipes and the animating top layer (shade, QS) was
    # composed by the GPU. Cache-based comp puts updating layers on MDP and
    # keeps the unchanged ones in the (reused) framebuffer target.
    patch_file(
        SRC / "hardware/qcom-caf/msm8974/display/libhwcomposer/hwc_mdpcomp.cpp",
        "LOS21-UL: cache-based comp first",
        "    if(isSkipPresent(ctx, mDpy) or list->flags & HWC_GEOMETRY_CHANGED) {\n",
        "    /* LOS21-UL: cache-based comp first, the HWC2 adapter flags geometry\n"
        "     * changes on almost every frame */\n"
        "    if(isSkipPresent(ctx, mDpy)) {\n",
        "hwc_mdpcomp: try cache-based comp first",
    )
    # The adapter stored the HWC2 surface damage but never copied it into the
    # HWC1 layer, so numRects stayed 0 ("whole layer updated") for every layer
    # and the QCOM HWC could never keep unchanged layers in a cached FB.
    patch_file(
        SRC / "hardware/interfaces/graphics/composer/2.1/utils/hwc2on1adapter/HWC2On1Adapter.cpp",
        "LOS21-UL: forward surface damage to HWC1",
        "    for (size_t i = 0; i < mVisibleRegion.size(); i++) {\n"
        "        rects[i] = mVisibleRegion[i];\n"
        "    }\n"
        "}\n",
        "    for (size_t i = 0; i < mVisibleRegion.size(); i++) {\n"
        "        rects[i] = mVisibleRegion[i];\n"
        "    }\n"
        "\n"
        "    /* LOS21-UL: forward surface damage to HWC1 (rects are already counted in\n"
        "     * allocateRequestedContents), otherwise every layer looks updated */\n"
        "    auto& hwc1SurfaceDamage = hwc1Layer.surfaceDamage;\n"
        "    hwc1SurfaceDamage.numRects = mSurfaceDamage.size();\n"
        "    hwc_rect_t* damageRects = mDisplay.GetRects(hwc1SurfaceDamage.numRects);\n"
        "    hwc1SurfaceDamage.rects = damageRects;\n"
        "    for (size_t i = 0; damageRects && i < mSurfaceDamage.size(); i++) {\n"
        "        damageRects[i] = mSurfaceDamage[i];\n"
        "    }\n"
        "}\n",
        "hwc2on1adapter: forward surface damage",
    )
    # Cache-first alone made layers that update every other frame (IME) flip
    # in and out of the FB, forcing a GPU redraw per frame: only cache layers
    # that stayed unchanged for a while.
    patch_file(
        SRC / 'hardware/qcom-caf/msm8974/display/libhwcomposer/hwc_mdpcomp.h',
        'LOS21-UL: static layer tracking',
        '    bool mModeOn; // if prepare happened\n',
        '    /* LOS21-UL: static layer tracking. A layer is cached in the FB only after\n     * it stayed unchanged for kStaticFrames frames, so layers that update\n     * every other frame (IME) keep their MDP pipe instead of forcing a GPU\n     * redraw of the FB target on every frame. */\n    static const int kStaticFrames = 20;\n    void updateStaticCounts(hwc_context_t *ctx, hwc_display_contents_1_t* list);\n    buffer_handle_t mLastHnd[MAX_NUM_APP_LAYERS];\n    int mStaticCnt[MAX_NUM_APP_LAYERS];\n    bool mModeOn; // if prepare happened\n',
        'hwc_mdpcomp.h: static layer tracking',
    )
    patch_file(
        SRC / 'hardware/qcom-caf/msm8974/display/libhwcomposer/hwc_mdpcomp.cpp',
        'LOS21-UL: init static counts',
        'MDPComp::MDPComp(int dpy) : mDpy(dpy), mModeOn(false), mPrevModeOn(false) {\n};\n',
        'MDPComp::MDPComp(int dpy) : mDpy(dpy), mModeOn(false), mPrevModeOn(false) {\n    /* LOS21-UL: init static counts */\n    memset(mLastHnd, 0, sizeof(mLastHnd));\n    memset(mStaticCnt, 0, sizeof(mStaticCnt));\n};\n\nvoid MDPComp::updateStaticCounts(hwc_context_t *ctx,\n        hwc_display_contents_1_t* list) {\n    const int numAppLayers = ctx->listStats[mDpy].numAppLayers;\n    for(int i = 0; i < MAX_NUM_APP_LAYERS; i++) {\n        if(i >= numAppLayers) {\n            mLastHnd[i] = NULL;\n            mStaticCnt[i] = 0;\n            continue;\n        }\n        hwc_layer_1_t* layer = &list->hwLayers[i];\n        if(layer->handle != mLastHnd[i] || layerUpdating(layer))\n            mStaticCnt[i] = 0;\n        else if(mStaticCnt[i] < kStaticFrames)\n            mStaticCnt[i]++;\n        mLastHnd[i] = layer->handle;\n    }\n}\n',
        'hwc_mdpcomp.cpp: static counts',
    )
    patch_file(
        SRC / 'hardware/qcom-caf/msm8974/display/libhwcomposer/hwc_mdpcomp.cpp',
        'LOS21-UL: track static layers',
        '    //Do not cache the information for next draw cycle.\n    if(numLayers > MAX_NUM_APP_LAYERS or (!numLayers)) {\n',
        '    /* LOS21-UL: track static layers */\n    if(numLayers > 0 && numLayers <= MAX_NUM_APP_LAYERS)\n        updateStaticCounts(ctx, list);\n\n    //Do not cache the information for next draw cycle.\n    if(numLayers > MAX_NUM_APP_LAYERS or (!numLayers)) {\n',
        'hwc_mdpcomp.cpp: call updateStaticCounts',
    )
    patch_file(
        SRC / 'hardware/qcom-caf/msm8974/display/libhwcomposer/hwc_mdpcomp.cpp',
        'LOS21-UL: cache only long-static layers',
        '        hwc_layer_1_t * layer = &list->hwLayers[i];\n        if (!layerUpdating(layer)) {\n',
        '        hwc_layer_1_t * layer = &list->hwLayers[i];\n        /* LOS21-UL: cache only long-static layers */\n        if (!layerUpdating(layer) && mStaticCnt[i] >= kStaticFrames) {\n',
        'hwc_mdpcomp.cpp: cache only long-static layers',
    )

    print("=== CPU: 4 cores online, tuned interactive governor ===")
    gov = "/sys/devices/system/cpu/cpufreq/interactive"
    cpu_tune = (
        "    rm /data/system/default_values\n"
        "    # LOS21-UL: keep all 4 cores online. mpdecision unplugs 2 of them\n"
        "    # during UI frames while the CPU is already at its top clock.\n"
        "    stop mpdecision\n"
        "    write /sys/devices/system/cpu/cpu1/online 1\n"
        "    write /sys/devices/system/cpu/cpu2/online 1\n"
        "    write /sys/devices/system/cpu/cpu3/online 1\n"
        "    write /sys/devices/system/cpu/cpu0/cpufreq/scaling_governor interactive\n"
        "    write /sys/devices/system/cpu/cpu0/cpufreq/scaling_min_freq 300000\n"
        "    write /sys/devices/system/cpu/cpu0/cpufreq/scaling_max_freq 1190400\n"
        f"    write {gov}/boost 0\n"
        f"    write {gov}/boostpulse_duration 180000\n"
        f"    write {gov}/go_hispeed_load 50\n"
        f"    write {gov}/hispeed_freq 1190400\n"
        f"    write {gov}/above_hispeed_delay 0\n"
        f"    write {gov}/min_sample_time 60000\n"
        f"    write {gov}/timer_rate 10000\n"
        f"    write {gov}/timer_slack 20000\n"
        f"    write {gov}/io_is_busy 1\n"
        f"    write {gov}/target_loads 65\n"
        f"    write {gov}/sync_freq 787200\n"
        f"    write {gov}/up_threshold_any_cpu_load 50\n"
        f"    write {gov}/up_threshold_any_cpu_freq 998400\n"
        "    # PowerHAL would reset these on every screen wake: make them\n"
        "    # read-only for it, but keep boostpulse writable.\n"
        "    chown root root /sys/devices/system/cpu/cpu0/cpufreq/scaling_min_freq\n"
        "    chmod 0444 /sys/devices/system/cpu/cpu0/cpufreq/scaling_min_freq\n"
    )
    for f in ("go_hispeed_load", "hispeed_freq", "above_hispeed_delay",
              "min_sample_time", "timer_rate", "target_loads"):
        cpu_tune += f"    chown root root {gov}/{f}\n    chmod 0444 {gov}/{f}\n"
    cpu_tune += f"    chown system system {gov}/boost\n    chmod 0664 {gov}/boost\n"
    cpu_tune += f"    chown system system {gov}/boostpulse\n    chmod 0664 {gov}/boostpulse\n"
    patch_file(
        SRC / "device/motorola/msm8226-common/rootdir/etc/init.qcom.rc",
        "LOS21-UL: keep all 4 cores online",
        "    rm /data/system/default_values\n    start mpdecision\n",
        cpu_tune,
        "init.qcom.rc (4 cores online, tuned interactive)",
    )

    print("=== No-SIM Wi-Fi-only + disable bring-up eMMC logcatd/traced ===")
    # Drop telephony feature XMLs (Wi-Fi-only device: no SIM used -> skips MmsServiceBroker,
    # hides empty signal icon, avoids TeleService/com.android.phone persistent 38 MB RSS & ANRs)
    msm_mk = SRC / "device/motorola/msm8226-common/msm8226.mk"
    mk_txt = msm_mk.read_text()
    mk_changed = False
    for drop_line in (
        "    frameworks/native/data/etc/android.hardware.telephony.cdma.xml:$(TARGET_COPY_OUT_VENDOR)/etc/permissions/android.hardware.telephony.cdma.xml \\\n",
        "    frameworks/native/data/etc/android.hardware.telephony.gsm.xml:$(TARGET_COPY_OUT_VENDOR)/etc/permissions/android.hardware.telephony.gsm.xml \\\n",
        "    persist.traced.enable=1 \\\n",
        "    persist.traced.enable=0 \\\n",
        "    persist.logd.logpersistd=logcatd \\\n",
        "    persist.logd.logpersistd.buffer=all \\\n",
        "    persist.logd.logpersistd.size=20\n",
    ):
        if drop_line in mk_txt:
            mk_txt = mk_txt.replace(drop_line, "", 1)
            mk_changed = True
    # Clean trailing backslash left if persist.logd.logpersistd.size=20 was the last prop line
    if "    persist.logd.size=4M \\\nendif" in mk_txt:
        mk_txt = mk_txt.replace("    persist.logd.size=4M \\\nendif", "    persist.logd.size=256K\nendif", 1)
        mk_changed = True
    elif "    persist.logd.size=4M \\\n" in mk_txt:
        mk_txt = mk_txt.replace("    persist.logd.size=4M \\\n", "    persist.logd.size=256K \\\n", 1)
        mk_changed = True
    if mk_changed:
        msm_mk.write_text(mk_txt)
        print("  [PATCHED] msm8226.mk (no-SIM telephony XMLs, logd 256K, drop logcatd/traced)")
    else:
        print("  [SKIP]    msm8226.mk (no-SIM/logd/traced already patched)")

    # Disable cellular RIL/modem HALs & daemons (keep rmt_storage/rfs_access/wcnss-service for Wi-Fi)
    patch_file(
        SRC / "device/motorola/msm8226-common/rootdir/etc/init.qcom.rc",
        "    # LOS21-UL: no-SIM netmgrd disabled",
        "service netmgrd /vendor/bin/netmgrd\n    class main\n",
        "service netmgrd /vendor/bin/netmgrd\n    class main\n    # LOS21-UL: no-SIM netmgrd disabled\n    disabled\n",
        "init.qcom.rc (netmgrd disabled)",
    )
    patch_file(
        SRC / "device/motorola/msm8226-common/rootdir/etc/init.qcom.rc",
        "    # LOS21-UL: no-SIM qmuxd disabled",
        "service qmuxd /vendor/bin/qmuxd\n    class main\n",
        "service qmuxd /vendor/bin/qmuxd\n    class main\n    # LOS21-UL: no-SIM qmuxd disabled\n    disabled\n",
        "init.qcom.rc (qmuxd disabled)",
    )
    patch_file(
        SRC / "device/motorola/msm8226-common/radio/radio/android.hardware.radio@1.4-service.msm8226.rc",
        "    # LOS21-UL: no-SIM radio HAL disabled",
        "    class hal\n",
        "    class hal\n    # LOS21-UL: no-SIM radio HAL disabled\n    disabled\n",
        "radio@1.4-service.msm8226.rc (disabled)",
    )
    patch_file(
        SRC / "device/motorola/msm8226-common/radio/config/android.hardware.radio.config@1.1-service.msm8226.rc",
        "    # LOS21-UL: no-SIM radio config HAL disabled",
        "    class hal\n",
        "    class hal\n    # LOS21-UL: no-SIM radio config HAL disabled\n    disabled\n",
        "radio.config@1.1-service.msm8226.rc (disabled)",
    )
    patch_file(
        SRC / "hardware/ril/rild/rild.rc",
        "    # LOS21-UL: no-SIM rild disabled",
        "    class main\n",
        "    class main\n    # LOS21-UL: no-SIM rild disabled\n    disabled\n",
        "hardware/ril/rild/rild.rc (disabled)",
    )

    print("=== PowerHAL: direct interactive boost/boostpulse on LAUNCH & INTERACTION ===")
    # Ensure already-patched init.qcom.rc exposes boost/boostpulse to PowerHAL (system)
    # and raises boostpulse_duration to 180 ms (~11 UI frames per touch).
    init_qcom = SRC / "device/motorola/msm8226-common/rootdir/etc/init.qcom.rc"
    iq_txt = init_qcom.read_text()
    iq_changed = False
    if f"    write {gov}/boostpulse_duration 120000\n" in iq_txt:
        iq_txt = iq_txt.replace(
            f"    write {gov}/boostpulse_duration 120000\n",
            f"    write {gov}/boostpulse_duration 180000\n",
            1,
        )
        iq_changed = True
    old_boost_ro = f"    chown root root {gov}/boost\n    chmod 0444 {gov}/boost\n"
    new_boost_rw = (
        f"    chown system system {gov}/boost\n    chmod 0664 {gov}/boost\n"
        f"    chown system system {gov}/boostpulse\n    chmod 0664 {gov}/boostpulse\n"
    )
    if old_boost_ro in iq_txt:
        iq_txt = iq_txt.replace(old_boost_ro, new_boost_rw, 1)
        iq_changed = True
    if iq_changed:
        init_qcom.write_text(iq_txt)
        print("  [PATCHED] init.qcom.rc (boost/boostpulse writable by PowerHAL, 180ms pulse)")
    else:
        print("  [SKIP]    init.qcom.rc (PowerHAL boost permissions already updated)")

    # Wire POWER_HINT_LAUNCH -> interactive/boost (4x 1.19 GHz + 533 MHz DDR for
    # entire app launch) and POWER_HINT_INTERACTION -> interactive/boostpulse.
    # Stock power-8226.c returned HINT_NONE and failed calling missing perfd.
    patch_file(
        SRC / "vendor/qcom/opensource/power/power-8226.c",
        "LOS21-UL: direct interactive boost/boostpulse",
        """int power_hint_override(power_hint_t hint, void* data) {
    int ret_val = HINT_NONE;
    switch (hint) {
        case POWER_HINT_VIDEO_ENCODE:
            ret_val = process_video_encode_hint(data);
            break;
        case POWER_HINT_VIDEO_DECODE:
            ret_val = process_video_decode_hint(data);
            break;
        default:
            break;
    }
    return ret_val;
}""",
        """/* LOS21-UL: direct interactive boost/boostpulse without missing perfd */
#define INTERACTIVE_BOOST_PATH      "/sys/devices/system/cpu/cpufreq/interactive/boost"
#define INTERACTIVE_BOOSTPULSE_PATH "/sys/devices/system/cpu/cpufreq/interactive/boostpulse"

static int process_launch_boost_8226(void* data) {
    sysfs_write(INTERACTIVE_BOOST_PATH, data ? (char*)"1" : (char*)"0");
    return HINT_HANDLED;
}

static int process_interaction_boost_8226(void* data) {
    (void)data;
    sysfs_write(INTERACTIVE_BOOSTPULSE_PATH, (char*)"1");
    return HINT_HANDLED;
}

int power_hint_override(power_hint_t hint, void* data) {
    int ret_val = HINT_NONE;
    switch (hint) {
        case POWER_HINT_LAUNCH:
            ret_val = process_launch_boost_8226(data);
            break;
        case POWER_HINT_INTERACTION:
            ret_val = process_interaction_boost_8226(data);
            break;
        case POWER_HINT_VIDEO_ENCODE:
            ret_val = process_video_encode_hint(data);
            break;
        case POWER_HINT_VIDEO_DECODE:
            ret_val = process_video_decode_hint(data);
            break;
        default:
            break;
    }
    return ret_val;
}""",
        "power-8226.c (direct LAUNCH boost & INTERACTION boostpulse)",
    )
    patch_file(
        SRC / "vendor/qcom/opensource/power/power-8226.c",
        "/* LOS21-UL: ensure boost cleared on screen off */",
        """    if (!on) {
        /* Display off */""",
        """    if (!on) {
        /* Display off */
        /* LOS21-UL: ensure boost cleared on screen off */
        sysfs_write(INTERACTIVE_BOOST_PATH, (char*)"0");""",
        "power-8226.c (clear interactive boost on screen off)",
    )

    print("=== Cold-start & RAM tuning: skip SplashScreen overhead, EGL 10-bit probe, 16m heapstart, 512M ZRAM ===")
    # On 2014 Cortex-A7 + Adreno 305, SystemUI allocating a 3.7 MB 720p SplashScreen
    # buffer + animating a 177ms placeholder transition steals CPU & GPU right during
    # app cold-start (+150-180ms launch delay). Live-toggleable via persist.sys.titan.no_splash.
    patch_file(
        SRC / "frameworks/base/services/core/java/com/android/server/wm/ActivityRecord.java",
        "persist.sys.titan.no_splash",
        """        if (mTaskOverlay) {
            // We don't show starting window for overlay activities.
            return;
        }""",
        """        if (mTaskOverlay || android.os.SystemProperties.getBoolean("persist.sys.titan.no_splash", true)) {
            // We don't show starting window for overlay activities or low-RAM fast-launch mode.
            return;
        }""",
        "ActivityRecord.java (skip redundant SplashScreen starting window)",
    )
    # Adreno 305 only supports 8-bit RGBA; skip pointless 101010-2 EGL config probe
    # that stalls and logs EGL_BAD_ATTRIBUTE during every app's first frame.
    patch_file(
        SRC / "frameworks/base/libs/hwui/renderthread/EglManager.cpp",
        "LOS21-UL: skip 101010-2 probe",
        """    mEglConfig1010102 = load1010102Config(mEglDisplay, mSwapBehavior);
    if (mEglConfig1010102 == EGL_NO_CONFIG_KHR) {
        ALOGW("Failed to initialize 101010-2 format, error = %s",
              eglErrorString());
    }""",
        """    /* LOS21-UL: skip 101010-2 probe on 8-bit-only Adreno 305 */
    mEglConfig1010102 = EGL_NO_CONFIG_KHR;""",
        "EglManager.cpp (skip 10-bit EGL config probe on Adreno 305)",
    )
    # Raise ART initial heap start size 8m -> 16m to reduce mid-launch GC pauses
    patch_file(
        SRC / "device/motorola/msm8226-common/msm8226.mk",
        "dalvik.vm.heapstartsize=16m",
        "    dalvik.vm.heapstartsize=8m \\\n",
        "    dalvik.vm.heapstartsize=16m \\\n",
        "msm8226.mk (dalvik.vm.heapstartsize 8m -> 16m)",
    )
    # Increase ZRAM swap 384M -> 512M (lz4, 1 comp stream) to prevent LMK kills in 6-app multitasking
    patch_file(
        SRC / "device/motorola/msm8226-common/rootdir/etc/fstab.qcom",
        "zramsize=536870912,max_comp_streams=1",
        "zramsize=402653184,max_comp_streams=4",
        "zramsize=536870912,max_comp_streams=1",
        "msm8226-common/fstab.qcom (ZRAM 384M -> 512M, 1 stream)",
    )

    print("=== ALL PATCHES APPLIED SUCCESSFULLY ===")


if __name__ == "__main__":
    main()
