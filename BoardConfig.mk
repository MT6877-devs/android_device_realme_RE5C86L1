# SPDX-License-Identifier: Apache-2.0
# Unified Realme P1 5G (RMX3870, prjname 23709) / Narzo 70 5G (RMX3869, prjname 23707)
# Android 15 .940 firmware.

ifneq ($(TARGET_PRODUCT),lineage_RE5C86L1)
$(error Unsupported TARGET_PRODUCT '$(TARGET_PRODUCT)'. Use unified lineage_RE5C86L1.)
endif

# Both .940 firmware sets have identical boot, pristine init_boot, vendor_boot,
# DTB, platform ramdisk, fstab, vbmeta*, and expanded DLKM images. Only the DTBO
# MTK cert2 signature trailer differs, so dtbo is omitted from the partial OTA
# and each phone keeps its own stock .940 dtbo intact.
REALME_BASE_MODEL ?= RMX3870
ifeq ($(filter RMX3869 RMX3870,$(REALME_BASE_MODEL)),)
$(error Unsupported REALME_BASE_MODEL '$(REALME_BASE_MODEL)'. Expected RMX3869 or RMX3870.)
endif
REALME_MODEL := $(REALME_BASE_MODEL)
DEVICE_PATH := device/realme/RE5C86L1
REALME_KERNEL_PATH := device/realme/RE5C86L1-kernel/$(REALME_BASE_MODEL)

# The board shipped before these handsets. Product launch API is 34.
TARGET_BOARD_PLATFORM := mt6877
TARGET_BOOTLOADER_BOARD_NAME := RM6877
TARGET_OTA_ASSERT_DEVICE := RE5C86L1
TARGET_NO_BOOTLOADER := true
BOARD_SHIPPING_API_LEVEL := 30
TARGET_SCREEN_DENSITY := 480

TARGET_ARCH := arm64
TARGET_ARCH_VARIANT := armv8-a
TARGET_CPU_ABI := arm64-v8a
TARGET_CPU_VARIANT := generic
TARGET_2ND_ARCH := arm
TARGET_2ND_ARCH_VARIANT := armv8-a
TARGET_2ND_CPU_ABI := armeabi-v7a
TARGET_2ND_CPU_ABI2 := armeabi
TARGET_2ND_CPU_VARIANT := generic

# Stock boot carries the GKI kernel only. AOSP builds the generic ramdisk
# in init_boot and places the DTB and recovery in vendor_boot.
# Note: dtbo is deliberately excluded from the unified build/OTA so each phone
# retains its own stock .940 DTBO and MTK cert2 signature trailer.
BOARD_USES_GENERIC_KERNEL_IMAGE := true
TARGET_NO_KERNEL := true
BOARD_PREBUILT_BOOTIMAGE := $(REALME_KERNEL_PATH)/boot.img
BOARD_INCLUDE_DTB_IN_BOOTIMG := true
BOARD_PREBUILT_DTBIMAGE_DIR := $(REALME_KERNEL_PATH)
BOARD_BOOTIMAGE_PARTITION_SIZE := 41943040
BOARD_INIT_BOOT_IMAGE_PARTITION_SIZE := 8388608
BOARD_VENDOR_BOOTIMAGE_PARTITION_SIZE := 67108864

BOARD_BOOT_HEADER_VERSION := 4
BOARD_KERNEL_BASE := 0x40000000
BOARD_KERNEL_PAGESIZE := 4096
BOARD_KERNEL_CMDLINE := bootopt=64S3,32N2,64N2 buildvariant=$(TARGET_BUILD_VARIANT)
BOARD_MKBOOTIMG_INIT_ARGS := --header_version $(BOARD_BOOT_HEADER_VERSION)
BOARD_MKBOOTIMG_ARGS := --header_version $(BOARD_BOOT_HEADER_VERSION) \
    --kernel_offset 0x00080000 \
    --ramdisk_offset 0x11100000 \
    --tags_offset 0x07c80000 \
    --dtb_offset 0x07c80000
BOARD_RAMDISK_USE_LZ4 := true

include $(DEVICE_PATH)/configs/modules.mk
include $(DEVICE_PATH)/recovery/BoardConfigRecovery.mk

# These are the physical super size and the total stock main group limit.
# On stock .940 dumps, logical partitions span both main_<slot> and default
# groups alongside the 10 my_* OEM volumes. This subset is for individual
# image targets only, never a full super image or an OTA partition map.
BOARD_SUPER_PARTITION_SIZE := 15032385536
BOARD_SUPER_PARTITION_GROUPS := main
BOARD_MAIN_SIZE := 15028191232
BOARD_MAIN_PARTITION_LIST := system system_ext product vendor odm system_dlkm vendor_dlkm odm_dlkm

