; controls.i - commands of the player (Wing Commander II) : stick on the keyboard, mouse, throttle, afterburner, to the bit
; like the original (model : tools-py/wc/flight.py, "commands of the player"). After flight.i ; a5 = state.

STICK_P		equ	$440E		; notches of the stick, -9..9 : pitch, yaw, roll
STICK_Y		equ	$4410
STICK_R		equ	$4412
KEY		equ	$43C0		; key of the step (byte, PC code ; bit 7 : released), the previous one at +1
SHIFTS		equ	$D148		; bits 6-7 : Shift
CURSOR_USED	equ	$DC
CURSOR		equ	$CFDE		; x, y
CURSOR_STEP	equ	$D0F0		; its copy (the original's A328 points to it)
VIEW		equ	$BD38		; rectangle x0, y0, x1, y1
DAMAGE		equ	$468D		; bytes
E_RANDOM3	equ	$A904		; low word, high word

; Cursor at the centre of the view (0x12e0b). Destroys d0, d1.
centre_cursor:
	move.w	VIEW(a5),d0
	add.w	VIEW+4(a5),d0
	ext.l	d0
	divs.w	#2,d0
	move.w	VIEW+6(a5),d1
	add.w	VIEW+2(a5),d1
	ext.l	d1
	divs.w	#2,d1
	move.w	d0,CURSOR(a5)
	move.w	d1,CURSOR+2(a5)
	move.w	d0,CURSOR_STEP(a5)
	move.w	d1,CURSOR_STEP+2(a5)
	rts

; Stick on the keyboard (0x5e67) : arrows, "." "," Del Ins (roll), keypad 7 9 1 3 (diagonals), 5 (centre) ; Shift : notch
; 9 ; at 9 the notch alternates 8 / 9 while the key stays down.
stick_keyboard:
	move.b	KEY(a5),d5
	moveq	#0,d6			; second key
	lea	.diag(pc),a0
.dg:	move.b	(a0)+,d0
	beq.s	.one
	cmp.b	d5,d0
	beq.s	.dg1
	addq.l	#2,a0
	bra.s	.dg
.dg1:	move.b	(a0)+,d5
	move.b	(a0)+,d6
.one:	move.b	d5,d0
	bsr.s	.axis
	move.b	d6,d0
	bne.s	.axis
	rts
.axis:	cmp.b	#$4c,d0			; keypad 5
	bne.s	.a0
	bsr	centre_cursor
	clr.w	STICK_R(a5)
	clr.w	STICK_P(a5)
	clr.w	STICK_Y(a5)
	rts
.a0:	lea	.axes(pc),a0
.a1:	move.w	(a0)+,d1		; key, way
	beq.s	.f			; (unknown key)
	move.w	(a0)+,d2
	move.w	d1,d3
	ext.w	d3
	lsr.w	#8,d1
	cmp.b	d0,d1
	bne.s	.a1
	clr.w	CURSOR_USED(a5)
	move.w	(a5,d2.w),d4
	muls.w	d3,d4			; v
	tst.w	d4
	bpl.s	.a2
	moveq	#0,d4			; opposite way : centre
	bra.s	.a5
.a2:	move.w	SHIFTS(a5),d1
	and.w	#$c0,d1
	beq.s	.a3
	moveq	#9,d4
.a3:	cmp.w	#9,d4
	blt.s	.a4
	tst.b	KEY+1(a5)		; (previous : bit 7 = released)
	bmi.s	.a4
	subq.w	#1,d4
	bra.s	.a5
.a4:	addq.w	#1,d4
.a5:	muls.w	d3,d4
	move.w	d4,(a5,d2.w)
.f:	rts
.diag:	dc.b	$47,$48,$4b, $49,$48,$4d, $4f,$50,$4b, $51,$50,$4d, 0
	even
.axes:	dc.w	$4801,STICK_P, $50ff,STICK_P, $4d01,STICK_Y, $4bff,STICK_Y
	dc.w	$3401,STICK_R, $5301,STICK_R, $33ff,STICK_R, $52ff,STICK_R, 0

; Rotation speeds of the player from the stick (0x6169) : maximum of the class x notch / 8 ; state 8 (spin), 5D8E = -1 :
; end if the three maxima exceed the speeds, else the stick brakes.
rotations_player:
	moveq	#0,d0
	bsr	flight_object
	cmp.w	#8,O_STATE(a5)
	bne.s	.n
	cmp.w	#-1,O_SPIN(a5)
	bne.s	.f
	move.w	C_YAW(a4),d0
	cmp.w	O_YAW(a5),d0
	ble.s	.brake
	move.w	C_PITCH(a4),d0
	cmp.w	O_PITCH(a5),d0
	ble.s	.brake
	move.w	C_ROLL(a4),d0
	cmp.w	O_ROLL(a5),d0
	ble.s	.brake
	move.w	#-1,O_STATE(a5)
	rts
.brake:	move.w	STICK_Y(a5),d0
	sub.w	d0,O_YAW(a5)
	move.w	STICK_P(a5),d0
	sub.w	d0,O_PITCH(a5)
.f:	rts
.n:	move.w	C_PITCH(a4),d0
	muls.w	STICK_P(a5),d0
	ext.l	d0
	divs.w	#8,d0
	move.w	d0,O_PITCH(a5)
	move.w	C_YAW(a4),d0
	muls.w	STICK_Y(a5),d0
	neg.w	d0
	ext.l	d0
	divs.w	#8,d0
	move.w	d0,O_YAW(a5)
	move.w	C_ROLL(a4),d0
	muls.w	STICK_R(a5),d0
	neg.w	d0
	ext.l	d0
	divs.w	#8,d0
	move.w	d0,O_ROLL(a5)
	rts

; d0.w = system k -> d0 != 0 if it fails at this step (0x9b97) : damage squared > random from 0 to 15 of the other generator
; (0x16aaa : e = 3 e + (low word << 16), its high word). Destroys d1, d2.
damaged:
	move.b	DAMAGE(a5,d0.w),d0
	ext.w	d0
	muls.w	d0,d0
	move.w	E_RANDOM3+2(a5),d1
	swap	d1
	move.w	E_RANDOM3(a5),d1
	move.l	d1,d2
	add.l	d1,d1
	add.l	d2,d1
	swap	d2
	clr.w	d2
	add.l	d2,d1
	move.w	d1,E_RANDOM3(a5)
	swap	d1
	move.w	d1,E_RANDOM3+2(a5)
	and.w	#15,d1
	cmp.w	d0,d1
	scs	d0
	ext.w	d0
	rts

; d0.w = n : set point of the player + n x 256, n - 2 if the engine fails (0x300c7), with its noise every 3 steps.
throttle:
	move.w	d0,-(sp)
	moveq	#0,d0
	bsr	flight_object
	moveq	#0,d0
	bsr.s	damaged
	beq.s	.a
	subq.w	#2,(sp)
	move.w	$43c3(a5),d0
	ext.l	d0
	divs.w	#3,d0
	swap	d0
	tst.w	d0
	bne.s	.a
	FLIGHT_PLAY	$558
.a:	move.w	(sp)+,d0
	ext.l	d0
	lsl.l	#8,d0
	bra	flight_setpoint

; Tab (0x30117) : fuel left, engine not failing : afterburner for 8 steps, extended by 2 when 1 or 2 are left.
afterburner_key:
	tst.l	O_FUEL(a5)
	ble.s	.f
	moveq	#0,d0
	bsr	damaged
	bne.s	.wrong
	moveq	#8,d1
	cmp.w	#1,O_STATE(a5)
	bne.s	.go
	move.w	O_TIMER(a5),d0
	beq.s	.go
	cmp.w	#2,d0
	bgt.s	.f
	moveq	#2,d1
.go:	moveq	#0,d0
	bsr	flight_afterburner
	ifd	FLIGHT_SOUNDS
	tst.l	$c41a(a5)		; its sound : at its start, and at the step 0 (the original meant every 8 steps)
	beq.s	.s
	tst.w	$43c3(a5)
	bne.s	.f
.s:	move.w	#$5a0,d0
	moveq	#$7f,d1
	moveq	#$40,d2
	moveq	#0,d3
	moveq	#1,d4
	bsr	snd_play
	move.l	d0,$c41a(a5)
	endc
.f:	rts
.wrong:	FLIGHT_PLAY	$558
	rts

; d0.w = buttons, d1.w, d2.w = x, y of the cursor : mouse (0x62fa) : yaw and pitch ; right button, except during the
; afterburner : roll, and the throttle by - notch y / 2.
mouse:
	movem.w	d0-d2,-(sp)
	tst.w	CURSOR_USED(a5)
	bne.s	.a
	bsr	centre_cursor
	move.w	#1,CURSOR_USED(a5)
	move.w	#2,MOUSE_D0FF(a5)
.a:	movem.w	(sp)+,d0-d2
	move.w	d1,CURSOR_STEP(a5)
	move.w	d2,CURSOR_STEP+2(a5)
	move.w	d0,d7
	lea	VIEW(a5),a0
	move.w	d1,d3			; gap from the centre (x : + 1)
	move.w	4(a0),d0
	sub.w	(a0),d0
	ext.l	d0
	divs.w	#2,d0
	sub.w	d0,d3
	addq.w	#1,d3
	lea	$ee(a5),a1
	bsr	.notch
	move.w	(a0),d3
	move.w	4(a0),d4
	bsr	.edges
	move.w	d0,d6			; notch x
	move.w	d2,d3
	move.w	6(a0),d0
	sub.w	2(a0),d0
	ext.l	d0
	divs.w	#2,d0
	sub.w	d0,d3
	lea	$fa(a5),a1
	bsr	.notch
	move.w	2(a0),d3
	move.w	6(a0),d4
	move.w	d2,d1
	bsr	.edges			; d0 = notch y
	btst	#1,d7
	beq.s	.nob
	cmp.w	#1,O_STATE(a5)
	beq.s	.nob
	move.w	#1,$ec(a5)
	move.w	d6,$10c(a5)
	move.w	d6,STICK_R(a5)
	neg.w	d0
	move.w	d0,$10e(a5)
	ext.l	d0
	divs.w	#2,d0
	bra	throttle
.nob:	clr.w	STICK_R(a5)
	cmp.w	#1,$ec(a5)		; button just released : centre
	bne.s	.st
	clr.w	$ec(a5)
	bsr	centre_cursor
	moveq	#0,d0
	moveq	#0,d6
.st:	move.w	d6,$10c(a5)
	move.w	d6,STICK_Y(a5)
	move.w	d0,$10e(a5)
	move.w	d0,STICK_P(a5)
	rts
; d3.w = gap, a1 -> thresholds -> d0.w = notch (signed)
.notch:	moveq	#0,d0
	move.w	d3,d4
	bpl.s	.n1
	neg.w	d4
.n1:	cmp.w	(a1)+,d4
	blt.s	.n2
	addq.w	#1,d0
	bra.s	.n1
.n2:	tst.w	d3
	bpl.s	.n3
	neg.w	d0
.n3:	rts
; d1.w = position, d3.w, d4.w = edges, d0.w = notch -> +-8 at 4 pixels from the edges, bounded to +-8
.edges:	move.w	d1,d5
	subq.w	#4,d5
	cmp.w	d3,d5
	bgt.s	.e1
	moveq	#-8,d0
.e1:	addq.w	#8,d5
	cmp.w	d4,d5
	blt.s	.e2
	moveq	#8,d0
.e2:	cmp.w	#8,d0
	ble.s	.e3
	moveq	#8,d0
.e3:	cmp.w	#-8,d0
	bge.s	.e4
	moveq	#-8,d0
.e4:	rts
MOUSE_D0FF	equ	$D0FF
