; loop_t.s - test of src/loop.i (68030) against the Python model : reads C:\LOOPT.IN (tools-py/wc/test_loop68.py case),
; writes C:\LOOPT.OUT, compared by test_loop68.py compare (scripts/loop68_test.sh). Both files contain data of the player's
; copy : never distributed.
; LOOPT.IN : in_points (16 bytes, instr.i), flames_data (FLAMES_MAX bytes, loop.i), the radio's (RADIO_MAX bytes, radio.i), the
; mission's (MISSION_MAX bytes, mission.i), then per case, operation (word), number (word), d0-d7, a0, a1 (words ; addresses in the state), the whole state (64 KB, 68000 order) ; operation 0 : end.
; LOOPT.OUT : the state after each case. Operation 64 : a flight of "number" steps ; per step in LOOPT.IN : shifts (word),
; 7 PC codes held (words, 0 : none) ; the state written after each step.
; -DSLOW=1 : the paths of the 68060.

STACK_SIZE	equ	32768		; (chains of explosions : weapons.i)
DEATH		equ	1		; (death.i)
	include	"falcon.i"

main:
	lea	state,a5
	clr.w	-(sp)
	pea	name_in
	move.w	#$3d,-(sp)		; Fopen
	trap	#1
	addq.l	#8,sp
	move.w	d0,h_in
	bmi	.over
	clr.w	-(sp)
	pea	name_out
	move.w	#$3c,-(sp)		; Fcreate
	trap	#1
	addq.l	#8,sp
	move.w	d0,h_out
	bmi	.over
	lea	in_points,a0
	moveq	#16,d0
	bsr	read
	lea	tables,a0
	move.l	a0,flames_data
	move.l	#FLAMES_MAX,d0
	bsr	read
	lea	radio,a0		; the radio's data (RADIO_MAX bytes : make_fly.radio_data, texts only)
	move.l	a0,rd_base
	move.l	#RADIO_MAX,d0
	bsr	read
	move.l	rd_base,a0
	add.l	(a0),a0
	move.l	a0,rd_table
	lea	mission,a0		; the mission's files (MISSION_MAX bytes : make_fly.mission_data)
	move.l	a0,ms_data
	lea	MISSION_MAX-64(a0),a1	; (in its last 64 bytes : SO2's views, test_loop68.mission_block)
	move.l	a1,so2_views
	move.l	#MISSION_MAX,d0
	bsr	read
.case:	lea	op,a0
	moveq	#24,d0
	bsr	read
	move.w	op,d0
	beq	.end
	move.l	a5,a0
	move.l	#$10000,d0
	bsr	read
	clr.l	rd_text			; (a line in the state : its text there, as the model's)
	tst.w	RD_LINE+2(a5)
	bne.s	.nt
	moveq	#0,d0
	move.w	RD_LINE(a5),d0
	beq.s	.nt
	add.l	a5,d0
	move.l	d0,rd_text
.nt:
	ifnd	SLOW
	tst.b	fac_ready
	bne.s	.r
	cmp.w	#60,cpu_type
	slo	flight_fast
	bsr	flight_factors_ready
.r:
	endif
	cmp.w	#64,op
	beq.s	.flight
	move.w	op,d1
	lea	ops(pc),a0
	cmp.w	#101,d1
	blo.s	.o
	lea	ops_ai(pc),a0
	sub.w	#100,d1
	cmp.w	#101,d1
	blo.s	.o
	lea	ops_ms(pc),a0
	sub.w	#100,d1
	cmp.w	#101,d1
	blo.s	.o
	lea	ops_vc(pc),a0
	sub.w	#100,d1
	cmp.w	#101,d1
	blo.s	.o
	lea	ops_jp(pc),a0
	sub.w	#100,d1
	cmp.w	#101,d1
	blo.s	.o
	lea	ops_vw(pc),a0
	sub.w	#100,d1
.o:	move.l	-4(a0,d1.w*4),a2
	moveq	#0,d0
	move.w	regs+16,d0
	move.l	a5,a0
	add.l	d0,a0
	move.w	regs+18,d0
	move.l	a5,a1
	add.l	d0,a1
	movem.w	regs,d0-d7
	jsr	(a2)
	bsr	out
	bra	.case
.flight:
	lea	loop_age,a0
	moveq	#128/4-1,d0
.z:	clr.l	(a0)+
	dbra	d0,.z
.step:	lea	script,a0
	moveq	#16,d0
	bsr	read
	lea	loop_held,a0
	move.l	a0,a1
	moveq	#128/4-1,d0
.y:	clr.l	(a1)+
	dbra	d0,.y
	lea	SND_LIST(a5),a1		; (log of the sounds, of the music)
	move.w	#($a750-SND_LIST)/4-1,d0
.x:	clr.l	(a1)+
	dbra	d0,.x
	move.w	script,SHIFTS(a5)
	lea	script+2,a1
	moveq	#7-1,d1
.k:	move.w	(a1)+,d0
	beq.s	.k1
	st	(a0,d0.w)
.k1:	dbra	d1,.k
	bsr	keyboard_step
	tst.w	$7d52(a5)		; (a jump going on : no keys, the player's AI flies him, 0x736d)
	bne.s	.nokeys
	bsr	keys_step
	bsr	instr_keys
.nokeys:
	bsr	logic_step
	bsr	image_step
	bsr	rd_tick
	bsr	lock_step
	bsr	instr_logic
	bsr	out
	subq.w	#1,number
	bne	.step
	bra	.case
.end:	move.w	h_out,-(sp)
	move.w	#$3e,-(sp)
	trap	#1
	addq.l	#4,sp
.over:	rts

loop_cockpit:
ap_image:
de_pilot:
de_image:
de_fade:
	rts

out:	lea	$ff00(a5),a1		; (the line's text, for the comparison : FF00, 90 bytes, in the PC's stack : C246 holds the VID-COM's title)
	moveq	#90-1,d0
.c:	clr.b	(a1)+
	dbra	d0,.c
	move.l	rd_text,d0
	beq.s	.w
	move.l	d0,a0
	lea	$ff00(a5),a1
	moveq	#89-1,d0
.t:	move.b	(a0)+,(a1)+
	dbeq	d0,.t
.w:	move.l	a5,-(sp)
	move.l	#$10000,-(sp)
	move.w	h_out,-(sp)
	move.w	#$40,-(sp)
	trap	#1
	lea	12(sp),sp
	rts
read:	move.l	a0,-(sp)
	move.l	d0,-(sp)
	move.w	h_in,-(sp)
	move.w	#$3f,-(sp)
	trap	#1
	lea	12(sp),sp
	rts

ops:	dc.l	w_timers,camera,projection,scenery,scenery_start,shields,energy
	dc.l	instr_logic,t_key,flames,place_attached
	dc.l	w_create,w_remove,w_animate,w_animations,w_push,w_twist,w_aim,w_fire,w_fire_guns,w_fire_missile,w_lose_weapon
	dc.l	w_damage,w_systems,w_systems_player,w_destroy,w_blast,w_death,w_asteroid_hit,w_collision,w_objects,lock_step,snd_passing
	dc.l	rd_queue,rd_say,t_rd_ask,rd_tick,rd_face,rd_talk_end
	dc.l	rd_say_weapons,t_rd_system,t_rd_field,t_rd_blank
ops_ai:	dc.l	a_reaction,a_choose,a_choose_ordered,a_assess,a_formation,a_turrets,a_tail_turret,a_station,t_buoy,a_capital	; 101
	dc.l	a_gunboat,a_shoot,a_where_is,a_fighter,a_execute,a_o_destroyer,snd_music,snd_kill,a_launch
ops_ms:	dc.l	ms_enter,ms_next_wave,ms_wave_over,ms_check_sector,ms_pending,fd_areas,fd_step	; 201
ops_vc:	dc.l	vc_recipient,vc_message,vc_refresh,vc_open,vc_choose,vc_send,vc_objectives,vc_key,vc_landing	; 301
ops_jp:	dc.l	j_out,j_in,j_arrive,w_timers,j_key,j_player,ap_key,de_death,ej_wingman,ej_pod,ej_key	; 401
ops_vw:	dc.l	change_seen,v_next,v_key	; 501
t_rd_system:			; d0 = system (mod 9), d1 = 0 : " HIT" (5 blinks), 1 : " FIXD" (8)
	ext.l	d0
	divu.w	#9,d0
	swap	d0
	lea	w_s_hit,a0
	moveq	#5,d2
	btst	#0,d1
	beq.s	.h
	lea	w_s_fixd,a0
	moveq	#8,d2
.h:	move.w	d2,d1
	bra	rd_say_system
t_rd_field:	and.w	#1,d0
	bra	rd_field_of
t_rd_blank:	and.w	#1,d0
	bra	rd_blank
t_rd_ask:	exg	d0,d1			; d0 = ship, d1 = message -> rd_ask : the other way
	bra	rd_ask
t_buoy:	move.w	d7,d0
	bra	w_buoy
t_key:	and.l	#$ffff,d0		; number : one of the three keys
	divu.w	#3,d0
	swap	d0
	move.b	.k(pc,d0.w),d1
	ext.w	d1
	bra	instr_key
.k:	dc.b	K_N,K_T,K_L,0

SOUND_LOG	equ	1
FLIGHT_SOUNDS	equ	1
	include	"flight.i"
	include	"controls.i"
	include	"loop.i"
	include	"sounds.i"
	include	"weapons.i"
	include	"ai.i"
	include	"lock.i"
	include	"instr.i"
	include	"radio.i"
	include	"vidcom.i"
	include	"jumps.i"
	include	"autopilot.i"
	include	"views.i"
	include	"death.i"
	include	"eject.i"
	include	"mission.i"
	include	"fields.i"

	section	data
name_in:	dc.b	"LOOPT.IN",0
name_out:	dc.b	"LOOPT.OUT",0
	even
	section	bss
state:	ds.b	$10000
FLAMES_MAX	equ	32768		; (the fighters' tables : 17.5 KB at the start, 28 KB in mission 072)
tables:	ds.b	FLAMES_MAX
RADIO_MAX	equ	65536
radio:	ds.b	RADIO_MAX
MISSION_MAX	equ	32768
mission:	ds.b	MISSION_MAX
op:	ds.w	1
number:	ds.w	1
regs:	ds.w	10
script:	ds.w	8
h_in:	ds.w	1
h_out:	ds.w	1
