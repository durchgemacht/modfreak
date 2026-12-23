# CM4 (controls, presets, parameters), firmware 5.0.1

> Independent research, not affiliated with or endorsed by Arturia. Arturia and MiniFreak are trademarks of Arturia; the firmware is © Arturia and is not included here. Flashing modified firmware is at your own risk and may void your warranty.

Image: `0_main_CM4_@08120000.bin` (extracted with `tools/extract_for_ghidra.py`), load address **`0x08120000`**. All addresses were checked by disassembly (`tools/disasm.py`), except where marked "hypothesis".

## Startup code: `Reset_Handler` at `0x08123770`
1. Sets SP = `0x10020000` (D2 SRAM alias).
2. Calls **`SystemInit`** (`0x0812107c`). The function writes `0x08120000` to SCB VTOR (`0xE000ED00`).
3. **.data:** copies `0x081b9694` → `0x10000000`, length `0x64c`.
4. **.bss:** fills `0x10000650–0x10013ef0` with zeros.
5. Calls `0x081aacf8`, probably `__libc_init_array`.
6. Calls **`main`** (`0x08121cbc`).

There is no ITCM code, and all vectors point into flash.

## Strings: the CM4 is the "brain"
The image contains 5887 strings, including C++ signatures from assert texts:
- `Preset::set/get` for `eSynthParams`, `eFXParams`, `eCtrlParams`, `eSeqParams`, `eSeqStepParams`, `eSeqAutomParams`, `eShaperParams`
- `Settings::set/get(eSettingsParams)`, `MNF_Edit::set/get(eEditParams)`
- `CvCalib::…` (calibration), `MNF_WheelsController::…` (wheel LEDs)
- the version string `5.0.1.2787`

Tables of pointers to UI texts (selection):