BOARD_PARTIAL_OTA_UPDATE_PARTITIONS_LIST := $(AB_OTA_PARTITIONS)
BOARD_USES_METADATA_PARTITION := true
TARGET_USERIMAGES_USE_EXT4 := true
TARGET_USERIMAGES_USE_F2FS := true
BOARD_USERDATAIMAGE_FILE_SYSTEM_TYPE := f2fs
BOARD_SYSTEMIMAGE_FILE_SYSTEM_TYPE := erofs
BOARD_SYSTEM_EXTIMAGE_FILE_SYSTEM_TYPE := erofs
BOARD_PRODUCTIMAGE_FILE_SYSTEM_TYPE := erofs
TARGET_COPY_OUT_SYSTEM_EXT := system_ext
TARGET_COPY_OUT_PRODUCT := product

include vendor/realme/RE5C86L1/BoardConfigVendor.mk

# The two .940 prebuilts report this patch level. The generated init_boot
# follows the source tree's patch level.
BOOT_SECURITY_PATCH := 2025-10-01
VENDOR_SECURITY_PATCH := 2025-10-01
INIT_BOOT_SECURITY_PATCH := $(PLATFORM_SECURITY_PATCH)

# Development keys only. AOSP regenerates the boot hash footer.
# Match stock rollback indices and chain locations for .940.
# Stock dtbo is NOT chained in vbmeta and is left untouched on each phone.
BOARD_AVB_ENABLE := true
BOARD_AVB_KEY_PATH := external/avb/test/data/testkey_rsa2048.pem
BOARD_AVB_ALGORITHM := SHA256_RSA2048
BOARD_AVB_ROLLBACK_INDEX := 0

BOARD_AVB_VBMETA_SYSTEM := product system system_ext
BOARD_AVB_VBMETA_SYSTEM_KEY_PATH := $(BOARD_AVB_KEY_PATH)
BOARD_AVB_VBMETA_SYSTEM_ALGORITHM := $(BOARD_AVB_ALGORITHM)
BOARD_AVB_VBMETA_SYSTEM_ROLLBACK_INDEX := 0
BOARD_AVB_VBMETA_SYSTEM_ROLLBACK_INDEX_LOCATION := 2

BOARD_AVB_BOOT_KEY_PATH := $(BOARD_AVB_KEY_PATH)
BOARD_AVB_BOOT_ALGORITHM := $(BOARD_AVB_ALGORITHM)
BOARD_AVB_BOOT_ROLLBACK_INDEX := 0
BOARD_AVB_BOOT_ROLLBACK_INDEX_LOCATION := 3

BOARD_AVB_VBMETA_VENDOR := vendor
BOARD_AVB_VBMETA_VENDOR_KEY_PATH := $(BOARD_AVB_KEY_PATH)
BOARD_AVB_VBMETA_VENDOR_ALGORITHM := $(BOARD_AVB_ALGORITHM)
BOARD_AVB_VBMETA_VENDOR_ROLLBACK_INDEX := 0
BOARD_AVB_VBMETA_VENDOR_ROLLBACK_INDEX_LOCATION := 4

# Android's system root is read-only when vendor init binds the stock partitions.
# Create only the mount points. The volumes remain owned by the installed ROM.
BOARD_ROOT_EXTRA_FOLDERS += \
    my_product my_engineering my_company my_carrier my_region \
    my_heytap my_stock my_preload my_bigball my_manifest
BOARD_VENDOR_SEPOLICY_DIRS += $(DEVICE_PATH)/sepolicy/vendor
SYSTEM_EXT_PRIVATE_SEPOLICY_DIRS += $(DEVICE_PATH)/sepolicy/system_ext/private

# Baseline OEM AIDL interfaces (54 vendor.* HALs plus 5 optional Realme
# framework-namespace instances) from .940 firmware. The host helper
# regenerates vintf/generated/RE5C86L1.xml from vendor and DSDS ODM manifests
# when building via tools/build.sh.
re5c_matrix := $(DEVICE_PATH)/vintf/generated/RE5C86L1.xml
DEVICE_FRAMEWORK_COMPATIBILITY_MATRIX_FILE := $(if $(wildcard $(re5c_matrix)),$(re5c_matrix),$(DEVICE_PATH)/vintf/framework_compatibility_matrix.xml)
