# SPDX-License-Identifier: Apache-2.0
# The .940 first-stage drivers are ELF objects with stock module signatures.
# Let the Android kernel module rules install them and run depmod.
re5c_modules := $(REALME_KERNEL_PATH)/platform/lib/modules
BOARD_DO_NOT_STRIP_VENDOR_RAMDISK_MODULES := true
BOARD_VENDOR_RAMDISK_KERNEL_MODULES := $(sort $(wildcard $(re5c_modules)/*.ko))
ifneq ($(BOARD_VENDOR_RAMDISK_KERNEL_MODULES),)
BOARD_VENDOR_RAMDISK_KERNEL_MODULES_LOAD := $(strip $(shell cat $(re5c_modules)/modules.load))
BOARD_VENDOR_RAMDISK_RECOVERY_KERNEL_MODULES_LOAD := $(strip $(shell cat $(re5c_modules)/modules.load.recovery))
ifneq ($(words $(BOARD_VENDOR_RAMDISK_KERNEL_MODULES)):$(words $(BOARD_VENDOR_RAMDISK_KERNEL_MODULES_LOAD)):$(words $(BOARD_VENDOR_RAMDISK_RECOVERY_KERNEL_MODULES_LOAD)),227:214:211)
$(error Incomplete $(REALME_MODEL) .940 kernel module set)
endif
ifneq ($(filter-out $(notdir $(BOARD_VENDOR_RAMDISK_KERNEL_MODULES)),$(BOARD_VENDOR_RAMDISK_KERNEL_MODULES_LOAD) $(BOARD_VENDOR_RAMDISK_RECOVERY_KERNEL_MODULES_LOAD)),)
$(error Stock modules.load refers to a missing $(REALME_MODEL) driver)
endif
endif
