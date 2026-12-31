#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Read-only model, project-ID, and .940 firmware preflight check for RE5C86L1.

Never flashes, wipes, changes slots, or modifies device state.
"""
import argparse
import re
import subprocess
import sys
from pathlib import Path

EXPECTED_DEVICE = "RE5C86L1"
MODEL_PRJNAME = {
    "RMX3869": "23707",  # Realme Narzo 70 5G
    "RMX3870": "23709",  # Realme P1 5G
}
# Raw /vendor/build.prop reports the numeric vendor incremental; live stock
# getprop overlays my_manifest's release incremental onto the same property.
EXPECTED_VENDOR_INCREMENTALS = frozenset({"1762018389218", "U.R4T2.20a2fcf_14a36"})
EXPECTED_VENDOR_PATCH = "2025-10-01"
GETPROP_RE = re.compile(r"^\[([^\]]+)\]:\s*\[(.*)\]\s*$")
KV_RE = re.compile(r"^([A-Za-z0-9._-]+)=(.*)$")


def parse_props(text):
    props = {}
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        m = GETPROP_RE.match(line)
        if m:
            props[m.group(1)] = m.group(2)
            continue
        m = KV_RE.match(line)
        if m:
            props[m.group(1)] = m.group(2)
    return props


def evaluate(model, props):
    if model == "RE5C86L1":
        prj = props.get("ro.boot.prjname", "")
        detected = next((m for m, p in MODEL_PRJNAME.items() if p == prj), None)
        if not detected:
            return [
                f"ro.boot.prjname is {prj!r}, expected '23707' (RMX3869) or '23709' (RMX3870) "
                "for unified RE5C86L1."
            ], []
        model = detected
    if model not in MODEL_PRJNAME:
        return [f"Unsupported model {model!r}; expected one of {['RE5C86L1', *sorted(MODEL_PRJNAME)]}."], []
    errors = []
    warnings = []
    expected_prj = MODEL_PRJNAME[model]

    device = props.get("ro.product.device", "")
    if device != EXPECTED_DEVICE:
        errors.append(f"ro.product.device is {device!r}, expected {EXPECTED_DEVICE!r}.")

    prj = props.get("ro.boot.prjname", "")
    if prj != expected_prj:
        other = next((m for m, p in MODEL_PRJNAME.items() if p == prj), None)
        hint = f" (this matches {other}, DO NOT cross-flash!)" if other else ""
        errors.append(f"ro.boot.prjname is {prj!r}, expected {expected_prj!r} for {model}{hint}.")

    reported_model = props.get("ro.product.model", "")
    if reported_model and reported_model != model:
        warnings.append(
            f"ro.product.model is {reported_model!r} (expected {model!r}); "
            "verify this is not a cross-model package or spoofed prop."
        )

    vendor_inc = props.get("ro.vendor.build.version.incremental", "")
    if vendor_inc not in EXPECTED_VENDOR_INCREMENTALS:
        allowed = ", ".join(sorted(EXPECTED_VENDOR_INCREMENTALS))
        errors.append(
            f"ro.vendor.build.version.incremental is {vendor_inc!r}, "
            f"expected one of {{{allowed}}} (.940 base)."
        )

    display_id = props.get("ro.build.display.id", "")
    if display_id and "15.0.0.940" in display_id and not display_id.startswith(model + "_"):
        errors.append(
            f"ro.build.display.id is {display_id!r}, which does not match model {model!r}."
        )

    vendor_patch = props.get("ro.vendor.build.security_patch", "")
    if vendor_patch != EXPECTED_VENDOR_PATCH:
        errors.append(
            f"ro.vendor.build.security_patch is {vendor_patch!r}, "
            f"expected {EXPECTED_VENDOR_PATCH!r} (.940 base)."
        )

    locked = props.get("ro.boot.flash.locked", "")
    vbmeta_state = props.get("ro.boot.vbmeta.device_state", "")
    if locked == "1" or vbmeta_state == "locked":
        errors.append(
            "Bootloader appears locked "
            f"(ro.boot.flash.locked={locked!r}, ro.boot.vbmeta.device_state={vbmeta_state!r}). "
            "Development-key builds require an unlocked bootloader."
        )
    elif locked != "0" and vbmeta_state != "unlocked":
        warnings.append(
            "Bootloader lock state not reported "
            f"(ro.boot.flash.locked={locked!r}, ro.boot.vbmeta.device_state={vbmeta_state!r}). "
            "Confirm unlocked state before any test."
        )

    slot = props.get("ro.boot.slot_suffix", "")
    if slot not in ("_a", "_b"):
        warnings.append(f"Unexpected or missing ro.boot.slot_suffix={slot!r}.")

    return errors, warnings


def read_adb_props(serial=None):
    cmd = ["adb"]
    if serial:
        cmd.extend(["-s", serial])
    cmd.extend(["shell", "getprop"])
    res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, check=False)
    if res.returncode != 0:
        raise RuntimeError(f"adb getprop failed ({res.returncode}): {res.stderr.strip()}")
    return parse_props(res.stdout)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", default="RE5C86L1", choices=["RE5C86L1", *sorted(MODEL_PRJNAME)])
    src = parser.add_mutually_exclusive_group(required=True)
    src.add_argument("--adb", action="store_true", help="Read properties from a connected device (read-only).")
    src.add_argument("--props", type=Path, help="Read properties from a saved getprop/prop text file.")
    parser.add_argument("--serial", help="Optional adb serial when using --adb.")
    args = parser.parse_args()

    try:
        props = read_adb_props(args.serial) if args.adb else parse_props(args.props.read_text(errors="replace"))
    except (OSError, RuntimeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    errors, warnings = evaluate(args.model, props)
    for w in warnings:
        print(f"WARN: {w}", file=sys.stderr)
    if errors:
        for e in errors:
            print(f"FAIL: {e}", file=sys.stderr)
        return 1

    resolved = next((m for m, p in MODEL_PRJNAME.items() if p == props.get("ro.boot.prjname")), args.model)
    print(
        f"OK: {resolved} (prjname={MODEL_PRJNAME.get(resolved, 'unknown')}, "
        f"device={EXPECTED_DEVICE}, vendor={props.get('ro.vendor.build.version.incremental')}, "
        f"patch={EXPECTED_VENDOR_PATCH}, slot={props.get('ro.boot.slot_suffix', 'unknown')})"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
