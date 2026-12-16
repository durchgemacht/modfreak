# Mod 002: wider volume bar on the osc page

> Independent research, not affiliated with or endorsed by Arturia. Arturia and MiniFreak are trademarks of Arturia; the firmware is © Arturia and is not included here. Flashing modified firmware is at your own risk and may void your warranty.

**Purpose:** the vertical volume bar on the right of the oscillator page (param 10/20) is hard to read. Cause: it is only **3 pixels wide**. With a 1-pixel border on the left and right, only 1 pixel remains for the fill. First mod that changes **code** (not just text).

## Analysis (checked by disassembly, details in `notes/display.md`)
The function that draws the osc page (around `0x08172e00`–`0x08173140`) reads parameters 4/5/6 (icons) and 10 (volume) for osc 1. For the bar:
```
08172fc2  movs r2, #0x10      ; y = 16
08172fc4  movs r1, #0x7d      ; x = 125         <- patch: 0x7a (122)
08172fc8  bl   0x08179f58     ; set cursor (moveTo)
08172fcc  lsls r3, r6, #1     ; value = volume*2+1 (1..127)
          ...
08172fd0  movs r2, #1         ; 4th argument: 1 = vertical (hypothesis)
08172fda  movs r2, #0x20      ; height = 32
08172fdc  movs r1, #0x3       ; width = 3       <- patch: 6
08172fe0  bl   0x0817a418     ; bar(width, height, value, vertical, 0)
```
`0x0817a418` reaches `0x081a6e60` → `0x081a6d44` via the function pointer `0x10000264`. That function sends the values to the ui_screen as the widget command `AF CC …`. **The ui_screen draws the bar; the CM4 determines its position and size.**

The same function is called elsewhere with other sizes: 16×32 vertical, 107×10 and 48×8 horizontal. So the ui_screen already handles other widths. That suggests 6 pixels will work.

## Change
| Address | Old | New | Meaning |
|---|---|---|---|
| `0x08172fc4` | `7d 21` (`movs r1,#125`) | `7a 21` (`movs r1,#122`) | x position 3 pixels to the left |
| `0x08172fdc` | `03 21` (`movs r1,#3`) | `06 21` (`movs r1,#6`) | width 3 → 6 pixels |

The bar still ends at column 127 as before (122…127). Same instruction length, no branch and no address shifted.

**File:** `minifreak_5_0_1_mod002_widebar.mnf` (SHA-256 `535ef027…baec9`), built with:
```
python3 -I tools/build_mnf.py <official-5.0.1-package> mods/002_wide_volume_bar/patch.json <output-folder>/minifreak_5_0_1_mod002_widebar.mnf
```

`<official-5.0.1-package>` is the official MiniFreak 5.0.1 firmware from Arturia (`.zip`/`.mnf`, or the unpacked folder). It is not included in this repository. Write the output to a folder outside the repository (`<output-folder>`), so firmware never ends up in it.
Checked (2026-12-15):
- Re-extracted with `extract_for_ghidra.py`: all 7 images are readable, reset vectors unchanged.
- In the CM4 exactly 2 bytes differ (`0x52fc4`, `0x52fdc`), plus the XOR sum `0x80` → `0x82`. The other 6 images are identical.
- The disassembly of the patched location shows `movs r1,#0x7a` and `movs r1,#0x6`.

## Risk
- A pure display change. Sound, presets and storage are not affected.
- **Open:** how wide the third icon is. From the photos, the flask for "Speech" ends at about x≈119–122. So the bar might touch the icon by up to 1–2 pixels. That would only be cosmetic. Other oscillator types have other icons; look at those during the test too.
- Worst case: the ui_screen cannot handle the value. Then the display shows garbage or hangs. Rescue: flash the original `.mnf` normally or via the button path (Shift + Octave down). The ui_* images themselves are **not** changed.

## Test procedure
1. Flash: MiniFreak V → "upload from file" → `minifreak_5_0_1_mod002_widebar.mnf`.
2. Set osc 1 to "Speech", turn Volume 1: is the bar wider? Is the fill level visible? Does it change evenly from 0 to 100?
3. The same for osc 2 (Volume 2) and for 2–3 other osc types (look at the icons: do they overlap?).
4. Briefly check that other pages look normal (filter, envelopes).
5. Back: flash the original `.mnf`, or keep the mod if everything is fine.

## Result (2026-12-15): **successful**
- Flashed on the device. The device runs.
- The volume bar is **wider** and **does not touch the flask** (osc type "Speech").
- This confirms the first mod with a code change on the device. The analysis is also correct: the CM4 determines the position and width of the bar.
- **Osc 2 (Volume 2)** also works correctly. This confirms that both oscillators use the same drawing code.
- **Other osc types** also look good. According to the user's observation, all osc types use the same glassware graphics. This fits the code: the icon calls `0x0817a45c` get fixed IDs that do not depend on the type (not checked in detail).
- **Other display pages** look normal.
- **Mod fully tested.**
