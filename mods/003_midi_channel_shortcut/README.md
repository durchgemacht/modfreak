# Mod 003: MIDI Channel Shortcut (MIDI output channel via Shift + seq step)

> Independent research, not affiliated with or endorsed by Arturia. Arturia and MiniFreak are trademarks of Arturia; the firmware is © Arturia and is not included here. Flashing modified firmware is at your own risk and may void your warranty.

**Purpose:** hold **Shift** and press **seq step button n** (1–16) to set the **MIDI output channel** to n. It is a shortcut for Utility > MIDI > Output Channel: the same setting is changed and then saved (like confirming the menu value with the encoder press), so the menu shows the new value and it survives a power cycle. Only the output channel is changed, not the input channel. Since v8 a short pop-up in the display shows the new channel ("Midi CH 5").

**Status:** **v9 works on the device (2026-12-23)**, alone and combined with mod 002. `patch.json`, `wrapper.s` and the web patcher are v9.

Tested only on the MiniFreak 37 (the firmware also serves the MiniFreak 49; not tested there).

## How it works (details in `notes/cm4.md`, sections "Panel controls and the built-in combo engine", "Correction (2026-12-16)", "How the firmware handles button presses, releases and combos")
- Panel button presses go through the UI method `0x081453d8(ui, id, value)` (vtable slot 1; proven with `mods/003b_path_diagnostic`). It stores the value at `ui + 0x60c + 2*id`, then calls `0x081434b4(ui + 4, id)` with `bl` at `0x08145402` (sets the control's bit in the held bitset `ui + 4 + 8`), then runs the normal press path. Releases go through slot 2 `0x08145494`: store the value, `bl 0x08144ee8` at `0x081454be` (clears the held bit), then the normal release path. **The step selection (arp mode, seq step on/off) happens in the release path** (e.g. `0x08144644`), not only on press.
- The mod redirects both calls to a wrapper **appended** to the CM4 image at `0x081b9ce0` (no free space inside the image; appending was tested with `mods/003a_trampoline_test`).
- **Press** (`wrap_press`): if the control is a seq step (ids 70 … 55 = step 1 … 16), it is pressed (value ≠ 0) and control 39 (Shift) is held (≠ 0), it calls `0x081348ac(0x1000b580, 1, 2048*(n−1) + 1024)`, the Settings call that the User Scale editor uses (setting 1 = Output Channel, decoded by every reader as `(v*16 ± 7) / 32768`, so this gives channel n). Then it **skips** `0x081434b4` and the normal press path and continues at the epilogue of `0x081453d8` (`0x0814542e`). The step's held bit therefore stays clear. Since v7 it then **saves the settings**: `save(storage, 0)` = vtable slot +0x20 (`0x081367dc`) of the settings storage object `*(0x10011084 + 0x3c)`, called exactly like the firmware does at `0x08189f58`. (The Settings call alone changes only the live value; the original firmware also saves only on the menu's encoder press.) Otherwise it continues with `0x081434b4` unchanged.
- **Pop-up (v8, text changed in v9):** after the save, `wrap_press` formats `" Midi CH \n%d"` (title with one space on each side like the stock "Seq Transpose" pop-up, number on the second line, so the box is equally wide for all channels) into a 16-byte stack buffer with the firmware's own sprintf `0x0812c7b0` and calls the firmware's text pop-up `0x0817dfe4(*(0x10011084 + 0xc), text, 0)`, as the original does for "Pasted %d steps" (`0x081895ca`). The text is copied; the pop-up stays for 3 s, and another channel change during that time replaces the text and restarts the time. Details: `notes/display.md`, "Text pop-up".
- **Release** (`wrap_release`): for a seq step whose held bit is **clear** (its press was swallowed), it skips `0x08144ee8` and the normal release path and continues at the epilogue of `0x08145494` (`0x0814550c`). For every other control, and for a step whose press went through normally (bit set, e.g. a step that was touched before Shift), the release runs unchanged. So no step can be left in the "held" state (Seq hold view).
- Source: [`wrapper.s`](wrapper.s). `patch.json` holds the assembled bytes; branches to fixed addresses are `{bl …}`/`{b.w …}` tokens that `build_mnf.py` encodes.

