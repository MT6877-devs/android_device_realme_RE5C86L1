#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Extract two pinned recovery dependencies or audit the built boot chain."""
import argparse
import hashlib
import posixpath
import struct
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PRIVATE = ROOT / "recovery/proprietary"
MODELS = ("RMX3869", "RMX3870")
STOCK = "d8cae282d4425621f29b6d3c0d132db17d7bc675ad9e6f1f1e4a7349ef830c9d"
# Normalized to full 8 MiB DTBO partition size, including OEM MTK cert1/cert2 trailers.
DTBO_PADDED_SHA256 = {
    "RMX3869": "34d7a19c439070fc053ed65af6ca99f68b4cd918c7eb09e95054a917e2ba6646",
    "RMX3870": "2fed4e7b14cb9388d3ecefaa8be8f836a2ccbefa2b498c3232a84ec491c4a144",
}
BLOBS = {
    "system/bin/hw/android.hardware.boot-service.mtk_recovery":
        "ad9f57ceae32fc7dce5b3d07add89bbe33afdda152759e97ce45b4607734b185",
    "system/lib64/libmtk_bsg.so":
        "2656222e9e1f9b66c19c47b67e913c1bc60787fcf614504bd9f388b384ff9e2e",
}
MIB = 1 << 20
AVB_FOOTER_SIZE = 64
AVB_FOOTER_MAGIC = b"AVBf"
EM_AARCH64 = 183


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def align(n):
    return (n + 4095) & ~4095


def unpack_entries(frame):
    """Read newc entries in memory as {name: (mode, memoryview)}.

    Archive paths never control output paths.
    """
    require(frame[:4] == b"\x02\x21\x4c\x18", "expected legacy LZ4")
    data = subprocess.run(["lz4", "-dc"], input=frame, stdout=subprocess.PIPE,
                          check=True).stdout
    entries = {}
    dev_dir = None
    pos = 0
    while True:
        hdr = data[pos:pos+110]
        require(len(hdr) == 110 and hdr[:6] == b"070701", "bad newc header")
        mode = int(hdr[14:22], 16)
        size, n = int(hdr[54:62], 16), int(hdr[94:102], 16)
        pos += 110
        start = (pos + n + 3) & ~3
        require(1 <= n <= 4096 and start + size <= len(data)
                and data[pos+n-1] == 0, "truncated ramdisk")
        name = data[pos:pos+n-1].decode().removeprefix("./")
        if name == "TRAILER!!!":
            require(not any(data[start:]), "unexpected extra archive")
            return entries
        pos = (start + size + 3) & ~3
        # mkbootfs can emit dev/ from both the staging tree and ramdisk_node_list.
        # Allow only the same empty directory with identical mode, uid and gid.
        if name == "dev" and not size and (mode & 0o170000) == 0o040000:
            if dev_dir == hdr[14:38]:
                continue
            dev_dir = hdr[14:38]
        require(name not in entries, f"duplicate ramdisk path {name}")
        entries[name] = (mode, memoryview(data)[start:start+size])


def unpack(frame):
    """Read newc entries in memory as {name: memoryview}."""
    return {name: payload for name, (_, payload) in unpack_entries(frame).items()}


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


def extract_oem_dtbo(data):
    """Return the OEM DTBO image bytes prior to any appended AVB metadata."""
    require(len(data) == 8*MIB, "dtbo size")
    footer = data[-AVB_FOOTER_SIZE:]
    if footer[:4] == AVB_FOOTER_MAGIC:
        magic, major, minor, orig_size, vbmeta_off, vbmeta_size = struct.unpack_from(
            ">4sIIQQQ", footer)
        require(magic == AVB_FOOTER_MAGIC and major == 1, "bad DTBO AVB footer")
        require(32 <= orig_size <= vbmeta_off and vbmeta_off + vbmeta_size <= len(data) - AVB_FOOTER_SIZE,
                "invalid DTBO AVB footer bounds")
        return data[:orig_size]
    return data


