# Update package and file format (MiniFreak)

> Independent research, not affiliated with or endorsed by Arturia. Arturia and MiniFreak are trademarks of Arturia; the firmware is © Arturia and is not included here. Flashing modified firmware is at your own risk and may void your warranty.

As of 2026-12-22. Checked against all 56 MiniFreak images (8 versions × 7 images).

## Available packages
Official packages as downloaded from Arturia. They are **not included** in this repository.

| Package | Version / build | Date | Form |
|---|---|---|---|
| `MiniFreak_Firmware_Update_1_1_0_1080.mnf` | 1.1.0.1080 | 2022-11-21 | `.mnf`, same structure |
| `minifreak__2_0_0_1478.mnf` | 2.0.0.1478 | 2023-12-07 | `.mnf` = **ZIP archive (uncompressed)** with info.json + 7 .bin |
| `minifreak__2_0_0_1634/` | 2.0.0.1634 | 2024-04-19 | unpacked |
| `minifreak__3_0_0_1959_0/` | 3.0.0.1959 | 2024-12-09 | unpacked |
| `minifreak__4_0_0/` | 4.0.0.2177 | 2025-04-30 | unpacked |
| `minifreak__4_0_1/` | 4.0.1.2229 | 2025-06-18 | unpacked |
| `minifreak__5_0_0/` | 5.0.0.2765 | 2026-09-10 | unpacked |
| `minifreak__5_0_1/` | 5.0.1.2787 | 2026-09-29 | unpacked |
| `keystep_mk2__1_0_4/` | KeyStep mk2 1.0.4.920 | 2026-02-25 | different device, different header format (see below) |

## info.json
Contents: method `dfu`, USB VID `0x1C75` (Arturia), PID `0x0602`. The 7 images are always in the same order:

| # | Image | Initial SP | Reset vector (5.0.1) | Load address | Chip / role |
|---|---|---|---|---|---|
| 0 | main_CM4 | `0x10020000` | `0x08123771` (unchanged since 2.0.0) | **`0x08120000`** | Cortex-M4 core of the dual-core STM32H7: controls, presets, parameters |
| 1 | main_CM7 | `0x20020000` | `0x08007f51` | `0x08000000` | Cortex-M7 core: audio engine |
| 2 | fx | `0x24080000` | `0x08001905` | `0x08000000` | Effects processor (STM32H7, single-core) |
| 3 | ui_screen | `0x20009000` | `0x080016f5` | `0x08000000` | Display controller (STM32G0) |
| 4 | ui_matrix | `0x20009000` | `0x08000e31` | `0x08000000` | Matrix/buttons (STM32G0) |
| 5 | ui_ribbon | `0x20009000` | `0x08000ec9` | `0x08000000` | Touch strips (STM32G0) |
| 6 | ui_kbd | `0x20009000` | `0x08000c85` | `0x08000000` | Keyboard (STM32G0) |

Evidence:
- **Load addresses:** pointer analysis on string starts. For the CM4 there are 1691 hits at `0x08120000`; the next best address has only 628. In addition, the CM4 `SystemInit` itself writes `0x08120000` into the VTOR register.
- **Chip families:**
  - STM32H7: RCC is at `0x58024400`. CM4/CM7 also use HSEM `0x58026400`.
  - STM32G0: IOPORT is at `0x50000000`, RCC at `0x40021000`.
  - The exact model is open. ui_screen is larger than 128 KB.
- The roles of the UI chips are derived from the file names.
- The range **`0x08100000–0x0811FFFF`** is **not in the update package**. Candidate for the Arturia bootloader, see `recovery.md`.

## 64-byte header of each .bin
- Byte 0 is always `0x80`.
- **Byte 1 = XOR of all bytes from offset 64 on.** This holds for all 56 images.
- Offset 8 holds the length of the actual firmware (uint32, little endian).
- All other header bytes are 0.

## Padding
- For CM4 and CM7 the firmware is followed by 1–32 zero bytes, so the payload is a multiple of 32 bytes (256-bit flash word of the H7): payload size = `(length // 32 + 1) * 32`. If the length is already a multiple of 32, a full 32 bytes are added.
- This holds for all 16 CM4/CM7 images (1.1.0–5.0.1). An earlier version of this note said `round_up(length + 8, 32)`; the 1.1.0 CM4 disproves that (length `0x8227c`, only 4 zero bytes). Reported in issue #1.
- fx and UI have no padding.

## No encryption
- A normal Cortex-M vector table starts at offset 64.
- Between 4.0.0 → 4.0.1 and 5.0.0 → 5.0.1, images of equal size differ in only **9–10 bytes**:
  - the checksum
  - the `__TIME__` and `__DATE__` strings
  - 1 byte holding the low byte of the build number (2177 = `0x881` → `0x81`)
- So fx and UI were not changed in content, only rebuilt.

## Miscellaneous
- Readable strings in the fx image, among others "Scheduler full", "Segmentation fault", "build version : ".
- The CM7 contains hardly any text. The CM4 contains almost all UI texts (see `cm4.md`). ui_* and fx contain no synth terms.

## Open
- The last 4 bytes of the fx/UI images look like RAM addresses (fx: `0x200189f0`). Their meaning is unclear.
- ~~Whether the bootloader checks more than the XOR sum~~ → **Resolved 2026-12-12:** A modified CM4 image with a recomputed XOR sum is accepted and runs (`mods/001_label_test`). So there is no signature. Untested: whether a *wrong* XOR sum would be rejected.
- **Firmware self-check: none found** (2026-12-12). All 7 images were searched for the CRC peripheral (`0x58024C00`), HASH/CRYP, CRC polynomials and tables. Only the littlefs CRC in the CM4 (file system) was found. In the CM7, `FLASH` (`0x52002000`) appears only in the clock/latency configuration. The practical test (see above) confirms that the bootloader does not object to the change either.

## KeyStep mk2 (noted only)
- `ks2_embedded__…_image_552.bin` is 435292 bytes. It is a single image for two PIDs (`0x228`, `0x229`).
- The header is structured differently: byte 0 is `0x10`, offset 8 is 0, and other fields are used.
- The vector table is also at offset 64 (SP `0x20024000`, reset `0x08021f11`).
