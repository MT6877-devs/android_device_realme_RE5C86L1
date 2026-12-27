#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Run in the Android source root. This script never interacts with a phone.
set -e
case "$1" in
    RMX3869|RMX3870) model="$1" ;;
    *) echo "Usage: bash $0 RMX3869|RMX3870 /path/to/stock-images" >&2; exit 2 ;;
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
python3 "$device-kernel/import-kernel.py" --model "$model" --images "$images"
python3 "$device/tools/boot.py" --extract "$images/vendor_boot.img"
if [[ ! -d "$vendor/proprietary/$model" ]]; then
    python3 "$vendor/import-vendor.py" --model "$model" --images "$images"
fi
(cd "$vendor/proprietary/$model" && sha256sum -c SHA256SUMS)
make -f "$device/tools/check.mk" MODEL="$model"

# These products have the same TARGET_DEVICE. Never reuse the other model's out.
export OUT_DIR="out-los-$model"
jobs=${BUILD_JOBS:-12}
source build/envsetup.sh
lunch "lineage_$model-bp1a-userdebug"
m -j"$jobs" nothing
m -j"$jobs" fsck.erofs
python3 "$device/tools/matrix.py" --model "$model" --images "$vendor/proprietary/$model" --fsck "$ANDROID_HOST_OUT/bin/fsck.erofs"
m -j"$jobs" bootimage initbootimage vendorbootimage "$OUT_DIR/target/product/RE5C86L1/dtbo.img"
python3 "$device/tools/boot.py" --check "$ANDROID_PRODUCT_OUT" --model "$model"
m -j"$jobs" systemimage systemextimage productimage vendorimage odmimage \
    vendor_dlkmimage odm_dlkmimage system_dlkmimage vbmetaimage \
    avbtool checkvintf secilc fsck.erofs apexd_host
host="$ANDROID_HOST_OUT/bin"
"$host/avbtool" verify_image --image "$ANDROID_PRODUCT_OUT/vbmeta.img" \
    --key external/avb/test/data/testkey_rsa2048.pem --follow_chain_partitions
python3 "$device/tools/compat.py" --out "$ANDROID_PRODUCT_OUT" --host-bin "$host"
m -j"$jobs" partialotapackage
zip="$ANDROID_PRODUCT_OUT/lineage_$model-partial-ota.zip"
test -s "$zip"
unzip -tq "$zip"
python3 "$device/tools/check-ota.py" "$zip" "$model"
sha256sum "$zip" | tee "$zip.sha256"
echo "Experimental LineageOS 22.2 build for $model by Yash. Hardware boot is untested."
