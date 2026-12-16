# Version diff 5.0.0 → 5.0.1

> Independent research, not affiliated with or endorsed by Arturia. Arturia and MiniFreak are trademarks of Arturia; the firmware is © Arturia and is not included here.

Compared: `5.0.0.2765` (build date 2026-09-10) and `5.0.1.2787` (2026-09-29), all 7 images, extracted with `tools/extract_for_ghidra.py`. Addresses are 5.0.1 unless marked otherwise.

## Summary

| Image | Size 5.0.0 → 5.0.1 | Real change |
|---|---|---|
| CM4 | 629976 → 629984 (+8) | **Preset format conversion** (`0x0815a498`), version message, version string, build date/time |
| CM7 | 527688 (same) | none: only the `__TIME__`/`__DATE__` strings (8 bytes) |
| fx | 122592 (same) | none: build number + build date/time |
| ui_screen, ui_matrix, ui_ribbon, ui_kbd | same | none: build number + build date/time |

So 5.0.1 is a bug-fix release that touches **only the conversion of presets from older formats** on the CM4. The audio engine (CM7), the FX core and the UI controllers are functionally identical.

## Build number in fx / UI images

Each of these images contains the build number with bit 14 set: 5.0.0 has `0x4ACD` = `0x4000 | 2765`, 5.0.1 has `0x4AE3` = `0x4000 | 2787`. In the UI images it is part of a literal (`… 0b cd 4a` → `… 0b e3 4a`); in fx it is built with `movs r3, #0xcd` → `#0xe3`. The other differing bytes are the compiler's `__TIME__` and `__DATE__` strings.

## How the CM4 was compared

- Code up to `0x0815a498` and from `0x0815c2c0` keeps its address. The changed function keeps its total size, too.
- Two small insertions shift everything behind them:
  - `+4` from `0x081a49ae` (5.0.0 address): a 2-byte longer instruction plus alignment, see "Version message" below.
  - `+4` more from `0x081a9450` (5.0.0): alignment padding before a function.
- Comparison method:
  - Disassemble both images.
  - Map every branch target and literal-pool pointer through these shifts.
  - Compare instruction by instruction.
- All 13,740 branches/calls outside the changed function map 1:1. All remaining byte differences are pointers into the shifted data area: string tables, vtables, menu tables.

## CM4: preset format conversion `0x0815a498`

Called from `0x08141e9e` and `0x0817167e`, right after a preset header check. It upgrades a preset object (size `0xd60` bytes, unchanged) from an older **format version** to the current one and returns 1, or 0 if the version is unsupported.

The object layout (from the code):
- `+0x02`: format version (byte); current = **23**.
- `+0x08`: name. On error, "Error" is written here.
- `+0x15`, `+0x23`: flags checked first.
- `+0x80`: synth parameters (`Preset::set(eSynthParams)`); `+0x240`: FX block.

Steps per format version (identical in both releases):

| From version | Step |
|---|---|
| 1–15 | parameter conversions, chained (each falls through to the next). E.g. v14 re-quantizes the int16 at `+0x276` to 19 steps; v15 sets synth param 207 (Filter FM, `+0x21e`) to 0 |
| 16–19 | unsupported → return 0 |
| ≤ 20 | insert 16 bytes at `+0x230` (synth parameters 216–223 added; the FX block moves from `+0x230` to `+0x240`) |
| ≤ 21 | `memmove(+0x268, +0x240, …)` |
| ≤ 22 | insert 0x28 zero bytes at `+0x2ea`, then `memmove(+0x240, +0x268, …)` and clear the last 0x28 bytes |
| 23 | nothing to do |

The conversions for versions 1–15 use **final-layout offsets**, for example the FX fields `+0x242/+0x254/+0x266` and `+0x24a/+0x25c/+0x26e`: 3 slots of 0x12 bytes from `+0x240`.

### What 5.0.1 changed

1. **Order.**
   - 5.0.0 ran the version 1–15 conversions first and the layout moves (v20–22) last. So for presets in format ≤ 15, the conversions wrote into the *old* layout, where the FX block still started at `+0x230`. The subsequent moves then shifted those values away from the intended fields.
   - 5.0.1 first does the layout moves (`ver ≤ 20`, `== 21`, `== 22`, jump table replaced by `cmp #0x14/#0x15/#0x16`). Only after that does it run the per-version conversions (second jump table at `0x0815a508`; versions 20–23 → return 1).
2. **Move lengths +8 bytes.**

   | | 5.0.0 | 5.0.1 |
   |---|---|---|
   | v21 move | `0xac8` | `0xad0` |
   | v22 first move | `0xa46` | `0xa4e` |
   | v22 second move | `0xaf0` | `0xaf8` |
   | v22 clear at | `+0xd30` | `+0xd38` |

   With the object size `0xd60`, 5.0.1's moves end exactly at the end of the object. 5.0.0's moves were 8 bytes short: when converting a preset in format ≤ 22, the **last 4 int16 values of the preset** were not carried along.
3. Small reshuffles without functional effect: the `+0x23` flag check moved to the start, and `strh` to `+0x22` is direct instead of via `+0x16+0xc`.

**Practical meaning:** 5.0.1 fixes importing presets saved with older firmware (formats before 23). Presets already in format 23 are not affected.

## CM4: version message `0x081a4990`

A vtable method (entry at `0x081b80b0`) builds a 6-byte message and passes it to the delegate at `this+4`:

`3A`, build low, build high, major, minor, patch

- 5.0.0: literal `0x050acd3a` + halfword `0x0000` → `3A CD 0A 05 00 00` (5.0.0, build 2765)
- 5.0.1: literal `0x050ae33a` + halfword `0x0100` → `3A E3 0A 05 00 01` (5.0.1, build 2787)

The `movs r2,#0` → `mov.w r2,#0x100` is 2 bytes longer and causes the first +4 shift. Who receives the message (UI controller, USB host) is still open.

## Open

- Diff other version pairs (4.x → 5.0.0) for real feature changes.
- Which values sit in the last 8 bytes of the preset (`+0xd58…+0xd5f`), i.e. which parameter group lost data in 5.0.0?
- The receiver of the version message.
