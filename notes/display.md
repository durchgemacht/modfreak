# Display: who draws what? (started 2026-12-15, last update 2026-12-23)

> Independent research, not affiliated with or endorsed by Arturia. Arturia and MiniFreak are trademarks of Arturia; the firmware is © Arturia and is not included here. Flashing modified firmware is at your own risk and may void your warranty.

Reason: mod request "make the display of Volume 1/2 (param 10/20) easier to read".

## Findings (checked in the image)
- **ui_screen** (`3_ui_screen_@08000000.bin`, STM32G0, 165 640 bytes):
  - Code up to about `0x0801c000`, no readable texts.
  - **`0x0801c000` to the end: graphics data** in OLED page format: 1 bit per pixel, 8 vertical pixels per byte (bit 0 = top), 128 bytes per row → **128 pixels wide**.
  - Contents: fonts (several sizes, some rotated), MiniFreak logo, icons, frog animation (single frames), faces, grids/axes. A rendering of this area was made locally for the analysis (not included, as it shows Arturia's graphics).
- **CM4** contains the texts ("Volume 1" `0x081b1e58`, "Volume 2" `0x081b1e94`) and builds the pages ("Couldn't create macro edit display" `0x081b72a0`).

## Conclusion (first hypothesis; confirmed later, see "Drawing commands" and "Text styles" below)
- Fonts and bitmaps live in the ui_screen. Presumably the CM4 sends commands (text, value, widget type) and the ui_screen draws.
- Changing the **graphics themselves** would mean changing the ui_screen. That is forbidden by the project rules.
- Possible CM4 route: if the CM4 chooses a widget type per parameter, Volume could be switched to another existing type (e.g. number or bar). → Next: find the CM4 → ui_screen communication (see the correction below regarding UART8).

## Peripheral literals (rough count)
- ui_screen: DMA1 12, USART1 4, SPI1 2, USART2/3 2 each
- CM4: DMA1 21, **UART8 12**, DMA2 8, USART1 5

## Oscillator page, volume bar (2026-12-15)
- Photos from the device: osc type "Speech" shows three glassware icons (test tube, bottle, Erlenmeyer flask) whose fill level shows the values. **At the far right** there is a narrow vertical bar for **Volume 1** (param 10). Below it the text "Volume 1  51.4".
- The glassware icons are sprites in the ui_screen bitmap area (empty and filled, about `0x08020d00`–`0x08021100`). The sprites have **different widths**, so in the 128 px grid some of them appear shifted.
- I did **not** find a separate sprite for the volume bar. Hypothesis: the ui_screen draws it as a rectangle in code.
- The ui_screen code has 362 pointers into the graphics area (sprite tables, not evaluated yet).
- Correction to the above: the "UART8" hits in the CM4 are not UART addresses but the floating-point number `0x40007fff`. Real UART base addresses in the CM4: USART1 (`0x40011000`), USART2 (`0x40004400`), USART3 (`0x40004800`), init code around `0x08123360`/`0x081234f4`/`0x08123678`.

## Open question for the mod
Does the CM4 decide the position/size of the bar (then a CM4 mod is possible), or does it only send the value and the ui_screen does the layout (then only a ui_screen patch would work)? → Find the CM4 → ui_screen protocol.

## CM4 → UI chips: transport (2026-12-15, checked by disassembly)
### UART driver
- Configuration table `0x081b80c4`, `0x18` bytes each: {USART, DMA RX, DMA TX, RX stream, TX stream, IRQ}
  - Index 0: USART1 (`0x40011000`), DMA1 stream 2/1
  - Index 1: USART2 (`0x40004400`), stream 3/4
  - Index 2: USART3 (`0x40004800`), stream 5/0
- Class with vtable `0x081b811c`, constructor `0x081a5278(obj, index, rxbuf, txbuf)`. Buffers of `0x200` bytes each, fill level at `+0x200`.
  - `0x081a5224` = send 1 byte
  - `0x081a54cc` = `write(obj, buf, len)`
  - `0x081a535c` = RX fill level
  - `0x081a53ac` = read
- Objects, created at `0x081456fa…0x0814571a`:
  - USART1 → `0x10007d50`
  - USART2 → `0x100085a4`
  - USART3 → `0x1000a630`
- `0x081a4478`: handshake/echo test over USART3 (send 3 bytes, compare 3 bytes back).
- Which USART belongs to which UI chip is **still open**.

### Packet format (same for all senders)
- **8 bytes:** `AA p0 p1 p2 p3 p4 p5 cs`, with `cs = (0xAA + p0 + … + p5) & 0xFF`.
- The payload (6 bytes) sits in a queue: 129 entries of 6 bytes each from `obj+0xc`, read/write index at `+4`/`+8`. A flush sends them via the pointer `+0x314` or `+0x318`.
- Flush functions with a `write` call: `0x081353a0`, `0x081354a4`, `0x081355a8`(?), `0x081356a0`, `0x081370b4`, `0x08137604`, `0x081388d8`, `0x0813ad..`, `0x0813e8..`. All use the constant `0x0fe03f81` (division by 129).
- `p0` is apparently a **command byte**. Example `0x081370b4`: `{0x9F, (x&0xF)<<4|1, x>>4, 0, 0, 0}`.

### Conclusion
- With 6 payload bytes per packet the CM4 sends compact commands, not pixels. **Superseded (see below):** the CM4 determines the layout (position, size) via drawing and widget commands. The ui_screen only renders.
- Whether there is a command that sets the shape/size of the bar is **not yet resolved**. That would require finding the command sent when turning Volume.

## Drawing commands CM4 → ui_screen (2026-12-15, checked by disassembly)
The trail via the `SetSynthParam` listeners does not lead to the display:
- `0x08160a90` handles params 79–85 and 204.
- `0x0819c8ec` handles param 32.
- `0x0815c800` remembers values per osc type and calls `SetSynthParam` again via the synth object `0x1000a648` (vtable `0x081ace38`, +8 = `SetSynthParam`).

### Display object
- Wrappers in the CM4: `0x08179f58`… `0x0817a520` call methods of a display object. Its pointer is stored in `0x10012404`, set via the factory `0x081a3aa4` → function pointer `0x10000440` → `0x081a6dc8`. That returns `*(0x10012814)`, a sub-object `+0x778` of a large object with **vtable `0x081b86b0`**.
- The display object sends packets via `this+0x1c` (link, vtable[0] = send 6-byte message) whose **first payload byte is `0xAF`**:
  - vtable+0x14 (`0x081a8318`), wrapper `0x08179f58(x,y)`: `AF 00 x(16) y(12)|op0<<12` = **moveTo**
  - vtable+0x1c (`0x081a834c`), wrapper `0x08179f74`: op 1 = **lineTo** (hypothesis)
  - vtable+0x4c (`0x081a8388`), wrapper `0x08179fdc`: op 5, relative
  - vtable+0x20 (`0x081a8540`): op 2, preceded by `AF 1C C0 1F` and a data packet
- The coordinates fit a display of **128 × 64** pixels (envelope page: y up to 0x2f, x up to 0x7d).

### Widget commands via function pointers
The pointers `0x10000258`–`0x10000270` are in .data. Initially they point to empty stubs (`0x08179f39`…); at runtime `0x081a75e6`ff sets them to the real functions:
| Pointer | Wrapper | Real function |
|---|---|---|
| `0x10000258` | `0x0817a4c8` | `0x081a6f25` |
| `0x1000025c` | `0x0817a47c` | `0x081a6f15` |
| `0x10000260` | `0x0817a45c` (icon/sprite? `(id, value)`) | `0x081a6f01` |
| `0x10000264` | `0x0817a418` (**bar**) | `0x081a6e61` → `0x081a6d44` |
| `0x10000268` | ? | `0x081a6ead` |
| `0x1000026c` | several (**text with a style**, see "Text styles") | `0x081a6edd` → `0x081a6c04` |
| `0x10000270` | `0x0817a218` (text) | `0x081a6f25`? (not checked) |

**Bar** `0x0817a418(this, width, height, value 0..127, vertical?, 0)` → `0x081a6d44` sends a data packet (width, height, value) and then `AF CC (2|flag<<2) …`. All calls:
| Call | Width × height | 4th arg | Page |
|---|---|---|---|
| `0x08172fe0` | **3 × 32** | 1 | **Osc page, Volume** (cursor 125,16) |
| `0x08174a6a` | 16 × 32 | 1 | ? (cursor x=5) |
| `0x08175e48` | 107 × 10 | 0 | ? |
| `0x08176f30`, `0x08176fa4` | 48 × 8 | 0 | ? (cursor 40,23) |

### Osc page (function around `0x08172e00`)
- Osc 1: r8=4, r9=5, r10=6 (Wave/Timbre/Shape), s16=10 (Volume 1). Osc 2 branches off at `0x08173212`.
- It fetches values via `[this+0x668]->vtable[0xc](param)`, scaled to 0..63 (`sbfx #9`).
- Icons (corrected 2026-12-17): `0x0817a45c(id, value*2)` after a cursor move. The icon command (`0x081a6bbc`) only carries sprite id 0–5 and a fill value 0–127, so the **shape and size of the glassware are fixed in the ui_screen**; the CM4 only sets position and value.
  | Icon | Cursor set at | Cursor | Sprite id | Value |
  |---|---|---|---|---|
  | Test tube (Wave) | `0x08172f46`/`0x08172f48` | (17,18) | 2 | param 4 ×2 |
  | Bottle (Timbre) | `0x08173100`/`0x08173102` | (56,18) | 3 | param 5 ×2 |
  | Flask (Shape) | `0x081730e6`/`0x081730e8` | (95,18) | 4 | param 6 ×2 |
  | Placeholder instead of bottle | `0x08172f72`/`0x08172f74` | (54,22) | 5 | 0 |
  | Placeholder instead of flask | `0x08172f9c`/`0x08172f9e` | (93,22) | 5 | 0 |
  The placeholder branch depends on stack flags `[sp+0xc]`/`[sp+0x10]` (probably "parameter unused for this osc type"; with mod 002 v3 the placeholders were seen on the device at the shifted positions and sit correctly). Osc 2 sets `r11 = 2` at `0x08173212` and runs the same code, so the coordinates apply to both oscillators.
- Measured from a device photo (original firmware, 2026-12-17): the cursor is the **left edge** of the sprite (the left edges in the photo match the cursor spacing 39/39 and the bar at x=125). Approximate sprite widths (±1 px, glow in the photo): test tube ≈ 11, bottle ≈ 19, flask ≈ 25 px. Resulting gaps in the original: ≈ 28 / 20 / 5 px (with mod 002: ≈ 28 / 20 / 2 px), i.e. visibly uneven.
- **Volume bar:** cursor (125,16), `bar(3, 32, vol*2+1, 1, 0)`. → **Mod 002** v1 makes it 6 pixels wide at x=122; v2 (2026-12-17) also moves icons/bar to x = 10 / 37 / 71 / 112 (placeholders 35 / 69) for margins 10 and computed gaps 16/15/16; on the device the middle icons looked 1 px too far left, so v3 uses 10 / 38 / 72 / 112 (placeholders 36 / 70). The photo-based sprite widths are therefore only accurate to about 1 px.

### FX page (function `0x081737a0`, checked 2026-12-17)
- Reads its values from a different param-group interface (`[this+0x66c]`, osc page uses `+0x668`). Per FX slot (`this+0x6b2` = selected slot/type range) it loads a type index and 3 value indices: slot A 0 / 2,3,4; slot B 9 / 11,12,13; slot C 0x12 / 20,21,22 (= Time / Intensity / Amount, matches the user's observation; the index-to-name mapping of this group is not verified).
- Draws the **same three glassware sprites** (ids 2/3/4) with the **same coordinates as the osc page, but its own instructions**:
  | Icon | Cursor x set at (`movs r1`) | Cursor |
  |---|---|---|
  | Test tube | `0x081738fe`, `0x08173ab0` | (17,18) |
  | Bottle | `0x08173918`, `0x08173b82`, `0x08173baa` | (56,18) |
  | Flask | `0x08173934` | (95,18) |
  y = 18 is set by `movs r2,#0x12` right before each. No placeholder sprite and no bar call in this function.
- Consequence: moving the osc page icons does **not** move the FX page icons; both must be patched separately.

## Text pop-up (2026-12-23, checked by disassembly, used on the device by mod 003 v8/v9)
The small box with one or two lines of text ("\ncopied", "Clipboard is empty", "Paraphony On\nOsc 2 not available", "Preset saved", "Pasted %d steps") is one shared function:
- **`0x0817dfe4(screens, text, variant)`**, 41 call sites. `screens` = `*(0x10011084 + 0xc)` (the callers load `0x10011084` through the pointer `0x081ad830`). `variant` 0 = 3000 ms (`0xbb8`), otherwise 1000 ms (`0x3e8`) with another priority value (0 instead of 2).
- It opens a screen with the draw function `0x08173ec4` through `0x0816746c(screens, draw fn, 0, ms, priority)`, clears its 64-byte text buffer (`screen + 0x14`) and copies up to 62 characters into it (`0x081ab4ae`, strncpy). So the caller's text may be on the stack. `\n` starts a second line.
- **Pop-up already open:** `0x0816746c` recognises the same draw function, sets the time again (`0x081a3b80`), marks the screen for redrawing (`0x081a3b44`) and returns 1, so the new text replaces the old one.
- **Another screen in front:** `0x0814035c` can refuse the pop-up, depending on the priority and age of that screen. The function then returns without showing anything.
- **Numbers:** the callers use sprintf `0x0812c7b0(buffer, format, ...)`, e.g. "Pasted %d steps" at `0x081895ca`.
- Used by mod 003 since v8 (shows the new MIDI channel).

**Recipe for own mods** (as in `mods/003_midi_channel_shortcut/wrapper.s`):
1. reserve a buffer on the stack; at most 62 characters are copied,
2. `sprintf(buffer, format, value)` with `0x0812c7b0`,
3. `0x0817dfe4(*(0x10011084 + 0xc), buffer, 0)`.

Keep the widest line constant (value on its own line, title with one space on each side), otherwise edges of a wider previous box can stay visible.

### Size of the pop-up box (2026-12-23, ui_screen read only, not changed)
- The CM4 sends only the text (command `AF`, op `0x0C`, text style 2). The two extra size bytes of that command are 0 and **style 2 ignores them** (handler `0x08012f4e` in the ui_screen). So the CM4 cannot set the box size directly.
- The ui_screen measures the text (`0x080058fc`: width = **widest line**, height = number of lines x font height) and draws the box centred with a margin (`0x0800f120`): box = text width + width of "A" by text height + height of "A". It clears only the area of the new box.
- **Consequence:** a narrower pop-up that replaces a wider one leaves the left and right edges of the old box visible. Seen on the device with mod 003 v8 (channel 10, then channel 1). Computed with the proportional font at `0x0801e770` (font height 15, "1" is 3 px wide, most digits 7, "4" and "7" 8, space 4): "Midi CH 1" = 56 px, "Midi CH 10" = 63 px, "Midi CH 14" = 64 px.
- **Every line is centred on its own** (text widget `0x0800ed30`, horizontal alignment 1), so no leading spaces are needed to centre a short second line.
- **How the stock firmware pads the box:** the "Seq Transpose" pop-up uses the same call `0x0817dfe4` (from `0x08169ffc`), but its first line has one space on each side: `" Seq Transpose \n"` + `"+3 semi-tones"`. The title is built from inline constants at `0x0816a198`-`0x0816a1a0`, which is why a string search does not find it. One space = 4 px, so the gap between title and box edge is about 7 px per side instead of 3.
- **Constant width from the CM4 side:** put the number on a second line and pad the first line the same way: `" Midi CH \n%d"`. The first line is always the widest, so the box is 57 px for all 16 channels (49 px without the spaces), with constant height. Confirmed on the device with mod 003 v9 (2026-12-23): constant width, no old edges, number centred.
- **Remaining limit:** if a wider stock pop-up is replaced while it is still visible, its edges can stay for the same reason. This follows from the code, it was not seen on the device. Avoiding it would need a change in the ui_screen.

## Text styles and command decoding (2026-12-23, checked by disassembly)
- **CM4 side:** the text wrappers pass a style index 0-7, which table `0x081b8674` maps to the ui_screen's style number:

  | CM4 index | Wrapper | ui_screen style | Handler (ui_screen) |
  |---|---|---|---|
  | 0 | `0x0817a268` | 3 | `0x08012fb8` |
  | 1 | `0x0817a2ac` | 4 | `0x08012fe2` |
  | 2 | `0x0817a234` | 0 | `0x08012dc6` |
  | 3 | `0x0817a2f0` | 5 | `0x08013092` |
  | 4 | `0x0817a334` | 6 | `0x08013100` |
  | 5 | `0x0817a494` | 10 | `0x08013142` |
  | 6 | `0x0817a378` (**pop-up**) | 2 | `0x08012f4e` |
  | 7 | `0x0817a4e4` | 13 | `0x08012d9e` |

  Index 3/4 draw a name and its value as two separate texts at fixed positions (e.g. in the function that ends at `0x08179a1a`).
- **ui_screen side:** the drawing routine `0x0800ac3c` selects by the high nibble of the first byte (table `0x0801f8e0`; `0xAF` → `0x0800ad4c`). For `AF`, the low 2 bits of the second byte choose a group; group 0 uses bits 2-5 as index into table `0x0801f98c` (12 entries). Example pop-up: second byte `0x0C` → index 3 → `0x0800b130` → `0x08012d44(style, a, b)` → style table `0x0801fd40` (14 entries).

## Fonts in the ui_screen (2026-12-23)
- Two fonts are stored in the old **Windows bitmap font format (.FNT, version 2)**: version `0x0200`, file size at `+2`, height at `+0x58`, first/last character at `+0x5f`/`+0x60`, character table from `+0x76` with 4 bytes each (u16 width, u16 offset of the bitmap from the start of the font).

  | Address | Height | Width | Characters |
  |---|---|---|---|
  | `0x0801cf08` | 16 px | fixed, 9 px | 32-255 |
  | `0x0801e770` | 15 px | proportional, up to 15 px | 32-255 |
- Both are assigned at `0x08009e7e` when the display object is set up; the proportional one is the default text font. So text widths can be computed on the computer before building a mod. (The search only looked for .FNT headers; other glyph graphics may exist in another form.)
