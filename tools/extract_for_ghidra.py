#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 durchgemacht
"""Arturia MiniFreak firmware: strip the 64-byte update header so the images
can be loaded into Ghidra as raw binaries.

Usage:
    python3 -I extract_for_ghidra.py <package-folder or .mnf> <output-folder>

Reads info.json plus the .bin files (from a folder or directly from a .mnf
ZIP), checks every header (magic byte 0x80, XOR checksum in byte 1, length
at offset 8) and writes the bare firmware, without header and padding.
The originals are only read, never changed.
"""
import json
import struct
import sys
import zipfile
from pathlib import Path

HEADER_SIZE = 64

# Load addresses, verified for 5.0.1 against the vector table and pointers
# to strings (see notes/firmware_format.md). Key = part of the file name.
LOAD_BASE = {
    "main_CM4": 0x08120000,
    "main_CM7": 0x08000000,
    "fx": 0x08000000,
    "ui_screen": 0x08000000,
    "ui_matrix": 0x08000000,
    "ui_ribbon": 0x08000000,
    "ui_kbd": 0x08000000,
}


def open_package(src: Path):
    """Returns (info_dict, read_function) for a folder or a .mnf ZIP."""
    if src.is_file():
        z = zipfile.ZipFile(src)
        return json.loads(z.read("info.json")), z.read
    info = json.loads((src / "info.json").read_text())
    return info, lambda name: (src / name).read_bytes()


def role_of(file_name: str) -> str:
    for key in LOAD_BASE:
        if f"minifreak_{key}__" in file_name:
            return key
    raise SystemExit(f"Unknown image: {file_name}")


def strip(data: bytes, name: str) -> bytes:
    if len(data) < HEADER_SIZE + 8:
        raise SystemExit(f"{name}: too short")
    if data[0] != 0x80:
        raise SystemExit(f"{name}: byte 0 is 0x{data[0]:02x}, expected 0x80")
    length = struct.unpack_from("<I", data, 8)[0]
    body = data[HEADER_SIZE:]
    if length > len(body):
        raise SystemExit(f"{name}: length field {length} > payload {len(body)}")
    xor = 0
    for b in body:
        xor ^= b
    if xor != data[1]:
        raise SystemExit(f"{name}: XOR checksum 0x{xor:02x} != header 0x{data[1]:02x}")
    if any(body[length:]):
        raise SystemExit(f"{name}: padding after the firmware is not empty")
    return body[:length]


def main() -> None:
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    src, out = Path(sys.argv[1]), Path(sys.argv[2])
    info, read = open_package(src)
    out.mkdir(parents=True, exist_ok=True)
    print(f"Version {info['version_number']} ({info['date']})")
    for img in sorted(info["images"], key=lambda i: i["image_num"]):
        name = img["file_name"]
        role = role_of(name)
        fw = strip(read(name), name)
        sp, reset = struct.unpack_from("<II", fw, 0)
        base = LOAD_BASE[role]
        if not base <= (reset & ~1) < base + len(fw):
            raise SystemExit(f"{name}: reset vector 0x{reset:08x} is not inside the image at 0x{base:08x}")
        target = out / f"{img['image_num']}_{role}_@{base:08x}.bin"
        target.write_bytes(fw)
        print(f"  {target.name:32} {len(fw):7d} bytes  SP 0x{sp:08x}  Reset 0x{reset:08x}")


if __name__ == "__main__":
    main()
