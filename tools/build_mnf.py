#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 durchgemacht
"""Build a modified .mnf from an original package and a patch file.

Usage:
    python3 -I build_mnf.py <original-folder|.mnf> <patch.json> <output.mnf>

patch.json:
    {
      "name": "short description",
      "base_version": "5.0.1.2787",
      "patches": [
        {"image": "main_CM4", "address": "0x081b49b4",
         "old": "FW version", "new": "Mod Test 1"}
      ]
    }
"old"/"new" are ASCII text or "hex:41 42 ...". Both must have the same length.

Safety rules:
- only main_CM4 and main_CM7 may be changed, never fx/ui_*
- the old bytes must match exactly, otherwise abort
- same length, no shifting
- the original is only read; the output must not overwrite it or be inside an
  unpacked original folder

Afterwards the generated .mnf is read back and checked: XOR sum of every image,
info.json unchanged, and only the patched bytes plus the checksum byte may
differ from the original.
"""
import json
import struct
import sys
import zipfile
from pathlib import Path

HEADER_SIZE = 64
ALLOWED = {"main_CM4": 0x08120000, "main_CM7": 0x08000000}
ROLES = ["main_CM4", "main_CM7", "fx", "ui_screen", "ui_matrix", "ui_ribbon", "ui_kbd"]


def die(msg: str) -> None:
    raise SystemExit(f"ERROR: {msg}")


def open_package(src: Path):
    """Returns (info.json bytes, read function, zip metadata or None)."""
    if src.is_file():
        z = zipfile.ZipFile(src)
        return z.read("info.json"), z.read, {i.filename: i for i in z.infolist()}
    return (src / "info.json").read_bytes(), lambda n: (src / n).read_bytes(), None


def entry_info(name: str, meta) -> zipfile.ZipInfo:
    """Copies date, attributes etc. from the original zip, so that the
    result differs only in content (and CRC)."""
    if meta is None:
        zi = zipfile.ZipInfo(name)
        zi.external_attr = 0o644 << 16
    else:
        o = meta[name]
        zi = zipfile.ZipInfo(name, date_time=o.date_time)
        for attr in ("create_system", "create_version", "extract_version",
                     "external_attr", "internal_attr", "flag_bits", "comment", "extra"):
            setattr(zi, attr, getattr(o, attr))
    zi.compress_type = zipfile.ZIP_STORED
    return zi


def role_of(name: str) -> str:
    for r in ROLES:
        if f"minifreak_{r}__" in name:
            return r
    die(f"unknown image {name}")


def parse_bytes(v: str) -> bytes:
    if v.startswith("hex:"):
        return bytes.fromhex(v[4:])
    b = v.encode("ascii")
    return b


def xor_of(body: bytes) -> int:
    x = 0
    for b in body:
        x ^= b
    return x


def check_image(data: bytes, name: str) -> None:
    if data[0] != 0x80:
        die(f"{name}: byte 0 is not 0x80")
    if xor_of(data[HEADER_SIZE:]) != data[1]:
        die(f"{name}: XOR checksum does not match")
    length = struct.unpack_from("<I", data, 8)[0]
    if length > len(data) - HEADER_SIZE:
        die(f"{name}: length field too large")


def main() -> None:
    if len(sys.argv) != 4:
        raise SystemExit(__doc__)
    src, patch_file, out = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
    src_r, out_r = src.resolve(), out.resolve()
    if out_r == src_r or (src.is_dir() and src_r in out_r.parents):
        die("output must not overwrite the original or be inside the original folder")
    if out.suffix != ".mnf":
        die("output must end in .mnf (MiniFreak V requires it)")

    info_raw, read, meta = open_package(src)
    info = json.loads(info_raw)
    spec = json.loads(patch_file.read_text())
    if spec.get("base_version") != info["version_number"]:
        die(f"patch is for {spec.get('base_version')}, package is {info['version_number']}")

    images = sorted(info["images"], key=lambda i: i["image_num"])
    originals = {}
    for img in images:
        name = img["file_name"]
        originals[name] = read(name)
        check_image(originals[name], name)

    modified = {n: bytearray(d) for n, d in originals.items()}
    expected_diff = {n: set() for n in originals}
    for p in spec["patches"]:
        role = p["image"]
        if role not in ALLOWED:
            die(f"image {role} must not be changed (only {', '.join(ALLOWED)})")
        name = next(i["file_name"] for i in images if role_of(i["file_name"]) == role)
        data = modified[name]
        old, new = parse_bytes(p["old"]), parse_bytes(p["new"])
        if len(old) != len(new):
            die(f"{p['address']}: old and new differ in length ({len(old)} / {len(new)})")
        addr = int(p["address"], 16)
        length = struct.unpack_from("<I", data, 8)[0]
        off = addr - ALLOWED[role]
        if off < 0 or off + len(old) > length:
            die(f"{p['address']}: not inside image {role}")
        foff = HEADER_SIZE + off
        if bytes(data[foff:foff + len(old)]) != old:
            die(f"{p['address']}: old bytes do not match: {bytes(data[foff:foff+len(old)])!r}")
        data[foff:foff + len(new)] = new
        expected_diff[name].update(foff + i for i in range(len(new)) if old[i] != new[i])
        print(f"  {role} @ {p['address']}: {old!r} -> {new!r}")

    for name, data in modified.items():
        if expected_diff[name]:
            data[1] = xor_of(data[HEADER_SIZE:])
            if data[1] != originals[name][1]:
                expected_diff[name].add(1)
            print(f"  {role_of(name)}: new XOR sum 0x{data[1]:02x} (before 0x{originals[name][1]:02x})")

    out.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out, "w", compression=zipfile.ZIP_STORED) as z:
        z.writestr(entry_info("info.json", meta), info_raw)
        for img in images:
            z.writestr(entry_info(img["file_name"], meta), bytes(modified[img["file_name"]]))

    # Cross-check: read back
    z = zipfile.ZipFile(out)
    if z.namelist() != ["info.json"] + [i["file_name"] for i in images]:
        die("file list in the result does not match")
    if z.read("info.json") != info_raw:
        die("info.json changed")
    for name, orig in originals.items():
        new = z.read(name)
        check_image(new, name)
        if len(new) != len(orig):
            die(f"{name}: length changed")
        diff = {i for i in range(len(orig)) if orig[i] != new[i]}
        if diff != expected_diff[name]:
            die(f"{name}: unexpected differences at {sorted(diff ^ expected_diff[name])[:10]}")
        print(f"  checked {role_of(name):10s} {len(diff):3d} bytes differ")
    print(f"OK: {out}")


if __name__ == "__main__":
    main()
