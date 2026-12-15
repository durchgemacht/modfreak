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
  2. `flags = GetParamFlags(param)`. With flag `0x10` the value is taken unchanged, with `0x08` it is halved. Otherwise the code jumps to `0x0813cae0` (not investigated yet).
  3. Waits for `SRAM4+0x5f4 == 0`, sets the flags `+0x5ec`/`+0x5f4` and writes **`*(int16_t*)(0x3800000C + 2*param) = value`**. Then it releases the flags again.
  4. Calls `0x08167684` with {param, value}. Purpose unknown.
  5. Special case **79 (Voicing)**: additionally a message `16 4F …` is sent via an object.
  6. Sets a "changed" flag and compares `param | 0x1000` with `0x10001720`. Probably forwarding to the outside (MIDI?), not investigated yet.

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
