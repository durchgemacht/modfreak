# Ghidra project: status and lessons learned

> Independent research, not affiliated with or endorsed by Arturia. Arturia and MiniFreak are trademarks of Arturia; the firmware is © Arturia and is not included here. Flashing modified firmware is at your own risk and may void your warranty.

Project: a local Ghidra project `MiniFreak_5_0_1` (Ghidra 12.2 via Homebrew, not included in this repository). Setup instructions are in `ghidra/README.md`.

## Imported and set up
| Program | Base | Memory map | Analysis |
|---|---|---|---|
| `1_main_CM7_@08000000.bin` | `0x08000000` | complete, ITCM as byte-mapped `ITCM_CODE` (`0x0`, `0x7030`, source `0x08000298`) + `ITCM` from `0x7030` | yes |
| `0_main_CM4_@08120000.bin` | `0x08120000` | complete (SRAM_D2_alias instead of ITCM/DTCM) | yes |

Not imported yet: fx, ui_*.

## Assigned names
- **CM7:** `Reset_Handler`, `SystemInit`, `main`, `MPU_Cache_Clock_Config`, `MX_GPIO_Init`, `MX_DMA_Init`, `MX_MDMA_Init`, `App_Init`, `App_Loop`, `DMA2_Stream0_IRQHandler` (signature `void (void)`), `pDMA2_Stream0`, `pSharedSRAM4`, `pVoicesBegin`, `pVoicesBegin2`, `pVoicesEnd`, `DMA2_Stream0`, `g_SharedSRAM4`, `g_Voices`. In the audio IRQ the local variables are also named `shared` and `voices`.
- **CM4:** `Reset_Handler`, `SystemInit`, `main`, `Preset_set_Synth`, `Preset_get_Synth`, `Preset_set_FX`, `Log_WriteStr`, `Log_WriteInt`, `SetSynthParam`, `GetParamFlags`

## Naming convention
- `p…` = pointer constant in the literal pool
- no prefix = the target itself (e.g. peripheral register)
- `g_…` = global variable in RAM
- `_` is used instead of `::` (`Preset_set_Synth`)

## Lessons learned / pitfalls
- **Memory:** start Ghidra with `GHIDRA_MAXMEM=8G ghidraRun` (about half the RAM). The default (¼ RAM) was not enough: the decompiler ran into an `OutOfMemoryError` on the CM7 audio IRQ, after which Ghidra hung completely.
- **Saving:** `Cmd+S` after every step. Ghidra also takes a recovery snapshot every 5 minutes, which is offered on opening after a crash.
- **`F` after `D`:** for large functions it takes a few seconds until the FUNCTION box appears.
- **Virtual methods** (C++) are often not recognized as functions by auto-analysis. You recognize them by `LAB_…+1` with `XREF[0,n]`. Then press `F` by hand.
- **The decompiler can miscalculate**, e.g. for the ITCM copy loop. When in doubt, look at the listing or the literal pool, or cross-check with `tools/disasm.py`. FPv5 instructions (CM7) are a known case, see `ghidra/README.md`.
- Several open programs run in separate CodeBrowser windows. Close windows you don't need; that saves memory.
- In the language dialog the filter sometimes doesn't work. The correct row is **ARM · Cortex · 32 · little · default**.
