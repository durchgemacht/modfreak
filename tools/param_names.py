#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 durchgemacht
"""Write the list of MiniFreak synth parameters (number -> name -> flags)
as Markdown, read from the CM4 image of 5.0.1.

Usage:
    python3 -I param_names.py <0_main_CM4_@08120000.bin> <output.md>

Sources in the image (5.0.1, see notes/cm4.md):
- Name table: char* names[] at 0x081b25a0, index = parameter number - 1
  (checked: 1-10 = osc 1, 11-20 = osc 2, 86/202 = vibrato,
  209-223 = 3 x 5 matrix entries). The firmware checks number - 1 <= 0xDE,
  e.g. at 0x081724da. Parameter 0 has no name; the slot before the table is
  the last entry of the MNF_Edit name table.
- GetParamFlags at 0x0813c8cc: switch with jump table (tbb) at 0x0813c8d6.
"""
import struct
import sys
from pathlib import Path

BASE = 0x08120000
NAMES = 0x081b25a0          # index = param - 1
COUNT = 224                 # valid: param <= 0xDF
FLAGS_TBB = 0x0813c8d6      # tbb table of GetParamFlags (index = param - 1)
FLAGS_TABLE = 0x081ac120    # byte table that some cases read from


def cstr(d: bytes, addr: int) -> str:
    o = addr - BASE
    return d[o:d.index(b"\0", o)].decode("ascii", "replace")


def flag_of(d: bytes, param: int) -> str:
    if not 1 <= param <= 0xDF:
        return "–"
    target = FLAGS_TBB + 2 * d[FLAGS_TBB - BASE + param - 1]
    lo, hi = struct.unpack_from("<HH", d, target - BASE)
    if lo == 0xF04F:                       # mov.w r0, #imm
        return f"`{hi & 0xff:#04x}`"
    if (lo & 0xF800) == 0x4800 and (hi & 0xF800) == 0x7800:  # ldr r3,[pc] ; ldrb r0,[r3,#off]
        off = (hi >> 6) & 0x1F
        val = d[FLAGS_TABLE - BASE + off]
        return f"Tab+{off:#x} = `{val:#04x}`"
    return "?"


def main() -> None:
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    d = Path(sys.argv[1]).read_bytes()
    rows = ["| No. | Hex | Name | Flags (GetParamFlags) |", "|---|---|---|---|"]
    for p in range(COUNT):
        name = ""
        if p >= 1:
            ptr = struct.unpack_from("<I", d, NAMES - BASE + 4 * (p - 1))[0]
            name = cstr(d, ptr)
        name = name or "*(empty, unused)*"
        rows.append(f"| {p} | `{p:#04x}` | {name} | {flag_of(d, p)} |")
    head = ("# MiniFreak 5.0.1 – synth parameters (eSynthParams)\n\n"
            "> Independent research, not affiliated with or endorsed by Arturia. "
            "Arturia and MiniFreak are trademarks of Arturia; the firmware is © Arturia "
            "and is not included here. Flashing modified firmware is at your own risk "
            "and may void your warranty.\n\n"
            "Generated automatically by `tools/param_names.py` from the CM4 image.\n"
            "Names from the table at `0x081b25a0` (index = number - 1; number 0 has no name). Flags: `0x10` = value passed to the CM7 unchanged, "
            "`0x08` = value halved, other values not yet understood.\n"
            "In SRAM4, parameter *n* is at `0x3800000C + 2*n` (int16).\n\n")
    Path(sys.argv[2]).write_text(head + "\n".join(rows) + "\n")


if __name__ == "__main__":
    main()
