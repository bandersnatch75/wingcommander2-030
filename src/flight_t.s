; flight_t.s - test of src/flight.i and src/controls.i (68030) against the Python model : the cases of build/data/volt.bin
; (tools-py/wc/test_flight68.py case) one by one in the same state, results in C:\VOLT.BIN ; then test_flight68.py compare
; (scripts/flight68_test.sh). Contains tables of the player's copy : never distributed.
; volt.bin : state (64 KB, 68000 order) ; number of fields, bytes of fields per case (words) ; fields (address, step per
; object, bytes : words) ; number of cases (long) ; per case : operation, object (words), argument (long), fields.
; VOLT.BIN : per case d0 (long), fields ; the whole state ; steps, 200 Hz ticks, ships (longs).
; -DSLOW=1 : the paths of the 68060 (flight_fast = 0) and the length without the table of the factors.

	include	"falcon.i"

W_A		equ	$F000
W_B		equ	$F00C
W_C		equ	$F018
STEPS		equ	100

main:
	lea	state,a5
	ifnd	SLOW
	cmp.w	#60,cpu_type		; (64-bit multiplication and division except on 68060 : flight.i)
	slo	flight_fast
	bsr	flight_factors_ready
	endif
	clr.w	-(sp)			; Fcreate("VOLT.BIN")
	pea	name
	move.w	#$3c,-(sp)
	trap	#1
	addq.l	#8,sp
	move.w	d0,handle
	bmi	.over
	move.w	state+$10000,d0		; number of fields
	mulu.w	#6,d0
	lea	state+$10004,a4
	add.l	d0,a4			; number of cases
	move.l	(a4)+,d7
	lea	out_buf,a3
.case:	move.w	(a4)+,d0
	move.w	(a4)+,t_i
	move.l	(a4)+,t_arg
	move.w	d0,-(sp)
	bsr	fields_in		; a4 -> state
	move.w	(sp)+,d0
	movem.l	d7/a3-a4,-(sp)
	add.w	d0,d0
	lea	ops(pc),a0
	add.w	(a0,d0.w),a0
	move.l	t_arg,d0
	jsr	(a0)
	movem.l	(sp)+,d7/a3-a4
	move.l	d0,(a3)+
	bsr	fields_out		; state -> a3
	cmp.l	#out_buf+60000,a3
	blo.s	.n
	bsr	flush
.n:	subq.l	#1,d7
	bne.s	.case
	bsr	flush
	lea	state,a0
	move.l	#$10000,d0
	bsr	write
	bsr	speed
	lea	t_time,a0
	moveq	#12,d0
	bsr	write
	move.w	handle,-(sp)		; Fclose
	move.w	#$3e,-(sp)
	trap	#1
	addq.l	#4,sp
.over:	rts

flush:	lea	out_buf,a0
	move.l	a3,d0
	sub.l	a0,d0
	move.l	a0,a3
; a0, d0 = length -> file
write:	movem.l	d7/a3-a5,-(sp)
	move.l	a0,-(sp)
	move.l	d0,-(sp)
	move.w	handle,-(sp)
	move.w	#$40,-(sp)
	trap	#1
	lea	12(sp),sp
	movem.l	(sp)+,d7/a3-a5
	rts

; a0 = next field : a1 -> its bytes in the state for t_i, d1 = bytes - 1
field:	moveq	#0,d0
	move.w	(a0)+,d0
	lea	(a5,d0.l),a1
	move.w	(a0)+,d0
	mulu.w	t_i,d0
	add.l	d0,a1
	move.w	(a0)+,d1
	subq.w	#1,d1
	rts
fields_in:
	lea	state+$10004,a0
	move.w	state+$10000,d2
	subq.w	#1,d2
.f:	bsr.s	field
.b:	move.b	(a4)+,(a1)+
	dbra	d1,.b
	dbra	d2,.f
	rts
fields_out:
	lea	state+$10004,a0
	move.w	state+$10000,d2
	subq.w	#1,d2
.f:	bsr.s	field
.b:	move.b	(a1)+,(a3)+
	dbra	d1,.b
	dbra	d2,.f
	rts

OP	macro
	dc.w	\1-ops
	endm
ops:	OP	o_nothing
	OP	o_fmul
	OP	o_fdiv
	OP	o_length
	OP	o_dot
	OP	o_cross
	OP	o_normalise
	OP	o_cos
	OP	o_sin
	OP	o_rotate
	OP	o_rotate_y
	OP	o_random
	OP	o_rotations
	OP	o_motion
	OP	o_actuator
	OP	o_setpoint
	OP	o_setpoint_to
	OP	o_afterburner
	OP	o_state
	OP	o_speed
	OP	o_acc
	OP	o_rotations_p
	OP	o_stick
	OP	o_throttle
	OP	o_tab
	OP	o_mouse

