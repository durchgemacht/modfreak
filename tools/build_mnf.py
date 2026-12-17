#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 durchgemacht
"""Build a modified .mnf from an original package and one or more patch files.

Usage:
    python3 -I build_mnf.py <original-folder|.mnf> <patch.json> [<patch.json> ...] <output.mnf>

Several patch files (mods) are combined into one package. Before anything is
written, all byte ranges of all patches are checked: no two patches (of the
same or of different mods) may touch the same byte. The result does not
depend on the order of the patch files.

patch.json:
    {
      "name": "short description",
      "base_version": "5.0.1.2787",
      "patches": [
        {"image": "main_CM4", "address": "0x081b49b4",
         "old": "FW version", "new": "Mod Test 1"},
        {"image": "main_CM4", "address": "0x081449c4",
         "old": "hex:{bl 0x08143864}", "new": "hex:{bl 0x081b9ce0}"},
        {"image": "main_CM4", "address": "0x081b9ce0", "append": true,
         "new": "hex:07 b5 ... {b.w 0x08143864} {word 0x1000b580}"}
      ]
    }

Byte strings ("old"/"new") are ASCII text or "hex:41 42 ...". In hex strings
these tokens are allowed; they are encoded for the address where they end up:
    {bl 0xADDR}    Thumb-2 BL to ADDR (4 bytes)
    {b.w 0xADDR}   Thumb-2 B.W to ADDR (4 bytes)
    {word 0xVAL}   32-bit little-endian value (4 bytes)

Two kinds of patch:
- replace (default): "old" and "new" have the same length, "old" must match
  the image exactly, and the bytes must lie inside the image.
- append ("append": true, no "old"): "new" is added behind the end of the
  original image, at its own fixed "address" (its slot, see mods/README.md).
  The address may lie behind the current end; the gap is filled with zeros
  (when a mod with a lower slot is not part of the build). Append patches are
  applied in address order, after all replace patches. The length field (header offset 8)
  grows, the payload is padded with zeros to round_up(length + 8, 32) bytes,
  which is the rule all original CM4/CM7 images follow. The new end must stay
  below the next 128 KB boundary after the original end (assumed flash sector
  of the STM32H7; the sector holding the original end can hold nothing else).

Safety rules:
- only main_CM4 and main_CM7 may be changed, never fx/ui_*
- replace: the old bytes must match exactly, otherwise abort; no shifting
- the original is only read; the output must not overwrite it or be inside an
  unpacked original folder

Afterwards the generated .mnf is read back and checked: XOR sum of every image,
info.json unchanged, only the patched bytes, the checksum byte and (after an
append) the length field differ inside the original range, the appended bytes
are exactly as specified, the padding is zero and the size follows the rule.
"""
import json
import re
import struct
import sys
import zipfile
from pathlib import Path

HEADER_SIZE = 64
ALLOWED = {"main_CM4": 0x08120000, "main_CM7": 0x08000000}
ROLES = ["main_CM4", "main_CM7", "fx", "ui_screen", "ui_matrix", "ui_ribbon", "ui_kbd"]
SECTOR = 0x20000  # 128 KB, assumed STM32H745/747/755/757 flash sector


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


def encode_branch(kind: str, src: int, dst: int) -> bytes:
    """Thumb-2 BL (T1) or B.W (T4) at address src to address dst."""
    if src & 1 or dst & 1:
        die(f"{kind} 0x{dst:08x} at 0x{src:08x}: addresses must be even")
    off = dst - (src + 4)
    if not -(1 << 24) <= off < (1 << 24):
        die(f"{kind} 0x{dst:08x} at 0x{src:08x}: out of range")
    s = (off >> 24) & 1
    i1, i2 = (off >> 23) & 1, (off >> 22) & 1
    j1, j2 = (~i1 ^ s) & 1, (~i2 ^ s) & 1
    hw1 = 0xF000 | (s << 10) | ((off >> 12) & 0x3FF)
    hw2 = (0xD000 if kind == "bl" else 0x9000) | (j1 << 13) | (j2 << 11) | ((off >> 1) & 0x7FF)
    enc = struct.pack("<HH", hw1, hw2)
    if decode_branch(enc, src) != (kind, dst):
        die(f"{kind} 0x{dst:08x} at 0x{src:08x}: encoding self-check failed")
    return enc


