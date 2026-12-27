#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Extract two pinned recovery dependencies or audit the built boot chain."""
import argparse
import hashlib
import struct
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PRIVATE = ROOT / "recovery/proprietary"
MODELS = ("RMX3869", "RMX3870")
STOCK = "d8cae282d4425621f29b6d3c0d132db17d7bc675ad9e6f1f1e4a7349ef830c9d"
BLOBS = {
    "system/bin/hw/android.hardware.boot-service.mtk_recovery":
        "ad9f57ceae32fc7dce5b3d07add89bbe33afdda152759e97ce45b4607734b185",
    "system/lib64/libmtk_bsg.so":
        "2656222e9e1f9b66c19c47b67e913c1bc60787fcf614504bd9f388b384ff9e2e",
}
MIB = 1 << 20


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def align(n):
    return (n + 4095) & ~4095


def unpack(frame):
    """Read newc entries in memory. Archive paths never control output paths."""
    require(frame[:4] == b"\x02\x21\x4c\x18", "expected legacy LZ4")
    data = subprocess.run(["lz4", "-dc"], input=frame, stdout=subprocess.PIPE,
                          check=True).stdout
    files = {}
    dev_dir = None
    pos = 0
    while True:
        hdr = data[pos:pos+110]
        require(len(hdr) == 110 and hdr[:6] == b"070701", "bad newc header")
        size, n = int(hdr[54:62], 16), int(hdr[94:102], 16)
        pos += 110
        start = (pos + n + 3) & ~3
        require(1 <= n <= 4096 and start + size <= len(data)
                and data[pos+n-1] == 0, "truncated ramdisk")
        name = data[pos:pos+n-1].decode().removeprefix("./")
        if name == "TRAILER!!!":
            require(not any(data[start:]), "unexpected extra archive")
            return files
        pos = (start + size + 3) & ~3
        # mkbootfs can emit dev/ from both the staging tree and ramdisk_node_list.
        # Allow only the same empty directory with identical mode, uid and gid.
        if name == "dev" and not size and (int(hdr[14:22], 16) & 0o170000) == 0o040000:
            if dev_dir == hdr[14:38]:
                continue
            dev_dir = hdr[14:38]
        require(name not in files, f"duplicate ramdisk path {name}")
        files[name] = memoryview(data)[start:start+size]


def fragments(data):
    require(struct.unpack_from("<8s5I", data)[:5] ==
            (b"VNDRBOOT", 4, 4096, 0x40080000, 0x51100000), "vendor_boot geometry")
    require(struct.unpack_from("<I", data, 2076)[0] == 0x47c80000, "tags address")
    require(data[28:2076].split(b"\0")[0].split()[0:1] == [b"bootopt=64S3,32N2,64N2"],
            "MediaTek boot arguments")
    length = struct.unpack_from("<I", data, 24)[0]
    header, size, address, table_size, count, stride, config = struct.unpack_from(
        "<IIQ4I", data, 2096)
    require((header, address, table_size, count, stride, config) ==
            (2128, 0x47c80000, 216, 2, 108, 0), "vendor_boot v4 layout")
    dtb = 4096 + align(length)
    table = dtb + align(size)
    offset = 0
    parts = []
    for i, expected in enumerate([(1, b""), (2, b"recovery")]):
        n, start, kind, name = struct.unpack_from("<III32s", data, table+i*stride)
        require(start == offset and n and (kind, name.rstrip(b"\0")) == expected,
                f"bad fragment {i}")
        offset += n
        parts.append(data[4096+start:4096+offset])
    require(offset == length, "fragment size mismatch")
    return data[dtb:dtb+size], *parts


def extract(path):
    require(path.stat().st_size == 64*MIB, "expected stock 64 MiB vendor_boot")
    stock = path.read_bytes()
    require(sha(stock) == STOCK, "use unmodified .940 vendor_boot.img")
    recovery = unpack(fragments(stock)[2])
    with tempfile.TemporaryDirectory(dir=PRIVATE.parent) as tmp:
        for name, expected in BLOBS.items():
            blob = recovery[name]
            require(sha(blob) == expected, f"wrong recovery blob {name}")
            (Path(tmp) / Path(name).name).write_bytes(blob)
        if PRIVATE.exists():
            require(not PRIVATE.is_symlink() and all(
                sha((PRIVATE / Path(name).name).read_bytes()) == digest
                for name, digest in BLOBS.items()), "existing recovery blobs differ")
        else:
            Path(tmp).rename(PRIVATE)
    print("Verified MTK recovery boot control and BSG library")


