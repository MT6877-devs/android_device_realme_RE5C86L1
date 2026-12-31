#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""List optional OEM AIDL services in a framework VINTF extension."""
import argparse
import subprocess
import tempfile
from collections import defaultdict
from pathlib import Path
from xml.etree import ElementTree as ET

from boot import ROOT, MODELS, require


# OEM instances absent from the Android 15 FCM. Never wildcard standard HALs.
IMS = {"imsSlot1", "imsSlot2"}
REALME_INSTANCES = {
    ("android.hardware.audio.core", 2, "IModule"): {"binaural_record", "virtual"},
    ("android.hardware.radio.modem", 3, "IRadioModem"): IMS | {"se1", "se2"},
    ("android.hardware.radio.network", 3, "IRadioNetwork"): IMS,
    ("android.hardware.radio.sim", 3, "IRadioSim"): IMS | {"se1", "se2"},
    ("android.hardware.radio.voice", 3, "IRadioVoice"): IMS,
}


def extension(roots):
    services = defaultdict(lambda: defaultdict(set))
    for base in roots:
        d = base / "etc/vintf"
        manifests = [d/"manifest.xml", d/"manifest_dsds.xml", *sorted((d/"manifest").glob("*.xml"))]
        for path in manifests:
            if not path.exists():
                continue
            require(path.resolve().is_relative_to(base.resolve()), "external manifest link")
            for hal in ET.parse(path).findall("hal"):
                name = hal.findtext("name", "").strip()
                if hal.get("format") != "aidl":
                    continue
                version = int(hal.findtext("version", "1"))
                entries = [fq.text.strip().split("/", 1) for fq in hal.findall("fqname")]
                entries.extend((iface.findtext("name").strip(), inst.text.strip())
                               for iface in hal.findall("interface")
                               for inst in iface.findall("instance"))
                for interface, instance in entries:
                    allowed = REALME_INSTANCES.get((name, version, interface), ())
                    if name.startswith("vendor.") or instance in allowed:
                        services[name, version][interface].add(instance)
    require(any(name.startswith("vendor.") for name, _ in services), "no OEM interfaces found")
    matrix = ET.Element("compatibility-matrix", version="1.0", type="framework")
    for (name, version), entries in sorted(services.items()):
        hal = ET.SubElement(matrix, "hal", format="aidl", optional="true")
        ET.SubElement(hal, "name").text = name
        ET.SubElement(hal, "version").text = str(version)
        for name, instances in sorted(entries.items()):
            interface = ET.SubElement(hal, "interface")
            ET.SubElement(interface, "name").text = name
            for instance in sorted(instances):
                ET.SubElement(interface, "instance").text = instance
    ET.indent(matrix, space="    ")
    return ET.tostring(matrix, encoding="utf-8")+b"\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", choices=(*MODELS, "RE5C86L1"), required=True)
    parser.add_argument("--images", type=Path, required=True)
    parser.add_argument("--fsck", required=True)
    args = parser.parse_args()
    try:
        with tempfile.TemporaryDirectory(dir=args.images.parent) as tmp:
            roots = [Path(tmp)/name for name in ("vendor", "odm")]
            for part in roots:
                subprocess.run([args.fsck, "--no-preserve", f"--extract={part}",
                                args.images/(part.name+".img")], check=True)
            data = extension(roots)
            dest = ROOT / "vintf/generated" / (args.model + ".xml")
            dest.parent.mkdir(exist_ok=True)
            if not dest.exists() or dest.read_bytes() != data:
                dest.write_bytes(data)
            print("Prepared", dest)
    except (ValueError, OSError, ET.ParseError, subprocess.CalledProcessError) as e:
        parser.error(str(e))