def decode_branch(enc: bytes, src: int):
    """Inverse of encode_branch; returns (kind, target) or None."""
    hw1, hw2 = struct.unpack("<HH", enc)
    if hw1 & 0xF800 != 0xF000:
        return None
    kind = {0xD000: "bl", 0x9000: "b.w"}.get(hw2 & 0xD000)
    if kind is None:
        return None
    s = (hw1 >> 10) & 1
    i1 = (~((hw2 >> 13) & 1) ^ s) & 1
    i2 = (~((hw2 >> 11) & 1) ^ s) & 1
    off = (s << 24) | (i1 << 23) | (i2 << 22) | ((hw1 & 0x3FF) << 12) | ((hw2 & 0x7FF) << 1)
    if s:
        off -= 1 << 25
    return kind, src + 4 + off


TOKEN = re.compile(r"\{\s*(bl|b\.w|word)\s+(0x[0-9a-fA-F]+)\s*\}")


def parse_bytes(v: str, addr: int) -> bytes:
    """addr = address of the first byte (needed for branch tokens)."""
    if not v.startswith("hex:"):
        return v.encode("ascii")
    out = bytearray()
    pos = 0
    text = v[4:]
    for m in TOKEN.finditer(text):
        out += bytes.fromhex(text[pos:m.start()])
        kind, val = m.group(1), int(m.group(2), 16)
        if kind == "word":
            out += struct.pack("<I", val)
        else:
            out += encode_branch(kind, addr + len(out), val)
        pos = m.end()
    rest = text[pos:]
    if "{" in rest or "}" in rest:
        die(f"unknown token in {v!r}")
    out += bytes.fromhex(rest)
    return bytes(out)


def xor_of(body: bytes) -> int:
    x = 0
    for b in body:
        x ^= b
    return x


def length_of(data) -> int:
    return struct.unpack_from("<I", data, 8)[0]


def payload_size(length: int) -> int:
    return (length + 8 + 31) // 32 * 32


def check_image(data: bytes, name: str) -> None:
    if data[0] != 0x80:
        die(f"{name}: byte 0 is not 0x80")
    if xor_of(data[HEADER_SIZE:]) != data[1]:
        die(f"{name}: XOR checksum does not match")
    if length_of(data) > len(data) - HEADER_SIZE:
        die(f"{name}: length field too large")


