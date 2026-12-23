# Mods: slots and combinations

> Independent research, not affiliated with or endorsed by Arturia. Arturia and MiniFreak are trademarks of Arturia; the firmware is © Arturia and is not included here. Flashing modified firmware is at your own risk and may void your warranty.

## Combining mods
`tools/build_mnf.py` accepts several patch files and builds them into one package:
```bash
python3 -I tools/build_mnf.py <official-5.0.1-package> mods/002_osc_page_layout/patch.json mods/003_midi_channel_shortcut/patch.json <output-folder>/minifreak_5_0_1_mod002+003.mnf
```
- Before anything is written, the tool checks that no two patches touch the same byte (in place or in appended code). Overlapping mods cannot be combined and the build stops.
- The order of the patch files does not matter: replace patches are applied first, appended code in address order. Both orders give the same file.
- Two mods that do not overlap can still interfere at run time (e.g. both hooking the same behaviour in different places). Therefore only combinations that were **tested on the device** are listed as tested below.

## Slots for appended code
Code appended to the CM4 image gets a **fixed address (slot)** per mod, so that mods with appended code can be combined without moving code. A mod's slot never changes once published. If a mod with a lower slot is not part of a build, the tool fills the gap with zero bytes (never executed).

The original 5.0.1 CM4 image ends at `0x081b9ce0`. The appended code must stay below `0x081c0000` (end of the assumed 128 KB flash sector), which leaves 25 KB.

| Slot | Mod | Size | Notes |
|---|---|---|---|
| `0x081b9ce0`–`0x081b9d7f` | 003_midi_channel_shortcut | 160 bytes | v7: 112 bytes |
| `0x081b9d80`– | free | | next mod with appended code starts here (address and size multiples of 4) |

The test mods 003a and 003b also use `0x081b9ce0`; they are not meant to be combined with anything.

## Tested builds
All for firmware 5.0.1.2787. SHA-256 of the built `.mnf` (the build is deterministic, so your build must give the same hash).

| Mods | SHA-256 | Status |
|---|---|---|
| 002 (v3) | `42c0c78f70bf05fec71f7ebaa3a97bec96276d02975982943aab786f5513e0f5` | tested on the device |
| 003 (v9) | `578b76e82e0b295facf4bbb9a1a29f86090f2421c48c28685c4e3f40f49b8b2b` | tested on the device |
| 002 (v3) + 003 (v9) | `8294714621575bff05194210f9fd4da66aadde48fa4a829e615f68254612d4a8` | tested on the device (Shift + step channel with pop-up incl. power cycle) |

The same list in machine-readable form is [builds.json](builds.json), together with the SHA-256 of the official package. The web patcher in `docs/`, published at [durchgemacht.github.io/modfreak](https://durchgemacht.github.io/modfreak/), offers only these combinations and refuses to download a result with any other hash. When a mod or a build changes:

1. update `builds.json` (and this table),
2. regenerate the site data: `python3 -I tools/build_site_data.py` (writes `docs/mods.json`),
3. check the web patcher against the tested builds: `node tools/check_web_patcher.js <official-5.0.1-package> [<build_mnf.py output> …]`.
