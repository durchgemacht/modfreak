#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 durchgemacht
"""Disassemble part of a raw firmware image with the llvm-objdump from Apple's
Command Line Tools. That tool cannot read raw binaries, so the image is first
wrapped in a minimal ELF file in a temporary folder.

Usage:
    python3 -I disasm.py <image.bin> <base> <start> <end> [cpu]
    cpu: thumbv7em (default, Cortex-M4/M7) or thumbv6m (Cortex-M0+)
Example:
    python3 -I disasm.py extracted/5_0_1/1_main_CM7_@08000000.bin 0x08000000 0x08007dec 0x08007e08
"""
import re
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

OBJDUMP = "/Library/Developer/CommandLineTools/usr/bin/llvm-objdump"


def make_elf(code: bytes, base: int) -> bytes:
    shstr = b"\0.text\0.shstrtab\0"
    ehsize, shentsize = 52, 40
    code_off = ehsize
    shstr_off = code_off + len(code)
    sh_off = (shstr_off + len(shstr) + 3) & ~3
    ident = b"\x7fELF" + bytes([1, 1, 1]) + bytes(9)
    # e_type=EXEC, e_machine=ARM(40), version 1, entry, phoff=0, shoff, flags=EABI5
    eh = ident + struct.pack("<HHIIIIIHHHHHH", 2, 40, 1, base | 1, 0, sh_off,
                             0x05000000, ehsize, 0, 0, shentsize, 3, 2)
    null = bytes(shentsize)
    text = struct.pack("<IIIIIIIIII", 1, 1, 0x6, base, code_off, len(code), 0, 0, 4, 0)
    strtab = struct.pack("<IIIIIIIIII", 7, 3, 0, 0, shstr_off, len(shstr), 0, 0, 1, 0)
    body = eh + code + shstr
    body += bytes(sh_off - len(body))
    return body + null + text + strtab


def main() -> None:
    if len(sys.argv) not in (5, 6):
        raise SystemExit(__doc__)
    image = Path(sys.argv[1]).read_bytes()
    base, start, end = (int(x, 0) for x in sys.argv[2:5])
    cpu = sys.argv[5] if len(sys.argv) == 6 else "thumbv7em"
    # The H7 cores have an FPU (FPv4 on the M4, FPv5 on the M7); without this
    # option vpush, vmaxnm, vsel ... show up as <unknown> or cdp2
    fpu = ["--mattr=+fp-armv8d16"] if cpu.startswith("thumbv7em") else []
    with tempfile.TemporaryDirectory() as tmp:
        elf = Path(tmp) / "image.elf"
        elf.write_bytes(make_elf(image, base))
        out = subprocess.run(
            [OBJDUMP, "-d", f"--triple={cpu}-none-eabi", *fpu,
             f"--start-address={start:#x}", f"--stop-address={end:#x}", str(elf)],
            capture_output=True, text=True)
    lines = out.stdout.splitlines()
    print("\n".join(l for l in lines if re.match(r"\s*[0-9a-f]+(:| <)", l)) or out.stdout + out.stderr)


if __name__ == "__main__":
    main()
