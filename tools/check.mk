# SPDX-License-Identifier: Apache-2.0
# Standalone GNU Make smoke test. Run from the root of the source checkout.
LOCAL_DIR := device/realme/RE5C86L1
SRC_TARGET_DIR := build/make/target
TARGET_COPY_OUT_VENDOR_RAMDISK := vendor_ramdisk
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
	@if test -d "$(REALME_KERNEL_PATH)"; then \
	  test "$(words $(filter %.ko,$(PRODUCT_COPY_FILES)))" = 227 && \
	  test "$(words $(PRODUCT_COPY_FILES))" = 233 || exit 1; \
	fi
	@echo "$(PRODUCT_NAME) configuration OK"
