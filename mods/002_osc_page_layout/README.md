# Mod 002: Osc Page Layout (wider volume bar, even spacing on the osc page)

> Independent research, not affiliated with or endorsed by Arturia. Arturia and MiniFreak are trademarks of Arturia; the firmware is © Arturia and is not included here. Flashing modified firmware is at your own risk and may void your warranty.

**Purpose:** the vertical volume bar on the right of the oscillator page (param 10/20) is hard to read. Cause: it is only **3 pixels wide**. With a 1-pixel border on the left and right, only 1 pixel remains for the fill. First mod that changes **code** (not just text). Version 2 additionally spaces the three icons and the bar evenly (see "Change").

## Analysis (checked by disassembly, details in `notes/display.md`)
The function that draws the osc page (around `0x08172e00`–`0x08173140`) reads parameters 4/5/6 (icons) and 10 (volume) for osc 1. For the bar:
```
08172fc2  movs r2, #0x10      ; y = 16
08172fc4  movs r1, #0x7d      ; x = 125         <- patch v1: 0x7a (122), v2: 0x70 (112)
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

## Change (version 3, 2026-12-17: even spacing)
Version 1 only widened the bar. The page still looked uneven: the three glassware icons are drawn at left edges x = 17 / 56 / 95 (equal steps of 39), but the sprites have different widths, so the gaps were about 28 / 20 / 2 pixels. Version 2 moved the icons and the bar for outer margins of 10 and computed gaps of 16 / 15 / 16 pixels. On the device the two middle icons looked 1 pixel too far left, so version 3 moves them (and their placeholders) 1 pixel to the right. This also suggests the measured sprite widths are about 1 pixel off; the device look is what counts.

The icons are sprites in the ui_screen: the CM4 only sends "draw sprite id N with fill level V" at the current cursor, so only the cursor position can be changed, not the size (details in `notes/display.md`). The cursor is the left edge of the sprite. Sprite widths were measured from a device photo (test tube ≈ 11, bottle ≈ 19, flask ≈ 25 px, ±1 px).

| Address | Old | New | Meaning |
|---|---|---|---|
| `0x08172f48` | `11 21` (`movs r1,#17`) | `0a 21` (`movs r1,#10`) | test tube x |
| `0x08173102` | `38 21` (`movs r1,#56`) | `26 21` (`movs r1,#38`) | bottle x |
| `0x081730e8` | `5f 21` (`movs r1,#95`) | `48 21` (`movs r1,#72`) | flask x |
| `0x08172f74` | `36 21` (`movs r1,#54`) | `24 21` (`movs r1,#36`) | placeholder sprite instead of the bottle (keeps the original −2 offset) |
| `0x08172f9e` | `5d 21` (`movs r1,#93`) | `46 21` (`movs r1,#70`) | placeholder sprite instead of the flask (−2 offset) |
| `0x08172fc4` | `7d 21` (`movs r1,#125`) | `70 21` (`movs r1,#112`) | bar x (occupies 112–117) |
| `0x08172fdc` | `03 21` (`movs r1,#3`) | `06 21` (`movs r1,#6`) | bar width 3 → 6 pixels |

All are `movs r1,#imm` with the same length: no branch and no address shifted. Osc 1 and osc 2 share this code. The FX page draws the same sprites in its own function with its own coordinates and is **not** changed.

