# MiniFreak firmware research

Reverse-engineering notes, tools and small mods for the firmware of the **Arturia MiniFreak** synthesizer (firmware 5.0.1).

> **Independent research. Not affiliated with, endorsed by or supported by Arturia.**
>
> **Trademarks:** Arturia, MiniFreak, MiniFreak V and MicroFreak are trademarks of Arturia. They are used here only to describe what this research is about.
>
> **Copyright:** the MiniFreak firmware and its graphics are © Arturia. This repository contains **no Arturia firmware**: only my own notes, tools and patch descriptions. To use the tools you need the official firmware package from Arturia.
>
> **Flashing modified firmware is at your own risk and may void your warranty.** It can leave the device unusable. Two recovery paths worked on my unit (see [notes/recovery.md](notes/recovery.md)), but there is no guarantee they work for you.

**Just want the mods?** Use the web patcher: **[durchgemacht.github.io/modfreak](https://durchgemacht.github.io/modfreak/)**. You drop in the official firmware, it is patched locally in your browser (nothing is uploaded), and you get a `.mnf` that is byte-identical to the build tested on the device. Then load it with MiniFreak V. The page's source is in [docs/](docs/).

## What is known so far
- **Update package:** a `.mnf` file is an uncompressed ZIP with `info.json` and 7 images. Every image has a 64-byte header; byte 1 is an XOR over the payload. No encryption, **no signature**: a modified image with a recomputed XOR sum is accepted. → [notes/firmware_format.md](notes/firmware_format.md)
- **Own messages on the display:** the firmware's text pop-up can be called from mod code (one or two lines, 3 s), without touching the display chip's firmware. Mod 003 uses it. → [notes/display.md](notes/display.md) ("Text pop-up")
- **Longer images work:** new code can be appended behind the end of the CM4 image (length field and padding updated) and is executed; the device accepts the longer image. This is how mod 003 adds its own code without moving anything. → [mods/003a_trampoline_test/README.md](mods/003a_trampoline_test/README.md), [notes/cm4.md](notes/cm4.md) ("Code cave search")
- **Hardware:** dual-core STM32H7. The **Cortex-M4** is the "brain" (controls, presets, parameters, display layout), the **Cortex-M7** runs the audio engine with 6 voices. Plus an FX processor (STM32H7) and four STM32G0 controllers (display, panel, touch strips, keyboard).
- **CM4 → CM7:** each of the 224 synth parameters is written into shared memory (SRAM4), where the audio engine reads it; most values arrive there halved. 120 parameters have names in the firmware; 0, 87–186 (probably the modulation matrix) and three others have none. → [notes/cm4.md](notes/cm4.md), [notes/cm7.md](notes/cm7.md), [notes/synth_params_5_0_1.md](notes/synth_params_5_0_1.md)
- **MIDI CC output:** a table in the CM4 maps parameters to CC numbers. It matches the CC chart in the user manual, plus one undocumented entry: Filter FM (a MiniFreak 49 control) sends CC 79. With Local Control off the knobs always send CCs, even when "Knob Send CC" is off (checked on the device). → [notes/cm4.md](notes/cm4.md)
- **Link to MiniFreak V:** parameter changes go through a queue to the computer software as Protocol Buffers messages (nanopb); changes coming back from the software are applied the same way and not echoed. The USB transport is not confirmed yet. → [notes/cm4.md](notes/cm4.md)
- **Panel buttons and settings:** button presses and releases go through two UI methods in the CM4 (hookable for mods); global settings (MIDI channels, Local Control, …) live in RAM and are saved to the file system as one block only when confirmed (e.g. the menu's encoder press). The MIDI router follows the manual's Local Control / MIDI Seq/Synth table exactly. → [notes/cm4.md](notes/cm4.md)
- **Hidden Debug menu:** the stock firmware has a menu that is not reachable from Utility. Hold **Select** (oscillator section), then tap **Type** (filter section). Its entry **Click To Load** set to Off loads presets while you turn the Preset encoder, without a click. **Careful:** do not confirm "Format FileSystem" (probably erases the stored presets) or "Calib" (analog calibration) in the same menu, and back up your presets first. → [notes/cm4.md](notes/cm4.md) (found by [syl8o](https://github.com/syl8o), [PR #2](https://github.com/durchgemacht/modfreak/pull/2))
- **Display:** the CM4 sends compact drawing and widget commands over UART; the display controller only renders them. Position and size of elements are therefore decided in the CM4, which makes display mods possible without touching the display controller. → [notes/display.md](notes/display.md)
- **Firmware versions:**
  - **4.0.1 → 5.0.0:** 8 more synth parameters (216 → 224: Filter FM, Pan, 15 matrix "MxCtrl" values). Also new: "Stereo"/"Stereo Distrib" in FX, matrix user destinations in Ctrl, and preset format 15 → 23. The 5.0.x firmware serves both the MiniFreak 37 and the MiniFreak 49.
  - **5.0.0 → 5.0.1:** only the CM4 changed functionally. The fix is in converting presets from older formats; CM7, FX and the UI controllers differ only in build number and date.

  → [notes/version_diff.md](notes/version_diff.md)

## Mods
Mods are distributed as **patch files** (`patch.json`), never as modified firmware. You build the `.mnf` yourself from the official package: in the browser with the [web patcher](https://durchgemacht.github.io/modfreak/) (mods 002 and 003, alone or combined), or with `tools/build_mnf.py` (see below).

| Mod | What it does | Status |
|---|---|---|
| [001_label_test](mods/001_label_test/README.md) | Renames the menu label "FW version" to "Mod Test 1". Proof that modified firmware is accepted. | tested on the device |
| [002_osc_page_layout](mods/002_osc_page_layout/README.md) | Makes the volume bar on the oscillator page 6 instead of 3 pixels wide, so it is easier to read; version 2 also spaces the three icons and the bar evenly. | tested on the device (v3) |
| [003_midi_channel_shortcut](mods/003_midi_channel_shortcut/README.md) | **Shift + seq step 1–16** sets the MIDI output channel 1–16, shows it in a short pop-up and saves it (survives a power cycle). The normal step action of that touch is skipped. | tested on the device |
| [003a_trampoline_test](mods/003a_trampoline_test/README.md) | Test only: appends code to the CM4 image (longer image), no visible change. | tested on the device |
| [003b_path_diagnostic](mods/003b_path_diagnostic/README.md) | Test only: found the code path of the panel buttons (a step press sets a marker channel). | tested on the device |

All mods are for firmware **5.0.1.2787** and only change the CM4 image. Mods can be **combined** into one package; slots for appended code and the tested combinations are listed in [mods/README.md](mods/README.md).

## Tools
Python 3, standard library only.

| Tool | Purpose |
|---|---|
| [tools/build_mnf.py](tools/build_mnf.py) | Builds a modified `.mnf` from the official package and one or more `patch.json` (combined mods; overlapping patches are refused). Only CM4/CM7 may be patched; it checks the old bytes, recomputes the XOR sum and verifies the result. It can also append code at the end of an image (length field and padding are updated) and encodes `{bl …}` / `{b.w …}` / `{word …}` tokens for their final address. |
| [tools/build_site_data.py](tools/build_site_data.py) | Bundles `mods/builds.json` and the mods' `patch.json` into `docs/mods.json` for the web patcher (`--check` only compares). |
| [tools/check_web_patcher.js](tools/check_web_patcher.js) | Node script: builds every tested combination with the web patcher (`docs/patcher.js`) and compares the SHA-256 with `mods/builds.json` and with `build_mnf.py` outputs. |
| [tools/extract_for_ghidra.py](tools/extract_for_ghidra.py) | Strips the headers so the images can be loaded into Ghidra; checks XOR, length and reset vector. |
| [tools/disasm.py](tools/disasm.py) | Disassembles part of an image. Uses `llvm-objdump` from Apple's Command Line Tools (macOS). |
| [tools/xrefs.py](tools/xrefs.py) | Finds calls (BL/B.W) and 32-bit literals referring to an address. |
| [tools/param_names.py](tools/param_names.py) | Generates the synth parameter list from the CM4 image. |

Setting up Ghidra for these images: [ghidra/README.md](ghidra/README.md).

## Building and flashing a mod
The easiest way for mods 002 and 003 is the [web patcher](https://durchgemacht.github.io/modfreak/). To build on the command line:

1. Download the official MiniFreak **5.0.1** firmware from Arturia.
2. Build the modified package, e.g. for mod 002:
   ```bash
   python3 -I tools/build_mnf.py <official-5.0.1-package> mods/002_osc_page_layout/patch.json <output-folder>/minifreak_5_0_1_mod002.mnf
   ```
   Several mods: list several `patch.json` files before the output (see [mods/README.md](mods/README.md)).
   The source can be the official `.zip`/`.mnf` or the unpacked folder. The output must end in `.mnf`; write it to a folder outside the repository.
3. Back up your presets.
4. Flash with **MiniFreak V** → Firmware Update → "Upload from file". After "Update Successful", wait for the reboot (about 1 minute) and do not switch the device off.
5. To go back, flash the official firmware the same way. If the device no longer starts normally, use the bootloader: hold **Shift + Octave down** while switching on, then flash the official `.mnf` (details in [notes/recovery.md](notes/recovery.md)).

## Safety rules for new mods
- Only patch the **CM4/CM7** images, **never the ui_\* images**: the bootloader key combination probably depends on them.
- Don't shift existing code or data: change bytes in place, or **append** new code behind the end of the image (`"append": true` in `patch.json`, tested with mods 003a/003) at the mod's own slot (see [mods/README.md](mods/README.md)) and reach it with a redirected `bl`/`b.w`.
- Check every claim about the code in the disassembly before patching.

## Open questions
- Parameters 87–186 have no names (hypothesis: modulation matrix 7 × 13).
- How the firmware tells a MiniFreak 37 from a MiniFreak 49.
- Where the bootloader lives (candidate `0x08100000–0x0811FFFF`) and whether it checks the XOR sum.
- Which USART is connected to which UI controller.

Contributions and notes from others working on the MiniFreak or MicroFreak are welcome.

## License
- Everything except `mods/` and `docs/fonts/`: **GPL-3.0-or-later**, see [LICENSE](LICENSE).
- `mods/`: **MIT**, see [mods/LICENSE](mods/LICENSE). Patch payloads end up inside Arturia's proprietary firmware, so they use a permissive license to avoid any GPL conflict. Third-party code in payloads must be MIT/BSD-compatible.
- `docs/fonts/`: the [Inter](https://rsms.me/inter/) typeface 4.1 by The Inter Project Authors, unchanged, **SIL Open Font License 1.1**, see [docs/fonts/LICENSE.txt](docs/fonts/LICENSE.txt).

Copyright (C) 2026 durchgemacht

## Credits
Analysis, tools and documentation were developed together with **Claude** (Anthropic) as co-author.

Arturia, MiniFreak, MiniFreak V and MicroFreak are trademarks of Arturia; the firmware is © Arturia. This project is not affiliated with or endorsed by Arturia. Flashing modified firmware is at your own risk and may void your warranty.
