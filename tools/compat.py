#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check actual stock vendor/ODM alongside the new AOSP framework on a build host."""
import argparse
import gzip
import re
import struct
import subprocess
import tempfile
from pathlib import Path

from boot import require


def kernel_info(boot):
    data = boot.read_bytes()
    size = struct.unpack_from("<I", data, 8)[0]
    image = gzip.decompress(data[4096:4096+size])
    release = re.search(br"Linux version ([^ ]+)", image)
    require(release and release[1].startswith(b"6.6.82-android15-"), "unexpected kernel")
    start = image.index(b"IKCFG_ST") + 8
    config = gzip.decompress(image[start:image.index(b"IKCFG_ED", start)])
    require(b"CONFIG_ARM64_4K_PAGES=y\n" in config, "unexpected kernel page size")
    return release[1].decode("ascii"), config


def policy_inputs(roots):
    dirs = {key: path / "etc/selinux" for key, path in roots.items()}
    v = dirs["vendor"]
    level = (v / "plat_sepolicy_vers.txt").read_text().strip()
    require(level == "202404", f"unexpected vendor SELinux level {level}")
    inputs = [dirs["system"] / "plat_sepolicy.cil", dirs["system"] / f"mapping/{level}.cil"]
    for path in (dirs["system"] / f"mapping/{level}.compat.cil",
                 dirs["system_ext"] / "system_ext_sepolicy.cil",
                 dirs["system_ext"] / f"mapping/{level}.cil",
                 dirs["system_ext"] / f"mapping/{level}.compat.cil",
                 dirs["product"] / "product_sepolicy.cil",
                 dirs["product"] / f"mapping/{level}.cil"):
        if path.is_file():
            inputs.append(path)
    inputs.extend([v / "plat_pub_versioned.cil", v / "vendor_sepolicy.cil"])
    odm = dirs["odm"] / "odm_sepolicy.cil"
    if odm.is_file():
        inputs.append(odm)
    for path in inputs:
        require(path.is_file(), f"missing policy input {path}")
    return inputs


def audit(out, host, tmp):
    def run(tool, *args):
        subprocess.run([host / tool, *args], check=True)

    roots = {p: out / p for p in ("system", "system_ext", "product")}
    # Prebuilt vendor images contain the authoritative HAL and SELinux files.
    # The staging directories in PRODUCT_OUT only contain build-time defaults.
    for part in ("vendor", "odm"):
        roots[part] = tmp / part
        run("fsck.erofs", "--no-preserve", f"--extract={roots[part]}", out / (part+".img"))

    run("secilc", "-m", "-M", "true", "-G", "-c", "30", *policy_inputs(roots),
        "-o", tmp / "combined.policy", "-f", tmp / "file_contexts")
    release, config = kernel_info(out / "boot.img")
    (tmp / "kernel.config").write_bytes(config)
    roots["apex"] = tmp / "apex"
    roots["apex"].mkdir()
    run("apexd_host", *(s for p, path in roots.items() for s in ("--"+p+"_path", path)))
    run("checkvintf", "--check-compat", "--kernel", f"{release}:{tmp}/kernel.config",
        "--property", "ro.product.first_api_level=34",
        "--property", "ro.boot.product.hardware.sku=dsds",
        *(s for p, path in roots.items() for s in ("--dirmap", f"/{p}:{path}")))
    print("Combined policy and VINTF checks passed for", release)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--host-bin", type=Path, required=True)
    args = parser.parse_args()
    try:
        with tempfile.TemporaryDirectory(dir=args.out) as stage:
            audit(args.out, args.host_bin, Path(stage))
    except (ValueError, OSError, subprocess.CalledProcessError) as e:
        parser.error(str(e))
