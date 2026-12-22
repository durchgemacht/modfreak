# Version diffs

> Independent research, not affiliated with or endorsed by Arturia. Arturia and MiniFreak are trademarks of Arturia; the firmware is © Arturia and is not included here. Flashing modified firmware is at your own risk and may void your warranty.

Contents: [4.0.1 → 5.0.0](#version-diff-401--500) (feature release), [5.0.0 → 5.0.1](#version-diff-500--501) (bug fix).

All images were extracted with `tools/extract_for_ghidra.py`.

## Version diff 4.0.1 → 5.0.0

Compared: `4.0.1.2229` (build date 2025-06-18) and `5.0.0.2765` (2026-09-10). Addresses are 5.0.0 unless marked otherwise. These two versions are much further apart than 5.0.0/5.0.1, so code moves everywhere. This diff therefore starts from tables and strings, not from a full instruction comparison.

### Summary

| Image | Size 4.0.1 → 5.0.0 | Change |
|---|---|---|
| CM4 | 620152 → 629976 (+9.8 KB) | 8 more synth parameters (216 → 224); new names for 207–223; new FX and Ctrl parameters; preset format 15 → 23; more robust file transfer |
| CM7 | 524096 → 527688 (+3.5 KB) | parameter block from the CM4 grows to 224 values; DSP changes not analyzed yet |
| fx | 122576 → 122592 (+16) | same set of functions; a few functions use a stack frame 0x40 bytes larger (around `0x08008298–0x08008f3c`); not analyzed |
| ui_* | ui_screen −7.7 KB, others −0.7…−1.8 KB | C++ class names (e.g. `AdcScan<11>`, `Azoteq<5, 5>`, `GammaCorrector<unsigned char>`) are no longer in the images, probably a build-setting change. Not analyzed further (ui images are off limits for mods). |

### Synth parameters: 216 → 224

- `Preset::set(eSynthParams)` bound: 4.0.1 `cmp r1, #0xd7` (216 parameters, `0x08157bd6`), 5.0.0/5.0.1 `cmp r1, #0xdf` (224).
- Shared memory to the CM7: the parameter block `0x3800000C + 2*n` ends at `0x380001BC` in 4.0.1 and at `0x380001CC` in 5.0.0. The SRAM4 areas behind it move by 0x10 as well (`0x38000320 → 0x38000330`, `0x38000410 → 0x38000420`).
- The CM7 copies the block in its audio code (`0x08000a7e…`, inside the ITCM copy) with `memcpy(…, 0x1b0)` in 4.0.1 and `memcpy(…, 0x1c0)` in 5.0.0, 25–26 times (once per voice and buffer).

**Parameter name tables.** The `char*` tables of the groups (edit, synth, FX, Ctrl, …) follow each other directly. The synth table starts at 4.0.1 `0x081afe24`, 5.0.0 `0x081b2598`, 5.0.1 `0x081b25a0` and is read with index `param - 1`. The indices below count from the slot before it (the last edit name, "Favorites Page"), so that they match the synth parameter numbers. Counted like this, 4.0.1 has 546 entries and 5.0.0 has 587. Differences:

| Index (5.0.0) | New in 5.0.0 |
|---|---|
| 206 | *(empty)* |
| 207 | **Filter FM** |
| 208 | **Pan** |
| 209–213 | MxCtrl Val (×5) |
| 214–218 | MxCtrl Dest (×5) |
| 219–223 | MxCtrl Amount (×5) |
| 253–254 | **Stereo**, **Stereo Distrib** (FX group, after "Preset Volume") |
| 285–304 | MxCtrl Bipolar User Dest/Amount, MxCtrl Vector User Dest/Amount (×5 each, Ctrl group after the chord parameters) |
| 541 | `VCF_Fm` (calibration list, between "VCA offset" and "VCA_Offset_Reset") |

4.0.1 had 216 synth parameters, but its name table only covers 1–205. Its parameters 206–215 therefore had no name. 5.0.0 uses them, plus the 8 new ones, for Filter FM, Pan and the 15 "MxCtrl" values. Index 206 stays empty.

Other new CM4 strings:
- In the MNF_Edit name list: "Mx Assign" and "Octave Tune 2" (next to "Mx Cursor", "Mx Page", "Mx Mode", "Octave Tune").
- Two log messages of the file transfer (`0x081ad930`, used at `0x0814ab2c`): "FS store: superseding unfinished transfer" and "FS store: ack requested on an incomplete transfer outside the expected ack cadence -- a chunk was likely lost".
- Removed: the class name strings (e.g. `ArpHandler`, `VoiceAllocator`, `MNF_KeyRouter`) and the log text "build version :".

### Preset format 15 → 23

- 4.0.1's conversion function (`0x081589f8` in 4.0.1) handles format versions 1–15. Version 15 is current (`return 1`); anything above 15 is rejected.
- 5.0.x handles 1–15 and 20–23 (16–19 are rejected, probably never released). See the 5.0.1 section below for the steps.
- **A preset saved with 4.x (format 15) takes these steps on 5.0.x:**
  1. The v15 step sets Filter FM (param 207) to 0.
  2. The v20 step inserts synth parameters 216–223 and moves the FX block from `+0x230` to `+0x240`.
  3. The v21/v22 steps change the layout behind the FX block.
- **The steps are the same in both versions.** The v14 step writes to `+0x266` in 4.0.1 and to `+0x276` in 5.0.x. That is the same field, just 0x10 later in the new layout. This confirms that the 5.0.x conversions use final-layout offsets, which is what 5.0.1 fixed.
- **Which presets 5.0.0's bug affected:**
  - Format 15 (4.x): only the v15 step runs, and it writes below `+0x230`, so its value lands in the right place. The order bug does not matter. The 8-byte move truncation does apply: the last 4 int16 values are lost.
  - Format ≤ 14 (older firmware): the order bug applies as well.

### Open

- CM7: where do Filter FM (207), Pan (208) and the MxCtrl values (209–223) enter the DSP? Look for reads of the local parameter copy at offset `2*207 = 0x19e` and `0x1a0`.
- CM4: what do the matrix "MxCtrl" parameters do (5 matrix control slots?), and how do "Mx Assign" and "Octave Tune 2" work in the UI?
- fx: what the larger stack frame is for (Stereo Distrib?).
- A function-level diff of CM4/CM7 is noisy, because the parameter count changes many constants and offsets. Matching needs better normalization or a Ghidra BSim/Version Tracking session.

## Version diff 5.0.0 → 5.0.1

Compared: `5.0.0.2765` (build date 2026-09-10) and `5.0.1.2787` (2026-09-29), all 7 images. Addresses are 5.0.1 unless marked otherwise.

### Summary

| Image | Size 5.0.0 → 5.0.1 | Real change |
|---|---|---|
| CM4 | 629976 → 629984 (+8) | **Preset format conversion** (`0x0815a498`), version message, version string, build date/time |
| CM7 | 527688 (same) | none: only the `__TIME__`/`__DATE__` strings (8 bytes) |
| fx | 122592 (same) | none: build number + build date/time |
| ui_screen, ui_matrix, ui_ribbon, ui_kbd | same | none: build number + build date/time |

So 5.0.1 is a bug-fix release that touches **only the conversion of presets from older formats** on the CM4. The audio engine (CM7), the FX core and the UI controllers are functionally identical.

### Build number in fx / UI images

Each of these images contains the build number with bit 14 set: 5.0.0 has `0x4ACD` = `0x4000 | 2765`, 5.0.1 has `0x4AE3` = `0x4000 | 2787`. In the UI images it is part of a literal (`… 0b cd 4a` → `… 0b e3 4a`); in fx it is built with `movs r3, #0xcd` → `#0xe3`. The other differing bytes are the compiler's `__TIME__` and `__DATE__` strings.

### How the CM4 was compared

- Code up to `0x0815a498` and from `0x0815c2c0` keeps its address. The changed function keeps its total size, too.
- Two small insertions shift everything behind them:
  - `+4` from `0x081a49ae` (5.0.0 address): a 2-byte longer instruction plus alignment, see "Version message" below.
  - `+4` more from `0x081a9450` (5.0.0): alignment padding before a function.
- Comparison method:
  - Disassemble both images.
  - Map every branch target and literal-pool pointer through these shifts.
  - Compare instruction by instruction.
- All 13,740 branches/calls outside the changed function map 1:1. All remaining byte differences are pointers into the shifted data area: string tables, vtables, menu tables.

### CM4: preset format conversion `0x0815a498`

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

#### What 5.0.1 changed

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

### CM4: version message `0x081a4990`

A vtable method (entry at `0x081b80b0`) builds a 6-byte message and passes it to the delegate at `this+4`:

`3A`, build low, build high, major, minor, patch

- 5.0.0: literal `0x050acd3a` + halfword `0x0000` → `3A CD 0A 05 00 00` (5.0.0, build 2765)
- 5.0.1: literal `0x050ae33a` + halfword `0x0100` → `3A E3 0A 05 00 01` (5.0.1, build 2787)

The `movs r2,#0` → `mov.w r2,#0x100` is 2 bytes longer and causes the first +4 shift. Who receives the message (UI controller, USB host) is still open.

### Open

- Diff older version pairs (3.x → 4.x).
- Which values sit in the last 8 bytes of the preset (`+0xd58…+0xd5f`), i.e. which parameter group lost data in 5.0.0?
- The receiver of the version message.