def check_dtbo(out_dtbo, kernel_dtbo, model):
    """Verify full DTBO table and model-specific MTK cert1/cert2 trailer."""
    require(model in DTBO_PADDED_SHA256, f"unknown model {model}")
    require(kernel_dtbo[:4] == b"\xd7\xb7\xab\x1e", "bad stock DTBO magic")
    table_len = int.from_bytes(kernel_dtbo[4:8], "big")
    require(32 <= table_len <= len(kernel_dtbo) <= 8*MIB, "bad stock DTBO length")
    oem = extract_oem_dtbo(out_dtbo)
    require(oem[:4] == b"\xd7\xb7\xab\x1e" and len(oem) >= table_len
            and oem[:table_len] == kernel_dtbo[:table_len], "DTBO table mismatch")
    norm_out = oem.ljust(8*MIB, b"\0")
    norm_stock = kernel_dtbo.ljust(8*MIB, b"\0")
    require(sha(norm_out) == sha(norm_stock) == DTBO_PADDED_SHA256[model],
            f"DTBO trailer does not match {model} .940")


def _norm_module_path(token):
    clean = token.lstrip("/")
    require(clean.startswith("lib/modules/") and clean.endswith(".ko"),
            f"invalid module path in modules.dep: {token!r}")
    return clean


def check_module_metadata(files, modules, required_loads):
    """Validate generated modules.dep, modules.alias, and modules.softdep."""
    dep_raw = bytes(files["lib/modules/modules.dep"]).decode("utf-8", errors="strict")
    deps = {}
    for raw_line in dep_raw.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        require(":" in line, f"malformed modules.dep line: {line!r}")
        lhs, rhs = line.split(":", 1)
        mod = _norm_module_path(lhs.strip())
        require(mod in modules, f"modules.dep lists unknown module {mod}")
        require(mod not in deps, f"duplicate modules.dep entry {mod}")
        targets = [_norm_module_path(tok) for tok in rhs.split()]
        for t in targets:
            require(t in modules, f"modules.dep references missing dependency {t} for {mod}")
        deps[mod] = targets
    require(deps, "modules.dep is empty")
    for mod in required_loads:
        key = "lib/modules/" + mod
        require(key in deps, f"modules.dep missing entry for loaded module {mod}")

    alias_raw = bytes(files["lib/modules/modules.alias"]).decode("utf-8", errors="strict")
    alias_count = 0
    for raw_line in alias_raw.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split()
        require(len(parts) >= 3 and parts[0] == "alias",
                f"malformed modules.alias line: {line!r}")
        alias_count += 1
    require(alias_count > 0, "modules.alias has no alias entries")

    softdep_raw = bytes(files["lib/modules/modules.softdep"]).decode("utf-8", errors="strict")
    softdep_count = 0
    for raw_line in softdep_raw.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split()
        require(len(parts) >= 3 and parts[0] == "softdep"
                and any(tok in ("pre:", "post:") for tok in parts[2:]),
                f"malformed modules.softdep line: {line!r}")
        softdep_count += 1
    require(softdep_count > 0, "modules.softdep has no softdep entries")


def _is_arm64_elf(data):
    return (
        len(data) >= 64
        and data[:4] == b"\x7fELF"
        and data[4] == 2  # ELFCLASS64
        and data[5] == 1  # ELFDATA2LSB
        and struct.unpack_from("<H", data, 18)[0] == EM_AARCH64
    )


def _resolve_entry(entries, path):
    seen = set()
    cur = path
    for _ in range(8):
        require(cur in entries, f"missing ramdisk entry {cur}")
        require(cur not in seen, f"symlink loop at {cur}")
        seen.add(cur)
        mode, payload = entries[cur]
        ftype = mode & 0o170000
        if ftype == 0o120000:  # symlink
            target = bytes(payload).decode("utf-8", errors="strict")
            require(target and "\x00" not in target, f"invalid symlink target at {cur}")
            if target.startswith("/"):
                cur = posixpath.normpath(target.lstrip("/"))
            else:
                cur = posixpath.normpath(posixpath.join(posixpath.dirname(cur), target))
            require(not cur.startswith("..") and cur != ".", f"escaping symlink at {cur}")
            continue
        require(ftype == 0o100000, f"expected regular file at {cur}, got mode {oct(mode)}")
        return cur, bytes(payload)
    raise ValueError(f"too many symlink hops resolving {path}")


