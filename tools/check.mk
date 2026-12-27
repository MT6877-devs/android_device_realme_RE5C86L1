# SPDX-License-Identifier: Apache-2.0
# Standalone GNU Make smoke test. Run from the root of the source checkout.
LOCAL_DIR := device/realme/RE5C86L1
SRC_TARGET_DIR := build/make/target
TARGET_COPY_OUT_VENDOR_RAMDISK := vendor_ramdisk
TARGET_COPY_OUT_RECOVERY := recovery
TARGET_BUILD_VARIANT := userdebug
TARGET_PRODUCT := aosp_$(MODEL)
include $(LOCAL_DIR)/AndroidProducts.mk

ifneq ($(filter $(LOCAL_DIR)/$(TARGET_PRODUCT).mk,$(PRODUCT_MAKEFILES)),$(LOCAL_DIR)/$(TARGET_PRODUCT).mk)
$(error Missing product)
endif
ifneq ($(filter $(TARGET_PRODUCT)-aosp_current-userdebug,$(COMMON_LUNCH_CHOICES)),$(TARGET_PRODUCT)-aosp_current-userdebug)
$(error Missing lunch combo)
endif
# Evaluate the local inheritance only. Check platform paths if available.
define inherit-product
$(eval check_inherits += $(1))
$(if $(filter device/%,$(1)),$(eval include $(1)),$(if $(wildcard $(SRC_TARGET_DIR)/product),$(if $(wildcard $(1)),,$(error Missing $(1)))))
endef
include $(LOCAL_DIR)/$(TARGET_PRODUCT).mk
include $(LOCAL_DIR)/BoardConfig.mk
verify:
	@test "$(PRODUCT_NAME):$(PRODUCT_MODEL):$(PRODUCT_DEVICE)" = "$(TARGET_PRODUCT):$(MODEL):RE5C86L1"
	@test "$(TARGET_BOARD_PLATFORM):$(BOARD_BOOT_HEADER_VERSION):$(BOARD_KERNEL_PAGESIZE)" = mt6877:4:4096
	@test "$(BOARD_AVB_ENABLE):$(BOARD_INCLUDE_RECOVERY_RAMDISK_IN_VENDOR_BOOT)" = true:true
	@test "$(PRODUCT_USE_DYNAMIC_PARTITIONS):$(PRODUCT_BUILD_SUPER_PARTITION):$(PRODUCT_BUILD_SUPER_EMPTY_IMAGE)" = true:false:false
	@test "$(BOARD_PREBUILT_BOOTIMAGE)" = "device/realme/RE5C86L1-kernel/$(MODEL)/boot.img"
	@test "$(BOARD_PREBUILT_VENDORIMAGE)" = "vendor/realme/RE5C86L1/proprietary/$(MODEL)/vendor.img"
	@awk '!/^#/ && NF {if (NF != 5 || seen[$$2]++) exit 1}' $(TARGET_RECOVERY_FSTAB)
	@for p in $(BOARD_MAIN_PARTITION_LIST); do grep -q "^$$p /$$p erofs ro .*slotselect.*logical" $(TARGET_RECOVERY_FSTAB) || exit 1; done
	@test "$(words $(filter %/fstab.mt6877,$(PRODUCT_COPY_FILES)))" = 1
	@test -z "$(filter %.ko,$(PRODUCT_COPY_FILES))"
	@test "$(words $(filter %/generic_ramdisk.mk %/base_vendor.mk %/compression.mk,$(check_inherits)))" = 3
	@test "$(words $(filter android.hardware.boot-service.mtk_recovery android.hardware.health-service.example_recovery fastbootd update_engine_sideload,$(PRODUCT_PACKAGES)))" = 4
	@test "$(BOARD_DO_NOT_STRIP_VENDOR_RAMDISK_MODULES)" = true
	@test "$(words $(sort $(BOARD_ROOT_EXTRA_FOLDERS)))" = 10
	@test -s $(DEVICE_PATH)/recovery/root/init.recovery.$(TARGET_BOARD_PLATFORM).rc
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
	@echo "$(PRODUCT_NAME) configuration OK"
