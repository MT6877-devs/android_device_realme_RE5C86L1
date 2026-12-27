# Realme P1 5G and Narzo 70 5G

Maintainer **Yash**

Experimental LineageOS 22.2 (Android 15) device tree for the Indian MT6877 variants on stock 15.0.0.940. **No ROM build, sideload or hardware boot has been validated. Do not flash these outputs.**

| Phone | Model | LineageOS lunch target |
| --- | --- | --- |
| Realme P1 5G | RMX3870 | `lineage_RMX3870-bp1a-userdebug` |
| Realme Narzo 70 5G | RMX3869 | `lineage_RMX3869-bp1a-userdebug` |

Both products share `RE5C86L1`. They use separate firmware input directories because their DTBO trailers differ. The [kernel companion](https://github.com/really-yash/android_device_realme_RE5C86L1-kernel) imports the .940 kernel and first-stage modules. Its source manifest pins Realme's older 6.6.30 release for comparison with the shipped 6.6.82 kernel. The [vendor companion](https://github.com/really-yash/android_vendor_realme_RE5C86L1) imports stock vendor, ODM and all three DLKM images. Keep these files private.

## Prepare sources

Use an [AOSP Linux build host](https://source.android.com/docs/setup/start/requirements) with repo, Python 3.9+ and lz4. From a new working directory run

```sh
repo init -u https://github.com/LineageOS/android.git -b lineage-22.2 --depth=1 --git-lfs
mkdir -p .repo/local_manifests
curl -fsSL https://raw.githubusercontent.com/really-yash/android_device_realme_RE5C86L1/lineage-22.2/tools/realme.xml -o .repo/local_manifests/realme.xml
repo sync -c -j4
```

## Build and validate

The build helper applies a one-line hook to `system/sepolicy/Android.bp` in the local checkout. It includes device-private CIL restrictions in `system_ext`. The stock .940 image stays intact and the combined policy must pass neverallow checks. The restrictions affect debug sockets, watchdog tracing, two OEM service lookups and the virtual face sensor. Check radio and IMS on hardware. To undo the build hook after finishing, run `git -C system/sepolicy apply -R "$PWD/device/realme/RE5C86L1/tools/system_ext_cil.patch"`.

Use Git LFS, Python 3.9+, GNU Make and the lz4 CLI. Choose one model per invocation. The P1 input is a full .940 OTA ZIP or payload.bin. The Narzo input is the .940 EX01 factory ZIP containing IMAGES/. Keep all eight images from the same release together. If you already have extracted images, set the images path and skip the extraction command.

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

The build helper targets a development-key partial A/B OTA for the selected .940 base. It includes system, system_ext, product, boot, init_boot, vendor_boot, dtbo and the three vbmeta images. It leaves vendor, ODM, the DLKM partitions and the ten OEM logical partitions out of the payload. Do not use a full OTA or super image. The helper checks ZIP integrity, the payload digest, partition names and build identity. These checks cannot establish available snapshot space, bootloader acceptance or device safety.

The two models report the same device name. Keep the model-specific output directories separate. Use the ZIP only for development inspection pending hardware validation.
