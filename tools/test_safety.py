#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Offline safety regression tests for DTBO, modules, snapuserd, and partial OTA."""
import runpy
import struct
import subprocess
import unittest
from pathlib import Path

import boot

TOOLS = Path(__file__).resolve().parent
KERNEL_ROOT = TOOLS.parents[1] / "android_device_realme_RE5C86L1-kernel"
CHECK_OTA = runpy.run_path(str(TOOLS / "check-ota.py"))


def make_arm64_elf():
    buf = bytearray(64)
    buf[0:4] = b"\x7fELF"
    buf[4] = 2  # ELFCLASS64
    buf[5] = 1  # ELFDATA2LSB
    struct.pack_into("<H", buf, 18, boot.EM_AARCH64)
    return bytes(buf)


def make_avb_wrapped_dtbo(raw):
    size = 8 * boot.MIB
    vbmeta_off = (len(raw) + 4095) & ~4095
    vbmeta_size = 512
    buf = bytearray(size)
    buf[:len(raw)] = raw
    buf[vbmeta_off:vbmeta_off+4] = b"AVB0"
    struct.pack_into(">4sIIQQQ", buf, size - 64,
                     b"AVBf", 1, 0, len(raw), vbmeta_off, vbmeta_size)
    return bytes(buf)


def encode_varint(n):
    out = bytearray()
    while True:
        b = n & 0x7F
        n >>= 7
        if n:
            out.append(b | 0x80)
        else:
            out.append(b)
            return bytes(out)


def encode_bytes_field(field_num, data):
    return encode_varint((field_num << 3) | 2) + encode_varint(len(data)) + data


def make_manifest(names, snapshot_flag, dynamic_names):
    group = encode_bytes_field(1, b"main") + b"".join(
        encode_bytes_field(3, n.encode()) for n in sorted(dynamic_names))
    dyn = encode_bytes_field(1, group)
    if snapshot_flag is not None:
        dyn += bytes([16, snapshot_flag])
    parts = b"".join(encode_bytes_field(13, encode_bytes_field(1, n.encode())) for n in names)
    return parts + encode_bytes_field(15, dyn) + bytes([128, 1, 1])  # field 16 = 1 (partial)


