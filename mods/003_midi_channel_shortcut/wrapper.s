@ SPDX-License-Identifier: MIT
@ Mod 003: Shift + seq step 1-16 sets the MIDI output channel 1-16.
@ v6: the normal step action of that touch is skipped (press and release).
@ v7: the settings are saved right after the change (as the menu's encoder
@ press does), so the channel survives a power cycle.
@ v8: a short pop-up shows the new channel.
@ v9: number on a second line, title padded with spaces (constant box width).
@ Appended to the CM4 image at 0x081b9ce0. Two calls are redirected:
@   0x08145402 (in the UI press method 0x081453d8):   bl 0x081434b4 -> bl wrap_press
@   0x081454be (in the UI release method 0x08145494): bl 0x08144ee8 -> bl wrap_release
@ Entry of both: r0 = ui + 4 (combo object), r1 = control id; the control's
@ value is already stored at ui + 0x60c + 2*id. Seq steps: id 70 = step 1 ...
@ id 55 = step 16. 0x081434b4 sets the control's bit in the held bitset
@ combo + 8 (word id/32); 0x08144ee8 clears it on release for non-combo
@ controls such as the steps.
@ Branches to fixed firmware addresses are {bl}/{b.w} tokens in patch.json
@ (clang cannot link them).
.syntax unified
.thumb
wrap_press:
  push    {r0, r1, r2, lr}
  rsb.w   r3, r1, #70            @ r3 = step - 1 for ids 70..55
  cmp     r3, #15
  bhi     1f
  add.w   r2, r0, r1, lsl #1
  ldrsh.w r2, [r2, #0x608]       @ value of this control (ui + 0x60c + 2*id)
  cbz     r2, 1f                 @ 0 = not pressed
  ldrsh.w r2, [r0, #0x656]       @ control 39 = Shift (ui + 0x65a)
  cbz     r2, 1f                 @ Shift not held
  lsls    r2, r3, #11            @ step n -> channel n: 2048*(n-1) + 1024
  add.w   r2, r2, #0x400
  ldr     r0, =0x1000b580        @ Settings interface
  movs    r1, #1                 @ setting 1 = Output Channel
  bl      settings_set           @ 0x081348ac
  @ Save the settings like the firmware does after a confirmed change
  @ (e.g. 0x08189f58): storage = *(0x10011084 + 0x3c) (= 0x10010f34),
  @ vtable slot +0x20 = save(storage, 0) (0x081367dc): checksum over the
  @ 0x108-byte settings block, then file-system write.
  ldr     r0, =0x10011084        @ application object
  ldr     r0, [r0, #0x3c]        @ settings storage object
  ldr     r3, [r0]
  ldr     r3, [r3, #0x20]        @ save
  movs    r1, #0
  blx     r3
  @ Show the firmware's own text pop-up (3 s), like its callers do
  @ (e.g. "Pasted %d steps" at 0x081895ca): sprintf into a stack buffer, then
  @ popup(*(0x10011084 + 0xc), text, 0). The text is copied, so the buffer
  @ may go away afterwards.
  ldr     r2, [sp, #4]           @ saved r1 = control id
  rsb.w   r2, r2, #71            @ channel 1-16
  sub     sp, #16                @ longest text: 10 characters + NUL
  adr     r1, popup_fmt
  mov     r0, sp
  bl      sprintf                @ 0x0812c7b0
  ldr     r0, =0x10011084
  ldr     r0, [r0, #0xc]         @ screen manager
  mov     r1, sp
  movs    r2, #0                 @ 0 = 3000 ms variant
  bl      popup                  @ 0x0817dfe4
  add     sp, #16
  pop.w   {r0, r1, r2, lr}
  @ Swallow the press: skip 0x081434b4 (so the step's held bit stays clear)
  @ and the normal press path; continue at the epilogue of 0x081453d8
  @ (add sp, #0x10; pop.w {r4-r8, pc}).
  b.w     press_epilogue         @ 0x0814542e
1:
  pop.w   {r0, r1, r2, lr}
  b.w     button_press           @ 0x081434b4, original press handling

wrap_release:
  rsb.w   r3, r1, #70
  cmp     r3, #15
  bhi     2f                     @ not a seq step
  lsrs    r3, r1, #5
  add.w   r3, r0, r3, lsl #2
  ldr     r3, [r3, #8]           @ held bitset word of this control
  and     r12, r1, #31
  lsr.w   r3, r3, r12
  lsls    r3, r3, #31            @ bit -> N flag
  bmi     2f                     @ held: the press went through, release normally
  @ Held bit clear: this step's press was swallowed by wrap_press, so swallow
  @ the release too: skip 0x08144ee8 and the normal release path; continue at
  @ the epilogue of 0x08145494 (add sp, #0x1c; pop {r4-r7, pc}).
  b.w     release_epilogue       @ 0x0814550c
2:
  b.w     button_release         @ 0x08144ee8, original release handling
.ltorg
.balign 4
popup_fmt:
  .asciz  " Midi CH \n%d"
.balign 4
