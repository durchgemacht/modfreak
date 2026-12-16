# Recovery: how to rescue a MiniFreak

> Independent research, not affiliated with or endorsed by Arturia. Arturia and MiniFreak are trademarks of Arturia; the firmware is © Arturia and is not included here. Flashing modified firmware is at your own risk and may void your warranty.

Research as of 2026-12-11. The sources are forum reports by users. The official Arturia support articles could not be fetched by Claude (HTTP 403), so read them yourself in a browser if needed.

## Known
- **Bootloader mode:** device off, hold **Shift + Octave down**, switch on. Then start the firmware update over USB with MiniFreak V ("upload from file"). Several users rescued bricked devices this way.
- **Tips from successful rescues:**
  - Connect directly to a USB port of the computer, without a hub. In one case a front port helped instead of a rear port.
  - If an update hangs, restart the software or the computer, do not switch off the device.
  - Use the firmware file from the Arturia site and the current MiniFreak V.
- **Not every case was recoverable:** in 2024, after FW 2.0, there were boot loops without bootloader access and without USB. Those devices went to Arturia via RMA. Which chip was affected is unknown.
- **Downgrade:** one user managed 2.0 → 1.1 after many attempts. Arturia advises against it.
- **SWD/BOOT0:** not publicly documented. The teardown thread has only photos, without component details.
- **Community:** there is no custom firmware for the MiniFreak. For the MicroFreak there is "SuperFreaker" (2026, unofficial, beta).

## Comparison with the firmware analysis (hypotheses)
- The bootloader is not in the update package and is therefore not overwritten by updates. A candidate for its location is `0x08100000–0x0811FFFF`, i.e. 128 KB directly before the CM4 image. The H7 can boot from there via option bytes.
- Shift/Octave is probably read by a UI controller (ui_matrix/ui_kbd). If its firmware is broken, the key combination may no longer work. → **For now mod only CM4/CM7, never the ui_\* images.**
- The only known check is the XOR sum in the header. **Practical test 2026-12-12:** a modified CM4 image with a correct XOR sum is accepted (`mods/001_label_test`). So there is no signature check.

## Procedure before the first mod
1. ~~Dress rehearsal~~ **done 2026-12-12:** both paths work with the original 5.0.1, the normal path and the button path (see below).
2. Apply mods only to CM4/CM7, always keep the originals at hand.
3. Optional later: open the device (warranty!) and look for SWD pads on the H7. With an ST-Link (about €20–30) there is then a rescue path that does not depend on the bootloader.

## Firmware file for restoring
The official 5.0.1 download is a `.zip`. A copy renamed to `minifreak__5_0_1.mnf` has identical contents (SHA-256 `24d4adcd…aeb27`).
- Downloaded via right-click → "Download Linked File". A normal click yields a folder, because the browser unpacks automatically.
- The 8 files are byte-identical to the unpacked package `minifreak__5_0_1/`.
- The structure is the same as the 2.0.0 `.mnf`: files sit at the top level, without subfolders, uncompressed ("Stored").
- **MiniFreak V only accepts the extension `.mnf`.** Confirmed on 2026-12-12: it did not work with `.zip`, but did after renaming.

## Tested on 2026-12-12
### 1. Normal path
The device runs normally. MiniFreak V → Firmware Update → "Upload from file" → `.mnf`. Worked. This path needs working firmware, because the app first sends the device into update mode by command (assumption).
- Observed later (2026-12-16, mod 003 builds): during the transfer on the normal path **the display stays dark**. The text "MiniFreak Algorithmic Synthesizer" belongs to the button path (start screen, see below), not to the normal path. A dark display during a normal-path update is therefore expected; wait for "Update Successful" and the reboot.

### 2. Button path (emergency path)
1. Device off, hold **Shift + Octave down**, switch on. The display shows **"MiniFreak Algorithmic Synthesizer"**, i.e. no dedicated bootloader screen. The buttons were held for about 10 s. The minimum time needed is unknown.
2. Start MiniFreak V. The device is recognized; the update dialog shows **"Your Current Firmware Version: unknown"** and 5.0.1 as "Latest Available".
   → In button mode the device reports no version. This fits the idea that not the normal firmware but a separate bootloader is running.
3. "Upload from file" → original `minifreak__5_0_1.mnf`. During the transfer **the LEDs "Assign 1", "Sound Edit" and "Save" blink**.
4. MiniFreak V reports "Update Successful" and "Please wait until device reboot…". **The reboot takes about 1 minute.** After that everything is normal.
   - Hypothesis, not proven: during this minute the secondary processors (fx, ui_*) are written.
   - Conclusion: wait at least 1–2 minutes, do not switch off early.

### Observation: "UPDATE REQUIRED" right after the update (2026-12-12)
- At the end of the transfer of **mod 001** (the device had already rebooted), MiniFreak V showed **"UPDATE REQUIRED"**, with "Your Current: 5.0.1", "Latest: 5.0.1" and the bar "Please wait until device reboot… (100.0%)".
- After **unplugging and replugging the USB cable** once, it showed "Your MINIFREAK is up to date".
- Interpretation (assumption): the app did not notice the reboot or the new connection and shows a stale state. Only after replugging does it query the device again. No sign of a problem.
- MiniFreak V reads the version from the device (5.0.1). We did not change the version string in the mod, and the app does not detect the mod.
- Open: whether the same happens with the original. With the button path and the original, "Update Successful" appeared instead.

### General precautions
- Computer on mains power, sleep off, USB direct without a hub, close other Arturia programs.
- Back up presets via MiniFreak V before larger experiments.
- If something gets stuck: do **not** switch off the device. Restart MiniFreak V or the computer and try again. Then try a different USB port. If nothing helps, use the button path, and as a last resort Arturia support.

## Sources
- [Arturia forum: Minifreak attempted firmware update … possibly bricked (Dec. 2025)](https://forum.arturia.com/t/minifreak-attempted-firmware-update-3-x-o-4-01-possibly-bricked-minifreak-h-w-dec-20-2025/8780)
- [Arturia forum: Help, my unit is bricked](https://forum.arturia.com/t/help-my-unit-is-bricked/3720)
- [Arturia forum: My MiniFreak is rendered useless after attempted firmware update](https://forum.arturia.com/t/my-minifreak-is-rendered-useless-after-attempted-firmware-update/5190)
- [Arturia forum: Is it safe to rollback MiniFreak firmware?](https://forum.arturia.com/t/is-it-safe-to-rollback-minifreak-firmware/2649)
- [Arturia forum: This is what Minifreak looks like from the inside](https://forum.arturia.com/t/this-is-what-minifreak-looks-like-from-the-inside/5539)
- [Arturia Support: Firmware updates failures – What can I do](https://support.arturia.com/hc/en-us/articles/19388096110364-Firmware-updates-failures-What-can-I-do) (not read, 403)
- [Arturia Support: Firmware updates procedures](https://support.arturia.com/hc/en-us/articles/19308012283036-Firmware-updates-procedures) (not read, 403)
- [Arturia Support: MiniFreak V Firmware Update](https://support.arturia.com/hc/en-us/articles/7751065855900-MiniFreak-V-Firmware-Update) (not read)
- [SynthAnatomy: SuperFreaker for the MicroFreak](https://synthanatomy.com/2026/10/superfreaker-a-custom-firmware-for-the-arturia-microfreak-with-effects-and-more.html)
- [GearNews: Third-party hacks for synths](https://www.gearnews.com/third-party-hacks-synth/)
