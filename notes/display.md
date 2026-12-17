# Display: who draws what? (as of 2026-12-15)

> Independent research, not affiliated with or endorsed by Arturia. Arturia and MiniFreak are trademarks of Arturia; the firmware is © Arturia and is not included here. Flashing modified firmware is at your own risk and may void your warranty.

Reason: mod request "make the display of Volume 1/2 (param 10/20) easier to read".

## Findings (checked in the image)
- **ui_screen** (`3_ui_screen_@08000000.bin`, STM32G0, 165 640 bytes):
  - Code up to about `0x0801c000`, no readable texts.
  - **`0x0801c000` to the end: graphics data** in OLED page format: 1 bit per pixel, 8 vertical pixels per byte (bit 0 = top), 128 bytes per row → **128 pixels wide**.
  - Contents: fonts (several sizes, some rotated), MiniFreak logo, icons, frog animation (single frames), faces, grids/axes. A rendering of this area was made locally for the analysis (not included, as it shows Arturia's graphics).
- **CM4** contains the texts ("Volume 1" `0x081b1e58`, "Volume 2" `0x081b1e94`) and builds the pages ("Couldn't create macro edit display" `0x081b72a0`).

## Conclusion (hypothesis, not yet proven)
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
| `0x1000026c` | several | `0x081a6edd` |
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
