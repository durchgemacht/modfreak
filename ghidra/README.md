# Loading MiniFreak images into Ghidra

> Independent research, not affiliated with or endorsed by Arturia. Arturia and MiniFreak are trademarks of Arturia; the firmware is © Arturia and is not included here. Flashing modified firmware is at your own risk and may void your warranty.

Ghidra needs the firmware images **without** the 64-byte Arturia header and without padding.
Produce them yourself with `tools/extract_for_ghidra.py` from the official firmware package (not included in this repository). The script also checks the XOR checksum, the length field and the reset vector.
The file name contains the load address, e.g. `1_main_CM7_@08000000.bin` → base address `0x08000000`.
**Careful with the CM4** (`0_main_CM4_@08120000.bin`): it is at the top of the list but has a different address: `0x08120000`.

| File | Base address | Length in the import dialog |
|---|---|---|
| `0_main_CM4_@08120000.bin` | `0x08120000` | `0x99ce0` |
| `1_main_CM7_@08000000.bin` | `0x08000000` | `0x80d48` |
| `2_fx_@08000000.bin` | `0x08000000` | `0x1dee0` |
| `3_ui_screen_@08000000.bin` | `0x08000000` | `0x28708` |
| `4_ui_matrix_@08000000.bin` | `0x08000000` | `0x10b0c` |
| `5_ui_ribbon_@08000000.bin` | `0x08000000` | `0x10750` |
| `6_ui_kbd_@08000000.bin` | `0x08000000` | `0xa130` |

The "Length" value in the options dialog tells you which file you are importing.

Extract the images like this (example 5.0.1; other versions work the same way):

```bash
python3 -I tools/extract_for_ghidra.py <official-5.0.1-package> extracted/5_0_1
```

The source can be the official `.zip`/`.mnf` or the unpacked package folder.

## 1. Install Ghidra
- Installed via Homebrew: `brew install ghidra`. It is a formula, not a cask. Version 12.2 brings openjdk@25 itself.
- Start with **`GHIDRA_MAXMEM=8G ghidraRun`**. Adjust the value to the Mac's RAM, about half of it.
  - Reason: the default is only ¼ of the RAM. While decompiling the huge `DMA2_Stream0_IRQHandler` (CM7, about 5300 lines), Ghidra ran into an `OutOfMemoryError: Java heap space` on 2026-12-11 and then hung completely.
  - Permanently: add `export GHIDRA_MAXMEM=8G` to `~/.zshrc`.
- Save with `Cmd+S` after every larger step. Ghidra also takes a recovery snapshot every 5 minutes.

## 2. Create the project and import an image
1. `File → New Project → Non-Shared Project`
   - Project Directory: a folder of your choice
   - Project Name: `MiniFreak_5_0_1`

   Ghidra creates `MiniFreak_5_0_1.gpr` and the folder `MiniFreak_5_0_1.rep` there. Both belong together. Delete or rename the project only from within Ghidra, not in the Finder.
2. `File → Import File…` and choose e.g. `1_main_CM7_@08000000.bin`.
3. Set in the import dialog:
   - **Format:** `Raw Binary`
   - **Language:** `ARM:LE:32:Cortex:default` (search field: "Cortex"). That is ARM, little endian, Thumb instructions only.
   - **Options… → Base Address:** the address from the file name, e.g. `0x08000000`
4. Confirm the import. **Answer "No" at first** when asked about auto-analysis: create the memory blocks first (step 3), then analyze. Otherwise Ghidra finds many references into nowhere.

## 3. Create memory blocks
`Window → Memory Map`, then create new blocks with the green **+**:
- Type **Uninitialized**
- Peripheral blocks additionally with **Volatile** checked

### Images 0 + 1: main_CM4 / main_CM7 (dual-core STM32H7)
| Name | Start | Size | Note |
|---|---|---|---|
| ITCM | `0x00000000` | `0x10000` | CM7 only. Better split it, see the note below the table |
| DTCM | `0x20000000` | `0x20000` | CM7 only, the CM7 stack ends at `0x20020000` |
| SRAM_D2_alias | `0x10000000` | `0x48000` | CM4 only, the CM4 stack ends at `0x10020000` |
| AXI_SRAM | `0x24000000` | `0x80000` | |
| SRAM_D2 | `0x30000000` | `0x48000` | |
| SRAM4 | `0x38000000` | `0x10000` | |
| BKPSRAM | `0x38800000` | `0x1000` | |
| PERIPH | `0x40000000` | `0x20000000` | Volatile |
| CORTEX_SYS | `0xE0000000` | `0x100000` | Volatile (NVIC, SysTick, SCB) |

