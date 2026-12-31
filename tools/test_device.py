# SPDX-License-Identifier: Apache-2.0
"""Offline structural and negative tests. No stock files are used in CI."""
import struct
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from xml.etree import ElementTree

import boot
import matrix
import preflight


def fragment_image():
    data = bytearray(16384)
    struct.pack_into("<8s5I", data, 0, b"VNDRBOOT", 4, 4096, 0x40080000, 0x51100000, 6)
    struct.pack_into("<40s", data, 28, b"bootopt=64S3,32N2,64N2 buildvariant=user")
    struct.pack_into("<I", data, 2076, 0x47c80000)
    struct.pack_into("<IIQ4I", data, 2096, 2128, 3, 0x47c80000, 216, 2, 108, 0)
    data[4096:4102] = b"abcdef"
    data[8192:8195] = b"dtb"
    struct.pack_into("<III32s", data, 12288, 3, 0, 1, b"")
    struct.pack_into("<III32s", data, 12396, 3, 3, 2, b"recovery")
    return data


class DeviceTests(unittest.TestCase):
    def test_v4(self):
        self.assertEqual(boot.fragments(fragment_image()), (b"dtb", b"abc", b"def"))

    def test_invalid_geometry_or_fragment(self):
        for at in (8, 12, 16, 20, 24, 28, 2076, 2104, 2116, 12396, 12400, 12404, 12408):
            data = fragment_image()
            data[at] ^= 1
            with self.subTest(offset=at), self.assertRaises(ValueError):
                boot.fragments(data)

    def test_mkbootfs_duplicate_dev(self):
        def entry(name, mode=0o40755, uid=0):
            attrs = (1, mode, uid, 0, 1, 0, 0, 0, 0, 0, 0, len(name)+1, 0)
            header = "070701" + "".join(f"{v:08x}" for v in attrs)
            raw = (header+name).encode() + bytes(1)
            return raw + bytes(-len(raw) % 4)

        def parse(*entries):
            data = b"".join(entries)+entry("TRAILER!!!")
            with patch("boot.subprocess.run", return_value=subprocess.CompletedProcess([], 0, data)):
                return boot.unpack(bytes.fromhex("02214c18"))

        self.assertIn("init", parse(entry("dev"), entry("dev"), entry("init", 0o100755)))
        for bad in (entry("dev", uid=1000), entry("dev", 0o100755), entry("dev", 0o40700)):
            with self.assertRaisesRegex(ValueError, "duplicate"):
                parse(entry("dev"), bad)
        with self.assertRaisesRegex(ValueError, "duplicate"):
            parse(entry("system"), entry("system"))

    def test_incomplete_ramdisk(self):
        with patch("boot.subprocess.run", return_value=subprocess.CompletedProcess([], 0, b"070701")):
            with self.assertRaisesRegex(ValueError, "newc"):
                boot.unpack(b"\x02\x21\x4c\x18")

    def test_overlay_and_boot_service(self):
        root = boot.ROOT
        values = ElementTree.parse(root/"overlay/frameworks/base/core/res/res/values/config.xml")
        self.assertEqual(values.findtext(".//*[@name='config_defaultPeakRefreshRate']"), "120")
        self.assertEqual(values.findtext(".//*[@name='config_showNavigationBar']"), "true")
        hal = ElementTree.parse(root/"recovery/android.hardware.boot-service.mtk.xml")
        rc = (root/"recovery/android.hardware.boot-service.mtk_recovery.rc").read_text()
        self.assertIn("interface aidl " + hal.findtext("hal/name")+"."+hal.findtext("hal/fqname"), rc)
        bp = (root/"recovery/Android.bp").read_text()
        for blob in boot.BLOBS:
            self.assertIn("proprietary/"+Path(blob).name, bp)

    def test_matrix_respects_framework_and_sku(self):
        base = ElementTree.parse(boot.ROOT/"vintf/framework_compatibility_matrix.xml")
        hals = base.findall("hal")
        vendor_hals = [h for h in hals if h.findtext("name").startswith("vendor.")]
        realme_hals = [h for h in hals if not h.findtext("name").startswith("vendor.")]
        self.assertEqual(len(vendor_hals), 54)
        self.assertEqual(len(realme_hals), len(matrix.REALME_INSTANCES))
        self.assertTrue(all(h.get("optional") == "true" for h in hals))
        found_realme = {}
        for h in realme_hals:
            iface = h.find("interface")
            key = (h.findtext("name"), int(h.findtext("version")), iface.findtext("name"))
            found_realme[key] = {i.text for i in iface.findall("instance")}
        self.assertEqual(found_realme, matrix.REALME_INSTANCES)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            d = root/"etc/vintf"
            d.mkdir(parents=True)
            (d/"manifest_dsds.xml").write_text("""
                <manifest>
                  <hal format="aidl"><name>vendor.example.radio</name>
                    <version>2</version><fqname>IRadio/slot1</fqname>
                    <interface><name>IRadio</name><instance>slot2</instance></interface>
                  </hal>
                  <hal format="aidl"><name>android.hardware.radio.sim</name>
                    <version>3</version><fqname>IRadioSim/imsSlot1</fqname>
                    <fqname>IRadioSim/slot1</fqname><fqname>IRadioSim/other</fqname>
                  </hal>
                  <hal format="aidl"><name>android.hardware.boot</name>
                    <fqname>IBootControl/default</fqname>
                  </hal>
                </manifest>""")
            generated = ElementTree.fromstring(matrix.extension([root]))
            instances = {h.findtext("name"): (h.findtext("version"), [i.text for i in h.iter("instance")])
                         for h in generated.findall("hal")}
            self.assertEqual(instances, {"android.hardware.radio.sim": ("3", ["imsSlot1"]),
                                         "vendor.example.radio": ("2", ["slot1", "slot2"])})

    def test_module_contract(self):
        # Run the real board rules even when the proprietary projects are empty.
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            device = root/"device/realme/RE5C86L1"
            device.parent.mkdir(parents=True)
            device.symlink_to(boot.ROOT, target_is_directory=True)
            vendor = root/"vendor/realme/RE5C86L1"
            vendor.mkdir(parents=True)
            (vendor/"BoardConfigVendor.mk").write_text(
                "BOARD_PREBUILT_VENDORIMAGE := vendor/realme/RE5C86L1/proprietary/$(REALME_MODEL)/vendor.img\n")
            for model in boot.MODELS:
                platform = root/"device/realme/RE5C86L1-kernel"/model/"platform"
                drivers = platform/"lib/modules"
                drivers.mkdir(parents=True)
                names = [f"driver{i}.ko" for i in reversed(range(227))]
                for name in names:
                    (drivers/name).touch()
                for suffix, count in (("", 214), (".recovery", 211)):
                    (drivers/("modules.load"+suffix)).write_text("".join(n+"\n" for n in names[:count]))
                mountpoints = (device/"sepolicy/system_ext/private/file_contexts").read_text().splitlines()
                (platform/"first_stage_ramdisk").mkdir()
                (platform/"first_stage_ramdisk/fstab.mt6877").write_text("".join(
                    f"/mnt/vendor{n} {n} none ro,bind wait,nofail\n"
                    for n in (s.split()[0] for s in mountpoints if s.startswith("/"))))
                cmd = ["make", "-f", str(device/"tools/check.mk"), "MODEL="+model]
                subprocess.run(cmd, cwd=root, check=True)
                (drivers/names[0]).rename(drivers/"other.ko")
                bad = subprocess.run(cmd, cwd=root, capture_output=True, text=True)
                self.assertNotEqual(bad.returncode, 0)
                self.assertIn("missing", bad.stderr)

    def test_rejects_unknown_model_and_checks_sepolicy(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            device = root/"device/realme/RE5C86L1"
            device.parent.mkdir(parents=True)
            device.symlink_to(boot.ROOT, target_is_directory=True)
            vendor = root/"vendor/realme/RE5C86L1"
            vendor.mkdir(parents=True)
            (vendor/"BoardConfigVendor.mk").write_text(
                "BOARD_PREBUILT_VENDORIMAGE := vendor/realme/RE5C86L1/proprietary/$(REALME_MODEL)/vendor.img\n")
            bad = subprocess.run(
                ["make", "-f", str(device/"tools/check.mk"), "MODEL=RMX9999"],
                cwd=root, capture_output=True, text=True)
            self.assertNotEqual(bad.returncode, 0)
            self.assertIn("Unsupported REALME_BASE_MODEL", bad.stderr)
            bad_bc = subprocess.run(
                ["make", "-f", str(device/"BoardConfig.mk"), "TARGET_PRODUCT=lineage_RMX9999"],
                cwd=root, capture_output=True, text=True)
            self.assertNotEqual(bad_bc.returncode, 0)
            self.assertIn("Unsupported TARGET_PRODUCT", bad_bc.stderr)
        fc = (boot.ROOT/"sepolicy/vendor/file_contexts").read_text()
        self.assertIn("/dev/block/by-name/misc", fc)
        self.assertIn("/dev/block/by-name/metadata", fc)
        self.assertIn("/dev/ufs-bsg0", fc)
        te = (boot.ROOT/"sepolicy/vendor/hal_bootctl_default.te").read_text()
        self.assertIn("type vendor_re5c86l1_bsg_device, dev_type;", te)
        self.assertIn("recovery_only(", te)
        self.assertIn("sys_rawio", te)
        libinit = (boot.ROOT/"libinit/init_re5c86l1.cpp").read_text()
        self.assertIn('"23709", "RMX3870"', libinit)
        self.assertIn('"23707", "RMX3869"', libinit)
        self.assertIn("ro.boot.prjname", libinit)

    def test_preflight_model_and_firmware_guards(self):
        base = {
            "ro.product.device": "RE5C86L1",
            "ro.boot.prjname": "23709",
            "ro.product.model": "RMX3870",
            "ro.vendor.build.version.incremental": "1762018389218",
            "ro.vendor.build.security_patch": preflight.EXPECTED_VENDOR_PATCH,
            "ro.boot.flash.locked": "0",
            "ro.boot.vbmeta.device_state": "unlocked",
            "ro.boot.slot_suffix": "_b",
        }
        errs, warns = preflight.evaluate("RMX3870", base)
        self.assertEqual((errs, warns), ([], []))
        # Live getprop overlays my_manifest incremental onto the same property.
        live = dict(base, **{
            "ro.vendor.build.version.incremental": "U.R4T2.20a2fcf_14a36",
            "ro.build.display.id": "RMX3870_15.0.0.940(EX01)",
        })
        self.assertEqual(preflight.evaluate("RMX3870", live), ([], []))
        # Narzo 70 5G happy path.
        narzo = dict(live, **{
            "ro.boot.prjname": "23707",
            "ro.product.model": "RMX3869",
            "ro.build.display.id": "RMX3869_15.0.0.940(EX01)",
        })
        self.assertEqual(preflight.evaluate("RMX3869", narzo), ([], []))
        # Unified RE5C86L1 mode accepts both prjnames and rejects unknown ones.
        self.assertEqual(preflight.evaluate("RE5C86L1", live), ([], []))
        self.assertEqual(preflight.evaluate("RE5C86L1", narzo), ([], []))
        unknown = dict(live, **{"ro.boot.prjname": "99999"})
        errs, _ = preflight.evaluate("RE5C86L1", unknown)
        self.assertTrue(any("99999" in e for e in errs))
        # Cross-model prjname must fail clearly.
        errs, _ = preflight.evaluate("RMX3869", base)
        self.assertTrue(any("RMX3870" in e and "DO NOT cross-flash" in e for e in errs))
        # Wrong vendor base must fail.
        wrong_fw = dict(base, **{"ro.vendor.build.version.incremental": "9999999999"})
        errs, _ = preflight.evaluate("RMX3870", wrong_fw)
        self.assertTrue(any("incremental" in e for e in errs))
        # Locked bootloader must fail.
        locked = dict(base, **{"ro.boot.flash.locked": "1", "ro.boot.vbmeta.device_state": "locked"})
        errs, _ = preflight.evaluate("RMX3870", locked)
        self.assertTrue(any("locked" in e for e in errs))


if __name__ == "__main__":
    unittest.main()