## Change
| Address | Old | New | Meaning |
|---|---|---|---|
| `0x08145402` | `bl 0x081434b4` | `bl 0x081b9ce0` | press: call `wrap_press` |
| `0x081454be` | `bl 0x08144ee8` | `bl 0x081b9d42` | release: call `wrap_release` |
| `0x081b9ce0`–`0x081b9d7f` (appended) | (end of image) | `wrap_press` (98 bytes), `wrap_release` (36 bytes), 2 bytes padding, literals `0x1000b580`, `0x10011084`, text `" Midi CH \n%d"` (padded to 16 bytes) | see above |

The CM4 image grows by 160 bytes (length `0x99ce0` → `0x99d80`).

**Easiest way:** the [web patcher](https://durchgemacht.github.io/modfreak/) builds the tested v9 (SHA-256 `578b76e8…9b8b2b`) in your browser.

**File:** `minifreak_5_0_1_mod003_midich_v9.mnf` (SHA-256 `578b76e8…9b8b2b`), built with:
```
python3 -I tools/build_mnf.py <official-5.0.1-package> mods/003_midi_channel_shortcut/patch.json <output-folder>/minifreak_5_0_1_mod003_midich_v9.mnf
```

`<official-5.0.1-package>` is the official MiniFreak 5.0.1 firmware from Arturia (`.zip`/`.mnf`, or the unpacked folder). It is not included in this repository. Write the output to a folder outside the repository (`<output-folder>`), so firmware never ends up in it.

To rebuild the bytes from the source: `clang -target thumbv7em-none-eabi -c wrapper.s` (the branch targets are left as relocations and replaced by the tokens in `patch.json`).

Checked (2026-12-23, v9): re-extracted, all 7 images readable, CM4 630144 bytes (160 more than the original); inside the original CM4 range only the 2 × 4 bytes at the two hooks differ, the other 6 images are identical; header XOR `0x80` → `0xe0`; the disassembly of the built image matches `wrapper.s` (all branch targets, literals and the text).

Checked (2026-12-16, v7):
- Re-extracted with `extract_for_ghidra.py`: all 7 images readable, reset vectors unchanged, CM4 image 630096 bytes (112 more than the original).
- Inside the original range of the CM4 only the 2 × 4 bytes at `0x08145402` and `0x081454be` differ, plus header bytes (XOR `0x80` → `0x13`, length field). The other 6 images are identical.
- The disassembly of the built image matches `wrapper.s` instruction by instruction: `bl 0x081348ac`, the save call (`ldr r0, =0x10011084; ldr r0, [r0, #0x3c]; ldr r3, [r0]; ldr r3, [r3, #0x20]; movs r1, #0; blx r3`), `b.w 0x0814542e`, `b.w 0x081434b4`, `b.w 0x0814550c`, `b.w 0x08144ee8` and the literals `0x1000b580`, `0x10011084` are correct; `0x0814542e` is the epilogue `add sp, #0x10; pop.w {r4-r8, pc}` of `0x081453d8`, `0x0814550c` the epilogue `add sp, #0x1c; pop {r4-r7, pc}` of `0x08145494`; both wrappers leave the stack as it was at the `bl`.
- The wrapper logic was traced by hand for ids 0, 39, 54, 55, 56, 62, 70, 71, 181, without Shift and on release: only ids 55–70 pressed with Shift held set a value (v4: id 70 → channel 1, id 55 → channel 16).

## History
- **v1 (2026-12-16, SHA-256 `cab12602…`):** hook at `0x081449c4` in `0x0814499c`. Flashed: the device ran normally, but **the channel did not change**. Cause: `0x0814499c` is only vtable slot 4 of the UI class (`0x081acdcc`) and is not on the hardware button path. The next assumption was that the physical buttons arrive through the callback `0x081a7e24` (an inlined copy of slots 1/2), which turned out to be wrong too (see v2). The wrapper code itself was never called.
- **v2 (SHA-256 `cc6d8568…`):** same wrapper bytes, hook moved to `0x081a7e58` (press path of `0x081a7e24`), tail call to `0x081434b4`. `0x081434b4` takes only `r0`/`r1` (it overwrites `r2`/`r3` before reading them), and `r0 = ui + 4` as in v1, so the offsets `0x608`/`0x656` stay valid.
  Flashed: channel did not change either. `0x081a7e24` turned out to serve only one analog button (id 19, probably the pedal input).
- **Diagnostic `mods/003b_path_diagnostic`:** showed that the panel buttons use UI vtable slot 1 `0x081453d8`.
- **v3 (SHA-256 `eb3e4ae1…`):** same wrapper bytes, hook at `0x08145402` (press call in slot 1). Register state there: `r0 = ui + 4`, `r1 = id`, value already stored at `ui + 0x60c + 2*id`.
  Flashed: **Shift + step works**, Shift is detected and the setting changes, but the order was reversed: step 1 → channel 16, step 16 → channel 1. So **step 1 = id 70 … step 16 = id 55**.
- **v4 (SHA-256 `d4dea54b…`, not flashed):** `sub.w r3, r1, #55` replaced by `rsb.w r3, r1, #70` (same length, range check unchanged: ids outside 55–70 give a value > 15 unsigned). Step n → channel n.
- Observed with v3: in Arp and Seq mode Shift + step also triggered the normal step action (as in the original firmware, where Shift + step acts like a plain step press). The step pads are touch pads and act on touch; in Seq mode holding a step shows its note, gate and velocity until the release.
- **v5 (SHA-256 `1268df9a…`):** like v4, plus the step action of a Shift + step press is skipped (see "How it works"). Only the press is swallowed; the release passes through, so a step that is held for its hold view is never left hanging.
  Flashed: order correct, but in Arp and Seq mode the step selection still happened. Cause: the selection is made in the **release** path (`0x08144644` sets an Arp/Seq parameter via `0x08134cec(0x1000b574, 0x40 or 0x81, step)`), which v5 let through.
- **v6:** the press of Shift + step skips `0x081434b4` as well (held bit stays clear), and a second hook at `0x081454be` skips the release of any step whose held bit is clear. A step touched before Shift keeps its normal release.
  **Flashed (2026-12-16): works.** Step n → channel n, and in Arp and Seq mode Shift + step no longer changes the arp mode or the steps.
  Further device tests (2026-12-16): **not persistent**, the channel set with Shift + step is lost after a power cycle (open). Step touched before Shift, then released while Shift is held: behaves as without Shift (ok). Seq hold view without Shift and Shift + another step: ok. Channel change while the sequencer runs: ok (hanging notes on external gear not checked; expected as in the original). MiniFreak V has no display of the hardware MIDI output channel.
  Cause of the missing persistence: the original firmware saves settings only when the menu value is confirmed with the encoder press (turning alone, or leaving the menu, does not save; device test). The Settings call only changes the live value.
- **v7 (SHA-256 `456788cf…`):** like v6, plus a call of the settings save routine right after the change (see "How it works").
  **Flashed (2026-12-16): the channel set with Shift + step survives a power cycle.; all other test points ok.**
- **v8 (2026-12-23, SHA-256 `cf3a41ee…`):** like v7, plus the pop-up with the new channel.
  **Flashed as combo 002 v3 + 003 v8 (SHA-256 `03d2b892…`): works.** Cosmetic fault: the box is as wide as its text, so after channel 10 → channel 1 the left and right edges of the wider box stay visible. Cause: `notes/display.md`, "Size of the pop-up box".
- **v9 (2026-12-23, SHA-256 `578b76e8…`; combo with 002 v3 `82947146…`):** same code as v8, only the pop-up text changed to `" Midi CH \n%d"`: constant box width (computed 57 px) and more space between title and frame.
  **Flashed 2026-12-23, alone and as the combo: works.** No old frame edges after channel 10 → 1, same box width for 14 → 11, spacing like "Seq Transpose", number centred, channel 16 survives a power cycle.

## Device test results (v7, 2026-12-16)
All points of the test procedure below were checked on the device and behaved as expected:
- Shift is detected while held and not after release (Shift + step changes the channel, a step alone does not).
- Step n → channel n; the normal step action is skipped in Arp and Seq mode; normal step use, hold view and other Shift combos are unchanged.
- The channel survives a power cycle (v6: no). Other settings and the current preset are unchanged after the restart.
- No noticeable delay on Shift + step, no stutter of a running sequencer during the save.

## Known limitation
Like a channel change in the original menu, the switch sends no note-off on the old channel. A note that is held (or played by the sequencer) while the channel changes gets its note-off on the new channel, so external gear may keep it hanging. Possible later extension: All Notes Off on the old channel.

## Risk
- Same technique as `mods/003a_trampoline_test`, which ran without problems; only CM4, ui_* images unchanged.
- If the wrapper were wrong, the most likely effect is a crash at the first panel event or a wrong setting value. Rescue: flash the original `.mnf` normally or via the button path (Shift + Octave down), both tested.
- If a wrong value were stored for Output Channel, it would be decoded into a channel 1–16 anyway (the decoder only produces 0–15 for values 0…32767), and the menu can set it back.

## Test procedure
Preparation: a MIDI monitor on the computer; note the current Output Channel (Utility > MIDI).
1. Flash: MiniFreak V → "upload from file" → `minifreak_5_0_1_mod003_midich_v9.mnf`. The device should start normally.
2. **Mapping:** hold Shift, press step 5. Play a note: the MIDI monitor should show `94 …` (note on, channel 5). Check the menu: Output Channel = 5.
3. Repeat with step 1 (`90 …`, channel 1), step 16 (`9F …`, channel 16) and one more (e.g. step 10 → `99 …`).
4. **No side effects:** step buttons without Shift behave as before (Arp: modes, Seq: steps); Shift alone and other Shift combos (e.g. Shift + Sound Edit = Utility) still work; knobs and notes normal.
5. **Step action skipped:** in **Arp** mode, Shift + step 3 changes the channel, the arp mode stays as it was (not UpDown). In **Seq** mode, Shift + step changes the channel, the step is not set or cleared and no step hold view (note/gate/velocity) appears or stays open.
6. **Normal step use still works:** in Seq mode, touching and holding a step without Shift shows the hold view and closes it on release; setting steps and choosing arp modes without Shift work as before. Also: hold a step (hold view open), then Shift + another step: the channel changes, the held step's view closes normally on release. And: touch and hold a step, then press Shift, then release the step: the step behaves as without Shift (its press already went through).
7. **Sequencer running:** start the seq on channel 1, Shift + step 2 while it runs: the notes move to channel 2 (a held note may hang on channel 1, see "Known limitation").
8. **Persistence:** set channel 7 with Shift + step 7 (do not open the menu), switch the device off and on, check the menu and the MIDI monitor. Also check that other settings and the current preset are unchanged after the restart.
9. Optional: MiniFreak V shows the new Output Channel.
10. **Pop-up (v9):** Shift + step 5 shows "Midi CH" with "5" centred below it for about 3 s, then the previous page returns. Check also: channel 10 → 1 and 14 → 11 (no old frame edges left); step 1 and step 16 (number correct, text fits the box); several steps quickly one after the other (always the last channel); releasing Shift while the pop-up is visible; with the Utility menu open; in Arp and Seq mode with the sequencer running (no stutter); in Seq mode while another step is held (hold view).
11. Back: flash the original `.mnf`, or keep the mod.