| Address | Contents |
|---|---|
| `0x081b24f0` | **`MNF_Edit` names** (44 entries, index = edit param id, see below) |
| `0x081b25a0` | **Synth parameter names** (223 entries, index = param − 1, see below) |
| `0x081b29a8` | Scale, Root, User Scale Note, Chord … (probably another parameter group) |
| `0x081b2a64` | Note values 1/32t … 1/1, Step En … (sequencer) |
| `0x081b2cc0` | Run, Loop, LP/BP/HP/Notch, **oscillator types** (Basic Waves, SuperWave, Harmo, KarplusStr, VAnalog …) |
| `0x081b2df4` | Calibration menu, LFO waveforms |
| `0x081b38a0` | −12dB … +12dB |
| `0x081b40f0` | **FX types** (Distortion, Bit Crusher, 3 Bands EQ, …, Vocoder) |
| `0x081b6d20` | Easter egg texts (welcome messages with developers' first names) |

C library: error texts (`errno`) from `0x081ab334`.

### Settings menu "Misc" (checked 2026-12-12)
- At `0x081b50d8` there is a submenu entry named **"Misc"** (length 4, pointer `0x081b4914`). Shortly after it (`0x081b50ec`) a pointer points to the entry at **`0x081b4bd0`**.
- Entry `0x081b4bd0`: length `0xa`, pointer to **"FW version"** (`0x081b49b4`), then `0x10` (probably the type "display only"), then a pointer to **"5.0.1.2787"** (`0x081ada50`). **Confirmed on the device (2026-12-12):** after the patch the menu item reads "Mod Test 1", and one level down "5.0.1.2787" is shown. So both label and value come from this entry. That the item sits in the "Misc" menu was not noted on the device.
- More entries follow in memory, e.g. "Format FileSystem" (with function pointer `0x0817fbc5`), "Global Scale", "Global Tempo", "Local Control", "Panel Mode", "Knob Catch". Their assignment to menus has not been checked in detail.
- "FW version" occurs only once across all 7 images and is referenced only by this table. Checked: pointers at all alignments and `movw`/`movt` throughout the CM4 code. This made the text a good choice for the first test (`mods/001_label_test`).
- The version string "5.0.1.2787" is also referenced from code (literal pools `0x0814afb4`, `0x081720c0`). Probably the reply to MiniFreak V or the log. **Do not change it for tests**, otherwise MiniFreak V might misidentify the device.

### File system
- The CM4 uses **littlefs**. The string "littlefs" is at `0x081aecc8`, directly followed (`0x081aecd4`) by the 16-entry CRC32 table (0, `0x1db71064`, …, polynomial `0xEDB88320`). It is the only CRC found in the CM4 and belongs to the file system (presets etc.), not to a firmware check.

## Preset class
| Address | Name in Ghidra | Function |
|---|---|---|
| `0x08159670` | `Preset_set_Synth` | `bool Preset::set(eSynthParams, value_t)` |
| `0x08159728` | `Preset_get_Synth` | `value_t Preset::get(eSynthParams)` |
| `0x081597e4` | `Preset_set_FX` | `bool Preset::set(eFXParams, value_t)` |
| `0x081a40d0` | `Log_WriteStr` | Log: write a string |
| `0x081a40c0` | `Log_WriteInt` | Log: write a number |

`Preset_set_Synth(this, param, value)`:
- **224 parameters** (`param <= 0xDF`), type `value_t` = **int16_t**. `get` reads with `ldrsh`.
- Stored from `this + 0x80`: `*(int16_t*)(this + 0x80 + 2*param)`.
- On an invalid index it logs: "in bool Preset::set(eSynthParams, Preset::value_t) at line 15 : Param <n> out of bound". **It stores the value anyway.** This is a firmware bug: the value lands outside the array.

### The 13 callers of `Preset_set_Synth`
| Call at | Param | Value | Observation |
|---|---|---|---|
| `0x0813ca08` | variable | variable | in `SetSynthParam` (below) |
| `0x0813ed2c`, `0x0813ef0c` | variable | variable | also `this = r6 + 0x1b0` |
| `0x0813d4f0` | variable | variable | preset object from literal |
| `0x0813f34a`, `0x0813f938` | variable | `0x1bbc` (7100) | after comparison `> 1200` |
| `0x0813f496`, `0x0813f856` | variable | constant | after comparison `< −1200` |
| `0x0813f6e4` | variable | `0x7fff` | after comparison `> 0x3c` |
| `0x081405a0` | 202 (Vib Rate) | same | `get(202)` → `set(202, same value)` |
| `0x0814068a` | 86 (Vibrato Depth) | same | same pattern as above |
| `0x08143aca` | 202 (Vib Rate) | from message | dispatcher, branch "type == `0x77`" |
| `0x08143d60` | 86 (Vibrato Depth) | computed | scaled (division via `smull`) |

## `SetSynthParam` at `0x0813c9fc`: the bridge to the CM7
- It is a virtual method: it is not called directly, but has 5 pointer references (vtables). In Ghidra it therefore had to be created by hand with `F`.
- Arguments: `r0 = this`, `r1 = param`, `r2 = value`. Flow:
  1. `Preset_set_Synth(this + 0x1b0, param, value)`
  2. `flags = GetParamFlags(param)` decides how the value is scaled **for the CM7 only** (see "Value scaling" below). The original value stays on the stack as `{param, value}` for steps 4–7.
  3. Waits for `SRAM4+0x5f4 == 0`, sets the flags `+0x5ec`/`+0x5f4` and writes **`*(int16_t*)(0x3800000C + 2*param) = scaled value`**. Then it releases the flags again (a simple handshake with the CM7).
  4. Calls `0x08167684(obj, {param, value})` with `obj = *(0x10000100 + 0x48)`: **panel feedback and MIDI CC output** (see below).
  5. Special case **79 (Voicing)**: additionally a message `16 4F 00 <lo> <hi> 00` is sent via `*(0x10000100 + 0x44)`.
  6. Sets a "changed" byte (`*(0x10000100 + 0x3c)` + 4 = 1).
  7. **Forwarding to the host software** (see below), only if the byte `*(0x10011420) != 0`.
  8. Calls three listeners with `{param, value}`: `0x08160a90`, `0x0819c8ec`, `0x0815c800` (see `display.md`).

### Value scaling for the CM7 (`0x0813ca1a`)
| Flag in `GetParamFlags` | Value written to SRAM4 |
|---|---|
| `0x10` set | unchanged |
| `0x08` set (and not `0x10`) | `value / 2`, rounded toward 0 (`add r6, r6, r6, lsr #31; asrs #1`) |
| neither | `value >> 1`, arithmetic shift, rounded toward −∞ (the branch `0x0813cae0` is only this `asrs` and jumps back) |

So every parameter except those with flag `0x10` reaches the CM7 halved. The two halving variants differ only for negative odd values. Hypothesis: `0x08` marks bipolar parameters.

### `0x08167684`: panel feedback and MIDI CC output (step 4)
`r6 = obj` (`0x1000b9a8`), `r5 = *(0x081ad830)` = `0x10011084` (an application/UI object built at runtime; `+0x3c` = settings storage object `0x10010f34`, see "Saving the settings"; `+0x04`, `+0x0c` = display object, `+0x30`, `+0x64` are sub-objects). Flow:
1. **Display shortcut:** if the display has an active page (`display+0x698 != 0`, `0x0817a680`) and the item shown there (`+0x0a`) is this parameter, it only redraws it (`0x0817d97c`) and returns. Exception: param 204 (Unison Mode) continues.
2. `r8 = 0x081642ac(obj)` (a mode check on flags `obj+0x598`, details open).
3. **Switch over param 1–204** (`tbh` at `0x081676c2`). 53 params go straight to the common part. Own cases exist for groups that need extra handling: 1/2/11/12 (Coarse/Fine), 3/13 (Osc Type), 4–6 and 14–16 (Wave/Timbre/Shape), 24–26 (filter), 29–32 (ADSR), 38–46 (Cycling Env), 47–60 (LFOs), 61/62 (Macros), 79 (Voicing), 86/202 (Vibrato), 87–95, 204 and others. Not analysed one by one.
   - **96–186 (91 params):** `i = param − 96`; only `i < 28` (= 7 × 4) is handled. It computes `(i >> 2) * 7 + (i & 3)` and calls `r5+0x04` vtable `[0](index, value != 0)` (and before that vtable `+0x14`). This looks like switching a matrix cell on/off on the panel. Fits the hypothesis "96–186 = modulation matrix"; the exact layout is still open.
4. Common part (`0x081678c8`): `0x08166f10(obj+0x60, {param, value})` (only acts on 86/202, depending on flags `+0x538`); remembers the param in `display+0x6b0`.
5. **MIDI CC:** if `*(0x10001100) & 0x0c` (change context flags, see below), it looks up a table of signed bytes at **`0x081b0cc4`** (index `param − 1`, 207 entries, `−1` = no CC). If there is a CC number, it calls `r5+0x64` vtable `+0x18(cc, value)`. A second table (`tbb` at `0x08167918`) selects the scaling: **bipolar** params are converted with `(value + 0x8000) >> 1`, all others are passed unchanged.
6. At the end it redraws the display if the shown item is this param (same check as step 1).

**Param → CC table (5.0.1)** (`*` = bipolar scaling):

| Param | CC | | Param | CC |
|---|---|---|---|---|
| 1 Coarse 1 * | 70 | | 29 Attack | 80 |
| 4 Wave 1 | 14 | | 30 Decay | 81 |
| 5 Timbre 1 | 15 | | 31 Sustain | 82 |
| 6 Shape 1 | 16 | | 32 Release | 83 |
| 10 Volume 1 | 17 | | 39 Rise | 76 |
| 11 Coarse 2 * | 73 | | 40 Fall | 77 |
| 14 Wave 2 | 18 | | 41 Hold | 78 |
| 15 Timbre 2 | 19 | | 42 Rise Curve | 68 |
| 16 Shape 2 | 20 | | 43 Fall Curve | 69 |
| 20 Volume 2 | 21 | | 48 LFO1 Rate / 49 LFO1 Sync | 85 |
| 21 Glide | 5 | | 55 LFO2 Rate / 56 LFO2 Sync | 87 |
| 25 Cutoff | 74 | | 61 Macro 1 | 117 |
| 26 Reso | 71 | | 62 Macro 2 | 118 |
| 27 Env Amt * | 24 | | 198 Velo > VCF | 94 |
| | | | 207 Filter FM * | 79 |

**Checked against the MIDI implementation chart in the official user manual (section 16.2.5):** all CCs that the manual lists for synth parameters match this table exactly (Glide, OSC 1/2 Tune/Wave/Timbre/Shape/Volume, Cutoff, Resonance, VCF Env Amt, Velocity Env Mod = param 198, Cycling Env Rise/Fall/Hold and Rise/Fall Shape, ADSR, LFO 1/2 Rate, M1/M2). Free and synced LFO rate share one CC.
- **Undocumented:** param 207 (Filter FM) → **CC 79** is in the firmware table but not in the manual. Explanation (user manual, section 9.1 "MiniFreak 49 mode"): **Filter FM is a feature of the newer MiniFreak 49** (49 full-size keys, pitch and mod wheels, dedicated bipolar FILTER FM knob: centre = off, clockwise = osc 2 modulates the filter, counter-clockwise = osc 1). The manual also lists Stereo Spread for the 49 (probably param 208 Pan / FX "Stereo", not checked). The 37-key model has no such knob, so CC 79 cannot be tested on it. **The 5.0.x firmware therefore serves both models**; how it detects the model is still open (candidate: setting `0x1f` "HW UI", unverified).
- **Device test (2026-12-16):** Cutoff → `Bn 4A`, Reso → `Bn 47`, Env → `Bn 18`, Velocity (Velo > VCF) → `Bn 5E`, i.e. CC 74 / 71 / 24 / 94 as in the table.
- **Not in this table:** Mod Wheel (CC 1), Sustain (CC 64), the FX CCs 22–23, 25–31, Seq Gate (115) and Spice (116). They are not synth parameters (FX uses `Preset_set_FX`), so they must be sent elsewhere.
- The manual names a setting "Knob Send CC" (Utility > MIDI). The check `*(0x10001100) & 0x0c` is **not** this setting (see "Change context flags" below). "Knob Send CC" (setting id 7) works through a separate switch, see "Knob Send CC" below.
- The manual also says that incoming CCs are ignored while the MiniFreak is connected to MiniFreak V. This fits the host connection object `0x100048b0` (connected byte `+0`) described below; the check itself is not found yet.

**Mod idea:** the table at `0x081b0cc4` is plain data, so CC numbers could be changed or added there (outgoing side only; the receive side is somewhere else).

### Change context flags `0x10001100`
A 32-bit word of flags that says **where the change currently being processed comes from**. It is not a stored setting:
- Nesting counter `0x100010fc`: the "begin" functions (e.g. `0x081305d0`, `0x0814a228`) increment it and clear `0x10001100` to 0 when the outermost level starts.
- About 45 places set single bits, typically `orr` → action → `bic` (e.g. `0x08145306`: set `0x02`, call, clear `0x02`). Bits seen: `0x02` (many sites in `0x08143xxx–0x08145xxx`), `0x04` (`0x08165086`), `0x08` (`0x0815c8xx`, `0x08164612`, several cases of `0x08167684`), `0x10` (`0x08164242`), `0x20` (`0x0814a274…`, next to the host link code).
- `0x081642ac` also compares the whole word with `2`.
- The MIDI CC output in `0x08167684` only runs if bit `0x04` or `0x08` is set. So CCs are sent only for changes from certain sources. That would prevent, for example, an incoming change from being sent straight back out. **Which bit stands for which source is not clarified yet.**

### Global object table at `0x10000100`
A table of pointers to the firmware's main objects, initialised from `.data` (values in 5.0.1, `+0x00` = `0x10001778` … `+0x48` = `0x1000b9a8`). `SetSynthParam` reaches all its helpers through it (`r5 = 0x10000100`). Used offsets: `+0x14`, `+0x18`, `+0x24` (listeners), `+0x30`, `+0x3c`, `+0x44`, `+0x48`. Initial values (5.0.1) of some entries: `+0x08` = `0x10008bb4` (MIDI router), `+0x18` = `0x100094b8` (Arp/Seq), `+0x24` = `0x10008de4` (engine), `+0x2c` = `0x10008db4` (MIDI out), `+0x38` = `0x10010f34` (settings storage), `+0x3c` = `0x1000bf58`, `+0x48` = `0x1000b9a8`, **`+0x4c` = `0x10007dfc` (UI object)**, `+0x54` = `0x1000a648` (synth object).

### Forwarding to the host software (step 7)
Parameter changes are sent to a connected computer program (very likely MiniFreak V or the Arturia software over USB). Chain:
1. ID = `param | 0x1000`. The upper 4 bits are a **group** (1 = synth parameters), the lower 12 bits the index.
2. **Echo suppression:** if `ID == *(int16*)0x10001720` and `value == *(int16*)0x1000171e`, nothing is sent. Both are written by the receive side (below) while it applies a change that came from the host, so the change is not sent back.
3. Otherwise it calls the function pointer `*(0x10000058)(&ID, &value)`. The slots `0x10000048…0x100000a8` are pairs `{fn, enable byte}`, filled with an empty function (`bx lr`, `0x081351f4`) in `.data` and set at startup by `0x081428xx` if the enable byte is set. Slot `0x10000058` gets **`0x08133004`**.
4. `0x08133004` → `0x0814d6e8(0x100048b0, ID, value)`: pushes an entry into a **ring buffer of 65 entries × 39 bytes** (write index `+0x3c`, read index `+0x40`, `% 65` via `smull`). Returns 0, or −1 if the buffer is full (the change is then lost for the host).
5. The object `0x100048b0` is the host connection: byte `+0` = connected, `+4` = time of the last contact. `0x0814d9c8` drops the connection after **3000 ms** without contact (`0xbb8`). The task `0x08149f20` empties the queue via `0x0814d9e0`.
6. `0x0814d9e0` encodes the messages with **nanopb (Protocol Buffers)**: `0x0815f280` = `pb_ostream_from_buffer`, `0x0815f29c` = `pb_write`, `0x0815fe18` = `pb_encode`. The nanopb error strings ("io error", "stream full", "invalid wire_type") are in the image. The transport itself (probably the USB vendor interface; the image contains `WINUSB` descriptors) is not confirmed yet.

### Receive side: changes from the host (`0x08130b94`)
- Input `{ID, value}`. Group = `ID >> 12` (1–8, each with its own handler slot in `0x10000060…0x100000a0`).
- It stores `ID` → `0x10001720` and `value` → `0x1000171e`, calls the group handler with `{ID & 0xfff, value}` and then sets `0x10001720` back to 0.
- Group 1 (synth parameters): slot `0x100000a0` → `0x08166974`, which calls vtable `+8` of the synth object `*(0x081ad7fc)` = `0x1000a648` (vtable `0x081ace38`, `+8` = `0x0813c9fd`), i.e. **`SetSynthParam`**, and afterwards a method of `*(0x10000100 + 0x48)`. Together with step 2 above this explains the echo suppression.

### MIDI output helper (found on the way, `0x0813cb08` / `0x0813cb9c`)
Right after `SetSynthParam` there are two functions that compute the length of a MIDI message from its status byte (`0x80–0xEF` → 2 or 3 bytes, `0xF1/0xF3` → 2, `0xF2` → 3, otherwise 1) and pass it on to two outputs (`+0x18` and `+0x20`, enable bytes `+0x29`/`+0x2a`, probably USB and DIN). During this, interrupt 27 is disabled via `NVIC_ICER` (`0xE000E180`). Not yet linked to `SetSynthParam`.

## Global settings (`Settings` class)
- **`Settings::set` = `0x0815cf80`**, **`Settings::get` = `0x0815d038`** (found via their log strings `bool Settings::set(eSettingsParams, Settings::value_t)` / `Settings::value_t Settings::get(eSettingsParams)`).
- Values are `int16` at **`this + 0x26 + 2*id`**, valid ids 0–111 (`cmp #0x6f`). On a bad id both functions log "out of bound" and **still** access the array (same bug as `Preset::set`).
- The `Settings` object is a member of the synth object: `this = synth + 0xa8` = **`0x1000a6f0`**, so setting `n` lives at `0x1000a716 + 2*n` (Local Control = `0x1000a722`, Knob Send CC = `0x1000a724`).
- Access paths:
  - synth vtable `0x081ace38`: `+0x68` = **SetSetting `0x081346b0`**, `+0x6c` = GetSetting `0x081331e0` (both add `0xa8` and call the functions above).
  - **Most readers use a second interface** at `synth + 0xf38` = `0x1000b580` (pointer stored at `0x081ad814`, vtable `0x081acfb8`: `+0x08` = set thunk `0x081348ac`, `+0x0c` = get thunk `0x081331e8`; both subtract `0xe90`). Typical call: `(*0x081ad814)->vtable[+0x0c](obj, id)`.
  - On/off settings are read as `(value*2 rounded) >> 15`, i.e. "on" means `value >= 0x4000`. Hypothesis: on = `0x7fff`, off = 0.
- **SetSetting `0x081346b0`** (like `SetSynthParam`): `Settings::set`, then for ids 9–17 apparently a write into SRAM4 for the CM7 (same handshake via `+0x5eb`/`+0x5f3`; not fully traced), listeners `*(0x10000100+0x4c)` → `0x081a7844` (ids `0x20–0x2c`) and `+0x48` → `0x0816534c` (ids 4–32 with own cases; for every id it ends in the auto-save check, see "Saving the settings"), special messages for ids 9, 10, `0x12`, `0x21` via `+0x44`, "changed" byte, **forwarding to the host with ID `id | 0x9000`** (group 9, same echo check as for synth params), ids 1/3/`0x24` (Output Channel, MIDI To, Program Change) go to the MIDI output object `*(0x10000100+0x2c)` = `0x10008db4`, and finally listeners `+0x24` → `0x08160dc8`, `+0x1c` → `0x08158af8`, `+0x18` → `0x0819c6f4`, `+0x08` → `0x081603ec`.
- Readers of id 6 via the interface: `0x0816557e`, `0x0818baaa`, `0x0818bb6a`, `0x0818bbe0`, `0x0818bca2`, `0x0818e854`, `0x0818e8ba`, `0x0818e9a2`, `0x08195e18` (not analysed). Readers of id 7: `0x081654de`, `0x08169e34`.

### Utility menu descriptors
The menu entries are a table in flash around `0x081b4bf8…0x081b4ec0`. Simple entries have 3 words: `{name length, pointer to name, (setting id << 16) | type}`. Entries with type `0x01` in the low byte are sub-menus (`{len, name, count<<8 | 1, 0x100123f8, pointers to the child entries…}`). Setting ids of the MIDI menu:

| Id | Name |
|---|---|
| 0 | Input Channel |
| 1 | Output Channel |
| 2 | MIDI From |
| 3 | MIDI To |
| 5 | MIDI Seq/Synth |
| 6 | Local Control |
| 7 | Knob Send CC |
| `0x24` | Program Change |

All setting ids found in the menu table (5.0.1):

| Id | Name | Id | Name | Id | Name |
|---|---|---|---|---|---|
| `0x00` | Input Channel | `0x0d` | Clock Source | `0x24` | Program Change |
| `0x01` | Output Channel | `0x0e` | Clock In Type | `0x25` | Velocity Curve |
| `0x02` | MIDI From | `0x0f` | Clock Out Type | `0x26` | Aftertouch Curve |
| `0x03` | MIDI To | `0x10` | Click To Load | `0x27` | Rec Count-In |
| `0x04` | Global Scale | `0x11` | Master Tune | `0x28` | SD Name Preserve |
| `0x05` | MIDI Seq/Synth | `0x12` | Metronome Level | `0x29` | AT Start Sens |
| `0x06` | Local Control | `0x1f` | HW UI | `0x2a` | AT End Sens |
| `0x07` | Knob Send CC | `0x20` | LED Intensity | `0x2b` | Transport Receive |
| `0x08` | Global Root | `0x21` | Stereo to Mono | `0x2c` | Touch Button Sens |
| `0x09` | Input Mode | `0x22` | Sustain Polarity | `0x2d` | Transport Send |
| `0x0a` | Input Gain | `0x23` | Global Tempo | `0x2e` | Clocks Send |
| `0x0b` | Knob Catch | | | `0x2f` | Panel Mode |

Ids `0x0c`, `0x13–0x1e` and `0x30–0x6f` have no menu entry (internal settings or unused).

### Hidden "Debug" menu and "Click To Load" (2026-12-22)
- The menu entry **"Debug"** (`0x081b51f4`, pointer at `0x081b52a8`) is not a child of the Utility menu (built at `0x0817fbe4`). It has five children: Calib, **Click To Load**, HW UI, SD Name Preserve, Format FileSystem.
- **How to open it: hold Osc Select, press Filter Type.** This is combo id 56 = controls 32 + 44 in the combo table `0x081b83e4`. The default combo handler `0x08164020` passes it to `0x0819877c`, whose `tbb` case 56 (`0x0819884e`) opens the Debug entry. **Confirmed on the device (5.0.1 with mods 002 + 003): the menu opens.** These mods do not touch the combo table or this code, so the original firmware should behave the same (not tested separately).
- Control ids derived from the code: 30 = Preset encoder click, 32 = Osc Select, 44 = Filter Type. The combo above confirms 32 and 44.
- **Click To Load** (setting `0x10`, factory value `0x7fff` = on, defaults table `0x081afb64`, indexed by id − 2): the preset browse function `0x0818f764` reads it at `0x0818f79c`. If it is 0, turning the Preset encoder calls the preset load directly (`0x0818f7aa`); otherwise the preset is only shown and the encoder click loads it (`0x0818f300`, control id `0x1e`). So **Off = presets load while turning, without a click.** **Confirmed on the device (2026-12-22): with Off, turning the encoder loads the presets without a click.** The setting survives a restart (also confirmed on the device).
- **Careful:** the same menu contains "Format FileSystem" (probably erases the stored presets) and "Calib" (single steps of the analog calibration). Back up the presets first and do not confirm these.

## MIDI router (Local Control, MIDI Seq/Synth)
Object **`0x10008bb4`** (= `*(0x10000100 + 0x08)`), constructor `0x081601ac`, vtable `0x081b06e4`. Class with two inputs (second base at `+0x10`, vtable `0x081b06fc`). Each input has up to 3 output slots (`connect(link, slot)` = vtable `+0x04`, `0x08160084`; slot `0xff` = first free).

**Settings in the router** (listener `0x081603ec`, called from SetSetting):
- id 6 Local Control → byte **`+0x27 = (value != 0)`**, default 1 (constructor).
- id 5 MIDI Seq/Synth → byte **`+0x28 = (value == 0)`**, i.e. 1 = "MIDI > Synth" (default), 0 = "MIDI > ArpSeq".
- `+0x29` = **(edit param 40 != 0)**, written by the router's `MNF_Edit` listener `0x08160418` (called from SetEdit). Edit param 40 is very likely "connected to MiniFreak V" (see `MNF_Edit` below). When set, the routing behaves like "MIDI > ArpSeq" even if "MIDI > Synth" is selected.
- `+0x25`: "consumed" flag, cleared per event; a target can set it to stop the chain.

**Wiring** (`0x08148146…0x081481f4` in the start-up code; targets are linked via small link structs `{fn, target, slot}` at `0x100017ac…0x100017fc`):

| Slot | Target | Meaning |
|---|---|---|
| A0 `+0x04` | `0x100094b8` (`*(0x10000100+0x18)`) | **Arp/Seq**: called first, can "consume" notes, its output slot `+0x0c` is linked back into input B (link `0x100017cc` → `router+0x10`). Its SetSetting listener `0x0819c6f4` handles Clock Source/In Type/Out Type (13–15), Global Tempo (35), Rec Count-In (39), Transport Receive (43), Transport Send (45), Clocks Send (46) |
| A1 `+0x08` | `0x10008db4` (`*(0x10000100+0x2c)`) | **MIDI output** (it also gets Output Channel / MIDI To / Program Change from SetSetting) |
| A2 `+0x0c` | `0x10008de4` (`*(0x10000100+0x24)`) | **sound engine / voice allocation** (also the `SetSynthParam` listener `0x08160a90` for Voicing params 79–85, 204) |
| B1 `+0x18` | `0x10008dbc` = MIDI output + 8 | MIDI output, second interface |
| B2 `+0x1c` | `0x10008dec` = engine + 8 | engine, second interface |

**Input A = keyboard** (`0x081601dc`, called from `0x0813450a` and `0x08144ace`; event bytes `+0x20…+0x22`):

| Local | Seq/Synth | Order of targets |
|---|---|---|
| On | MIDI > Synth | Arp/Seq → (if not consumed) MIDI out → (if not consumed) engine |
| On | MIDI > ArpSeq | MIDI out → Arp/Seq → (if not consumed) engine |
| Off | MIDI > Synth | Arp/Seq → (if not consumed) MIDI out |
| Off | MIDI > ArpSeq | MIDI out only |

**Input B = output of the Arp/Seq** (`0x081600e0`, vtable `+0x0c`): goes to MIDI out (B1), unless the event byte `+3` has bit 1 set in the "MIDI > ArpSeq" case. It goes to the engine (B2) if Local is On, or if Local is Off with "MIDI > ArpSeq"; with Local Off + "MIDI > Synth" the Arp/Seq does **not** reach the engine.

This matches the four configurations in the user manual (section 16.2.3) exactly; e.g. Local Off + MIDI > ArpSeq makes the keyboard a pure MIDI controller.

**Input C = notes with a source byte** (`0x081602d4(router, on, note, velocity, src)`, `src` stored in `+0x26`). Reached via the thunk `0x08133038`, which the start-up code (`0x081478a8`) installs as the note delegate (`+0x04`) of the **MIDI input dispatcher** object `0x1000a524` (constructor `0x081595b0`, vtable `0x081aed88`, method `0x08159494` switches on the status byte `0x80/0x90/0xA0/0xB0/0xD0/0xE0/0xF0…`). Note on/off from MIDI arrive with **`src = 1`** (`on = velocity != 0`).

| Local | Seq/Synth | `src = 0` (local) | `src != 0` (external MIDI) |
|---|---|---|---|
| On | MIDI > Synth | Arp/Seq → MIDI out → engine | engine only |
| On | MIDI > ArpSeq | MIDI out → Arp/Seq → engine | Arp/Seq → engine |
| Off | MIDI > Synth | Arp/Seq → MIDI out | engine only |
| Off | MIDI > ArpSeq | MIDI out only | Arp/Seq → engine |

(`→` = next target only if the previous one did not consume the event. "Connected" flag `+0x29` = treat as MIDI > ArpSeq.) The external column matches the manual as well: with "MIDI > ArpSeq" incoming notes drive the Arp/Seq, otherwise they go straight to the engine.

## MIDI output object (`0x10008db4`) and the output channel
Found while preparing mod 003 (MIDI channel shortcut), 2026-12-16.

- vtable `0x081ac924`; second interface at `obj+8` (vtable `0x081ac940`), which the router uses for input B (Arp/Seq output). Initialised in the start-up code at `0x08147946…0x08147984`; the word at `+0x28` is set to `0x00010100`.
- Fields: **`+0x28` = output channel 0–15**, `+0x29` / `+0x2a` = enable bytes of the two outputs (probably USB / DIN, set from "MIDI To"), `+0x2b` = Program Change on/off.
- **SetSetting id 1 (Output Channel)** at `0x08134804`: `channel = (value*16 + (value<0 ? -7 : 7)) >> 15`, stored as a byte at `+0x28`. So the setting is **not stored as 0–15** but scaled to the int16 range (channel n ≈ `n * 0x800`). Which exact value the Utility menu writes is still open.
- id 3 (MIDI To) uses `(value*4 …) >> 15` (0–3) and a `tbb` to set `+0x29`/`+0x2a`; id `0x24` (Program Change) sets `+0x2b = (value != 0)`.
- **Every note sent uses `+0x28`:**
  - keyboard path (input A, slot A1): method vtable `+0x08` = `0x0813b268`, status `0x80 | ch` (off) or `0x90 | ch` (on), then calls output `+0x18` (if `+0x29`) and `+0x20` (if `+0x2a`).
  - Arp/Seq path (input B, slot B1): method `0x0813a588` on `obj+8` reads `[this+0x20]` = `obj+0x28`; it also handles events with several notes (count at event `+0x35`).
  - `0x0813a4ec` (vtable `+0x10`) builds `0xA0 | ch` / `0xD0 | ch` (poly / channel aftertouch) from the same byte.
- **Conclusion:** changing setting 1 changes the channel for keyboard, Arp and Seq notes alike. No separate sequencer channel was found.

## Keyboard keys (`0x081344e4`) and the key event handler (`0x08144a5c`)
- `0x081344e4(kbd, key, velocity, on)` (vtable entry `0x081ad3a0`): `key` = 0–36 (**37 keys**, `cmp #0x24`). On note-on: `note = key + 12*octave + 0x30` (octave byte at `kbd+0x29`), stored per key at `kbd+4+key`; note-off reuses the stored note, so an octave change while a key is held cannot hang notes. Then calls router input A `0x081601dc` with `{note, velocity, on}`.
- `0x08144a5c(ui, event)` (called from `0x081452ea`): the UI-level key handler. Event bytes: `+2` = key, `+3` = velocity, `+4` = on. It contains an inlined copy of `0x081344e4` (devirtualised, compares the vtable entry against `0x081344e5`).
  - It first checks **mode bits in `ui+0x538`** (a 32-bit bitset of active UI handlers; each handler object has its id at `+4`, bit cleared at `0x08142054`): bit 21 → special branch (below); bit 24 clear → no note at all.
  - **Bit 21 branch (`0x08144af2`) = User Scale edit:** on note-on it reads settings `0x13…0x1e` (12 settings without menu entry = the 12 notes of the user scale), toggles setting `0x13 + key % 12` via the Settings interface (`0x081331e8` get / `0x081348ac` set, value `0x7fff`) and then continues to the normal note path. This is a working example of "a key press changes a setting", the same pattern mod 003 needs.
  - No read of the Shift state was found in this handler.

## Panel controls and the built-in combo engine
- `0x0814499c(ui, id, value)` (vtable `0x081acdcc` + `0x10`, class constructor `0x081a7124`): accepts panel control ids 0–181 (`cmp #0xb5`), **but it is not the hardware button path** (see "Correction (2026-12-16)" below). Stores the current value as int16 at **`ui + 0x60c + 2*id`**, then calls the combo engine. (The hardware press/release paths, UI slots 1/2, store the value at the same place.)
- `0x08143864(combo = ui+4, id, &out)` = **combo engine**: keeps a bitset of the controls that are held (182 bits), compares it against up to **58 combos** (`0x18` bytes each from `combo+0x30`: required-controls mask) and returns the combo id from the definition table.
- **Combo definition table `0x081b83e4`** (pointer at `ui+0x30` = `combo+0x2c`), 10-byte entries `{u8 combo_id, pad, u16 ctrl_a, u16 ctrl_b, u16 0xb6 (end), u8 count = 2, pad}`, 58 entries (ids 0–57). All combos are two panel controls; **no combo uses keyboard keys.**
  - Control **39** is the first control in 41 of the 58 combos → **very likely Shift.** Control 33 appears in 13 combos (a second modifier, not identified), 31, 32, 40, 41, 48, 74, 75, 77 a few times.
  - **Seq step buttons = control ids 55–70** (`0x37…0x46`): at least 12 places compute `id − 0x37` and check `≤ 15`, e.g. `0x08131bbc` (test bit in a 16-bit "steps held" mask at `obj+8`), `0x081342a4` (clears the bit on release; event `{u16 id, u8 state}` with `state` at `+2`), `0x0814454c` (UI dispatcher). Device test (mod 003 v3, 2026-12-16): **step 1 = id 70 … step 16 = id 55** (reversed). No combo in the table uses ids 55–70, which fits the device test (Shift + step has no Shift-specific function).
- Combo dispatch: `0x08144a5c`'s sibling `0x0814499c` calls `0x081431b8(obj = *(ui+0x604), {u8 combo_id, u16 ctrl, u8 consumed})` when a combo is recognised. It offers the combo to the active UI layers (bitset `obj+0x598`, each layer at its own offset, e.g. `+0x1dc`, `+0x284`, `+0x2d0`, `+0x358`) and finally to the default handler **`0x08164020`** (`tbb` over `combo_id − 3`, 0x36 cases). The combo count 58 is hard-coded (`cmp #0x3a`) and the masks live in RAM, so adding a Shift + step combo to the table would be invasive. (The plan to hook `0x0814499c` was dropped: that function is not on the hardware path; mod 003 hooks UI slots 1/2, see below.)
- "Shift + keyboard key" cannot be added to this table: keyboard keys are not panel controls. (Mod 003 finally uses Shift + seq step instead.)
- Resolved (2026-12-16): the `ui` instance is `0x10007dfc`; the value at `ui + 0x65a` (control 39) is ≠ 0 while Shift is held (mod 003 v3 device test). No firmware code reads `+0x65a` as a constant.

### Device tests for mod 003 (2026-12-16, original 5.0.1)
- **Shift + key, sequencer off:** plays the note normally, nothing else changes (display, LEDs, settings), normal note on/off on MIDI out. Low, middle and high keys behave the same. So Shift + key is free.
- **Shift + key, sequencer on:** the key transposes the sequence exactly as without Shift; with Shift held, a small pop-up "Seq Transpose +/-x semi-tone" appears in the display. Shift adds only this display hint, no function of its own (the transpose code was not found in `0x08144a5c`; probably in the Arp/Seq object, which gets the notes first).
- **Shift + seq step button 1–16:** tested in all modes (Off, Arp, Seq): **no Shift-specific function**; in Arp/Seq mode the step action happens exactly as without Shift (clarified 2026-12-16). Free for a mod. Step buttons are panel controls (ids 55–70, step 1 = id 70); presses arrive through UI vtable slot 1 `0x081453d8` (see "Correction (2026-12-16)"), not through the key path.
- **Output Channel menu:** values 1–16 only (no "Off"/"All"). Set to 5: keyboard notes **and** Arp/Seq notes go out on channel 5 (confirms the code analysis above).
- **Changing Output Channel in the menu while the sequencer plays:** the output simply switches to the new channel; **no extra note-off** (and no All Notes Off) is sent on the old channel. A note that started on the old channel gets its note-off on the new channel, so external gear can hang. Mod 003 must at least not be worse than this; sending All Notes Off on the old channel would be an improvement.

### Mod 003 design (section 1 result, 2026-12-16)
- **Combo engine return values** (`0x08143864`): 0 = control is not combo-capable (bit not in `combo+0x5d4`) or no combo matched (the control stays in the held set); 4 = a combo is complete (combo id stored at `combo+0x28`, the control is removed from the held set); a third path stores a value through the out pointer and returns 1 (control belongs to the combo that is currently active). `0x0814499c` sends 4 to `0x081431b8` (combo dispatch) and 1 to `0x08143f14`; for anything else, and if the dispatch did not consume the combo, it falls through to the normal control path (`0x081446a0`, `0x08163d24`).
- **Button values:** in the event `{u16 id, s16 value}` a release has value 0 (e.g. `0x0814454a`: step ids with low byte of value == 0 → release handling at `0x08144644`). Press = non-zero (exact value not checked).
- **Value encoding of the channel setting:** every reader in the firmware decodes setting 1 (and 0) as `(v*16 ± 7) / 32768`, the display adds 1 (`0x08178d08` for id 0, same pattern at `0x0817937a`). So channel n (0–15) is any `v` in `[2048n, 2048n+2047]`. The exact value the menu writes is not known; **the mod writes the bucket centre `2048n + 1024`**, which also decodes correctly if something computes `round(v*15/32767)`.
- **Planned hook (v1, did not work on the device, see correction below; v2 hooks `0x081a7e58` instead):** replace the `bl 0x08143864` at **`0x081449c4`** inside `0x0814499c` with a `bl` to a wrapper in a code cave. At that point `r0 = ui+4`, `r1 = id`, and the control's value has already been stored at `ui+0x60c+2*id`. The wrapper:
  1. if `55 ≤ id ≤ 70` and `*(s16*)(ui+0x60c+2*id) != 0` (step pressed) and `*(s16*)(ui+0x65a) != 0` (control 39 = Shift held):
     set setting 1 to `2048*(id−55) + 1024` via `0x081348ac(0x1000b580, 1, value)` (the Settings interface call that the User Scale editor uses at `0x08144b8e`; it ends in SetSetting `0x081346b0`, so MIDI out, menu and host are updated);
  2. restores `r0–r2` and tail-calls the original `0x08143864`.
  The original code then runs unchanged. (Superseded: Shift + step does trigger the normal step action in Arp/Seq mode, so v5/v6 swallow press and release; the value is not saved by this call, so v7 adds the save. Final state: section "How the firmware handles button presses…" and `mods/003_midi_channel_shortcut/README.md`.)
- Section 2 done (code cave search, trampoline test `mods/003a_trampoline_test` successful on the device). **v1 (2026-12-16): `mods/003_midi_channel_shortcut`** (wrapper source `wrapper.s`, 52 bytes appended at `0x081b9ce0`), flashed: device normal, **channel did not change** (hook was not on the hardware path, see below). v2 moves the hook to `0x081a7e58`.
- **Final design (v7, device-tested 2026-12-16):** hooks at `0x08145402` (press, UI slot 1) and `0x081454be` (release, UI slot 2); Shift + step n sets setting 1 to `2048*(n−1) + 1024`, saves the settings and swallows press and release of that step. 112 bytes appended at `0x081b9ce0`. (Since v9, 2026-12-23: same design plus a pop-up with the new channel, 160 bytes, see `notes/display.md` "Text pop-up".)

### Correction (2026-12-16): the hardware panel path
- The UI object is `0x10007dfc` (constructor `0x081a7124`, vtable `0x081acdcc`, stored in the global object table at `0x10000100 + 0x4c`; earlier notes said `+0x3c`, which is wrong). Vtable slots 0–4: `0x0814407c` (knob/analog), `0x081453d8` (button press), `0x08145494` (button release), `0x08144144`, `0x0814499c`.
- Start-up code `0x08142c46…` registers three thunks with the UI object: `0x08132f74` → `0x081a7cc4` (knobs, via `0x0814ea70`), `0x08132f78` → `0x081a7e24` (first assumed to be the buttons; it is the analog pedal button, see below; via `0x0814e9a0`), `0x08132f7c` → `0x081a7840` (via `0x0814eaf4`, not analysed).
- `0x081a7cc4`/`0x081a7e24` are inlined copies of slots 0/1/2. Buttons: press (value ≠ 0) → store value at `ui + 0x60c + 2*id`, `bl 0x081434b4(ui + 4, id)` at `0x081a7e58`; release → store 0, `0x08144ee8`. Id 0x13 has a special case (flag `ui + 0x7a6`).
- **`0x0814499c` (slot 4, combo engine `0x08143864`) is not on the hardware button path.** It is only referenced from vtables (`0x081acddc`, `0x081b8778`); its source is still unknown. The earlier statement "every panel control event goes through `0x0814499c`" was wrong.
- `0x081434b4(r0, r1)` uses only r0/r1 (r2/r3 are overwritten first).
- **v2 flashed (2026-12-16): device normal, channel still did not change.** Follow-up analysis:
  - The callback slot `0x100122b4` (set by `0x0814e9a0`, target `0x081a7e24`) is fed only by `0x0814e928`, the event method of a **threshold (analog) button** class (vtable `0x081ae918`). The only object of that class is built at `0x0812fe1c` with **id 0x13 (19)**, the id that `0x081a7e24` special-cases. So `0x081a7e24` serves one analog input (likely the sustain pedal), **not the panel buttons**. The knob slot `0x100122bc` is fed by `0x0814e9bc`/`0x0814ea8c` (analog conversions), probably pedal/expression inputs too. The third thunk `0x081a7840` is an empty `bx lr`.
  - The UI object's live vtable is `0x081b8768` (set at the end of the constructor, `0x081a75ec`); slots 0–4 are the same functions as in `0x081acdcc`.
  - The combo object `ui + 4` has its own vtable `0x081aca28`: slot 0 `0x08145278` and slot 3 `0x0814528c` take an event `{u16 id, …, u8 state}` and call `0x081434b4` (state ≠ 0) or `0x08144ee8` (release) **without storing anything at `ui + 0x60c`**.
  - Callers of `0x081434b4` (press): `0x08145280`, `0x08145294` (event methods above), `0x081452c8` (keyboard, id 0xb3), `0x08145402` (UI vtable slot 1), `0x081a7e58` (pedal callback). Which one the panel buttons use was found with the diagnostic build below (UI slot 1); the caller of UI slot 1 (`0x081453d8`) was not found statically (probably in the panel-chip UART driver).
  - Ids still look right: control 39 appears in 34 of the 58 combos (Shift); more than 25 places compute `id − 0x37` with `≤ 15` (steps).
  - Consequence: if the panel buttons arrive through the event methods, `ui + 0x60c + 2*id` is never written for them, and the Shift check of the wrapper (`ui + 0x65a`) cannot work either. No firmware code reads `ui + 0x65a`.
  - Next: diagnostic build `mods/003b_path_diagnostic` (2026-12-16): all four candidate call sites redirected; a step press sets the output channel to a marker (2 = UI slot 1, 3 = event fn `0x08145278`, 4 = event fn `0x0814528c`, 5 = analog callback). **Device result (2026-12-16): a step press sets channel 2 → the panel buttons use UI vtable slot 1 `0x081453d8` (press call at `0x08145402`).** That path stores the value at `ui + 0x60c + 2*id` before the call, so the v1 wrapper logic applies there. Mod 003 v3 hooks `0x08145402`.
  - **v3 flashed (2026-12-16): Shift + step works** (Shift = control 39 confirmed, its value at `ui + 0x65a` is ≠ 0 while held; slot 1 passes a non-zero value on press). **The step order is reversed: step 1 = id 70 … step 16 = id 55** (correction of the assumption above). v4 computes `70 − id`.
  - Also observed with v3 (2026-12-16): in **Arp and Seq mode** Shift + step changes the channel **and** the normal step action happens as without Shift (a step is set). The wrapper passes the press on to `0x081434b4` by design ("side effect only"), and slot 1 then runs the normal step path (`0x081443d0`). Open: suppress the step action for Shift + step (press **and** release need to be considered; release goes through slot 2 `0x08145494` → `0x08144ee8`). Clarified by the tester: the **original firmware does the same** (Shift + step sets steps exactly like a step press without Shift). "Free" in the device test meant "no Shift-specific function", not "no action at all".

### How the firmware handles button presses, releases and combos (2026-12-16, for suppressing Shift + step)
- **Press**, UI slot 1 `0x081453d8(ui, id, value)`: stores the value, sends event `{u16 id, u8 state = 1}`, calls `0x081434b4(ui + 4, id)`. Return 4 → combo dispatch `0x081431b8` with combo id `0xff`; return 5 → layer hook `0x08188e04` if bit 1 of `*(ui+0x604)+0x598` is set, else nothing; anything else → normal path `0x081443d0(*(ui+0x604) + 0x60, &event)` + `0x0816437c`. Epilogue at `0x0814542e` (`add sp, #0x10; pop.w {r4-r8, pc}`); the flag word `0x10001100` bit 1 is only set inside the branches, so returning to `0x0814542e` leaves it untouched.
- **`0x081434b4` (press) always returns 0** in the code read so far (all visible exits `movs r0, #0`; the branch at `0x08143840` not read). It sets the control's bit in the **held bitset `combo + 0x8`** (`ui + 0xc`, 6 words, bit `id`), marks combo candidates (`combo + 0x20`), handles hold/long-press candidates (`+0x5a0`, `+0x5bc`, ids at `+0x5ee`/`+0x5f4`).
- **Release**, UI slot 2 `0x08145494(ui, id, value)`: stores the value, event `{id, state = 0}`, calls `0x08144ee8(ui + 4, id, &out)`. `tbb` on the result: 1 → `0x08143f14`; 2 → combo-release dispatch (`0x08163df0` etc.); **3 → nothing**; **4 → combo dispatch `0x081431b8`** (a combo completes on release; if consumed, no normal action); 5 → layer hook `0x08188e04` or nothing; other → normal path `0x081443d0` + `0x0816437c`. Epilogue at `0x0814550c` (`add sp, #0x1c; pop {r4-r7, pc}`).
- So **combos are evaluated on release**; the press of every button (also the ones with Shift functions) goes through the normal path.
- **Confirmed on the device (2026-12-16):** the panel has two physical button types. **Mechanical buttons** (Shift, Octave +/−, Hold, Chord, Select, Type, Mode, …) act **on release**, which leaves room for combo detection. The **seq step / trig buttons are touch pads** and act **immediately on press**. The step action of Shift + step happens **only in Arp or Seq mode** (with Off nothing happens). In Arp mode the 16 pads select the arp mode and modifiers (printed below the pads: Up, Down, UpDown, Rand, Order, Poly, Walk, Pattern, Oct 1–4, Repeat, Ratchet, Rand Oct, Mutate); in Seq mode they are the sequence steps. The touch row also contains Off/Arp/Seq, Play, Rec, Mods and the five page/length pads (16/32/48/64/Last Step). No concrete combo was traced in code yet; the release behaviour comes from the slot 2 code and this device observation.
- `0x081443d0` dispatches the event to the active UI layers by the mode bitset `ui' + 0x538` (each bit → one layer handler, e.g. `+0x17c` → `0x08194cfc`). Step ids with state 0 have an extra release branch at `0x08144644`.
- **Device observations (2026-12-16):** the touch pads act on touch, with no visible release action, **except** in Seq mode: **holding a step** shows the step's note, gate length and velocity in the display (closed on release). So the step release event matters for this hold view (fits the "steps held" mask `0x08131bbc`/`0x081342a4`).
- **Decision for v5:** swallow **only the press** of Shift + step; the release passes through normally. A release without a preceding press should at most clear a bit / close a view that is not open (to be checked on the device). This removes the edge case below: no release hook, no RAM flag. Holding step A (hold view open) and then pressing Shift + step B only swallows B's press; A's release stays normal.
- **v5 built (2026-12-16):** wrapper sets `lr = 0x0814542f` before the tail call to `0x081434b4` when the shortcut fires (68 bytes appended).
- **v5 flashed (2026-12-16):** order correct, but the step selection still happened in Arp and Seq mode. Cause: **the selection is made on release** in the normal release path: `0x08144644` (step release, `rsb #0x46` = step index, mode flag `ui' + 0x1c0` bit 1) calls `0x08134cec(0x1000b574, 0x40 or 0x81, value)` depending on `0x08133120(0x1000b58c, 6)` (a different parameter group than the synth params). Also found: a separate step gesture recognizer (vtable `0x081ac8a4`, object embedded at `0x10011094`): `0x0813429a` tracks held steps (mask `+0x8`, last step `+0x1c`, time `+0x10`/`+0x18`) and returns tap/double-tap/hold codes; `0x08134170` fires a hold event after 1000 ms. Its caller was not found.
- Release function `0x08144ee8`: for a control that is not combo-capable (`+0x5d4` bit clear) it only clears the held bit (`combo + 8`) and returns 0 (→ normal release path).
- **v6 built (2026-12-16):** press of Shift + step skips `0x081434b4` too (held bit stays clear) and jumps to `0x0814542e`; a second hook at `0x081454be` (`bl 0x08144ee8` in slot 2) skips the release (jump to `0x0814550c`) of any step whose held bit is clear. No RAM flag needed; a step touched before Shift keeps its normal release. 96 bytes appended. **Flashed (2026-12-16): works**: step n → channel n, Arp and Seq are no longer affected by Shift + step. Further tests: **not persistent** after a power cycle (the call `0x081348ac` changes the live value but does not save it; solved in v7). Step touched before Shift: ok. Seq hold view: ok. Channel change while the seq runs: ok. MiniFreak V shows no hardware MIDI output channel.
  - Persistence analysis (2026-12-16): `Settings::set` `0x0815cf80` only stores the int16 at `settings + 0x26 + 2*id` (ids ≤ 0x6f) and returns. The thunk `0x081348ac` is a non-virtual copy of SetSetting `0x081346b0` (same code: Settings::set, then notification of `*(+0x4c)` → `0x081a7844` and `*(+0x48)` → `0x0816534c`, then the per-id handling). So the mod's call does the same as SetSetting; **saving to non-volatile memory is a separate step** (found, see the next point). Device tests (corrected): the "third channel after power cycle" could not be reproduced (withdrawn). **The original firmware saves settings only on confirmation:** changing Output Channel in the Utility menu and leaving it without pressing the Preset/Edit encoder → after a power cycle the last *saved* channel is back. So the mod's change is live but never saved; the save is a separate action of the menu (encoder press). Leaving the menu without the encoder press does **not** save either; only the encoder press does.
  - **Settings save routine found (2026-12-16)** (summary in "Saving the settings" below): the settings storage object is at `0x10010f34` (pointer at `0x10011084 + 0x3c`; 0x10011084 = application object, filled at `0x081474fe`), vtable `0x081ad0fc` (constructed at `0x0814590c`). Slots: +0x0c `0x08141c14` load, +0x20 **`0x081367dc` save(this, 0)**: writes the header into the settings block (synth + 0xa8: u16 id, u16 `0x4106`, u32 `0x21000` | checksum byte), checksum = XOR of all words of the 0x108-byte block, folded to a byte, `^ 0xf7`; then the file-system write through the function pointer `*(0x100000c0)` with the magic `0x1bedc141`. +0x2c `0x08133548` reset to defaults ("Settings are reset"). The stock code calls save(storage, 0) at `0x08165406` (settings listener `0x0816534c`: after every settings change **only if the change-context flags `0x10001100` have bit 0x20**; menu turning does not set it), `0x081658f6` and `0x08189f58` (`0x08189f30`: commit setting 0x30+idx, then save). The exact Utility-menu encoder-press path was not traced.
  - **v7 (2026-12-16):** after `0x081348ac` the wrapper calls save(storage, 0) the same way as `0x08189f58` (`*(0x10011084+0x3c)`, vtable +0x20, r1 = 0). 112 bytes appended; `wrap_release` moves to `0x081b9d24`. **Flashed: the channel survives a power cycle** (proves that `save(storage, 0)` writes the settings persistently).
- **Earlier idea (superseded):** in the press wrapper, when the shortcut fires, still call `0x081434b4` (keeps the held bitset consistent) but set `lr = 0x0814542f` so it returns straight into slot 1's epilogue (normal path skipped). For the release, hook `0x081454be` (`bl 0x08144ee8` in slot 2) the same way: for a step with Shift held, call `0x08144ee8` and return to `0x0814550c`. Edge case: a step pressed **before** Shift and released **while** Shift is held would lose its release in the layers (stuck "held" step); avoiding that needs a RAM flag per swallowed step.

### Code cave search (mod 003 section 2, 2026-12-16)
- `build_mnf.py` can only replace bytes inside the image (same length). Long runs of `00`/`FF` inside the CM4 image were checked:
  - `0x081b985c…`, `0x081b98a0…`, `0x081b9c8c…`: inside the **`.data` initial values** (`0x081b9694…0x081b9ce0`, copied to `0x10000000` at start-up), so in use.
  - `0x081ad712`, `0x081af14a`, `0x081afa02`, `0x081b0bd6`, `0x081b0d02`, `0x081b738e`, `0x081b8e80`: parts of tables (e.g. `0x081b0d02` is inside the CC table, where `FF` = "no CC").
  - **No usable cave inside the image.** The 32 zero bytes after the length field (`0x99ce0…0x99d00` in the file) are too small for the wrapper (52 bytes, see below) and it is unknown whether the updater writes them at all.
- **The `.data` initial values are the last thing in the image** (they end exactly at the length `0x99ce0` = `0x081b9ce0`). Code appended after `0x081b9ce0` does not overlap anything.
- **Nothing in CM4 or CM7 refers to flash after `0x081b9ce0`** (no aligned literal in `0x081b9ce0…0x081fffff`; the few raw hits were instruction encodings).
- **The CM4 never touches the flash controller** (no literal `0x52002000…0x520021ff`), so it cannot write internal flash at run time; littlefs must live on external storage. The CM7 uses `FLASH` only for the latency setting (see `firmware_format.md`). So only the updater writes this area.
- Flash geometry (inferred, 2026-12-16): the firmware reads `DBGMCU_IDCODE` (`0x5C001000`) only for the silicon revision (`>> 16`, compared with `0x1000`/`0x2000`, HAL style), never for the device id, and does not read the flash size register. Indirect evidence: dual core (CM4 + CM7, HSEM), CM4 stack in D2 SRAM via the `0x10000000` alias, CM4 code in bank 2 at `0x08120000` with bank 2 starting at `0x08100000` → STM32H745/747/755/757 with 2 MB flash. All of these have **128 KB sectors**. Not confirmed by reading the chip marking. `0x081b9ce0` is in the sector `0x081a0000…0x081bffff`, which the firmware itself occupies, so ~25 KB (`0x6320` bytes) after the image are in a sector that nothing else can use.
- **Wrapper draft assembled** (v1) with `clang -target thumbv7em-none-eabi` (Apple command line tools): 52 bytes (48 code + 1 literal `0x1000b580`). The two branches to fixed addresses (`bl 0x081348ac`, `b.w 0x08143864`) have to be encoded for the final address; `clang` alone cannot link to absolute addresses (no `ld.lld`), so the encoding is computed by the build tool.
- **Padding rule** checked on all 16 original CM4/CM7 images (1.1.0–5.0.1): payload size = `(length // 32 + 1) * 32`, i.e. 1–32 zero bytes (fx/UI images have no padding). Corrected 2026-12-22, see `firmware_format.md`; the old rule `round_up(length + 8, 32)` differs only for lengths with `length % 32 == 28`.
- **`tools/build_mnf.py` extended (2026-12-16):** `"append": true` patches add bytes at the image end (length field, padding and XOR updated, limit = next 128 KB boundary); hex strings accept `{bl 0x…}`, `{b.w 0x…}`, `{word 0x…}` tokens, encoded for their final address. Checks: mods 001/002 rebuild byte-identical to the tested builds; the branch encoder reproduces all 7631 `bl`/`b.w` instructions of the CM4 image; a trampoline test build (`bl 0x081b9ce0` at `0x081449c4`, appended `b.w 0x08143864`) disassembles as intended; 7 invalid patch files are rejected.
- **Plan:** grow the CM4 image by appending the wrapper at `0x081b9ce0` (update the length field at header offset 8, keep the payload a multiple of 32 bytes, recompute the XOR byte). `info.json` holds no sizes or hashes. **Risk: a longer image has never been tested by us** (the bootloader might limit the size). **Mitigating fact (2026-12-16):** the official images vary in length from version to version, so the update path already handles different sizes:

| Version | CM4 length | CM4 end | CM7 length | CM7 end |
|---|---|---|---|---|
| 1.1.0.1080 | `0x08227c` | `0x081a227c` | `0x050344` | `0x08050344` |
| 2.0.0.1478 | `0x09488c` | `0x081b488c` | `0x059940` | `0x08059940` |
| 2.0.0.1634 | `0x0948c4` | `0x081b48c4` | `0x059940` | `0x08059940` |
| 3.0.0.1959 | `0x095ec0` | `0x081b5ec0` | `0x07f760` | `0x0807f760` |
| 4.0.0.2177 | `0x097530` | `0x081b7530` | `0x07ff40` | `0x0807ff40` |
| 4.0.1.2229 | `0x097678` | `0x081b7678` | `0x07ff40` | `0x0807ff40` |
| 5.0.0.2765 | `0x099cd8` | `0x081b9cd8` | `0x080d48` | `0x08080d48` |
| 5.0.1.2787 | `0x099ce0` | `0x081b9ce0` | `0x080d48` | `0x08080d48` |

The CM4 grew by about 21 KB from 2.0.0 to 5.0.1, and by 8 bytes from 5.0.0 to 5.0.1. The CM7 even crossed a 128 KB boundary (`0x08080000`) with 5.0.0. The load addresses never changed, and the CM4 reset vector (`0x08123771`) has been the same since 2.0.0 (1.1.0: `0x0812370d`). A CM4 that is 4 bytes longer than 5.0.1 is far inside what the official updates already did.
- **Device test 2026-12-16 (`mods/003a_trampoline_test`): successful.** A CM4 image 4 bytes longer than the original was accepted, and the device behaves exactly as before. Recovery paths stay the same. **Correction (2026-12-16):** the hook `0x081449c4` is in `0x0814499c`, which turned out not to be on the hardware path, so this test only proved that a **longer image is accepted and runs normally**. That appended code really runs (and the `bl`/`b.w` encodings are right) was proven later by `mods/003b_path_diagnostic` and mod 003 v3.

## Saving the settings (2026-12-16)
- Settings live only in RAM (`Settings::set` stores the int16 and returns). They are written to the file system (littlefs) as one block by the **settings storage object `0x10010f34`** (pointer at `0x10011084 + 0x3c`, also in the global object table at `0x10000100 + 0x38`), vtable `0x081ad0fc`:
  - `+0x0c` `0x08141c14`: load; `+0x2c` `0x08133548`: reset to defaults ("Settings are reset").
  - **`+0x20` `0x081367dc` = save(this, 0):** writes the header into the settings block at synth + 0xa8 (u16 id, u16 `0x4106`, u32 `0x21000` with a checksum byte = XOR of all words of the 0x108-byte block folded to a byte, `^ 0xf7`), then calls the file-system write `*(0x100000c0)` with the magic `0x1bedc141`. Proven on the device with mod 003 v7 (a channel set by the mod survives a power cycle).
- **When the original firmware saves:** the settings listener `0x0816534c` (called by every SetSetting) calls save only if the change-context flags `0x10001100` have **bit 0x20**. Turning a value in the Utility menu does not set it, so **the menu saves only on the encoder press** (device test: turning alone or leaving the menu does not save). Other callers of save: `0x081658f6`, `0x08189f58` (`0x08189f30`: commit setting 0x30+idx, then save). The exact encoder-press path of the Utility menu was not traced.
- Consequence: a setting changed in RAM without saving is still saved later by **any** save, because save writes the whole block.

## Knob Send CC
- `0x0816c72c(obj, on)` with `obj = 0x1000b9a8` switches a state in `obj` (bit in `obj+0x598` selected by `obj+0x14c`, plus a call to `obj+0x148` vtable `+0x10`). Hypothesis: this is the enable switch for the knob CC output.
- It is called with **`on = 1` if Knob Send CC is on or Local Control is off**, otherwise with 0:
  - listener `0x0816534c`, case id 7 (`0x0816554c`): Knob Send CC on → 1; else Local off → 1; else → 0.
  - case id 6 (`0x081654b0`): Local off → 1; Local on and Knob Send CC on → 1; Local on and Knob Send CC off → no call.
  - same logic at `0x08169e10` (inside a larger function, context open).
  - Both cases first read **`MNF_Edit` param 40** (interface `*(0x081ad7f8)` = `0x1000b58c`, see below) and do nothing if it is set, i.e. (hypothesis) while MiniFreak V is connected.
- So with Local Control **Off**, the knobs send CCs even if Knob Send CC is off. That makes sense: otherwise the panel would do nothing at all.
- **Confirmed on the device (2026-12-16, MiniFreak V closed, Cutoff knob):** Local On + KSC On → CC sent; Local On + KSC Off → nothing; Local Off + KSC On → sent; **Local Off + KSC Off → sent**. MIDI Seq/Synth was left at its normal value (not involved in the code).

## Parameter group interfaces of the synth object
The synth object `0x1000a648` implements one small interface per parameter group at `+0xf10…+0xf48` (vtables `0x081acec8 + 0x18*k`, each with `+0x08` = set, `+0x0c` = get, offset-to-top in front):

| Offset | Object | Group (from the log string of the getter) |
|---|---|---|
| `+0xf10` | `0x1000b558` | `Preset::get(eFXParams)` |
| `+0xf14` | `0x1000b55c` | `Preset::get(eCtrlParams)` |
| `+0xf18` | `0x1000b560` | `Preset::get(eSeqParams)` |
| `+0xf1c`/`+0xf20` | `0x1000b564`/`0x1000b568` | `eSeqStepParams` |
| `+0xf24`/`+0xf28` | `0x1000b56c`/`0x1000b570` | `eSeqAutomParams` |
| `+0xf2c` | `0x1000b574` | `Preset::get(eShaperParams)` |
| `+0xf38` | `0x1000b580` | **`Settings`** (pointer at `0x081ad814`) |
| `+0xf44` | `0x1000b58c` | **`MNF_Edit`** (pointer at `0x081ad7f8`) |
| `+0xf30`, `+0xf34`, `+0xf3c`, `+0xf40`, `+0xf48` | | not identified |

Host IDs (`group << 12 | index`), from the "get value by ID" function `0x08133418`: 1 = synth, 2 = FX, 3 = shaper, 4 = ctrl, 5 = seq, 6 = seq step, 7 = array at synth `+0x6a` (unknown), 8 = seq automation, 9 = settings.

## `MNF_Edit` (edit / UI state parameters)
- 51 `int16` values at `synth + 4` (ids 0–50, `cmp #0x32`). Get `0x08133120`, set **`0x08139990`** (vtable `0x081ad000`); SetEdit stores the value and calls listeners via the global object table (`+0x48` → `0x081698dc`, …). The inlined copy in `0x0813a310` (below) shows the full list: `+0x48` → `0x081698dc`, `+0x24` → `0x08160f7c`, `+0x18` → `0x0819d55c`, `+0x0c` → `0x0815d5b8`, `+0x08` → router `0x08160418`.
- **Edit param 40** is written by `0x0813a310(state)`, a callback installed at `0x08145a88` (next to the host link setup): `state == 0` → 40 = `0x7fff`; `state == 1` → resets the host connection object `0x100048b0` (`+0` = 0, `+0x30` = 0), calls `0x0814beb4` and `0x08149ea8`, and sets 40 = 0; other states → 0. Readers: only the two Knob Send CC cases (`0x081654ba`, `0x08165556`) and, via the listener, router flag `+0x29`.
- **Hypothesis: edit param 40 = "MiniFreak V connected".** It fits the manual ("incoming CCs are ignored while connected to MiniFreak V") and the host link, but the meaning of `state` is not proven yet. **Strong support (2026-12-22):** entry 40 of the edit name table `0x081b24f0` is `VST_IsConnected`. The code at `0x081797e4` indexes this table without an offset.

## `GetParamFlags` at `0x0813c8cc`
A switch (`tbb` at `0x0813c8d6`) over param 1–223. The return value is a constant or a byte from the table `0x081ac120`. The values per parameter are in `synth_params_5_0_1.md`.

## Synth parameters: number → name
- The complete list is in **`synth_params_5_0_1.md`**, generated by `tools/param_names.py` from the table at `0x081b25a0`. The firmware reads it with index `param - 1` and the bound `0xDE` (e.g. `0x081724da`, `0x08179c8c`).
- The indexing is confirmed several times:
  - 1–10 = oscillator 1, 11–20 = oscillator 2. The flags are identical.
  - 86 = Vibrato Depth and 202 = Vib Rate. These are the two numbers hard-coded in the code.
  - 209–223 = 3 × 5 MxCtrl Val/Dest/Amount. The flags match exactly.
- Important numbers:
  - 24 Filter Type, 25 Cutoff, 26 Reso, 27 Env Amt
  - 29–32 Attack/Decay/Sustain/Release
  - 79 Voicing
- **87–186 have no name.** 96–186 are 91 = 7 × 13 entries. Hypothesis: the **modulation matrix**.
- **Param 0 has no name.** "Favorites Page" (`0x081b259c`) is entry 43, the last one, of the `MNF_Edit` name table `0x081b24f0` directly before it. So 120 synth parameters have names (corrected 2026-12-22, issue #1).

## Ghidra names in the CM4 project (assigned)
`Reset_Handler`, `SystemInit`, `main`, `Preset_set_Synth`, `Preset_get_Synth`, `Preset_set_FX`, `Log_WriteStr`, `Log_WriteInt`, `SetSynthParam`, `GetParamFlags`