class SafetyTests(unittest.TestCase):
    def test_dtbo_rejects_cross_model_trailer_swap(self):
        if not (KERNEL_ROOT / "RMX3869/dtbo.img").is_file():
            self.skipTest("local kernel companion not present")
        narzo = (KERNEL_ROOT / "RMX3869/dtbo.img").read_bytes()
        p1 = (KERNEL_ROOT / "RMX3870/dtbo.img").read_bytes()
        boot.check_dtbo(make_avb_wrapped_dtbo(narzo), narzo, "RMX3869")
        boot.check_dtbo(make_avb_wrapped_dtbo(p1), p1, "RMX3870")
        with self.assertRaisesRegex(ValueError, "RMX3870"):
            boot.check_dtbo(make_avb_wrapped_dtbo(narzo), p1, "RMX3870")
        with self.assertRaisesRegex(ValueError, "RMX3869"):
            boot.check_dtbo(make_avb_wrapped_dtbo(p1), narzo, "RMX3869")
        # Truncating OEM cert trailer must fail.
        table_len = int.from_bytes(p1[4:8], "big")
        with self.assertRaisesRegex(ValueError, "RMX3870"):
            boot.check_dtbo(make_avb_wrapped_dtbo(p1[:table_len]), p1, "RMX3870")

    def test_module_metadata_validation(self):
        mods = {"lib/modules/a.ko", "lib/modules/b.ko"}
        valid = {
            "lib/modules/modules.dep": b"/lib/modules/a.ko: /lib/modules/b.ko\n/lib/modules/b.ko:\n",
            "lib/modules/modules.alias": b"# hdr\nalias of:foo a\n",
            "lib/modules/modules.softdep": b"# hdr\nsoftdep a pre: b\n",
        }
        boot.check_module_metadata(valid, mods, {"a.ko", "b.ko"})

        # Empty metadata must fail.
        for key in valid:
            bad = dict(valid, **{key: b""})
            with self.subTest(empty=key), self.assertRaises(ValueError):
                boot.check_module_metadata(bad, mods, {"a.ko"})

        # Missing dependency target must fail.
        bad_dep = dict(valid, **{"lib/modules/modules.dep": b"/lib/modules/a.ko: /lib/modules/missing.ko\n"})
        with self.assertRaisesRegex(ValueError, "missing dependency"):
            boot.check_module_metadata(bad_dep, mods, {"a.ko"})

        # Loaded module missing from modules.dep must fail.
        with self.assertRaisesRegex(ValueError, "missing entry"):
            boot.check_module_metadata(valid, mods, {"a.ko", "b.ko", "c.ko"})

    def test_snapuserd_validation(self):
        elf = make_arm64_elf()
        good = {
            "init": (0o100755, elf),
            "system/bin/snapuserd": (0o120777, b"snapuserd_ramdisk"),
            "system/bin/snapuserd_ramdisk": (0o100755, elf),
        }
        boot.check_snapuserd(good)

        # Dangling symlink must fail.
        dangling = {
            "init": (0o100755, elf),
            "system/bin/snapuserd": (0o120777, b"snapuserd_ramdisk"),
        }
        with self.assertRaisesRegex(ValueError, "missing ramdisk entry"):
            boot.check_snapuserd(dangling)

        # Non-ELF target must fail.
        not_elf = {
            "init": (0o100755, elf),
            "system/bin/snapuserd": (0o120777, b"snapuserd_ramdisk"),
            "system/bin/snapuserd_ramdisk": (0o100755, b"not an elf"),
        }
        with self.assertRaisesRegex(ValueError, "ARM64 ELF"):
            boot.check_snapuserd(not_elf)

        # Symlink loop must fail.
        loop = {
            "init": (0o100755, elf),
            "system/bin/snapuserd": (0o120777, b"snapuserd"),
        }
        with self.assertRaisesRegex(ValueError, "symlink loop"):
            boot.check_snapuserd(loop)

    def test_partial_ota_requires_snapshot_flag(self):
        fields = CHECK_OTA["fields"]
        check_manifest = CHECK_OTA["check_manifest"]
        expected = sorted(CHECK_OTA["EXPECTED"])
        dyn_parts = ("product", "system", "system_ext")

        self.assertNotIn("dtbo", expected)
        self.assertEqual(len(expected), 9)
        check_manifest(fields(make_manifest(expected, 1, dyn_parts)))
        for bad_flag in (None, 0):
            with self.subTest(snapshot_flag=bad_flag), self.assertRaisesRegex(ValueError, "snapshot"):
                check_manifest(fields(make_manifest(expected, bad_flag, dyn_parts)))
        for forbidden in ("dtbo", "lk", "preloader_raw", "vendor"):
            with self.subTest(forbidden=forbidden), self.assertRaisesRegex(ValueError, "forbidden"):
                check_manifest(fields(make_manifest([*expected, forbidden], 1, dyn_parts)))

    def test_partial_sideload_patch_and_scripts(self):
        patch = (TOOLS / "patches/partial-sideload.patch").read_text()
        self.assertIn("manifest.partial_update()", patch)
        self.assertIn("set_progress %.6f", patch)
        self.assertIn("Refusing non-snapshot fallback", patch)
        for script in ("build.sh", "capture-bootlogs.sh"):
            subprocess.run(["bash", "-n", str(TOOLS / script)], check=True)
        cap_code = "\n".join(
            l for l in (TOOLS / "capture-bootlogs.sh").read_text().splitlines()
            if not l.lstrip().startswith("#")
        )
        self.assertNotIn("fastboot", cap_code)
        self.assertNotIn("flash", cap_code)
        self.assertNotIn("wipe", cap_code)


if __name__ == "__main__":
    unittest.main()