def check_platform(files, kernel):
    base = kernel / "platform"
    for name in ("first_stage_ramdisk/fstab.mt6877", "lib/modules/modules.load",
                 "lib/modules/modules.load.recovery"):
        require(files[name] == (base / name).read_bytes(), f"changed {name}")
    modules = {p.relative_to(base).as_posix() for p in (base / "lib/modules").glob("*.ko")}
    require(len(modules) == 227 and modules == {n for n in files if n.endswith(".ko")},
            "unexpected first-stage driver set")
    for name in modules:
        require(files[name] == (base / name).read_bytes(), f"changed driver {name}")
    for name in ("modules.dep", "modules.alias", "modules.softdep"):
        require("lib/modules/" + name in files, f"missing {name}")


def check_recovery(files):
    for name in ("system/bin/init", "system/bin/recovery", "system/bin/adbd",
                 "system/bin/fastbootd", "system/bin/update_engine_sideload",
                 "system/bin/hw/android.hardware.health-service.example_recovery",
                 "system/bin/servicemanager", "system/etc/init/hw/init.rc", "sepolicy"):
        require(files.get(name), f"recovery lacks {name}")
    for name, expected in BLOBS.items():
        require(sha(files[name]) == expected, f"wrong {name}")
    for path in ("init.recovery.mt6877.rc", "system/etc/recovery.fstab"):
        require(files[path] == (ROOT / "recovery/root" / Path(path).name).read_bytes(),
                f"wrong recovery {path}")
    require(b"vendor.boot-default" in bytes(files[
        "system/etc/init/android.hardware.boot-service.mtk_recovery.rc"]), "boot HAL service")


def check(out, kernel):
    for name, size in (("boot", 40), ("vendor_boot", 64), ("init_boot", 8), ("dtbo", 8)):
        require((out / (name+".img")).stat().st_size == size*MIB, f"{name} size")
    for name in ("boot.img", "init_boot.img"):
        img = (out / name).read_bytes()
        require(img[:8] == b"ANDROID!" and struct.unpack_from("<I", img, 40)[0] == 4,
                f"bad {name} header")
        k, r = struct.unpack_from("<II", img, 8)
        if name == "boot.img":
            stock = (kernel / name).read_bytes()
            require(r == 0 and k == struct.unpack_from("<I", stock, 8)[0]
                    and img[4096:4096+k] == stock[4096:4096+k], "kernel changed")
        else:
            require(k == 0 and r, "bad init_boot kernel/ramdisk")
            init = unpack(img[4096:4096+r])
            require(init.get("init") and init.get("system/bin/snapuserd"), "incomplete init_boot")
    dtbo = (kernel / "dtbo.img").read_bytes()
    length = int.from_bytes(dtbo[4:8], "big")
    require(dtbo[:4] == b"\xd7\xb7\xab\x1e" and 32 <= length <= len(dtbo)
            and (out / "dtbo.img").read_bytes()[:length] == dtbo[:length], "wrong DTBO")
    dtb, platform, recovery = fragments((out / "vendor_boot.img").read_bytes())
    require(dtb == (kernel / "mt6877.dtb").read_bytes(), "DTB mismatch")
    check_platform(unpack(platform), kernel)
    check_recovery(unpack(recovery))
    print("Boot image contents OK. Hardware boot is still untested.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--extract", type=Path, metavar="STOCK_VENDOR_BOOT")
    modes.add_argument("--check", type=Path, metavar="PRODUCT_OUT")
    parser.add_argument("--model", choices=MODELS)
    parser.add_argument("--kernel-root", type=Path, default=ROOT.parent / (ROOT.name+"-kernel"))
    args = parser.parse_args()
    try:
        if args.extract:
            extract(args.extract)
        elif args.model:
            check(args.check, args.kernel_root / args.model)
        else:
            parser.error("--check requires --model")
    except (ValueError, OSError, KeyError, struct.error, subprocess.CalledProcessError) as e:
        parser.error(str(e))


if __name__ == "__main__":
    main()
