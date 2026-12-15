#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 durchgemacht
"""Find references to an address in a raw Thumb-2 image (Cortex-M4/M7).

Finds:
  - BL / B.W (32-bit branch) whose target equals one of the addresses
  - 32-bit literals (aligned words) equal to the address or address|1

Usage:
    python3 -I xrefs.py <image.bin> <base> <addr> [<addr> ...]
Example:
    python3 -I xrefs.py extracted/5_0_1/0_main_CM4_@08120000.bin 0x08120000 0x0813c9fc
"""
import struct
import sys


def bl_target(hw1: int, hw2: int, pc: int):
    """Decode a 32-bit Thumb BL/B.W at pc. Returns (kind, target) or None."""
    if (hw1 & 0xF800) != 0xF000:
        return None
    op = hw2 & 0xD000
    if op == 0xD000:
        kind = "bl"
    elif op == 0x9000:
        kind = "b.w"
    else:
        return None
    s = (hw1 >> 10) & 1
    imm10 = hw1 & 0x3FF
    j1 = (hw2 >> 13) & 1
    j2 = (hw2 >> 11) & 1
    imm11 = hw2 & 0x7FF
    i1 = 1 - (j1 ^ s)
    i2 = 1 - (j2 ^ s)
    off = (s << 24) | (i1 << 23) | (i2 << 22) | (imm10 << 12) | (imm11 << 1)
    if s:
        off -= 1 << 25
    return kind, pc + 4 + off


def main():
    if len(sys.argv) < 4:
        print(__doc__)
        sys.exit(1)
    data = open(sys.argv[1], "rb").read()
    base = int(sys.argv[2], 0)
    targets = {int(a, 0) & ~1 for a in sys.argv[3:]}
    for i in range(0, len(data) - 3, 2):
        hw1, hw2 = struct.unpack_from("<HH", data, i)
        r = bl_target(hw1, hw2, base + i)
        if r and r[1] in targets:
            print(f"{base + i:08x}  {r[0]:4s} -> {r[1]:08x}")
    for i in range(0, len(data) - 3, 4):
        v = struct.unpack_from("<I", data, i)[0]
        if (v & ~1) in targets:
            print(f"{base + i:08x}  lit  =  {v:08x}")


if __name__ == "__main__":
    main()