; d0 = argument ; result in d0 (0 : none)
o_nothing:
	moveq	#0,d0
	rts
o_fmul:	move.l	W_A(a5),d0
	move.l	W_B(a5),d1
	bra	flight_fmul
o_fdiv:	move.l	W_A(a5),d0
	move.l	W_B(a5),d1
	bra	flight_fdiv
o_length:
	lea	W_A(a5),a0
	bra	flight_length
o_dot:	lea	W_A(a5),a0
	lea	W_B(a5),a1
	bra	flight_dot
o_cross:
	lea	W_A(a5),a0
	lea	W_B(a5),a1
	lea	W_C(a5),a2
	bsr	flight_cross
	bra	o_nothing
o_normalise:
	lea	W_A(a5),a0
	bra	flight_normalise
o_cos:	bra	flight_cos
o_sin:	bra	flight_sin
o_rotate:
	moveq	#0,d1
	bra.s	o_rot
o_rotate_y:
	moveq	#1,d1
o_rot:	lea	W_A(a5),a0
	lea	W_B(a5),a1
	bsr	flight_rotate
	bra	o_nothing
o_random:
	bra	flight_random
o_rotations:
	move.w	t_i,d0
	bsr	flight_rotations
	bra	o_nothing
o_motion:
	move.w	t_i,d0
	bsr	flight_motion
	bra	o_nothing
o_actuator:
	move.w	t_i,d0
	bsr	flight_actuator
	bra	o_nothing
object:	move.w	t_i,d0
	bsr	flight_object
	move.l	t_arg,d0
	rts
o_setpoint:
	bsr	object
	bsr	flight_setpoint
	bra	o_nothing
o_setpoint_to:
	bsr	object
	bsr	flight_setpoint_to
	bra	o_nothing
o_afterburner:
	move.w	d0,d1
	move.w	t_i,d0
	bsr	flight_afterburner
	bra	o_nothing
o_state:
	bsr	object
	bsr	flight_state
	bra	o_nothing
o_speed:
	bsr	object
	bsr	flight_speed_max
	ext.l	d0
	rts
o_acc:	bsr	object
	bra	flight_acceleration
o_rotations_p:
	bsr	rotations_player
	bra	o_nothing
o_stick:
	bsr	stick_keyboard
	bra	o_nothing
o_throttle:
	bsr	throttle
	bra	o_nothing
o_tab:	bsr	afterburner_key
	bra	o_nothing
o_mouse:
	move.w	W_A+2(a5),d1
	move.w	W_B+2(a5),d2
	bsr	mouse
	bra	o_nothing

; Time of STEPS steps : 10 ships turning on their three axes, driven, with the actuator ; 60 objects that only move.
speed:	move.l	$4ba.w,d0
.sync:	cmp.l	$4ba.w,d0
	beq.s	.sync
	move.l	$4ba.w,t_begin
	move.w	#STEPS-1,d7
.step:	moveq	#0,d6
.ship:	movem.l	d6-d7,-(sp)
	move.w	d6,d0
	add.w	d0,d0
	move.w	#5,O_PITCH(a5,d0.w)
	move.w	#-6,O_YAW(a5,d0.w)
	move.w	#4,O_ROLL(a5,d0.w)
	move.w	#12,O_TYPE(a5,d0.w)
	move.w	#-1,O_STATE(a5,d0.w)
	clr.w	O_HELD(a5,d0.w)
	move.w	d6,d0
	bsr	flight_rotations
	move.l	(sp),d0
	bsr	flight_actuator
	move.l	(sp),d0
	bsr	flight_motion
	movem.l	(sp)+,d6-d7
	addq.w	#1,d6
	cmp.w	#10,d6
	blo.s	.ship
.obj:	movem.l	d6-d7,-(sp)
	move.w	d6,d0
	bsr	flight_motion
	movem.l	(sp)+,d6-d7
	addq.w	#1,d6
	cmp.w	#70,d6
	blo.s	.obj
	dbra	d7,.step
	move.l	$4ba.w,d0
	sub.l	t_begin,d0
	move.l	#STEPS,t_time
	move.l	d0,t_time+4
	move.l	#10,t_time+8
	rts

FLIGHT_SOUNDS	equ	1
	include	"flight.i"
	include	"controls.i"
snd_play:				; (the sounds : sounds.i, checked by LOOPT)
	moveq	#0,d0
	tst.w	$70e(a5)
	beq.s	snd_stop
	move.l	#$a54c,d0
snd_stop:
	rts

	section	data
name:	dc.b	"VOLT.BIN",0
	even
state:	incbin	"volt.bin"

	section	bss
t_arg:	ds.l	1
t_begin:	ds.l	1
t_time:	ds.l	3
t_i:	ds.w	1
handle:	ds.w	1
out_buf:	ds.b	62000