**ITCM on the CM7 (5.0.1):** the `Reset_Handler` copies `0x7030` bytes from `0x08000298` to `0x00000000`. So that Ghidra sees this code at its runtime address, create the ITCM like this:
- `ITCM_CODE`: start `0x00000000`, length `0x7030`, **block type `Byte Mapped`**, source address `0x08000298`, R + X.
- `ITCM`: start `0x00007030`, length `0x8fd0`, Uninitialized, R + W + X.

### Image 2: fx (STM32H7, single-core)
As above, without the CM4 row. The stack ends at `0x24080000`, i.e. at the end of the AXI SRAM.

### Images 3–6: ui_* (STM32G0, Cortex-M0+)
| Name | Start | Size | Note |
|---|---|---|---|
| SRAM | `0x20000000` | `0x9000` | stack ends at `0x20009000` |
| PERIPH | `0x40000000` | `0x30000` | Volatile |
| IOPORT | `0x50000000` | `0x2000` | Volatile (GPIO) |
| CORTEX_SYS | `0xE0000000` | `0x100000` | Volatile |

## 4. Set the entry point and analyze
1. Jump to the base address with `G` (Go To). The vector table is there.
2. The second 32-bit word is the **reset vector**, e.g. `0x08007f51` for the CM7. Because the lowest bit only means "Thumb", the code starts one address lower: `0x08007f50`.
3. Jump there with `G` and press **`D`** (Disassemble). **`F`** creates a function there; with `L` you can rename it, e.g. to `Reset_Handler`.
4. Now start `Analysis → Auto Analyze…` with the default options. For CM4/CM7 this takes a few minutes.

## 5. First orientation
- **Search strings:** `Search → For Strings…`, e.g. for "build version". Double-click a hit, then see under `XREF` in the window on the right which function uses the string.
- **Decompiler:** `Window → Decompiler` shows C-like code for the current function.
- **Optional: name peripheral registers.** With the "SVD-Loader" script (GitHub, for Ghidra) and ST's SVD file for the chip, addresses like `0x58024400` are labelled automatically as `RCC`. Which exact H7 or G0 is fitted is not known yet (see notes).

## Notes and open points
- **FPv5 instructions are missing on the CM7 and fx.** The language `ARM:LE:32:Cortex` (Ghidra 12.2) does not include Ghidra's ARMv8 instruction file, which defines `VMAXNM`, `VMINNM`, `VRINT…` and `VSEL…`. They are decoded as `cdp2`, so the decompiler output for such code (min/max/clamp, float selection) is not reliable. The CM7 image of 5.0.1 contains about 500 of them. Cross-check DSP code with `tools/disasm.py`, which decodes them. (Pointed out in issue #1; checked in the language files, not in the Ghidra UI.)
- **The CM4 starts at `0x08120000`, not at the start of flash bank 2 (`0x08100000`).** This is proven by pointer analysis: 1691 hits on string starts; the next best address had 628. What is in `0x08100000–0x0811FFFF` (bootloader? data?) is unknown. It is not in the update package.
- **Chip families**, proven by peripheral addresses in the code:
  - **CM4/CM7/fx: STM32H7.** RCC is at `0x58024400`. CM4/CM7 also use HSEM (`0x58026400`), the synchronization between the cores. That points to a dual-core H7 (H745/H747/H755/H757).
  - **ui_*: STM32G0.** GPIO is at `0x50000000`, RCC at `0x40021000`.
  - The exact model is open. At 166 KB, ui_screen is larger than 128 KB, so not all G0 variants are possible.
- The memory block sizes above are the default values of the respective chip family. That is enough for the analysis. If they differ, Ghidra simply finds accesses outside the blocks, which you then see and can adjust.
