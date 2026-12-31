#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check the unified RE5C86L1 partial OTA contract before reporting success."""
import argparse
import base64
import hashlib
import runpy
import struct
import zipfile
from pathlib import Path

from boot import require

fields = runpy.run_path(str(Path(__file__).with_name("extract-images.py")))["fields"]
# dtbo, lk, preloader, vendor, odm, *_dlkm, and all 10 my_* volumes are
# deliberately excluded so each phone keeps its own stock .940 firmware intact.
EXPECTED = {"boot", "init_boot", "product", "system", "system_ext",
            "vbmeta", "vbmeta_system", "vbmeta_vendor", "vendor_boot"}
FORBIDDEN = {"dtbo", "lk", "preloader", "preloader_raw", "vendor", "odm",
             "system_dlkm", "vendor_dlkm", "odm_dlkm"}


def check_manifest(manifest):
    require(manifest.get(16) == [1], "expected a partial OTA")
    names = [fields(item)[1][0].decode() for item in manifest[13]]
    bad = sorted(set(names) & FORBIDDEN)
    require(not bad, f"forbidden stock partition(s) in unified partial OTA: {bad}")
    require(len(names) == len(EXPECTED) and set(names) == EXPECTED, f"payload partitions {names}")
    dynamic = fields(manifest[15][0])
    require(dynamic.get(2) == [1], "partial OTA requires snapshot support")
    groups = [fields(g) for g in dynamic[1]]
    require(len(groups) == 1 and groups[0][1] == [b"main"], "unexpected dynamic group")
    require(set(groups[0][3]) == {b"product", b"system", b"system_ext"},
            "unexpected dynamic partitions")
    return names


def check(path, target="RE5C86L1"):
    with zipfile.ZipFile(path) as z:
        require(len(z.namelist()) == len(set(z.namelist())), "duplicate zip paths")
        meta = z.read("META-INF/com/android/metadata").decode().splitlines()
        require("ota-type=AB" in meta and "pre-device=RE5C86L1" in meta, "wrong OTA target")
        require("ota-wipe=yes" not in meta, "OTA requests data wipe")
        props = dict(line.split("=", 1) for line in
                     z.read("payload_properties.txt").decode().splitlines() if "=" in line)
        info = z.getinfo("payload.bin")
        require(info.compress_type == 0 and info.file_size == int(props["FILE_SIZE"]), "payload size")
        with z.open(info) as f:
            header = f.read(24)
            magic, version, size, sig = struct.unpack(">4sQQI", header)
            require(magic == b"CrAU" and version == 2 and size+sig < 64*1024**2, "payload header")
            body = f.read(size)
            names = check_manifest(fields(body))
            digest = hashlib.sha256(header+body+f.read(sig))
            for block in iter(lambda: f.read(4*1024**2), b""):
                digest.update(block)
            require(base64.b64encode(digest.digest()).decode() == props["FILE_HASH"], "payload digest")
    system_props = (path.parent / "system/build.prop").read_text().splitlines()
    require("ro.lineage.maintainer=Yash" in system_props, "maintainer property missing")
    require(any(x.startswith("ro.lineage.version=22.2-") and x.endswith("-"+target)
                for x in system_props), "wrong target or Lineage version")
    print(target, "unified partial OTA verified:", " ".join(names))
    print("dtbo, vendor, odm, *_dlkm, and OEM my_* partitions stay untouched on both models.")
    print("Run tools/preflight.py --model RE5C86L1 --adb before any hardware trial.")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive", type=Path)
    p.add_argument("target", nargs="?", default="RE5C86L1", choices=("RE5C86L1",))
    args = p.parse_args()
    check(args.archive, args.target)
