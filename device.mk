# SPDX-License-Identifier: Apache-2.0
# LineageOS 22.2 uses the stock .940 vendor images and a generic GKI ramdisk.
$(call inherit-product, $(SRC_TARGET_DIR)/product/core_64_bit.mk)
$(call inherit-product, $(SRC_TARGET_DIR)/product/generic_ramdisk.mk)
$(call inherit-product, $(SRC_TARGET_DIR)/product/full_base_telephony.mk)
$(call inherit-product, $(SRC_TARGET_DIR)/product/virtual_ab_ota/compression.mk)

PRODUCT_SHIPPING_API_LEVEL := 34
# The stock vendor build.prop reports 35. Both retail product partitions
# set the phone's launch API to 34 after loading vendor properties.
PRODUCT_PRODUCT_PROPERTIES += ro.product.first_api_level=34
PRODUCT_AAPT_CONFIG := normal
PRODUCT_AAPT_PREF_CONFIG := xxhdpi
PRODUCT_PACKAGE_OVERLAYS += device/realme/RE5C86L1/overlay

PRODUCT_USE_DYNAMIC_PARTITIONS := true
PRODUCT_BUILD_SUPER_PARTITION := false
PRODUCT_BUILD_SUPER_EMPTY_IMAGE := false
PRODUCT_BUILD_USERDATA_IMAGE := false

# All hardware partitions stay matched to the installed .940 release.
# Use partialotapackage to retain the unlisted OEM logical partitions.
AB_OTA_UPDATER := true
AB_OTA_PARTITIONS := boot dtbo init_boot product system system_ext vbmeta \
    vbmeta_system vbmeta_vendor vendor_boot
PRODUCT_PACKAGES += bootctl update_engine update_verifier

TARGET_SCREEN_WIDTH := 1080
TARGET_SCREEN_HEIGHT := 2400
$(call inherit-product, vendor/lineage/config/common_full_phone.mk)
PRODUCT_SYSTEM_PROPERTIES += ro.lineage.maintainer=Yash

# Match the first-stage fstab to the same model as the kernel. AOSP generates
# modules.dep, modules.alias and the two load lists via configs/modules.mk.
re5c_platform := device/realme/RE5C86L1-kernel/$(patsubst lineage_%,%,$(TARGET_PRODUCT))/platform
PRODUCT_COPY_FILES += \
    $(re5c_platform)/first_stage_ramdisk/fstab.mt6877:$(TARGET_COPY_OUT_VENDOR_RAMDISK)/first_stage_ramdisk/fstab.mt6877 \
    device/realme/RE5C86L1/recovery/root/init.recovery.mt6877.rc:$(TARGET_COPY_OUT_RECOVERY)/root/init.recovery.mt6877.rc

PRODUCT_SOONG_NAMESPACES += device/realme/RE5C86L1/recovery
PRODUCT_PACKAGES += \
    android.hardware.boot-service.mtk_recovery \
    android.hardware.health-service.example_recovery \
    fastbootd \
    update_engine_sideload
