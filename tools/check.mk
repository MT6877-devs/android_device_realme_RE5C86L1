# SPDX-License-Identifier: Apache-2.0
# Standalone GNU Make smoke test for the unified lineage_RE5C86L1 tree.
# Run from the root of the source checkout.
LOCAL_DIR := device/realme/RE5C86L1
SRC_TARGET_DIR := build/make/target
TARGET_COPY_OUT_VENDOR_RAMDISK := vendor_ramdisk
TARGET_COPY_OUT_RECOVERY := recovery
TARGET_BUILD_VARIANT := userdebug
TARGET_PRODUCT := lineage_RE5C86L1
REALME_BASE_MODEL := $(MODEL)
include $(LOCAL_DIR)/AndroidProducts.mk

ifneq ($(filter $(LOCAL_DIR)/$(TARGET_PRODUCT).mk,$(PRODUCT_MAKEFILES)),$(LOCAL_DIR)/$(TARGET_PRODUCT).mk)
$(error Missing product)
endif
ifneq ($(filter $(TARGET_PRODUCT)-bp1a-userdebug,$(COMMON_LUNCH_CHOICES)),$(TARGET_PRODUCT)-bp1a-userdebug)
$(error Missing lunch combo)
endif
# Evaluate the local inheritance only. Check platform paths if available.
define inherit-product
$(eval check_inherits += $(1))
$(if $(filter device/%,$(1)),$(eval include $(1)),$(if $(wildcard $(SRC_TARGET_DIR)/product),$(if $(wildcard $(1)),,$(error Missing $(1)))))
endef
define soong_config_set
$(eval check_soong_config += $(1):$(2):$(3))
endef
include $(LOCAL_DIR)/$(TARGET_PRODUCT).mk
include $(LOCAL_DIR)/BoardConfig.mk
verify:
	@test "$(PRODUCT_NAME):$(PRODUCT_MODEL):$(PRODUCT_DEVICE)" = "lineage_RE5C86L1:RE5C86L1:RE5C86L1"
	@test "$(TARGET_BOARD_PLATFORM):$(BOARD_BOOT_HEADER_VERSION):$(BOARD_KERNEL_PAGESIZE)" = mt6877:4:4096
	@test "$(BOARD_AVB_ENABLE):$(BOARD_INCLUDE_RECOVERY_RAMDISK_IN_VENDOR_BOOT)" = true:true
	@test "$(PRODUCT_USE_DYNAMIC_PARTITIONS):$(PRODUCT_BUILD_SUPER_PARTITION):$(PRODUCT_BUILD_SUPER_EMPTY_IMAGE)" = true:false:false
	@test -z "$(BOARD_PREBUILT_DTBOIMAGE)"
	@test -z "$(filter dtbo lk preloader preloader_raw vendor odm system_dlkm vendor_dlkm odm_dlkm,$(AB_OTA_PARTITIONS))"
	@test "$(words $(AB_OTA_PARTITIONS))" = 9
	@test "$(filter libinit:vendor_init_lib://device/realme/RE5C86L1/libinit:libinit_re5c86l1,$(check_soong_config))" = "libinit:vendor_init_lib://device/realme/RE5C86L1/libinit:libinit_re5c86l1"
	@test -s $(DEVICE_PATH)/libinit/Android.bp
	@test -s $(DEVICE_PATH)/libinit/init_re5c86l1.cpp
	@test "$(BOARD_PREBUILT_BOOTIMAGE)" = "device/realme/RE5C86L1-kernel/$(REALME_BASE_MODEL)/boot.img"
	@test "$(BOARD_PREBUILT_VENDORIMAGE)" = "vendor/realme/RE5C86L1/proprietary/$(REALME_BASE_MODEL)/vendor.img"
	@awk '!/^#/ && NF {if (NF != 5 || seen[$$2]++) exit 1}' $(TARGET_RECOVERY_FSTAB)
	@for p in $(BOARD_MAIN_PARTITION_LIST); do grep -q "^$$p /$$p erofs ro .*slotselect.*logical" $(TARGET_RECOVERY_FSTAB) || exit 1; done
	@test "$(words $(filter %/fstab.mt6877,$(PRODUCT_COPY_FILES)))" = 1
	@test -z "$(filter %.ko,$(PRODUCT_COPY_FILES))"
	@test "$(words $(filter %/generic_ramdisk.mk %/full_base_telephony.mk %/compression.mk,$(check_inherits)))" = 3
	@test "$(words $(filter android.hardware.boot-service.mtk_recovery android.hardware.health-service.example_recovery fastbootd update_engine_sideload,$(PRODUCT_PACKAGES)))" = 4
	@test "$(BOARD_DO_NOT_STRIP_VENDOR_RAMDISK_MODULES)" = true
	@test "$(words $(sort $(BOARD_ROOT_EXTRA_FOLDERS)))" = 10
	@test -s $(DEVICE_PATH)/recovery/root/init.recovery.$(TARGET_BOARD_PLATFORM).rc
	@test "$(BOARD_VENDOR_SEPOLICY_DIRS)" = "$(DEVICE_PATH)/sepolicy/vendor"
	@test -s $(DEVICE_PATH)/sepolicy/vendor/file_contexts
	@test -s $(DEVICE_PATH)/sepolicy/vendor/hal_bootctl_default.te
	@grep -q "^/dev/ufs-bsg0 .*vendor_re5c86l1_bsg_device:s0" $(DEVICE_PATH)/sepolicy/vendor/file_contexts
	@grep -q "recovery_only(" $(DEVICE_PATH)/sepolicy/vendor/hal_bootctl_default.te
	@test -x $(DEVICE_PATH)/tools/preflight.py
	@for mount in $(BOARD_ROOT_EXTRA_FOLDERS); do grep -q "^/$$mount " $(SYSTEM_EXT_PRIVATE_SEPOLICY_DIRS)/file_contexts || exit 1; done
	@if test -d "$(REALME_KERNEL_PATH)"; then \
	  test "$(words $(BOARD_VENDOR_RAMDISK_KERNEL_MODULES))" = 227 && \
	  test "$(words $(BOARD_VENDOR_RAMDISK_KERNEL_MODULES_LOAD))" = 214 && \
	  test "$(words $(BOARD_VENDOR_RAMDISK_RECOVERY_KERNEL_MODULES_LOAD))" = 211 && \
	  printf '%s\n' $(BOARD_VENDOR_RAMDISK_KERNEL_MODULES_LOAD) | cmp - $(re5c_modules)/modules.load && \
	  printf '%s\n' $(BOARD_VENDOR_RAMDISK_RECOVERY_KERNEL_MODULES_LOAD) | cmp - $(re5c_modules)/modules.load.recovery && \
	  for mount in $(BOARD_ROOT_EXTRA_FOLDERS); do \
	    grep -q "^/mnt/vendor/$$mount /$$mount none ro,bind " $(re5c_platform)/first_stage_ramdisk/fstab.mt6877 || exit 1; \
	  done || exit 1; \
	fi
	@echo "$(PRODUCT_NAME) (base=$(REALME_BASE_MODEL)) configuration OK"
