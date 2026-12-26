# Realme P1 5G and Narzo 70 5G

Experimental Android 15 device tree for the Indian MT6877 variants on stock 15.0.0.940. **No ROM build, sideload or hardware boot has been validated. Do not flash these outputs.**

| Phone | Model | AOSP lunch target |
| --- | --- | --- |
| Realme P1 5G | RMX3870 | `aosp_RMX3870-aosp_current-userdebug` |
| Realme Narzo 70 5G | RMX3869 | `aosp_RMX3869-aosp_current-userdebug` |

Both products share `RE5C86L1`. They use separate firmware input directories because their DTBO trailers differ. The [kernel companion](https://github.com/really-yash/android_device_realme_RE5C86L1-kernel) imports the .940 kernel and first-stage modules. Its source manifest pins Realme's older 6.6.30 release for comparison with the shipped 6.6.82 kernel. The [vendor companion](https://github.com/really-yash/android_vendor_realme_RE5C86L1) imports stock vendor, ODM and all three DLKM images. Keep these files private.

## Prepare sources

Use an [AOSP Linux build host](https://source.android.com/docs/setup/start/requirements) with repo, Python 3.9+ and lz4. From a new working directory run

```sh
repo init -u https://android.googlesource.com/platform/manifest -b android-15.0.0_r36 --depth=1
mkdir -p .repo/local_manifests
curl -fsSL https://raw.githubusercontent.com/really-yash/android_device_realme_RE5C86L1/android-15.0/tools/realme.xml -o .repo/local_manifests/realme.xml
repo sync -c -j4
```

Use the original P1 full OTA ZIP or payload.bin, or the Narzo .940 EX01 factory ZIP with IMAGES/. Choose the exact model before running these commands. If your images are already extracted, set `images` to their directory and skip the first Python command.

```sh
model=RMX3870
d=device/realme/RE5C86L1
v=vendor/realme/RE5C86L1
images="$HOME/realme-images/$model"
python3 "$d/tools/extract-images.py" --model "$model" --archive /path/to/stock.zip --out "$images"
python3 "$d-kernel/import-kernel.py" --model "$model" --images "$images"
python3 "$v/import-vendor.py" --model "$model" --images "$images"
make -f "$d/tools/check.mk" MODEL="$model"
```

## First compile checks

Keep a separate output directory for each model. Stop on any error. CI only checks the local product definitions and import tools.

```sh
export OUT_DIR="out-$model"
source build/envsetup.sh
lunch "aosp_${model}-aosp_current-userdebug"
m nothing
m systemimage systemextimage productimage
m initbootimage vendorbootimage
```

## Before hardware testing

- Inspect the generated [v4 vendor_boot](https://source.android.com/docs/core/architecture/partitions/vendor-boot-partitions) for platform and recovery fragments, DTB, 227 platform modules, load order and 64 MiB limit. The platform ramdisk is repacked by AOSP.
- Validate stock VINTF, SELinux, MediaTek boot control, USB recovery and the AVB chain. The tree uses public development keys. No OEM signature is implied.
- Preserve all ten factory `my_*` logical partitions. The stock P1 OTA assigns only 3,866,624 bytes to product. Check space and snapshot metadata before designing an OTA. Super and super_empty builds are disabled. The A/B partition list covers only framework images and vbmeta_system. There is no supported sideload package.