def check_snapuserd(entries):
    """Verify init_boot has a valid ARM64 ELF snapuserd (resolving symlinks)."""
    require("init" in entries, "incomplete init_boot")
    init_mode, init_data = entries["init"]
    require((init_mode & 0o170000) == 0o100000 and len(init_data) > 0, "invalid init_boot init")
    resolved, binary = _resolve_entry(entries, "system/bin/snapuserd")
    require(_is_arm64_elf(binary), f"{resolved} is not a valid ARM64 ELF binary")
    if "system/bin/snapuserd_ramdisk" in entries:
        rd_resolved, rd_binary = _resolve_entry(entries, "system/bin/snapuserd_ramdisk")
        require(_is_arm64_elf(rd_binary), f"{rd_resolved} is not a valid ARM64 ELF binary")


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
    required_loads = set()
    for list_name in ("lib/modules/modules.load", "lib/modules/modules.load.recovery"):
        for line in bytes(files[list_name]).decode("utf-8", errors="strict").splitlines():
            line = line.strip()
            if line and not line.startswith("#"):
                required_loads.add(line)
    check_module_metadata(files, modules, required_loads)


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


def check(out, kernel, model=None):
    model = model or kernel.name
    for name, size in (("boot", 40), ("vendor_boot", 64), ("init_boot", 8)):
        require((out / (name+".img")).stat().st_size == size*MIB, f"{name} size")
    require(not (out / "dtbo.img").exists(),
            "unexpected dtbo.img in unified PRODUCT_OUT; dtbo must stay stock per device")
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
            check_snapuserd(unpack_entries(img[4096:4096+r]))
    dtb, platform, recovery = fragments((out / "vendor_boot.img").read_bytes())
    require(dtb == (kernel / "mt6877.dtb").read_bytes(), "DTB mismatch")
    check_platform(unpack(platform), kernel)
    check_recovery(unpack(recovery))
    print(f"Unified RE5C86L1 boot image contents OK (base={model}). Hardware boot is still untested.")


def check_stock_dtbo_file(dtbo_path, model):
    raw = dtbo_path.read_bytes()
    require(model in DTBO_PADDED_SHA256, f"unknown model {model}")
    require(raw[:4] == b"\xd7\xb7\xab\x1e", "bad stock DTBO magic")
    table_len = int.from_bytes(raw[4:8], "big")
    require(32 <= table_len <= len(raw) <= 8*MIB, "bad stock DTBO length")
    require(sha(raw.ljust(8*MIB, b"\0")) == DTBO_PADDED_SHA256[model],
            f"stock DTBO does not match {model} .940")
    print(f"Stock {model} .940 DTBO verified (left untouched by unified OTA).")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--extract", type=Path, metavar="STOCK_VENDOR_BOOT")
    modes.add_argument("--check", type=Path, metavar="PRODUCT_OUT")
    modes.add_argument("--check-stock-dtbo", type=Path, metavar="STOCK_DTBO")
    parser.add_argument("--model", choices=MODELS)
    parser.add_argument("--kernel-root", type=Path, default=ROOT.parent / (ROOT.name+"-kernel"))
    args = parser.parse_args()
    try:
        if args.extract:
            extract(args.extract)
        elif args.check_stock_dtbo:
            if not args.model:
                parser.error("--check-stock-dtbo requires --model")
            check_stock_dtbo_file(args.check_stock_dtbo, args.model)
        elif args.model:
            check(args.check, args.kernel_root / args.model, args.model)
        else:
            parser.error("--check requires --model")
    except (ValueError, OSError, KeyError, struct.error, UnicodeDecodeError,
            subprocess.CalledProcessError) as e:
        parser.error(str(e))


if __name__ == "__main__":
    main()
