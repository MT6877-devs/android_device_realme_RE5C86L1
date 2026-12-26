# SPDX-License-Identifier: Apache-2.0
# Android 15, 64-bit system with the stock 32-bit userspace ABI.
$(call inherit-product, $(SRC_TARGET_DIR)/product/core_64_bit.mk)
$(call inherit-product, $(SRC_TARGET_DIR)/product/generic_system.mk)
$(call inherit-product, $(SRC_TARGET_DIR)/product/handheld_system_ext.mk)
$(call inherit-product, $(SRC_TARGET_DIR)/product/telephony_system_ext.mk)
$(call inherit-product, $(SRC_TARGET_DIR)/product/aosp_product.mk)
$(call inherit-product, $(SRC_TARGET_DIR)/product/virtual_ab_ota/compression.mk)

PRODUCT_SHIPPING_API_LEVEL := 34
PRODUCT_AAPT_CONFIG := normal
PRODUCT_AAPT_PREF_CONFIG := xxhdpi
PRODUCT_USE_DYNAMIC_PARTITIONS := true
PRODUCT_BUILD_SUPER_PARTITION := false
PRODUCT_BUILD_SUPER_EMPTY_IMAGE := false
PRODUCT_BUILD_USERDATA_IMAGE := false

# Partial build targets only. The factory main group also holds Oplus my_*.
AB_OTA_UPDATER := true
AB_OTA_PARTITIONS := system system_ext product vbmeta_system
PRODUCT_PACKAGES += fastbootd

# Recreate the stock two-fragment layout. Put the OEM first-stage fstab and
# module dependency/load lists in AOSP's default platform fragment.
re5c_platform := device/realme/RE5C86L1-kernel/$(patsubst aosp_%,%,$(TARGET_PRODUCT))/platform
PRODUCT_COPY_FILES += \
    $(re5c_platform)/first_stage_ramdisk/fstab.mt6877:$(TARGET_COPY_OUT_VENDOR_RAMDISK)/first_stage_ramdisk/fstab.mt6877 \
    $(foreach f,$(sort $(wildcard $(re5c_platform)/lib/modules/*)),$(f):$(TARGET_COPY_OUT_VENDOR_RAMDISK)/lib/modules/$(notdir $(f)))