**Easiest way:** the [web patcher](https://durchgemacht.github.io/modfreak/) builds exactly this file (same SHA-256) in your browser.

**File:** `minifreak_5_0_1_mod002_spacing_v3.mnf` (SHA-256 `42c0c78f…13e0f5`), built with:
```
python3 -I tools/build_mnf.py <official-5.0.1-package> mods/002_osc_page_layout/patch.json <output-folder>/minifreak_5_0_1_mod002_spacing_v3.mnf
```

`<official-5.0.1-package>` is the official MiniFreak 5.0.1 firmware from Arturia (`.zip`/`.mnf`, or the unpacked folder). It is not included in this repository. Write the output to a folder outside the repository (`<output-folder>`), so firmware never ends up in it.
Checked (2026-12-17):
- Re-extracted with `extract_for_ghidra.py`: all 7 images are readable, reset vectors unchanged.
- In the CM4 exactly the 7 listed bytes differ, plus the XOR sum `0x80` → `0x93`. The other 6 images are identical.
- The disassembly of all 7 locations shows the new `movs r1` values; the `movs r2` (y) before them are unchanged.

### Version 2 (2026-12-17)
Same as version 3, but bottle/flask at x 37/71 and placeholders at 35/69. File `minifreak_5_0_1_mod002_spacing_v2.mnf` (SHA-256 `3795d5e9…a74457`). Flashed: works, middle icons 1 pixel too far left (by eye).

### Version 1 (2026-12-15)
Only the bar: x 125 → 122 and width 3 → 6 (`7a 21` / `06 21`), file `minifreak_5_0_1_mod002_widebar.mnf` (SHA-256 `535ef027…baec9`). Tested on the device, see "Result" below.

## Risk
- A pure display change. Sound, presets and storage are not affected.
- The sprite widths are measured from a photo (±1 px), so one gap may end up 1 pixel off on the device; that is cosmetic and fixable by changing one byte. (The version 1 question whether the bar touches the flask was answered on the device: it does not.)
- Sprites at new x positions are drawn by the unchanged ui_screen code, which already places these sprites at different x values (osc page vs. placeholder positions), so new positions should work.
- Worst case: the ui_screen cannot handle the value. Then the display shows garbage or hangs. Rescue: flash the original `.mnf` normally or via the button path (Shift + Octave down). The ui_* images themselves are **not** changed.

## Test procedure (version 3)
1. Flash: MiniFreak V → "upload from file" → `minifreak_5_0_1_mod002_spacing_v3.mnf`.
2. Osc page: do the three glasses and the bar look evenly spaced, with equal margins left and right? Does anything touch or get cut off at the edges?
3. Turn Wave/Timbre/Shape/Volume: do the fill levels still change correctly?
4. Choose an osc type where a parameter is unused (if the placeholder sprite appears): is it in the right place?
5. Osc 2 the same; FX page and other pages look as before.
6. Back: flash the original `.mnf`, or keep the mod if everything is fine.

## Test procedure (version 1)
1. Flash: MiniFreak V → "upload from file" → `minifreak_5_0_1_mod002_widebar.mnf`.
2. Set osc 1 to "Speech", turn Volume 1: is the bar wider? Is the fill level visible? Does it change evenly from 0 to 100?
3. The same for osc 2 (Volume 2) and for 2–3 other osc types (look at the icons: do they overlap?).
4. Briefly check that other pages look normal (filter, envelopes).
5. Back: flash the original `.mnf`, or keep the mod if everything is fine.

## Result version 3 (2026-12-17): **successful**
Flashed on the device: works, the spacing looks even. The placeholder sprites sit correctly, osc 2 looks the same as osc 1.

## Result version 2 (2026-12-17)
Flashed on the device: works. The user judged the two middle icons 1 pixel too far left → version 3.

## Result version 1 (2026-12-15): **successful**
- Flashed on the device. The device runs.
- The volume bar is **wider** and **does not touch the flask** (osc type "Speech").
- This confirms the first mod with a code change on the device. The analysis is also correct: the CM4 determines the position and width of the bar.
- **Osc 2 (Volume 2)** also works correctly. This confirms that both oscillators use the same drawing code.
- **Other osc types** also look good. According to the user's observation, all osc types use the same glassware graphics. This fits the code: the icon calls `0x0817a45c` get fixed IDs that do not depend on the type (not checked in detail).
- **Other display pages** look normal.
- **Mod fully tested.**
