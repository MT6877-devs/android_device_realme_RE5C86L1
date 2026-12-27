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

## Build and validate

Use Python 3.9+, GNU Make and the lz4 CLI. Choose one model per invocation. The P1 input is a full .940 OTA ZIP or payload.bin. The Narzo input is the .940 EX01 factory ZIP containing IMAGES/. Keep all eight images from the same release together. If you already have extracted images, set the images path and skip the extraction command.

~~~sh
model=RMX3869  # RMX3870 for the P1
d=device/realme/RE5C86L1
images="$HOME/realme-images/$model"
python3 "$d/tools/extract-images.py" --model "$model" --archive /path/to/stock.zip --out "$images"
bash "$d/tools/build.sh" "$model" "$images"
~~~

The script imports private files and uses a separate output directory per model. It configures AOSP, builds host tools and generates a per-model VINTF extension from the actual vendor and DSDS ODM manifests. The checked-in baseline describes 54 optional OEM AIDL HALs found in P1 firmware. Platform HALs remain governed by the Android framework matrices.

The script builds the boot chain first. It checks the kernel, DTB, DTBO table, first-stage fstab, 227 unstripped drivers, the 214 normal and 211 recovery load entries, and both [vendor ramdisk fragments](https://source.android.com/docs/core/architecture/partitions/vendor-boot-partitions). It then builds the framework images and verifies AVB, combined SELinux policy and VINTF against the imported stock vendor and ODM. The latter checks need temporary space to unpack those images. Stop on any failure.

## Hardware scope

- The [P1](https://www.realme.com/in/realme-p1-5g/specs) and [Narzo 70](https://www.realme.com/in/realme-narzo-70-5g/specs) use 1080 × 2400 AMOLED displays with a 120 Hz peak. The product overlay enables on-screen navigation and a 60 Hz default.
- Recovery uses stock MTK boot control and its BSG library, AOSP health, fastbootd and update_engine_sideload. The recovery USB controller is taken from the P1 dump. Verify USB and slot reporting on both models before using these services.
- Stock partitions still provide Android hardware services, firmware, audio policy, radio configuration and vendor SELinux policy. The tree creates the ten OEM bind mount points without rebuilding their contents.

## Limits

GitHub Actions checks source configuration and fixtures only. A reference repack using stock fragments can validate geometry but cannot demonstrate that newly compiled AOSP boots. Display, modem, cameras, fingerprint, encryption and hardware boot still need device testing.

This tree uses public development keys. Super and super_empty generation are disabled. The framework-only A/B list does not define a complete upgrade. The P1 OTA allocates just 3,866,624 bytes to product. Real partition sizes, snapshot space, AVB acceptance and the ten my_* partitions must be accounted for before OTA packaging. No flash or sideload procedure is supported yet.
