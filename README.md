# Realme P1 5G and Narzo 70 5G (Unified `RE5C86L1`)

Maintainer **Yash**

Unified LineageOS 22.2 (Android 15) device tree producing a **single `lineage_RE5C86L1-partial-ota.zip`** for both Indian MT6877 variants on stock `15.0.0.940`. **No rebuilt ROM or recovery has been hardware-validated yet. Do not flash until recovery/fastbootd and a tested restore route are verified.**

| Phone | Model | Project ID (`ro.boot.prjname`) | Product name | Lunch target |
| --- | --- | --- | --- | --- |
| Realme P1 5G | RMX3870 | `23709` | `RMX3870IN` | `lineage_RE5C86L1-bp1a-userdebug` |
| Realme Narzo 70 5G | RMX3869 | `23707` | `RMX3869IN` | `lineage_RE5C86L1-bp1a-userdebug` |

Why one ZIP is safe for both on `.940`: `boot.img`, pristine `init_boot.img`, `vendor_boot.img`, `mt6877.dtb`, the 22-entry DTBO table, `platform.cpio.lz4`, `fstab.mt6877`, all three `vbmeta` images (rollback index `0`, locations `2/3/4`), and expanded DLKMs are byte-for-byte identical across both phones. **Only the 256-byte MTK `cert2` signature trailer inside `dtbo.img` differs** (and stock `dtbo` is not AVB-chained in `vbmeta`), so **`dtbo` is omitted from the unified build and partial OTA**. Each phone retains its own stock `.940` `dtbo`, `vendor`, `odm`, `*_dlkm`, and ten `my_*` volumes untouched. At boot, `libinit/init_re5c86l1.cpp` (wired via LineageOS 22.2's `soong_config_set,libinit,vendor_init_lib`) sets model/name/market props from `ro.boot.prjname` while preserving `ro.product.device=RE5C86L1`. The [kernel companion](https://github.com/MT6877-devs/android_device_realme_RE5C86L1-kernel) imports the .940 kernel and first-stage modules. Its source manifest pins Realme's older 6.6.30 release for comparison with the shipped 6.6.82 kernel. The [vendor companion](https://github.com/MT6877-devs/android_vendor_realme_RE5C86L1) imports stock vendor, ODM and all three DLKM images. Keep these files private.

## Prepare sources

Use an [AOSP Linux build host](https://source.android.com/docs/setup/start/requirements) with repo, Python 3.9+ and lz4. From a new working directory run

```sh
repo init -u https://github.com/LineageOS/android.git -b lineage-22.2 --depth=1 --git-lfs
mkdir -p .repo/local_manifests
curl -fsSL https://raw.githubusercontent.com/MT6877-devs/android_device_realme_RE5C86L1/lineage-22.2/tools/realme.xml -o .repo/local_manifests/realme.xml
repo sync -c -j4
```

## Build and validate

The build helper applies two reversible source hooks in the local checkout:
- `tools/system_ext_cil.patch` on `system/sepolicy/Android.bp` to compile device-private CIL restrictions into `system_ext`.
- `tools/patches/partial-sideload.patch` on `system/update_engine` to block unsafe non-snapshot fallback for partial OTAs, fix fractional sideload progress (`set_progress %.6f`), and print sideload stage updates. **Rebuild recovery (`vendor_boot`)** so the patched installer actually runs on device.

To undo both hooks after finishing, run:
```sh
git -C system/sepolicy apply -R "$PWD/device/realme/RE5C86L1/tools/system_ext_cil.patch"
git -C system/update_engine apply -R "$PWD/device/realme/RE5C86L1/tools/patches/partial-sideload.patch"
```

The stock .940 image stays intact and the combined policy must pass neverallow checks. The restrictions affect debug sockets, watchdog tracing, two OEM service lookups and the virtual face sensor. Check radio and IMS on hardware. Recovery boot-control SELinux labels and `recovery_only` BSG/rawio permissions live in `sepolicy/vendor/`.

Use Git LFS, Python 3.9+, GNU Make and the lz4 CLI. Choose one model per invocation. The P1 input is a full .940 OTA ZIP or payload.bin. The Narzo input is the .940 EX01 factory ZIP containing IMAGES/. Keep all eight images from the same release together. If you already have extracted images, set the images path and skip the extraction command.

~~~sh
model=RMX3869  # RMX3870 for the P1
d=device/realme/RE5C86L1
images="$HOME/realme-images/$model"
python3 "$d/tools/extract-images.py" --model "$model" --archive /path/to/stock.zip --out "$images"
bash "$d/tools/build.sh" "$model" "$images"
~~~

The script imports private files and uses a separate output directory per model. It configures AOSP, builds host tools and generates a per-model VINTF extension from the actual vendor and DSDS ODM manifests. The checked-in baseline describes 54 optional OEM AIDL HALs found in P1 firmware. Platform HALs remain governed by the Android framework matrices.

The script builds the boot chain first (`boot.img`, `init_boot.img`, `vendor_boot.img` — **no `dtbo.img`**). It verifies the selected reference model's stock DTBO trailer separately, confirms `vbmeta.img` does **not** reference `dtbo`, checks the kernel, DTB, first-stage fstab, 227 unstripped drivers, the 214 normal and 211 recovery load entries, generated module dependency metadata, `snapuserd`/`snapuserd_ramdisk` ARM64 ELF targets, and both [vendor ramdisk fragments](https://source.android.com/docs/core/architecture/partitions/vendor-boot-partitions). It then builds the framework images and verifies AVB, combined SELinux policy and VINTF against the imported stock vendor and ODM. Stop on any failure.

## Preflight, fastboot safety & bootloop diagnostics

Run the read-only preflight check before any hardware trial (accepts both `prjname=23709` P1 and `prjname=23707` Narzo 70 on `.940`, and rejects unknown models, wrong firmware, or locked bootloaders):

```sh
python3 device/realme/RE5C86L1/tools/preflight.py --model RE5C86L1 --adb
# Or enforce a specific phone:
python3 device/realme/RE5C86L1/tools/preflight.py --model RMX3870 --props getprop.txt
```

### Mandatory fastboot / unbrick safety checklist before any flash
1. Confirm **both** `adb reboot bootloader` (LK fastboot) **and** `adb reboot fastboot` (`fastbootd`) work on stock first, and check `fastboot getvar is-userspace` and `fastboot getvar has-slot:vendor_boot`.
2. Keep one slot completely untouched on stock `.940` as a fallback, and keep off-device backups of your stock `boot`, pristine `init_boot`, `vendor_boot`, `dtbo`, `vbmeta`, `vbmeta_system`, and `vbmeta_vendor`.
3. Never flash a `partial-ota.zip` from an older recovery that lacks `tools/patches/partial-sideload.patch` and the `sepolicy/vendor/` boot-control labels.
4. Note why fastboot can appear dead during a bootloop on MT6877: broken `recovery`/`fastbootd` in `vendor_boot`, LK button timing/OEM restrictions, watchdog (`phx_rus_conf` 240s/250s + `monitor_hang.ko`) or slot exhaustion, or USB gadget failure (`11201000.usb0`). Recovery RC changes cannot fix LK bootloader fastboot.

To diagnose a bootloop without modifying the phone, boot to a working recovery or shell and collect read-only logs (including `/sys/fs/pstore/*` ramoops, which is enabled on stock `.940` cmdline):

```sh
bash device/realme/RE5C86L1/tools/capture-bootlogs.sh
```

Always use a **pristine** `.940` `init_boot.img` as reference (not a KernelSU-modified dump).

## Hardware scope

- The [P1](https://www.realme.com/in/realme-p1-5g/specs) and [Narzo 70](https://www.realme.com/in/realme-narzo-70-5g/specs) use 1080 × 2400 AMOLED displays with a 120 Hz peak. The product overlay enables on-screen navigation and a 60 Hz default.
- Recovery uses stock MTK boot control and its BSG library, AOSP health, fastbootd and update_engine_sideload. The recovery USB controller is taken from the P1 dump. Verify USB and slot reporting on both models before using these services.
- Stock partitions still provide Android hardware services, firmware, audio policy, radio configuration and vendor SELinux policy. The tree creates the ten OEM bind mount points without rebuilding their contents.

## Limits

GitHub Actions checks source configuration and fixtures only. A reference repack using stock fragments can validate geometry but cannot demonstrate that newly compiled AOSP boots. Display, modem, cameras, fingerprint, encryption and hardware boot still need device testing.

The build helper targets a single unified development-key partial A/B OTA (`lineage_RE5C86L1-partial-ota.zip`) for stock `.940`. It includes **9 partitions**: `boot`, `init_boot`, `product`, `system`, `system_ext`, `vbmeta`, `vbmeta_system`, `vbmeta_vendor`, and `vendor_boot`. It deliberately leaves **`dtbo`**, `lk`, `preloader`, `vendor`, `odm`, the three DLKM partitions, and the ten OEM `my_*` logical partitions out of the payload. Do not use a full OTA or super image. The helper checks ZIP integrity, the payload digest, snapshot support, exact partition names, and build identity. These checks cannot establish available snapshot space, bootloader acceptance or device safety.

Verify the unified build with `tools/preflight.py --model RE5C86L1 --adb` and confirm a working restore route before any hardware test.
