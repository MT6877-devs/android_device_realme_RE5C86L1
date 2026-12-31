#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Unified LineageOS 22.2 build helper for RE5C86L1 (RMX3870 & RMX3869).
# Run in the Android source root. This script never interacts with a phone.
set -e
case "${1:-}" in
    RMX3869|RMX3870) base_model="$1" ;;
    *) echo "Usage: bash $0 RMX3870|RMX3869 /path/to/stock-940-images" >&2; exit 2 ;;
esac
images="$2"
device=device/realme/RE5C86L1
vendor=vendor/realme/RE5C86L1
test -f build/envsetup.sh && test -f "$device/BoardConfig.mk" || {
    echo "Run from the LineageOS source root with all three projects synced." >&2
    exit 2
}
test -f "$images/vendor_boot.img" || { echo "Missing stock images directory." >&2; exit 2; }
# Connect device-private CIL to the regular Android policy compiler once.
hook="$PWD/$device/tools/system_ext_cil.patch"
if ! git -C system/sepolicy apply --reverse --check "$hook" 2>/dev/null; then
    git -C system/sepolicy apply --check "$hook"
    git -C system/sepolicy apply "$hook"
fi
# Prevent partial OTAs from falling back to destructive non-snapshot updates
# and fix fractional sideload progress reporting in update_engine.
ue_patch="$PWD/$device/tools/patches/partial-sideload.patch"
if ! git -C system/update_engine apply --reverse --check "$ue_patch" 2>/dev/null; then
    git -C system/update_engine apply --check "$ue_patch" || {
        echo "Failed to apply tools/patches/partial-sideload.patch to system/update_engine." >&2
        exit 1
    }
    git -C system/update_engine apply "$ue_patch"
fi
python3 "$device-kernel/import-kernel.py" --model "$base_model" --images "$images"
python3 "$device/tools/boot.py" --check-stock-dtbo "$images/dtbo.img" --model "$base_model"
python3 "$device/tools/boot.py" --extract "$images/vendor_boot.img"
if [[ ! -d "$vendor/proprietary/$base_model" ]]; then
    python3 "$vendor/import-vendor.py" --model "$base_model" --images "$images"
fi
(cd "$vendor/proprietary/$base_model" && sha256sum -c SHA256SUMS)
make -f "$device/tools/check.mk" MODEL="$base_model"

export OUT_DIR="out-los-RE5C86L1"
export REALME_BASE_MODEL="$base_model"
jobs=${BUILD_JOBS:-12}
source build/envsetup.sh
lunch "lineage_RE5C86L1-bp1a-userdebug"
m -j"$jobs" nothing
m -j"$jobs" fsck.erofs
python3 "$device/tools/matrix.py" --model RE5C86L1 --images "$vendor/proprietary/$base_model" --fsck "$ANDROID_HOST_OUT/bin/fsck.erofs"
m -j"$jobs" bootimage initbootimage vendorbootimage
python3 "$device/tools/boot.py" --check "$ANDROID_PRODUCT_OUT" --model "$base_model"
m -j"$jobs" systemimage systemextimage productimage vendorimage odmimage \
    vendor_dlkmimage odm_dlkmimage system_dlkmimage vbmetaimage \
    avbtool checkvintf secilc fsck.erofs apexd_host
host="$ANDROID_HOST_OUT/bin"
"$host/avbtool" verify_image --image "$ANDROID_PRODUCT_OUT/vbmeta.img" \
    --key external/avb/test/data/testkey_rsa2048.pem --follow_chain_partitions
if "$host/avbtool" info_image --image "$ANDROID_PRODUCT_OUT/vbmeta.img" | grep -qi "Partition Name:.*dtbo"; then
    echo "ERROR: vbmeta.img must not reference dtbo in the unified RE5C86L1 build." >&2
    exit 1
fi
python3 "$device/tools/compat.py" --out "$ANDROID_PRODUCT_OUT" --host-bin "$host"
m -j"$jobs" partialotapackage
zip="$ANDROID_PRODUCT_OUT/lineage_RE5C86L1-partial-ota.zip"
test -s "$zip"
unzip -tq "$zip"
python3 "$device/tools/check-ota.py" "$zip" RE5C86L1
sha256sum "$zip" | tee "$zip.sha256"
echo "Unified LineageOS 22.2 build for RE5C86L1 (RMX3870 & RMX3869) by Yash."
echo "Hardware boot is untested. Ensure a tested restore path before any trial."