def main() -> None:
    if len(sys.argv) < 4:
        raise SystemExit(__doc__)
    src, patch_files, out = Path(sys.argv[1]), [Path(a) for a in sys.argv[2:-1]], Path(sys.argv[-1])
    if len({f.resolve() for f in patch_files}) != len(patch_files):
        die("the same patch file is given twice")
    src_r, out_r = src.resolve(), out.resolve()
    if out_r == src_r or (src.is_dir() and src_r in out_r.parents):
        die("output must not overwrite the original or be inside the original folder")
    if out.suffix != ".mnf":
        die("output must end in .mnf (MiniFreak V requires it)")

    info_raw, read, meta = open_package(src)
    info = json.loads(info_raw)
    all_patches = []  # (patch file, patch)
    for pf in patch_files:
        spec = json.loads(pf.read_text())
        if spec.get("base_version") != info["version_number"]:
            die(f"{pf}: patch is for {spec.get('base_version')}, package is {info['version_number']}")
        all_patches += [(pf, p) for p in spec["patches"]]

    images = sorted(info["images"], key=lambda i: i["image_num"])
    originals = {}
    for img in images:
        name = img["file_name"]
        originals[name] = read(name)
        check_image(originals[name], name)

    # Overlap check over all patches of all mods, before anything is changed
    ranges = []  # (role, start, end, label)
    for pf, p in all_patches:
        if p["image"] not in ALLOWED:
            die(f"{pf}: image {p['image']} must not be changed (only {', '.join(ALLOWED)})")
        addr = int(p["address"], 16)
        ranges.append((p["image"], addr, addr + len(parse_bytes(p["new"], addr)),
                       f"{pf.parent.name or pf.name} @ {p['address']}"))
    ranges.sort()
    for a, b in zip(ranges, ranges[1:]):
        if a[0] == b[0] and b[1] < a[2]:
            die(f"patches overlap: {a[3]} (to 0x{a[2]:08x}) and {b[3]}")

    # replace patches first, then append patches in address order
    order = [x for x in all_patches if not x[1].get("append")]
    order += sorted((x for x in all_patches if x[1].get("append")),
                    key=lambda x: (x[1]["image"], int(x[1]["address"], 16)))

    modified = {n: bytearray(d) for n, d in originals.items()}
    expected_diff = {n: set() for n in originals}
    appended = {n: bytearray() for n in originals}
    for pf, p in order:
        role = p["image"]
        name = next(i["file_name"] for i in images if role_of(i["file_name"]) == role)
        data = modified[name]
        base = ALLOWED[role]
        addr = int(p["address"], 16)
        length = length_of(data)
        new = parse_bytes(p["new"], addr)
        tag = pf.parent.name or pf.name

        if p.get("append"):
            if "old" in p:
                die(f"{p['address']}: an append patch has no 'old'")
            if addr < base + length:
                die(f"{p['address']}: append must start at or behind the image end 0x{base + length:08x}")
            if addr % 4 or len(new) % 4:
                die(f"{p['address']}: append address and length must be multiples of 4")
            orig_end = base + length_of(originals[name])
            limit = (orig_end + SECTOR - 1) // SECTOR * SECTOR
            if addr + len(new) > limit:
                die(f"{p['address']}: appended code would cross 0x{limit:08x}")
            gap = bytes(addr - (base + length))
            new_len = length + len(gap) + len(new)
            body = data[HEADER_SIZE:HEADER_SIZE + length] + gap + new
            body += bytes(payload_size(new_len) - len(body))
            data[HEADER_SIZE:] = body
            struct.pack_into("<I", data, 8, new_len)
            appended[name] += gap + new
            gap_note = f" after {len(gap)} zero bytes" if gap else ""
            print(f"  [{tag}] {role} @ {p['address']}: appended {len(new)} bytes{gap_note}, length "
                  f"0x{length:x} -> 0x{new_len:x}")
            continue

        old = parse_bytes(p["old"], addr)
        if len(old) != len(new):
            die(f"{p['address']}: old and new differ in length ({len(old)} / {len(new)})")
        off = addr - base
        if off < 0 or off + len(old) > length:
            die(f"{p['address']}: not inside image {role}")
        foff = HEADER_SIZE + off
        if bytes(data[foff:foff + len(old)]) != old:
            die(f"{p['address']}: old bytes do not match: {bytes(data[foff:foff+len(old)])!r}")
        data[foff:foff + len(new)] = new
        if off + len(new) > length_of(originals[name]):
            die(f"{p['address']}: replace patches inside appended code are not supported")
        expected_diff[name].update(foff + i for i in range(len(new)) if old[i] != new[i])
        print(f"  [{tag}] {role} @ {p['address']}: {old.hex(' ')} -> {new.hex(' ')}")

    for name, data in modified.items():
        if expected_diff[name] or appended[name]:
            if appended[name]:
                orig = originals[name]
                expected_diff[name].update(i for i in range(8, 12) if data[i] != orig[i])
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
        old_len, new_len = length_of(orig), length_of(new)
        if new_len != old_len + len(appended[name]):
            die(f"{name}: length field is 0x{new_len:x}, expected 0x{old_len + len(appended[name]):x}")
        if appended[name]:
            if len(new) != HEADER_SIZE + payload_size(new_len):
                die(f"{name}: payload size does not follow the padding rule")
            start = HEADER_SIZE + old_len
            if new[start:start + len(appended[name])] != bytes(appended[name]):
                die(f"{name}: appended bytes do not match")
            if any(new[HEADER_SIZE + new_len:]):
                die(f"{name}: padding is not zero")
            compare_to = HEADER_SIZE + old_len
        else:
            if len(new) != len(orig):
                die(f"{name}: length changed")
            compare_to = len(orig)
        diff = {i for i in range(compare_to) if orig[i] != new[i]}
        if diff != expected_diff[name]:
            die(f"{name}: unexpected differences at {sorted(diff ^ expected_diff[name])[:10]}")
        extra = f", {len(appended[name])} bytes appended" if appended[name] else ""
        print(f"  checked {role_of(name):10s} {len(diff):3d} bytes differ{extra}")
    print(f"OK: {out}")


if __name__ == "__main__":
    main()
