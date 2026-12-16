# Mod 001: label test ("Mod Test 1")

> Independent research, not affiliated with or endorsed by Arturia. Arturia and MiniFreak are trademarks of Arturia; the firmware is © Arturia and is not included here. Flashing modified firmware is at your own risk and may void your warranty.

**Purpose:** find out whether the MiniFreak accepts a modified image. If it does, the way is open for mods.

**Change:** in the CM4 (5.0.1), the text "FW version" at `0x081b49b4` is replaced by "Mod Test 1". This is the label in the settings menu in front of the version number. Same length (10 characters), no code changed.

**File:** `minifreak_5_0_1_modtest1.mnf` (SHA-256 `6a825255…eeb7`), built with:
```
python3 -I tools/build_mnf.py <official-5.0.1-package> mods/001_label_test/patch.json <output-folder>/minifreak_5_0_1_modtest1.mnf
```

`<official-5.0.1-package>` is the official MiniFreak 5.0.1 firmware from Arturia (`.zip`/`.mnf`, or the unpacked folder). It is not included in this repository. Write the output to a folder outside the repository (`<output-folder>`), so firmware never ends up in it.
Checked (2026-12-12):
- In the CM4 exactly 9 text bytes differ, plus the checksum byte (`0x80` → `0x8a`).
- The other 6 images and info.json are byte-identical.
- `extract_for_ghidra.py` reads the package without errors.
- Second, independent check (2026-12-12, own script instead of build_mnf.py) against the tested original `.mnf`:
  - The whole `.mnf` file differs in exactly 18 bytes: 9 text bytes, 1 checksum byte and 4 bytes of zip CRC each in the local header and in the zip's central directory.
  - File names, order, sizes, dates and attributes of the zip entries are identical to the original.
  - All length fields are unchanged, the remaining header bytes are 0, and the XOR sum is correct for all 7 images.

## Test procedure
**Precondition met:** the button path (Shift + Octave down) was tested with the original firmware on 2026-12-12. After "Update Successful", wait about 1 minute for the reboot.

1. **Beforehand on the device (original firmware):** find the place where "FW version" is shown (according to the menu table probably in the settings under **Misc**) and note how to get there.
2. Flash: normal path (device running) or bootloader mode, both possible.
3. MiniFreak V → Firmware Update → "upload from file" → `minifreak_5_0_1_modtest1.mnf`.
4. Observe and note:
   - Do MiniFreak V or the device reject the file? With which message?
   - Does the device start normally? Do sound and controls work?
   - Does the menu show **"Mod Test 1"** instead of "FW version"?
5. **Back to the original:** afterwards flash the original `.mnf` again, normally or, if the device does not start properly, via Shift + Octave down.

## Possible outcomes
| Observation | Meaning |
|---|---|
| "Mod Test 1" visible, everything normal | No further check. Mods are possible |
| Update is rejected | There is another check (bootloader or MiniFreak V). Keep searching |
| Update completes, but the device does not start properly | Check at startup, or an error. Rescue via bootloader mode and the original `.mnf` |
| Update completes, but the text is unchanged | The image was not written, or the text comes from somewhere else |

## Result (2026-12-12): **successful**
- The update with the modified `.mnf` completed, and the device started normally.
- Afterwards MiniFreak V briefly showed "UPDATE REQUIRED" (5.0.1 / 5.0.1). After replugging USB it showed "up to date". Probably a display state of the app, details in `notes/recovery.md`.
- The menu item now reads **"Mod Test 1"** instead of "FW version". One level down (menu item selected) it still shows **"5.0.1.2787"**.
- **Conclusion:** a modified CM4 image with a correctly recomputed XOR sum is accepted by MiniFreak V and the bootloader. There is no signature or other check that detects this change. Whether the XOR sum itself is checked was not tested (deliberately, no reason to take that risk).
- The menu table is thereby confirmed on the device: label and displayed value are in the same entry.
