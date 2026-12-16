@ SPDX-License-Identifier: MIT
@ Mod 003b (diagnostic): find out which press path the panel buttons use.
@ Appended to the CM4 image at 0x081b9ce0. Four call sites of the button
@ press function 0x081434b4 are redirected to four entries below. When a seq
@ step button (control ids 55..70) is pressed, each entry sets the MIDI output
@ channel to its own marker, then continues with 0x081434b4 unchanged:
@   entry_slot1  (bl at 0x08145402, UI vtable slot 1)        -> channel 2
@   entry_evt0   (bl at 0x08145280, combo object event fn 0) -> channel 3
@   entry_evt3   (bl at 0x08145294, combo object event fn 3) -> channel 4
@   entry_pedal  (bl at 0x081a7e58, analog button callback)  -> channel 5
@ 0x081434b4 only uses r0/r1; r0-r2 and lr are preserved anyway.
@ Branches to fixed firmware addresses are {bl}/{b.w} tokens in patch.json.
.syntax unified
.thumb
entry_slot1:
  push    {r0, r1, r2, lr}
  movw    r2, #(1*2048 + 1024)     @ channel 2
  b       common
entry_evt0:
  push    {r0, r1, r2, lr}
  movw    r2, #(2*2048 + 1024)     @ channel 3
  b       common
entry_evt3:
  push    {r0, r1, r2, lr}
  movw    r2, #(3*2048 + 1024)     @ channel 4
  b       common
entry_pedal:
  push    {r0, r1, r2, lr}
  movw    r2, #(4*2048 + 1024)     @ channel 5
common:
  sub.w   r3, r1, #55              @ seq step buttons are ids 55..70
  cmp     r3, #15
  bhi     1f
  ldr     r0, =0x1000b580          @ Settings interface
  movs    r1, #1                   @ setting 1 = Output Channel
  bl      settings_set             @ 0x081348ac
1:
  pop.w   {r0, r1, r2, lr}
  b.w     button_press             @ 0x081434b4
.ltorg
