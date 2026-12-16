# CM4 (controls, presets, parameters), firmware 5.0.1

> Independent research, not affiliated with or endorsed by Arturia. Arturia and MiniFreak are trademarks of Arturia; the firmware is © Arturia and is not included here.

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
| `0x081b259c` | **Synth parameter names** (224 entries, see below) |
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
`r6 = obj` (`0x1000b9a8`), `r5 = *(0x081ad830)` = `0x10011084` (a UI object built at runtime; `+0x04`, `+0x0c` = display object, `+0x30`, `+0x64` are sub-objects). Flow:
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
- **Undocumented:** param 207 (Filter FM) → **CC 79** is in the firmware table but not in the manual.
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
A table of pointers to the firmware's main objects, initialised from `.data` (values in 5.0.1, `+0x00` = `0x10001778` … `+0x48` = `0x1000b9a8`). `SetSynthParam` reaches all its helpers through it (`r5 = 0x10000100`). Used offsets: `+0x14`, `+0x18`, `+0x24` (listeners), `+0x30`, `+0x3c`, `+0x44`, `+0x48`.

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
- **SetSetting `0x081346b0`** (like `SetSynthParam`): `Settings::set`, then for ids 9–17 apparently a write into SRAM4 for the CM7 (same handshake via `+0x5eb`/`+0x5f3`; not fully traced), listeners `*(0x10000100+0x4c)` → `0x081a7844` (ids `0x20–0x2c`) and `+0x48` → `0x0816534c` (ids 4–32), special messages for ids 9, 10, `0x12`, `0x21` via `+0x44`, "changed" byte, **forwarding to the host with ID `id | 0x9000`** (group 9, same echo check as for synth params), ids 1/3/`0x24` (Output Channel, MIDI To, Program Change) go to the MIDI output object `*(0x10000100+0x2c)` = `0x10008db4`, and finally listeners `+0x24` → `0x08160dc8`, `+0x1c` → `0x08158af8`, `+0x18` → `0x0819c6f4`, `+0x08` → `0x081603ec`.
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

## Knob Send CC
- `0x0816c72c(obj, on)` with `obj = 0x1000b9a8` switches a state in `obj` (bit in `obj+0x598` selected by `obj+0x14c`, plus a call to `obj+0x148` vtable `+0x10`). Hypothesis: this is the enable switch for the knob CC output.
- It is called with **`on = 1` if Knob Send CC is on or Local Control is off**, otherwise with 0:
  - listener `0x0816534c`, case id 7 (`0x0816554c`): Knob Send CC on → 1; else Local off → 1; else → 0.
  - case id 6 (`0x081654b0`): Local off → 1; Local on and Knob Send CC on → 1; Local on and Knob Send CC off → no call.
  - same logic at `0x08169e10` (inside a larger function, context open).
  - Both cases first read **`MNF_Edit` param 40** (interface `*(0x081ad7f8)` = `0x1000b58c`, see below) and do nothing if it is set, i.e. (hypothesis) while MiniFreak V is connected.
- So with Local Control **Off**, the knobs send CCs even if Knob Send CC is off. That makes sense: otherwise the panel would do nothing at all. Not checked on the device yet.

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
- **Hypothesis: edit param 40 = "MiniFreak V connected".** It fits the manual ("incoming CCs are ignored while connected to MiniFreak V") and the host link, but the meaning of `state` is not proven yet.

## `GetParamFlags` at `0x0813c8cc`
A switch (`tbb` at `0x0813c8d6`) over param 1–223. The return value is a constant or a byte from the table `0x081ac120`. The values per parameter are in `synth_params_5_0_1.md`.

## Synth parameters: number → name
- The complete list is in **`synth_params_5_0_1.md`**, generated by `tools/param_names.py` from the table at `0x081b259c`.
- The indexing is confirmed several times:
  - 1–10 = oscillator 1, 11–20 = oscillator 2. The flags are identical.
  - 86 = Vibrato Depth and 202 = Vib Rate. These are the two numbers hard-coded in the code.
  - 209–223 = 3 × 5 MxCtrl Val/Dest/Amount. The flags match exactly.
- Important numbers:
  - 24 Filter Type, 25 Cutoff, 26 Reso, 27 Env Amt
  - 29–32 Attack/Decay/Sustain/Release
  - 79 Voicing
- **87–186 have no name.** 96–186 are 91 = 7 × 13 entries. Hypothesis: the **modulation matrix**.
- Param 0 is called "Favorites Page", probably not a real synth parameter.

## Ghidra names in the CM4 project (assigned)
`Reset_Handler`, `SystemInit`, `main`, `Preset_set_Synth`, `Preset_get_Synth`, `Preset_set_FX`, `Log_WriteStr`, `Log_WriteInt`, `SetSynthParam`, `GetParamFlags`
