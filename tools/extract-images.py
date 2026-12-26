#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Offline import of eight stock images from Realme's .940 packages."""

import argparse
import bz2
import hashlib
import io
import lzma
import struct
import tempfile
import zipfile
from pathlib import Path

P1_MANIFEST_SHA256 = "06607dcc843387ea4c73b7bc7f7dd32fafbccc54992ba504f87af8005bd10eb7"

# RMX3869 .940 all_files_checksum.txt. These identify a build, not its publisher.
NARZO_MD5 = {
    "boot": "edf7fd4751ab9b4755d022983e478cf8",
    "vendor_boot": "e95ef88d602dc9b975990a44771676da",
    "dtbo": "281e84a6214e3896d31b95033f71dad0",
    "vendor": "615e383950dbcc4cb699d8e0558d5ca4",
    "odm": "ceadb92a517be796d0a8b71210d07302",
    "system_dlkm": "c3bc8706cab2d3490a12af39ef7032e2",
    "vendor_dlkm": "7f4aaca248ec419a66229fcdaa9c3b23",
    "odm_dlkm": "04e2eeb929475b0f72c3ac97be5f84a6",
}


def member(archive, path):
    matches = [entry for entry in archive.infolist() if entry.filename == path]
    if len(matches) != 1:
        raise ValueError(f"expected exactly one {path}")
    return matches[0]


def narzo(archive, out):
    for name, expected in NARZO_MD5.items():
        entry = member(archive, f"IMAGES/{name}.img")
        if not 0 < entry.file_size <= 2**31:
            raise ValueError(f"unexpected size for {name}")
        digest = hashlib.md5(usedforsecurity=False)
        with archive.open(entry) as source, (out / f"{name}.img").open("xb") as image:
            for data in iter(lambda: source.read(1024 * 1024), b""):
                digest.update(data)
                image.write(data)
        if digest.hexdigest() != expected:
            raise ValueError(f"{name} does not match RMX3869 .940")


def fields(data):
    """Only the protobuf wire types in the pinned .940 payload manifest."""
    buf = io.BytesIO(data)

    def varint():
        result = shift = 0
        while True:
            byte = buf.read(1)[0]
            result |= (byte & 127) << shift
            if byte < 128:
                return result
            shift += 7

    result = {}
    while buf.tell() < len(data):
        key, wire = divmod(varint(), 8)
        if wire not in (0, 2):
            raise ValueError("unexpected protobuf wire type")
        result.setdefault(key, []).append(varint() if wire == 0 else buf.read(varint()))
    return result


def p1_partition(source, base, partition, image):
    # Each selected partition has one contiguous destination extent per operation.
    info = fields(partition[7][0])
    digest = hashlib.sha256()
    for operation in partition[8]:
        op = fields(operation)
        extent, = op[6]
        target = fields(extent)
        size = target[2][0] * 4096
        kind = op[1][0]
        if kind == 6:  # ZERO
            data = bytes(size)
        else:
            source.seek(base + op[2][0])
            raw = source.read(op[3][0])
            if hashlib.sha256(raw).digest() != op[8][0]:
                raise ValueError(f"corrupt payload block in {image.name}")
            data = {0: bytes, 1: bz2.decompress, 8: lzma.decompress}[kind](raw)
        if image.tell() != target[1][0] * 4096 or len(data) != size:
            raise ValueError(f"invalid destination extent in {image.name}")
        digest.update(data)
        image.write(data)
    if image.tell() != info[1][0] or digest.digest() != info[2][0]:
        raise ValueError(f"final size or SHA-256 mismatch for {image.name}")


def p1(source, length, out):
    if source.read(24) != struct.pack(">4sQQI", b"CrAU", 2, 228433, 267):
        raise ValueError("expected RMX3870 .940 full payload")
    manifest = source.read(228433)
    if hashlib.sha256(manifest).hexdigest() != P1_MANIFEST_SHA256:
        raise ValueError("manifest does not match RMX3870 .940")
    data = fields(manifest)
    base = source.tell() + 267  # skip the metadata signature
    if length != base + data[4][0] + data[5][0]:
        raise ValueError("unexpected payload length")
    for entry in data[13]:
        partition = fields(entry)
        name = partition[1][0].decode()
        if name in NARZO_MD5:
            with (out / f"{name}.img").open("xb") as image:
                p1_partition(source, base, partition, image)


def extract(model, archive, out):
    if out.is_symlink() or (out.exists() and any(out.iterdir())):
        raise ValueError("--out must be an empty or new directory")
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as temp:
        stage = Path(temp) / "images"
        stage.mkdir()
        if model == "RMX3870" and not zipfile.is_zipfile(archive):
            with archive.open("rb") as source:
                p1(source, archive.stat().st_size, stage)
        else:
            with zipfile.ZipFile(archive) as package:
                if model == "RMX3869":
                    narzo(package, stage)
                else:
                    entry = member(package, "payload.bin")
                    with package.open(entry) as source:
                        p1(source, entry.file_size, stage)
        stage.rename(out)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", required=True, choices=("RMX3869", "RMX3870"))
    parser.add_argument("--archive", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    try:
        extract(args.model, args.archive, args.out)
    except (OSError, EOFError, ValueError, RuntimeError, zipfile.BadZipFile) as error:
        parser.error(str(error))
