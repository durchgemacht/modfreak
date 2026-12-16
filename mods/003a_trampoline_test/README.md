# Mod 003a: trampoline test (preparation for mod 003)

> Independent research, not affiliated with or endorsed by Arturia. Arturia and MiniFreak are trademarks of Arturia; the firmware is © Arturia and is not included here. Flashing modified firmware is at your own risk and may void your warranty.

**Purpose:** a test with **no visible change**. Mod 003 (MIDI output channel via Shift + seq step) needs new code. There is no free space inside the CM4 image, so the new code is **appended** to the image. This test checks the technique with code that does nothing:

1. Is a CM4 image that is **longer** than the original accepted by the update path and the bootloader?
2. Does code **after the original image end** (`0x081b9ce0`) run?
3. Are the branch encodings of `build_mnf.py` correct on the device?

Background and analysis: `notes/cm4.md`, sections "Panel controls and the built-in combo engine", "Mod 003 design" and "Code cave search".

## Change
| Address | Old | New | Meaning |
|---|---|---|---|
| `0x081449c4` | `fe f7 4e ff` = `bl 0x08143864` | `75 f0 8c f9` = `bl 0x081b9ce0` | the panel control handler `0x0814499c` calls the appended code instead of the combo engine |
| `0x081b9ce0` (appended) | (end of image) | `89 f7 c0 bd` = `b.w 0x08143864` | appended code: jumps straight on to the combo engine |

Because `bl` sets the return address and the appended `b.w` does not change it, the combo engine returns directly to `0x081449c8`, exactly as before. Registers are not touched. The CM4 image grows by 4 bytes (length field `0x99ce0` → `0x99ce4`, payload padded to `0x99d00` bytes as in the original).

Assumption at the time: the hooked call runs on every panel control event. **This was wrong** (see the result below).

**File:** `minifreak_5_0_1_mod003a_trampoline.mnf` (SHA-256 `ea0df1a9…7d0e42`), built with:
```
python3 -I tools/build_mnf.py <official-5.0.1-package> mods/003a_trampoline_test/patch.json <output-folder>/minifreak_5_0_1_mod003a_trampoline.mnf
```

`<official-5.0.1-package>` is the official MiniFreak 5.0.1 firmware from Arturia (`.zip`/`.mnf`, or the unpacked folder). It is not included in this repository. Write the output to a folder outside the repository (`<output-folder>`), so firmware never ends up in it.

Checked (2026-12-16):
- Re-extracted with `extract_for_ghidra.py`: all 7 images are readable, reset vectors unchanged, CM4 image 629988 bytes (4 more than the original).
- Inside the original range of the CM4 exactly the 4 bytes at `0x081449c4` differ (`cmp` against the original image), plus header bytes (XOR `0x80` → `0xcb`, length field). The other 6 images are identical.
- The disassembly of the built image shows `bl 0x081b9ce0` at `0x081449c4` and `b.w 0x08143864` at `0x081b9ce0`.

## Risk
- **New:** the first image that is longer than the original. Mitigation: the official CM4 image grew from version to version (about 21 KB from 2.0.0 to 5.0.1, 8 bytes from 5.0.0 to 5.0.1, table in `notes/cm4.md`), so the update path handles different sizes; 4 more bytes are far inside that range. Possible outcomes if the bootloader limits the size: the update is refused (harmless), or it is aborted. Rescue: flash the original `.mnf` normally or via the button path (Shift + Octave down), both tested.
- If an encoding were wrong, the CM4 would most likely crash (hard fault) at the first panel event after start-up, i.e. the device would hang as soon as a control is touched (or already while starting). Same rescue paths. The ui_* images are **not** changed, so the bootloader key combination stays available.
- Sound, presets and storage are not touched by the change itself.

## Test procedure
1. Flash: MiniFreak V → "upload from file" → `minifreak_5_0_1_mod003a_trampoline.mnf`. Watch whether the update is accepted and completes.
2. After the restart: does the device start normally and show the usual display?
3. Use many controls, because every one of them passes through the hook:
   - turn knobs (e.g. Cutoff), turn the preset encoder, press buttons (Octave, Hold, Arp, Seq …);
   - Shift combos, e.g. Shift + Sound Edit (Utility menu), Shift + Seq/Arp (Dice);
   - seq step buttons alone and Shift + step (should still do nothing);
   - play a few notes, start/stop the sequencer.
4. Optional: check in the menu that the firmware version is still shown normally.
5. Back: flash the original `.mnf` (or keep the test firmware; it behaves like the original).

## Result (2026-12-16): **successful**
- Flashed on the device with MiniFreak V ("upload from file"). The update was accepted and completed; **a CM4 image longer than the original works.**
- The device starts and runs normally.
- Knobs, encoder, buttons, Shift combos, seq step buttons (alone and with Shift), notes and the sequencer all behave as before.
- Test steps 1–4 passed. This is the basis for mod 003.

**Correction (2026-12-16):** the hooked function `0x0814499c` later turned out **not to be on the hardware button path** (mod 003 v1 used the same hook and had no effect; details in `notes/cm4.md`, "Correction (2026-12-16)"). So this test only answers question 1: **a longer CM4 image is accepted and runs normally.** Questions 2 and 3 (appended code runs, branch encodings correct) were answered later by `mods/003b_path_diagnostic` and mod 003 v3, whose appended code demonstrably ran on the device.
