# SPDX-License-Identifier: Apache-2.0
# Unified LineageOS 22.2 tree for Realme P1 5G (RMX3870) and Narzo 70 5G (RMX3869).
# Uses stock .940 vendor images, a generic GKI ramdisk, and runtime ro.boot.prjname detection.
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

# Hardware partitions (including dtbo, vendor, odm, *_dlkm, and 10 my_* OEM volumes)
# stay matched to each phone's installed .940 release.
# Omitting dtbo keeps each device's own signed MTK cert2 trailer intact.
AB_OTA_UPDATER := true
AB_OTA_PARTITIONS := boot init_boot product system system_ext vbmeta \
    vbmeta_system vbmeta_vendor vendor_boot
PRODUCT_PACKAGES += bootctl update_engine update_verifier

# Runtime model identity via ro.boot.prjname (23709=RMX3870, 23707=RMX3869).
# LineageOS 22.2 wires libinit through Soong config, not legacy TARGET_INIT_VENDOR_LIB alone.
$(call soong_config_set,libinit,vendor_init_lib,//device/realme/RE5C86L1/libinit:libinit_re5c86l1)

TARGET_SCREEN_WIDTH := 1080
TARGET_SCREEN_HEIGHT := 2400
$(call inherit-product, vendor/lineage/config/common_full_phone.mk)
PRODUCT_SYSTEM_PROPERTIES += ro.lineage.maintainer=Yash

# Both .940 platform ramdisks and fstabs are byte-for-byte identical.
# AOSP generates modules.dep, modules.alias and the two load lists via configs/modules.mk.
REALME_BASE_MODEL ?= RMX3870
ifeq ($(filter RMX3869 RMX3870,$(REALME_BASE_MODEL)),)
$(error Unsupported REALME_BASE_MODEL '$(REALME_BASE_MODEL)'. Expected RMX3869 or RMX3870.)
endif
re5c_platform := device/realme/RE5C86L1-kernel/$(REALME_BASE_MODEL)/platform
PRODUCT_COPY_FILES += \
    $(re5c_platform)/first_stage_ramdisk/fstab.mt6877:$(TARGET_COPY_OUT_VENDOR_RAMDISK)/first_stage_ramdisk/fstab.mt6877 \
    device/realme/RE5C86L1/recovery/root/init.recovery.mt6877.rc:$(TARGET_COPY_OUT_RECOVERY)/root/init.recovery.mt6877.rc

PRODUCT_SOONG_NAMESPACES += device/realme/RE5C86L1/recovery
PRODUCT_PACKAGES += \
    android.hardware.boot-service.mtk_recovery \
    android.hardware.health-service.example_recovery \
    fastbootd \
    update_engine_sideload
