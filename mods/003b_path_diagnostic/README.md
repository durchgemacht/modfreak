# Mod 003b: diagnostic, which press path do the panel buttons use?

> Independent research, not affiliated with or endorsed by Arturia. Arturia and MiniFreak are trademarks of Arturia; the firmware is © Arturia and is not included here. Flashing modified firmware is at your own risk and may void your warranty.

**Purpose:** a temporary test build for mod 003. Mod 003 v1 and v2 hooked call sites that the panel buttons do not use (details in `notes/cm4.md`, "Correction (2026-12-16)"). The button press function `0x081434b4` has four candidate callers besides the keyboard path. This build redirects all four. When a **seq step button** is pressed (without Shift), the output channel is set to a marker that tells which caller was used.

| Channel after a step press | Call site | Path |
|---|---|---|
| 2 | `0x08145402` | UI vtable slot 1 `0x081453d8` (stores the value at `ui + 0x60c`) |
| 3 | `0x08145280` | combo object event function `0x08145278` (`{id, state}`, nothing at `ui + 0x60c`) |
| 4 | `0x08145294` | combo object event function `0x0814528c` |
| 5 | `0x081a7e58` | analog button callback `0x081a7e24` (expected: never for steps) |
| unchanged | – | none of the four (another path) |

Other buttons, knobs and keys are not affected. After each marker the original press function runs unchanged.

## Change
- 4 × `bl 0x081434b4` → `bl` to the four entries at `0x081b9ce0`, `0x081b9ce8`, `0x081b9cf0`, `0x081b9cf8`.
- 60 bytes appended at `0x081b9ce0` (source: [`diag.s`](diag.s)); CM4 length `0x99ce0` → `0x99d1c`.

**File:** `minifreak_5_0_1_mod003b_diag.mnf` (SHA-256 `3dc01cd0…aa0f81`), built with:
```
python3 -I tools/build_mnf.py <official-5.0.1-package> mods/003b_path_diagnostic/patch.json <output-folder>/minifreak_5_0_1_mod003b_diag.mnf
```

Note (2026-12-22): the padding rule in `build_mnf.py` was corrected later (see `notes/firmware_format.md`). This is the only build it affects: rebuilt today, the CM4 image has 4 instead of 36 zero bytes at the end and the file has a different SHA-256. The flashed file had 36, and the device accepted it.

Checked (2026-12-16): the disassembly of the built image shows the four `bl` to the four entries and the appended code as in `diag.s`; marker values `0xc00`/`0x1400`/`0x1c00`/`0x2400` decode to channels 2/3/4/5; only the 16 hook bytes and the header differ in the original range; the other 6 images are identical.

## Risk
Same technique as mods 003a/003 (appended code, already flashed three times). New: the hooks sit in paths that are really used, so the wrapper code now runs on every button press (it only compares the id for buttons other than the steps). If it crashed, rescue as always: flash the original normally or via Shift + Octave down.

## Test procedure
1. Before: set Utility > MIDI > Output Channel to **1**.
2. Flash `minifreak_5_0_1_mod003b_diag.mnf`, wait for the restart.
3. Press **step 1** once (seq/arp off). Check Output Channel in the menu (or play a note: MIDI monitor `91`/`92`/`93`/`94` = channel 2/3/4/5).
4. Note the channel, then check that other buttons, knobs and keys work as usual.
5. Optional: set channel 1 again, press step 16, check again.
6. Afterwards flash the original or the next build.

## Result (2026-12-16)
Flashed: the device plays normally. Output Channel was 1; after a step press it was **2** (every step press sets 2, so only one change is visible, as expected for this build). → **The panel buttons use UI vtable slot 1 `0x081453d8`, press call at `0x08145402`.** Mod 003 v3 hooks this call.
