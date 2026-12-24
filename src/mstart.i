; mstart.i - the mission's start on the 68030 (FLIGHT : the campaign's way to a flight, 0x30ba5 then 0x728d's head up to its loop) :
; the model is tools-py/wc/mstart.py (game_state, setup), checked by scripts/mstart68_test.sh (tools-py/wc/mstart68.py) stage by stage.
; Its data : FLIGHT.DAT's BASE (the state the game's start leaves, 68000 order) and START (what it reads from the player's files, each
; part made for its place in the state : mstart68.start_piece).
; -DMS_STAGE=n : stopped where mstart.stage(n) is (tests) ; 99 : the whole start ; 100 (default) : and make_fly.state_of's bytes (FLIGHT's state).

	ifnd	MS_STAGE
MS_STAGE	equ	100
	endc
MS_MODULE	equ	0		; (START's parts : the longs of its head)
MS_DIFFLEVL	equ	7
MS_OBJSIZES	equ	8
MS_NOPILOT	equ	9
MS_COCKPITS	equ	10		; (20 longs per PCSHIP.Vnn : mstart68.cockpits)
MS_PATCH	equ	11		; (make_fly.state_of's bytes : FLIGHT's state)
MS_FONT		equ	12
MS_FLAMEDIR	equ	13		; (mstart68.flame_dir)
TB_KINDS	equ	0		; (ms_tables : make_fly.mission_tables's)
TB_SHIPS	equ	96
TB_CLASSES	equ	224
TB_OBJECTS	equ	480
TB_POINTS	equ	550
TB_SIZE		equ	566
MS_CP		equ	80

; PRW src,dn : a word in the PC's order -> dn.w ; PWW dn,dst : dn.w -> a word in the PC's order (dn kept) ; PRL, PWL : longs
PRW	macro
	move.w	\1,\2
	ror.w	#8,\2
	endm
PWW	macro
	ror.w	#8,\1
	move.w	\1,\2
	ror.w	#8,\1
	endm
PWL	macro
	ror.w	#8,\1
	swap	\1
	ror.w	#8,\1
	move.l	\1,\2
	ror.w	#8,\1
	swap	\1
	ror.w	#8,\1
	endm
PRL	macro
	move.l	\1,\2
	ror.w	#8,\2
	swap	\2
	ror.w	#8,\2
	endm

; ms_start : a5 = the state (64 KB) ; d0.w series, d1.w mission, a0 = the gameflow's 32 words (the PC's order, as CAMP keeps them),
; d2.l the random generator's seed. All registers kept.
ms_start:
	movem.l	d0-d7/a0-a4,-(sp)
	move.l	pp_tab+P_BASE,a1	; (mstart.game_state)
	move.l	a5,a2
	move.w	#$10000/16-1,d3
.base:	move.l	(a1)+,(a2)+
	move.l	(a1)+,(a2)+
	move.l	(a1)+,(a2)+
	move.l	(a1)+,(a2)+
	dbra	d3,.base
	lea	$e56a(a5),a2		; (the gameflow's table : 68000 order)
	moveq	#32-1,d3
.gf:	move.w	(a0)+,d4
	ror.w	#8,d4
	move.w	d4,(a2)+
	dbra	d3,.gf
	move.w	d0,d4			; 467F, 4681 : the PC's order
	ror.w	#8,d4
	move.w	d4,$467f(a5)
	move.w	d1,d4
	ror.w	#8,d4
	move.w	d4,$4681(a5)
	move.w	d0,$ae00(a5)
	move.w	d1,$ada0(a5)
	move.w	d2,E_RANDOM3(a5)	; (low word, high word)
	swap	d2
	move.w	d2,E_RANDOM3+2(a5)
	ifle	MS_STAGE
	bra	.end
	endc
	bsr	ms_mission_start
	ifge	MS_STAGE-100
	moveq	#MS_PATCH,d3		; (make_fly.state_of : the images there, expanded memory)
	bsr	ms_part
.pt:	move.w	(a1)+,d3
	cmp.w	#-1,d3
	beq.s	.end
	and.l	#$ffff,d3
	move.w	(a1)+,d4
	move.b	d4,(a5,d3.l)
	bra.s	.pt
	endc
.end:	movem.l	(sp)+,d0-d7/a0-a4
	rts

; START's part d3 -> a1
ms_part:
	move.l	pp_tab+P_START,a1
	move.l	(a1,d3.w*4),d3
	add.l	d3,a1
	rts

; 0x30ba5 : d0.w series, d1.w mission
ms_mission_start:
	clr.w	$074a(a5)
	clr.w	$092c(a5)
	clr.w	$7c6c(a5)
	clr.w	$074c(a5)
	clr.w	$4696(a5)
	st	$7d9a(a5)
	move.w	#$14,$c53c(a5)
	move.w	#-1,$c552(a5)
	bsr	ms_module
	ifle	MS_STAGE-1
	rts
	endc
	bsr	ms_objects_start
	ifle	MS_STAGE-4
	rts
	endc
	lea	$88ac(a5),a3		; (0x39a78 : OBJECTS.VGA's blocks while the far memory holds them)
	PRL	$c994(a5),d4
	moveq	#MS_OBJSIZES,d3
	bsr	ms_part
	move.l	a1,a4
.lw:	PRW	(a3),d3
	tst.w	d3
	beq.s	.lwe
	and.l	#$ffff,d3
	tst.l	(a5,d3.l)
	bne.s	.lwn
	PRW	6(a3),d0
	cmp.l	(a4,d0.w*4),d4
	ble.s	.lwn
	sub.l	(a4,d0.w*4),d4
	moveq	#0,d1
	moveq	#2,d2
	bsr	ms_fake
	move.l	d0,(a5,d3.l)
.lwn:	addq.l	#8,a3
	bra.s	.lw
.lwe:	PWL	d4,$c9a2(a5)
	moveq	#MS_DIFFLEVL,d3		; (0x7893 : DIFFLEVL.000 block 0 at 4340)
	bsr	ms_part
	lea	$4340(a5),a2
	moveq	#$67-1,d3
.dl:	move.b	(a1)+,(a2)+
	dbra	d3,.dl
	move.w	#$14,$7b6e(a5)
	clr.w	$7c6a(a5)
	move.w	#5,$c52c(a5)
	moveq	#10-1,d3
	lea	$6e46(a5),a0
.ai:	move.w	#-1,(a0)+
	move.w	#-1,$6e5a-$6e46-2(a0)
	dbra	d3,.ai
	clr.l	$717e(a5)
	clr.l	$7182(a5)
	ifle	MS_STAGE-5
	rts
	endc
	bsr	ms_player
	ifle	MS_STAGE-6
	rts
	endc
	bsr	ms_cockpit
	ifle	MS_STAGE-7
	rts
	endc
	clr.w	$9180(a5)
	lea	$c532(a5),a0
	moveq	#5-1,d0
.z:	clr.b	(a0)+
	dbra	d0,.z
	lea	$84d(a5),a0		; (0x30b7a : B132, 32 words of the 68030's, from the PC's 84D)
	lea	$b132(a5),a1
	moveq	#32-1,d0
.c:	move.b	1(a0),(a1)+
	move.b	(a0),(a1)+
	addq.l	#2,a0
	dbra	d0,.c
	move.w	$c1ae(a5),d0
	bsr	ms_sec
	moveq	#0,d0
	move.b	$2d(a0),d0
	ext.w	d0
	move.w	d0,$c5f8(a5)
	ifle	MS_STAGE-8
	rts
	endc
	tst.l	$93a9(a5)		; (0x4bd9a : no recorder)
	bsr	ms_flight_start
	rts

; 0x728d's head : sound and clock, the player's sector (his pilot's) entered, the cockpit drawn, the mouse
ms_flight_start:
	lea	$cc89(a5),a0
	moveq	#7-1,d0
.z:	clr.b	(a0)+
	dbra	d0,.z
	clr.w	$9180(a5)
	clr.w	$cd5a(a5)
	move.w	#1,$b2(a5)
	clr.w	$d138(a5)
	and.w	#$ffe0,$d148(a5)
	clr.w	$939d(a5)
	move.w	#1,$714(a5)		; (0x3ad52)
	move.w	#1,$710(a5)
	clr.w	$712(a5)
	move.w	$c1b4(a5),d0		; (his pilot's sector ; none : pilot -1's bytes)
	cmp.w	#-1,d0
	bne.s	.p
	moveq	#0,d0
	bsr	ms_no_pilot
	moveq	#-1,d0
	bsr	ms_pil
	move.b	$1d(a0),d2
	moveq	#1,d0
	bsr	ms_no_pilot
	bra.s	.e
.p:	bsr	ms_pil
	move.b	$1d(a0),d2
.e:	move.b	d2,d0
	ext.w	d0
	bsr	ms_enter
	ifle	MS_STAGE-9
	rts
	endc
	cmp.w	#8,$8f1(a5)		; (0x483ce(0, 0))
	blt	.nv
	move.w	#-1,$9389(a5)
	moveq	#0,d0
	bsr	change_view
	bsr	ms_view_window
	moveq	#0,d0			; (0x9e5f : the weapons screen drawn)
	move.b	$46be(a5),d0
	cmp.w	#1,$46a6(a5,d0.w*2)
	bne.s	.w
	move.w	$b45c(a5),d1
	add.w	$750(a5),d1
	move.w	d1,$c234(a5)
	move.w	$b45e(a5),d1
	add.w	$752(a5),d1
	move.w	d1,$c236(a5)
.w:	moveq	#0,d0			; (0x99a0)
	move.b	$46be(a5),d0
	move.w	$46a6(a5,d0.w*2),$46c1(a5)
	move.b	$46bf(a5),d0
	move.w	$46a6+8(a5,d0.w*2),$46c3(a5)
	cmp.w	#5,$46a6+8(a5,d0.w*2)
	bne.s	.nv
	bsr	ms_navigation_drawn
.nv:	moveq	#0,d0
	moveq	#$44,d1
	bsr	copy_frame
	move.w	$bd3e(a5),d0		; (0x12e0b : the mouse in the view's centre)
	add.w	$bd3a(a5),d0
	asr.w	#1,d0
	move.w	$bd38(a5),d1
	add.w	$bd3c(a5),d1
	asr.w	#1,d1
	move.w	d1,$cfde(a5)
	move.w	d0,$cfe0(a5)
	move.w	d1,$d0f0(a5)
	move.w	d0,$d0f2(a5)
	clr.w	$dc(a5)
	clr.w	$b0(a5)
	rts

; 0x1018e(B24) : the view's window B16 (the cockpit's block 4 + view : MS_COCKPITS) ; 0x5a69 : the window BD34, its rectangle
ms_view_window:
	moveq	#0,d0
	bsr	flight_object
	move.w	$16(a4),d0
	mulu.w	#MS_CP,d0
	moveq	#MS_COCKPITS,d3
	bsr	ms_part
	add.l	d0,a1
	moveq	#0,d0
	move.b	$b24(a5),d0
	lea	48(a1,d0.w*8),a1
	move.w	(a1),d0			; width
	move.w	d0,$b16(a5)
	move.w	d0,$bd3c(a5)
	subq.w	#1,$bd3c(a5)
	asr.w	#1,d0
	move.w	d0,$b1a(a5)
	move.w	2(a1),d0		; height
	move.w	d0,$b18(a5)
	move.w	d0,$bd3e(a5)
	subq.w	#1,$bd3e(a5)
	asr.w	#1,d0
	move.w	d0,$b1c(a5)
	move.w	4(a1),$b1e(a5)
	move.w	6(a1),$b20(a5)
	move.w	#$f0ff,$b22(a5)
	clr.w	$bd38(a5)
	clr.w	$bd3a(a5)
	move.w	#$0100,$d8(a5)		; (0x39b67 : the cockpit's picture shown)
	tst.w	$bd34(a5)
	bne.s	.r
	move.w	#$f0ff,$bd34(a5)
	move.w	#$f0ff,$bd36(a5)
.r:	rts

; The mission's tables (make_fly.mission_tables, from the state a5 that ms_start made) : ms_tb (KINDS, SHIPS, CLASSES, OBJECTS, POINTS :
; the image sets of SETDIR the fake far pointers name) and ms_fl (flames_data : mstart68.flame_dir's tables ; ms_fli : their numbers).
; All registers kept.
ms_tables:
	movem.l	d0-d7/a0-a4,-(sp)
	lea	ms_tb,a0
	move.w	#TB_SIZE-1,d0
.ff:	st	(a0)+
	dbra	d0,.ff
	lea	ms_tb+TB_KINDS+1,a0
	moveq	#48-1,d0
.k0:	clr.b	(a0)
	addq.l	#2,a0
	dbra	d0,.k0
	lea	ms_fl,a0
	lea	ms_fli,a1
	moveq	#112-1,d0
.f0:	clr.l	(a0)+
	move.w	#-1,(a1)+
	dbra	d0,.f0
; KINDS
	lea	ms_tb+TB_KINDS,a4
	moveq	#0,d7			; c
.kc:	move.w	d7,d0
	mulu.w	#$f3,d0
	lea	$14bc(a5,d0.l),a3	; its record
	cmp.w	#7,d7
	bhs.s	.kl
	move.w	$14(a3),d4		; type
	move.w	$16(a3),d5		; file
	cmp.w	#12,d4
	blt	.kn
	bgt.s	.kbig
	moveq	#0,d0			; (type 12 : a fighter's file, else laid out as a big ship's)
	move.w	d5,d1
	bsr	ms_find
	beq.s	.kbig
	moveq	#1,d0
	move.w	d5,d1
	moveq	#0,d2
	bsr	ms_set
	move.b	d0,(a4,d7.w*2)
	bra	.kn
.kbig:	moveq	#1,d0
	move.w	d5,d1
	moveq	#-1,d2
	bsr	ms_set
	move.b	d0,(a4,d7.w*2)
	move.b	#1,1(a4,d7.w*2)
	bra	.kn
.kl:	lea	.large(pc),a0		; (make_fly.LARGE)
.kl1:	move.b	(a0)+,d0
	beq.s	.ks
	cmp.b	d0,d7
	beq.s	.kl2
	addq.l	#3,a0
	bra.s	.kl1
.kl2:	moveq	#0,d0
	move.b	(a0)+,d0
	moveq	#0,d1
	move.b	(a0)+,d1
	moveq	#0,d2
	move.b	(a0)+,d2
	bsr	ms_set
	move.b	d0,(a4,d7.w*2)
	bra.s	.kn
.ks:	cmp.w	#$2e,d7
	bhs.s	.kn
	move.w	d7,d0			; (make_fly.SAME)
	lea	.same(pc),a0
.ks1:	move.b	(a0)+,d1
	beq.s	.ks2
	move.b	(a0)+,d2
	cmp.b	d1,d7
	bne.s	.ks1
	moveq	#0,d0
	move.b	d2,d0
.ks2:	mulu.w	#$f3,d0
	lea	$14bc+$eb(a5,d0.l),a0
	bsr	ms_unfake
	bne.s	.kn
	bsr	ms_set
	move.b	d0,(a4,d7.w*2)
.kn:	addq.w	#1,d7
	cmp.w	#48,d7
	blo	.kc
	lea	.areas(pc),a0		; (make_fly.AREAS : OBJECTS.VGA's blocks)
.ka:	moveq	#0,d7
	move.b	(a0)+,d7
	beq.s	.ships
	moveq	#0,d2
	move.b	(a0)+,d2
	cmp.b	#$ff,(a4,d7.w*2)
	bne.s	.ka
	moveq	#2,d0
	moveq	#0,d1
	bsr	ms_set
	move.b	d0,(a4,d7.w*2)
	bra.s	.ka
; SHIPS (make_fly.mission_files)
.ships:	clr.l	ms_files
	clr.l	ms_files+4
	moveq	#0,d7
.sc:	move.w	d7,d0
	mulu.w	#$f3,d0
	cmp.w	#12,$14bc+$14(a5,d0.l)
	blt.s	.sc1
	move.w	$14bc+$16(a5,d0.l),d1
	bsr	.mark
.sc1:	addq.w	#1,d7
	cmp.w	#7,d7
	blo.s	.sc
	moveq	#0,d7			; the sectors
.ss:	move.w	d7,d0
	mulu.w	#101,d0
	lea	$71dc(a5,d0.l),a3
	moveq	#3-1,d6
.ss1:	move.w	$3f(a3),d1
	cmp.w	#64,d1
	bhs.s	.ss2
	cmp.w	#12,$45(a3)
	blt.s	.ss2
	move.w	$4b(a3),d0
	cmp.w	#5,d0
	beq.s	.ss2
	cmp.w	#6,d0
	beq.s	.ss2
	cmp.w	#$3d,d0
	beq.s	.ss2
	cmp.w	#$2c,d0
	beq.s	.ss2
	move.w	d1,d5
	moveq	#0,d0
	bsr	ms_find
	bne.s	.ss3
	moveq	#1,d0
	move.w	d5,d1
	bsr	ms_find
	beq.s	.ss2
.ss3:	move.w	d5,d1
	bsr	.mark
.ss2:	addq.l	#2,a3
	dbra	d6,.ss1
	addq.w	#1,d7
	cmp.w	#10,d7
	blo.s	.ss
	lea	ms_tb+TB_SHIPS,a4
	moveq	#0,d7
.sf:	bfextu	ms_files{d7:1},d0
	beq.s	.sf2
	moveq	#0,d0
	move.w	d7,d1
	bsr	ms_find
	beq.s	.sbig
	moveq	#1,d0
	move.w	d7,d1
	moveq	#0,d2
	bsr	ms_set
	move.b	d0,(a4,d7.w*2)
	moveq	#1,d0
	move.w	d7,d1
	moveq	#1,d2
	bsr	ms_set
	move.b	d0,1(a4,d7.w*2)
	bra.s	.sf2
.sbig:	moveq	#1,d0
	move.w	d7,d1
	moveq	#-1,d2
	bsr	ms_set
	move.b	d0,(a4,d7.w*2)
.sf2:	addq.w	#1,d7
	cmp.w	#64,d7
	blo.s	.sf
; CLASSES, and the flames of those classes
	moveq	#0,d7
.cc:	cmp.w	#12,$64aa(a5,d7.w*2)
	blt.s	.cc1
	moveq	#0,d6
	move.b	$4b3c(a5,d7.w),d6
	move.w	d6,d0
	mulu.w	#$f3,d0
	lea	$14bc+$ef(a5,d0.l),a0
	bsr	ms_unfake
	bne.s	.cc2
	bsr	ms_set
	move.b	d0,ms_tb+TB_CLASSES(d6.w)
.cc2:	move.w	d6,d0
	bsr	.flame
.cc1:	addq.w	#1,d7
	cmp.w	#10,d7
	blo.s	.cc
	moveq	#$f,d6			; (start_state.MISSILES)
.cm:	move.w	d6,d0
	bsr	.flame
	addq.w	#1,d6
	cmp.w	#$13,d6
	bls.s	.cm
	moveq	#0,d7			; the fighters' files : block 2
.cf:	moveq	#0,d0
	move.w	d7,d1
	bsr	ms_find
	beq.s	.cf1
	move.l	#$f0010002,d0
	move.w	d7,d1
	lsl.w	#8,d1
	or.w	d1,d0
	move.w	d7,d1
	add.w	#48,d1
	bsr	.fl
.cf1:	addq.w	#1,d7
	cmp.w	#64,d7
	blo.s	.cf
; OBJECTS
	lea	ms_tb+TB_OBJECTS,a4
	moveq	#0,d7
.ob:	cmp.w	#3,$64aa(a5,d7.w*2)
	bne.s	.ob1
	lea	$4a24(a5,d7.w*4),a0
	bsr	ms_unfake
	bne.s	.ob1
	bsr	ms_set
	move.b	d0,(a4,d7.w)
.ob1:	addq.w	#1,d7
	cmp.w	#70,d7
	blo.s	.ob
; POINTS : skipped (0xa37f), out of the system (0x93a1)
	lea	ms_tb+TB_POINTS,a4
	moveq	#0,d7
.pt:	moveq	#1,d0
	moveq	#1,d1
	cmp.b	$44e1(a5),d7
	bge.s	.pt1
	move.w	d7,d0
	bsr	nm_a37f
	move.w	d0,d6
	move.w	d7,d0
	bsr	ms_out_of_system
	move.w	d0,d1
	move.w	d6,d0
.pt1:	move.b	d0,(a4,d7.w)
	move.b	d1,8(a4,d7.w)
	addq.w	#1,d7
	cmp.w	#8,d7
	blo.s	.pt
	movem.l	(sp)+,d0-d7/a0-a4
	rts
; d1.w = a ship file : marked
.mark:	cmp.w	#64,d1
	bhs.s	.mk
	bfset	ms_files{d1:1}
.mk:	rts
; d0.w = class : its flames (+2Eh) into ms_fl
.flame:	mulu.w	#$f3,d0
	lea	$14bc+$2e(a5,d0.l),a0
	bsr	ms_unfake
	bne.s	.fe
	swap	d0			; (the fake pointer : F0 tag nn k)
	clr.w	d0
	move.b	d1,d0
	lsl.w	#8,d0
	or.b	d2,d0
	or.l	#$f0000000,d0
	move.w	d6,d1
; d0.l = a fake pointer, d1.w = flames_data's long : its table, if the directory has it
.fl:	movem.l	d2-d3/a0-a1,-(sp)
	moveq	#MS_FLAMEDIR,d3
	bsr	ms_part
	move.w	(a1),d2
	lea	2(a1),a0
	moveq	#0,d3
	bra.s	.fl2
.fl1:	cmp.l	(a0),d0
	beq.s	.fl3
	addq.l	#8,a0
	addq.w	#1,d3
.fl2:	cmp.w	d2,d3
	blo.s	.fl1
	bra.s	.fl4
.fl3:	add.l	4(a0),a1
	lea	ms_fl,a0
	sub.l	a0,a1
	move.l	a1,(a0,d1.w*4)
	move.w	d3,ms_fli(d1.w*2)
.fl4:	movem.l	(sp)+,d2-d3/a0-a1
.fe:	rts
.large:	dc.b	$25,2,0,2, $26,2,0,3, $20,1,0,4, $2c,3,0,2, 0
.same:	dc.b	13,8, 14,10, $1d,$23, $1e,$23, $21,$23, $22,$23, 0
.areas:	dc.b	$15,$f, $16,$10, $18,$10, $1a,$10, $17,$11, $19,$11, $1b,$11, $1c,$10, 0
	even

; a0 = a far pointer in the state (the PC's order) -> Z set : a fake one (mission.fake ; not a big ship's ".wNN", 772Eh) : d0.w tag,
; d1.w nn, d2.w block. Destroys d0-d2.
ms_unfake:
	cmp.b	#$f0,3(a0)
	bne.s	.no
	cmp.b	#$2e,(a0)
	bne.s	.y
	cmp.b	#$77,1(a0)
	beq.s	.no
.y:	moveq	#0,d0
	move.b	2(a0),d0
	moveq	#0,d1
	move.b	1(a0),d1
	moveq	#0,d2
	move.b	(a0),d2
	cmp.b	d0,d0
	rts
.no:	moveq	#1,d0
	rts

; d0.w tag (mission.FILE_TAGS), d1.w nn, d2.w block (-1 : the whole file) -> d0.w its image set in SETDIR ($FF : none). Keeps d1-d7/a0-a6.
ms_set:
	movem.l	d1-d4/a0-a2,-(sp)
	lea	ms_tags(pc),a0
.t:	move.b	(a0)+,d3
	beq	.none
	cmp.b	d0,d3
	beq.s	.f
.s:	tst.b	(a0)+
	bne.s	.s
	bra.s	.t
.f:	lea	ms_fname,a1
	clr.l	(a1)
	clr.l	4(a1)
	clr.l	8(a1)
.c:	move.b	(a0)+,d3
	beq.s	.e
	cmp.b	#'a',d3
	blo.s	.u
	cmp.b	#'z',d3
	bhi.s	.u
	sub.b	#'a'-'A',d3
.u:	move.b	d3,(a1)+
	move.b	d3,d4
	bra.s	.c
.e:	cmp.b	#'V',d4			; (".Vnn" : its number)
	bne.s	.look
	moveq	#0,d3
	move.w	d1,d3
	divu.w	#10,d3
	add.b	#'0',d3
	move.b	d3,(a1)+
	swap	d3
	add.b	#'0',d3
	move.b	d3,(a1)+
.look:	move.l	pp_tab+P_SETDIR,a0
	move.w	(a0)+,d3
	moveq	#0,d0
	bra.s	.l2
.l1:	move.l	ms_fname,d4
	cmp.l	(a0),d4
	bne.s	.l3
	move.l	ms_fname+4,d4
	cmp.l	4(a0),d4
	bne.s	.l3
	move.l	ms_fname+8,d4
	cmp.l	8(a0),d4
	bne.s	.l3
	cmp.w	12(a0),d2
	beq.s	.r
.l3:	lea	14(a0),a0
	addq.w	#1,d0
.l2:	cmp.w	d3,d0
	blo.s	.l1
.none:	move.w	#$ff,d0
.r:	movem.l	(sp)+,d1-d4/a0-a2
	rts

; 0x93a1 : d0.w = point p -> d0.w = 1 : in another group of sectors than C5F8's. Keeps d1-d7/a0-a4.
ms_out_of_system:
	movem.l	d1-d2/a0,-(sp)
	mulu.w	#26,d0
	lea	$44eb(a5,d0.l),a0
	move.w	5(a0),d1
	cmp.w	#6,d1
	bhi.s	.no
	moveq	#0,d0
	move.b	7(a0),d0
	cmp.w	#0,d1
	beq.s	.s
	cmp.w	#5,d1
	beq.s	.s
	move.w	d0,d1
	bsr	nm_sector_of
	cmp.w	#-1,d0
	beq.s	.no
.s:	bsr	ms_sec
	move.b	$2d(a0),d0
	ext.w	d0
	cmp.w	$c5f8(a5),d0
	beq.s	.no
	moveq	#1,d0
	bra.s	.r
.no:	moveq	#0,d0
.r:	movem.l	(sp)+,d1-d2/a0
	rts

; 0x15928 without its drawing : a0 = a string (the state's), d0.w = x, d1.w = y, ms_area -> d0.w, d1.w the place after it. Keeps a1.
ms_text:
	movem.l	d2-d3/a1-a2,-(sp)
	moveq	#MS_FONT,d3
	bsr	ms_part
	move.l	a1,a2
.c:	moveq	#0,d2
	move.b	(a0)+,d2
	beq.s	.r
	cmp.b	#10,d2
	bne.s	.n
	move.w	ms_area,d0
	add.w	(a2),d1
	bra.s	.c
.n:	moveq	#0,d3
	move.b	2(a2,d2.w),d3		; (its width)
	move.w	d0,d2
	add.w	d3,d2
	subq.w	#1,d2
	cmp.w	ms_area+4,d2
	ble.s	.x
	move.w	ms_area,d0
	add.w	(a2),d1
.x:	add.w	d3,d0
	bra.s	.c
.r:	movem.l	(sp)+,d2-d3/a1-a2
	rts

; 0xa326 : the navigation screen's texts : where they end (B446 + 2, + 4 ; B34C), the distance (B238, 0905)
ms_navigation_drawn:
	lea	$b470(a5),a0
	lea	ms_area,a1
	move.l	(a0)+,(a1)+
	move.l	(a0)+,(a1)+
	moveq	#MS_FONT,d3
	bsr	ms_part
	lea	$a04(a5),a0		; the title, in the middle
	moveq	#0,d2
.w:	moveq	#0,d0
	move.b	(a0)+,d0
	beq.s	.we
	moveq	#0,d1
	move.b	2(a1,d0.w),d1
	add.w	d1,d2
	bra.s	.w
.we:	move.w	ms_area+4,d0
	sub.w	ms_area,d0
	addq.w	#1,d0			; wide
	move.w	ms_area,d3
	cmp.w	d0,d2
	bgt.s	.t
	sub.w	d2,d0
	addq.w	#1,d0
	asr.w	#1,d0
	add.w	d0,d3
.t:	move.w	d3,d0
	move.w	ms_area+2,d1
	lea	$a04(a5),a0
	bsr	ms_text
	move.b	G_POINT(a5),d4
	ext.w	d4			; p
	move.w	d4,d5
	mulu.w	#26,d5
	lea	$44eb(a5,d5.l),a3	; r
	lea	$9f7(a5),a4		; ("NONE")
	cmp.b	$44e1(a5),d4
	bge.s	.nm
	moveq	#0,d2
	move.w	$a(a3),d2
	lea	(a5,d2.l),a4
.nm:	lea	$a14(a5),a0		; its text, "%s" its name, then A26's
.s1:	move.b	(a0),d2
	beq.s	.s3
	cmp.b	#'%',d2
	bne.s	.s2
	cmp.b	#'s',1(a0)
	bne.s	.s2
	addq.l	#2,a0
	move.l	a0,-(sp)
	move.l	a4,a0
	bsr	ms_text
	move.l	(sp)+,a0
	bra.s	.s1
.s2:	move.b	(a0)+,ms_one
	move.l	a0,-(sp)
	lea	ms_one,a0
	bsr	ms_text
	move.l	(sp)+,a0
	bra.s	.s1
.s3:	lea	$a26(a5),a0
	bsr	ms_text
	lea	$b446(a5),a3
	PWW	d0,2(a3)
	PWW	d1,4(a3)
	moveq	#0,d0
	bsr	ms_frame
	move.w	d4,d0
	bsr	ms_out_of_system
	move.w	d0,d6			; out
	lea	$9dc(a5),a0		; ("Out-system")
	bne.s	.tx
	lea	$9e7(a5),a0		; ("CALCULATING")
	move.l	$4422(a5),d0
	ble.s	.tx
	lea	$b238(a5),a0		; the distance, then 9F3's
	lea	ms_digits+12,a1
	clr.b	-(a1)
.dg:	divul.l	#10,d2:d0
	add.b	#'0',d2
	move.b	d2,-(a1)
	tst.l	d0
	bne.s	.dg
.d1:	move.b	(a1)+,(a0)+
	bne.s	.d1
	subq.l	#1,a0
	lea	$9f3(a5),a1
.d2:	move.b	(a1)+,(a0)+
	bne.s	.d2
	lea	$b238(a5),a0
.tx:	cmp.w	#-$63,$b348(a5)		; (0x9026)
	beq.s	.nt
	move.w	$b348(a5),d0
	move.w	$b34a(a5),d1
	bsr	ms_text
	lea	$b446(a5),a3
	PWW	d0,2(a3)
	PWW	d1,4(a3)
	move.w	d0,$b34c(a5)
.nt:	tst.w	d6
	bne.s	.r
	move.l	$4422(a5),d0
	PWL	d0,$905(a5)
.r:	rts

; ms_ptr_alloc d0 = k, a0 = where : a fake far pointer to allocation k ("alloc")
MS_ALLOC	macro
	moveq	#\1,d0
	moveq	#0,d1
	moveq	#15,d2
	bsr	ms_fake
	move.l	d0,\2(a5)
	endm

; 0x3a3c1 : the cockpit of the player's class (PCSHIP.Vnn, C944), its screens and windows
ms_cockpit:
	move.w	#$0100,$89c1(a5)
	moveq	#0,d0
	bsr	flight_object
	move.w	$16(a4),d6		; nn
	moveq	#MS_COCKPITS,d3
	bsr	ms_part
	move.w	d6,d0
	mulu.w	#MS_CP,d0
	add.l	d0,a1
	move.l	a1,a4			; its entry
	lea	$c944(a5),a0		; ("pcship.vnn")
	lea	.name(pc),a1
.nm:	move.b	(a1)+,(a0)+
	bne.s	.nm
	move.w	d6,d0
	divu.w	#10,d0
	add.b	#'0',d0
	move.b	d0,$c944+8(a5)
	swap	d0
	add.b	#'0',d0
	move.b	d0,$c944+9(a5)
	clr.b	$c944+10(a5)
	clr.w	$b20b(a5)		; (0x9241)
	clr.w	$b20d(a5)
	clr.w	$b21a(a5)
	clr.w	$b21c(a5)
	clr.b	$b20a(a5)
	clr.b	$b219(a5)
	lea	$b184(a5),a0		; (0x951e)
	lea	$b172(a5),a1
	moveq	#7-1,d0
.z1:	clr.b	(a0)+
	clr.b	(a1)+
	dbra	d0,.z1
	tst.w	$adae(a5)		; (0x5a47 : no ship talks at the start)
	bne.s	.ld
	clr.l	$b18e(a5)		; (0xcdac)
	clr.l	$b192(a5)
	lea	$893c(a5),a3
	lea	$c944(a5),a2
	bsr	ms_load_table
	lea	$897c(a5),a3
	lea	$c944(a5),a2
	bsr	ms_load_table
.ld:	move.l	(a4),a0			; block 0Dh at 754
	add.l	a4,a0
	move.w	d6,d0
	mulu.w	#MS_CP,d0
	sub.l	d0,a0
	move.l	4(a4),d0
	lea	$754(a5),a1
	bsr	.copy
	tst.w	$12b8(a5)
	bne.s	.nr
	move.l	40(a4),d0
	PWW	d0,$8852(a5)
	move.w	#$f0ff,$12b8(a5)	; (a near block : 0xfff0)
.nr:	moveq	#0,d1			; the missiles' slots (0x2badc)
	moveq	#0,d2
	move.b	O_SLOTS(a5),d1
	bra.s	.ws
.w:	move.w	d1,d0
	mulu.w	#10,d0
	cmp.w	#$b,O_SLOTS+1(a5,d0.l)
	bne.s	.ws
	addq.w	#1,d2
.ws:	dbra	d1,.w
	tst.w	d2
	beq	.nw
	cmp.w	#3,d2
	bne.s	.w2
	moveq	#2,d2
.w2:	PWW	d2,$cd58(a5)
	moveq	#0,d5
.wp:	move.w	d5,d0
	add.w	#$e,d0
	move.w	d6,d1
	moveq	#4,d2
	bsr	ms_fake
	move.l	d0,$12ba(a5,d5.w*4)
	addq.w	#1,d5
	PRW	$cd58(a5),d0
	cmp.w	d0,d5
	blo.s	.wp
	subq.w	#1,d0			; (block n + 0Eh : entry 1 + n - 1)
	lsl.w	#3,d0
	move.l	8(a4,d0.w),a0
	move.l	12(a4,d0.w),d0
	add.l	a4,a0
	move.w	d6,d1
	mulu.w	#MS_CP,d1
	sub.l	d1,a0
	lea	$9024(a5),a1
	bsr	.copy
	move.w	#$6400,$cd5c(a5)
.nw:	lea	$b3c6(a5),a0		; BD6A : a copy of B3C6 (its words 6, 10 : the 68030's order there, the PC's here)
	lea	$bd6a(a5),a1
	moveq	#16,d0
	bsr	.copy
	move.w	$bd70(a5),d0
	ror.w	#8,d0
	move.w	d0,$bd70(a5)
	move.w	$bd74(a5),d0
	ror.w	#8,d0
	move.w	d0,$bd74(a5)
	bsr	ms_screens_windows
	lea	$b3e6(a5),a3
	bsr	ms_window
	move.w	#$c6b3,$b3e6(a5)	; (B3C6)
	lea	.frames(pc),a2
.fr:	move.w	(a2)+,d0
	bmi.s	.fe
	moveq	#0,d1
	move.w	(a2)+,d1
	PRW	$a83a(a5),d2		; rec
	and.l	#$ffff,d2
	lea	(a5,d2.l),a3
	move.w	(a5,d1.l),2(a3)
	move.w	2(a5,d1.l),4(a3)
	bsr	ms_frame
	bra.s	.fr
.fe:	lea	$822(a5),a0
	lea	$b45c(a5),a1
	bsr	.swap4
	lea	$82a(a5),a0
	lea	$b470(a5),a1
	bsr	.swap4
	clr.w	$918(a5)
	lea	$8914(a5),a3
	lea	$c944(a5),a2
	bsr	ms_load_table
	move.w	#$f0ff,$b19c(a5)
	move.w	#$a621,$b19e(a5)
	clr.l	$8f9(a5)
	moveq	#0,d0			; (79AE : the PC's long across the 68030's longs 79AC and 79B0)
	bsr	.at79ae
	clr.l	$8e5(a5)
	tst.l	$bd7a(a5)
	beq.s	.a1
	MS_ALLOC	1,$8f9
	moveq	#2,d0
	moveq	#0,d1
	moveq	#15,d2
	bsr	ms_fake
	bsr	.at79ae
.a1:	move.b	$88d(a5),d0		; (the PC's word 88D : its byte 88E at 88F, the 68030's word 88E)
	or.b	$88f(a5),d0
	beq.s	.a2
	MS_ALLOC	3,$8e9
.a2:	tst.l	$8ed(a5)
	beq.s	.a3
	MS_ALLOC	4,$8e5
.a3:	lea	$8a18(a5),a0		; (MESSAGE.Vnn)
	moveq	#0,d0
	bsr	ms_name_fake
	move.l	d0,$90e(a5)
	MS_ALLOC	5,$912
	lea	$b1a8(a5),a0		; (0xab4f)
	moveq	#10-1,d0
.z2:	clr.w	(a0)+
	dbra	d0,.z2
	move.w	#-1,$909(a5)
	clr.b	$7b76(a5)
	move.w	#8,$8f1(a5)
	move.w	#$3e,d3
	bsr	.kind
	PWW	d0,$7c6e(a5)
	move.w	#$3f,d3
	bsr	.kind
	PWW	d0,$7c70(a5)
	lea	$c2de(a5),a0
	moveq	#200/4-1,d0
.z3:	clr.l	(a0)+
	dbra	d0,.z3
	rts
.kind:	moveq	#0,d0			; d3 = kind -> d0 the first class of it (records + 18h : the 68030's order below 48)
.k:	move.w	d0,-(sp)
	bsr	w_class
	move.w	(sp)+,d0
	move.w	$18(a0),d1
	cmp.w	#48,d0
	blo.s	.k1
	ror.w	#8,d1
.k1:	cmp.w	d3,d1
	beq.s	.kr
	addq.w	#1,d0
	cmp.w	#$3f,d0
	bls.s	.k
.kr:	rts
.at79ae:	move.l	d0,d1			; d0 : a far pointer as the 68030 keeps it (the PC's bytes in memory order) at 79AE
	rol.l	#8,d1
	move.b	d1,$79ad(a5)
	rol.l	#8,d1
	move.b	d1,$79ac(a5)
	rol.l	#8,d1
	move.b	d1,$79b3(a5)
	rol.l	#8,d1
	move.b	d1,$79b2(a5)
	rts
.copy:	subq.w	#1,d0			; d0 bytes a0 -> a1
	bmi.s	.cr
.cc:	move.b	(a0)+,(a1)+
	dbra	d0,.cc
.cr:	rts
.swap4:	moveq	#4-1,d0			; 4 words of the PC's a0 -> the 68030's a1
.sw:	move.w	(a0)+,d1
	ror.w	#8,d1
	move.w	d1,(a1)+
	dbra	d0,.sw
	rts
.name:	dc.b	"pcship.v",0
	even
.frames:	dc.w	4,$812, 5,$816, 2,$81a, 3,$81e, -1

; 0x3a338 : the windows of the two screens (B424, B446 : their pictures B458, B46C copies of B3C6), mode 1 the weapons, 5 the navigation
ms_screens_windows:
	lea	$b3c6(a5),a0
	lea	$b458(a5),a1
	lea	$b46c(a5),a2
	moveq	#16-1,d0
.c:	move.b	(a0),(a1)+
	move.b	(a0)+,(a2)+
	dbra	d0,.c
	moveq	#0,d4
	lea	$b424(a5),a3
	move.w	#$58b4,d5		; (B458)
	moveq	#1,d6
	bsr.s	.one
	moveq	#1,d4
	lea	$b446(a5),a3
	move.w	#$6cb4,d5		; (B46C)
	moveq	#5,d6
.one:	bsr	ms_window
	move.w	d5,(a3)
	move.w	#$b9bd,$c(a3)		; (BDB9)
	move.w	d4,d0
	move.w	d6,d1
	bsr	ms_screen_mode
	clr.w	$46c1(a5,d4.w*2)
	rts

; 0x7bd2(rec a3, 2, 8A88, 8A82) : a window's record ; FONTS.FNT block 2 (B3DE : loaded once) its font ; A83A = rec. Keeps a3-a5.
ms_window:
	tst.l	$b3de(a5)
	bne.s	.f
	lea	$53e(a5),a0
	moveq	#2,d0
	bsr	ms_name_fake
	move.l	d0,$b3de(a5)
.f:	move.l	$b3de(a5),6(a3)
	move.b	$8a88(a5),$a(a3)
	move.b	$8a82(a5),$b(a3)
	move.l	a3,d0
	sub.l	a5,d0
	PWW	d0,$a83a(a5)
	rts

; 0x98c9(n d0.w, mode d1.w) : the mode of the cockpit's screen n (B200 + 15 n : its message ended if another mode)
ms_screen_mode:
	moveq	#0,d2
	move.b	$46be(a5,d0.w),d2
	move.w	d0,d3
	lsl.w	#2,d3
	add.w	d2,d3
	cmp.w	$46a6(a5,d3.w*2),d1
	beq.s	.s
	move.w	d0,d2
	mulu.w	#15,d2
	clr.b	$b20a(a5,d2.l)
	clr.l	$b20b(a5,d2.l)
.s:	clr.b	$46be(a5,d0.w)
	lsl.w	#3,d0
	move.w	d1,$46a6(a5,d0.w)
	rts

; 0x8fe1(n d0.w, rec a3) : B346 + 8 n : a window's record, its x, y (the PC's words), 0
ms_frame:
	lsl.w	#3,d0
	lea	$b346(a5,d0.w),a0
	move.l	a3,d1
	sub.l	a5,d1
	move.w	d1,(a0)
	move.w	2(a3),d1
	ror.w	#8,d1
	move.w	d1,2(a0)
	move.w	4(a3),d1
	ror.w	#8,d1
	move.w	d1,4(a0)
	clr.w	6(a0)
	rts

; 0x3108a : the player's ship (object 0) and his wingmen's, the navigation points ; no pilot (C1B4 = -1) : pilot -1's record (the
; bytes in front of the pilots') read as a pilot's record (MS_NOPILOT)
ms_player:
	cmp.w	#-1,$c1b4(a5)
	bne.s	ms_player1
	moveq	#0,d0
	bsr	ms_no_pilot
	bsr.s	ms_player1
	moveq	#1,d0
; d0.w = 0 : pilot -1's bytes as a pilot's ; 1 : back
ms_no_pilot:
	movem.l	d0-d3/a0-a2,-(sp)
	moveq	#MS_NOPILOT,d3
	bsr	ms_part
	lea	$75ce-62(a5),a0
	lea	ms_np,a2
	moveq	#62-1,d1
.c:	move.b	(a0)+,(a2)+
	dbra	d1,.c
	lea	$75ce-62(a5),a0
	lea	ms_np,a2
	moveq	#0,d1
.p:	move.b	(a1,d1.w),d2
	ext.w	d2
	tst.w	d0
	bne.s	.b
	move.b	(a2,d2.w),(a0,d1.w)	; (a pilot's byte d1 : the state's byte perm[d1])
	bra.s	.n
.b:	move.b	(a2,d1.w),(a0,d2.w)
.n:	addq.w	#1,d1
	cmp.w	#62,d1
	blo.s	.p
	movem.l	(sp)+,d0-d3/a0-a2
	rts
ms_player1:
	clr.w	$4683(a5)
	clr.b	$cc88(a5)
	lea	$cc92(a5),a0
	moveq	#7-1,d0
.z:	clr.b	(a0)+
	dbra	d0,.z
	clr.w	$cc86(a5)
	clr.w	$cc9e(a5)
	move.w	$c1b4(a5),d0
	move.w	d0,d6			; p
	bsr	ms_pil
	move.l	a0,a3			; q
	moveq	#0,d0
	move.b	$14(a3),d0
	move.w	d0,$4685(a5)
	move.w	$15(a3),d1
	moveq	#12,d2
	moveq	#0,d3
	bsr	ms_load_class
	moveq	#0,d1
	move.b	$13(a3),d1
	beq.s	.cr
	move.w	$4685(a5),d0
	bsr	ms_own_file
	moveq	#0,d0
	bsr	ms_own_ship
	bra.s	.sec
.cr:	moveq	#0,d0
	move.w	$4685(a5),d1
	moveq	#-1,d2
	st	w_mission
	bsr	w_create
.sec:	move.b	$c1ae+1(a5),$1d(a3)
	cmp.w	#-1,$cc(a5)
	beq.s	.ps
	move.b	$cc(a5),$1d(a3)
.ps:	moveq	#0,d7
	move.w	d6,d1
	moveq	#-1,d2
	bsr	ms_pilot_ship
	lea	$468d(a5),a0
	moveq	#9-1,d0
.z2:	clr.b	(a0)+
	dbra	d0,.z2
	move.w	#1,$7d8c(a5)
	move.w	#-1,$468b(a5)
	moveq	#0,d5			; k
.k:	move.w	$c1b6(a5,d5.w*2),d6
	cmp.w	#-1,d6
	beq.s	.n
	move.w	d6,d0
	bsr	ms_pil
	moveq	#0,d1
	move.b	$3b(a0),d1		; v
	cmp.w	#$19,d1
	beq.s	.in
	cmp.w	#5,$35(a0)
	bne.s	.in
	moveq	#0,d0			; (0x30b38)
	move.w	$cf98(a5),d0
	add.w	d1,d0
	add.w	d1,d0
	tst.w	(a5,d0.l)
	beq.s	.n
.in:	move.w	d6,d1
	bsr	nm_sector_of
	cmp.w	#-1,d0
	bne.s	.n
	move.w	d6,d0
	move.w	$c1ae(a5),d1
	bsr	ms_ship
.n:	addq.w	#1,d5
	cmp.w	#8,d5
	blo.s	.k
	clr.w	$7d8c(a5)
	bsr	ms_points
	move.w	$c1b2(a5),$b1d4(a5)
	clr.b	$9384(a5)
	clr.w	$46d8(a5)
	rts

; 0x3310c : the navigation points (BECC : 8 records of 64 bytes : type, pilot or sector, the PC's order ; 44EB : 26 bytes each), the
; first one offered aimed at
ms_points:
	moveq	#0,d5			; (0x3100c : the pilots' sectors)
.p:	move.w	d5,d0
	lsl.w	#6,d0
	lea	$becc(a5,d0.w),a3
	PRW	(a3),d1
	cmp.w	#1,d1
	blt.s	.pn
	cmp.w	#6,d1
	bgt.s	.pn
	cmp.w	#5,d1
	beq.s	.pn
	PRW	2(a3),d6		; p
	move.w	d6,d0
	bsr	ms_pil
	tst.w	$8018(a5)
	bne.s	.ps
	cmp.w	#6,d1
	beq.s	.ps
	cmp.b	#-1,$1d(a0)
	beq.s	.pn
.ps:	move.l	a0,a4
	move.w	d6,d1
	bsr	nm_sector_of
	move.b	d0,$1d(a4)
.pn:	addq.w	#1,d5
	cmp.w	#8,d5
	blo.s	.p
	clr.w	$7f4e(a5)
	moveq	#0,d5			; n
	moveq	#0,d4			; si
	lea	$becc(a5),a3		; di
	sf	ms_have_v
.l:	cmp.w	#-1,(a3)
	beq	.le
	cmp.w	#8,d5
	bge	.le
	PRW	(a3),d6			; t
	PRW	2(a3),d7		; x
	move.w	d5,d0
	mulu.w	#26,d0
	lea	$44eb(a5,d0.l),a4	; r
	clr.b	9(a4)
	cmp.w	#6,d6
	bhi.s	.nt
	cmp.w	#0,d6
	beq.s	.sec
	cmp.w	#5,d6
	bne.s	.pil
.sec:	move.w	d7,d0
	bsr	ms_sec
	move.l	a0,ms_v6
	lea	$1f(a0),a0
	lea	ms_v,a1
	move.l	(a0)+,(a1)+
	move.l	(a0)+,(a1)+
	move.l	(a0)+,(a1)+
	bra.s	.got
.pil:	move.w	d7,d0
	bsr	ms_pil
	move.l	a0,ms_v6
	move.w	d7,d0
	lea	ms_v,a1
	bsr	ms_where
.got:	st	ms_have_v
	move.b	d5,$44e3(a5,d4.w)
	addq.w	#1,d4
.nt:	tst.b	ms_have_v
	beq	.le			; (a point of an unknown type first : not modelled)
	move.w	d6,5(a4)
	move.b	2(a3),7(a4)		; (the PC's low byte)
	st	8(a4)
	move.l	a3,d0
	sub.l	a5,d0
	addq.w	#4,d0
	move.w	d0,$c(a4)
	lea	ms_v,a0
	lea	$e(a4),a1
	move.l	(a0)+,(a1)+
	move.l	(a0)+,(a1)+
	move.l	(a0)+,(a1)+
	move.l	ms_v,d0
	divs.l	#100,d0
	asr.l	#8,d0
	move.w	d0,(a4)
	move.l	ms_v+8,d0
	divs.l	#100,d0
	asr.l	#8,d0
	move.w	d0,2(a4)
	move.l	ms_v6,d0
	sub.l	a5,d0
	move.w	d0,$a(a4)
	addq.w	#1,d5
	move.b	d5,$44e1(a5)
	lea	64(a3),a3
	bra	.l
.le:	move.b	d5,$44e1(a5)
	cmp.w	#8,d4			; (8 points : the original's byte 44EB, the low one of the word 44EB)
	bne.s	.le1
	st	$44ec(a5)
	bra.s	.le2
.le1:	st	$44e3(a5,d4.w)
.le2:
	clr.b	$44e2(a5)
	clr.b	G_POINT(a5)
	tst.w	d5
	beq.s	.r
	moveq	#0,d6
.aim:	move.w	d6,d0
	bsr	ms_aim_point
	bne.s	.r
	addq.w	#1,d6
	bra.s	.aim
.r:	rts

; 0xa538 : d0.w = a, point a of the list aimed at if it is offered -> Z = 0 : aimed at
ms_aim_point:
	movem.l	d1-d7/a0-a4,-(sp)
	cmp.b	$44e1(a5),d0
	blt.s	.a
	moveq	#0,d0
.a:	cmp.b	#-1,$44e3(a5,d0.w)
	bne.s	.b
	moveq	#0,d0
.b:	move.b	d0,$44e2(a5)
	move.b	$44e3(a5,d0.w),d0
	and.w	#$ff,d0
	move.w	d0,d7
	bsr	nm_a37f
	tst.w	d0
	bne.s	.no
	move.b	d7,G_POINT(a5)
	move.w	d7,d0
	mulu.w	#26,d0
	move.w	$44f0(a5,d0.l),$6fe0(a5)
	bsr	ms_to_point
	moveq	#1,d0
	bra.s	.r
.no:	moveq	#0,d0
.r:	movem.l	(sp)+,d1-d7/a0-a4
	rts

; 0xacd8 without its checks (instr.i radar_point) : the navigation point on the radar, its distance
ms_to_point:
	move.b	G_POINT(a5),d0
	ext.w	d0
	muls.w	#26,d0
	lea	T_POINTS(a5,d0.l),a4
	move.l	a4,a0
	lea	O_POS(a5),a1
	bsr	in_from
	lea	in_v,a0
	moveq	#0,d0
	lea	in_w,a2
	bsr	frame_of
	lea	in_w,a0
	bsr	spherical
	asr.l	#8,d0
	move.l	d0,I_RANGE(a5)
	moveq	#10,d4
	bra	radar_place

; 0x3ab08 : once (89C3) : the objects taken out, the scenery's planets, the common classes ; d0.w series
ms_objects_start:
	movem.l	d0-d7/a0-a4,-(sp)
	cmp.w	#$0100,$89c3(a5)	; (1 : the PC's order)
	beq	.r
	move.w	#$0100,$89c3(a5)
	st	$b24(a5)
	move.w	d0,-(sp)
	moveq	#0,d2
.rm:	move.w	d2,d0
	bsr	w_remove
	addq.w	#1,d2
	cmp.w	#$46,d2
	blo.s	.rm
	move.w	(sp)+,d0
	clr.w	$43c5(a5)
	clr.w	G_STEPS(a5)
	clr.w	$46da(a5)
	move.w	#-1,$4689(a5)
	move.w	#-1,$4698(a5)
	lea	MS_SLOTS(a5),a0
	moveq	#5-1,d1
.sl:	move.w	#-1,(a0)
	lea	22(a0),a0
	dbra	d1,.sl
	ifle	MS_STAGE-2
	bra	.r
	endc
	bsr	ms_planets
	ifle	MS_STAGE-3
	bra	.r
	endc
	bsr	ms_common_classes
.r:	movem.l	(sp)+,d0-d7/a0-a4
	rts

; 0x3a24d : the scenery (B468 : PLANETS.Vnn block 0) and the series' planets (C6E2 : 4 records of 8 bytes each) ; d0.w series
ms_planets:
	tst.l	$b468(a5)
	bne	.r
	move.w	d0,d6
	PRW	$c9ae(a5),d1		; (nn)
	move.w	d1,d5
	moveq	#0,d0
	moveq	#5,d2
	bsr	ms_fake
	move.l	d0,$b468(a5)
	PRL	$c994(a5),d0
	cmp.l	#$1964,d0
	blt	.r
	subq.w	#1,d6
	bmi	.r
	lsl.w	#5,d6
	PRW	$c6e2(a5),d0
	add.w	d0,d6			; (the series' records)
	moveq	#0,d4			; k
.k:	moveq	#0,d3
	move.w	d4,d3
	lsl.w	#3,d3
	add.w	d6,d3			; e (16 bits)
	lea	(a5,d3.l),a3
	cmp.w	#-1,(a3)
	bne.s	.p
	move.w	#-1,$89ac(a5,d4.w*2)
	bra.s	.n
.p:	bsr	w_free
	cmp.w	#-1,d0
	beq.s	.w
	bsr	ms_planet
.w:	PWW	d0,$89ac(a5,d4.w*2)
.n:	addq.w	#1,d4
	cmp.w	#4,d4
	blo.s	.k
.r:	rts

; 0x3a13c : object d0.w a planet of record a3 (block - 1, yaw, pitch, roll : the PC's order), 7.3 million units away ; d5.w nn
; (PLANETS.Vnn). Keeps d0, d4-d6, a3.
ms_planet:
	movem.l	d0/d4-d6/a3,-(sp)
	move.w	d0,d7
	move.w	#3,O_TYPE(a5,d7.w*2)
	lea	O_RIGHT+12*$45(a5),a0	; (0xe6db : object 45h's axes, the identity)
	lea	O_TOP+12*$45(a5),a1
	lea	O_FRONT+12*$45(a5),a2
	moveq	#3-1,d0
.z:	clr.l	(a0)+
	clr.l	(a1)+
	clr.l	(a2)+
	dbra	d0,.z
	move.l	#256,O_RIGHT+12*$45(a5)
	move.l	#256,O_TOP+12*$45+4(a5)
	move.l	#256,O_FRONT+12*$45+8(a5)
	PRW	2(a3),d0
	neg.w	d0
	lea	O_RIGHT+12*$45(a5),a0
	lea	O_FRONT+12*$45(a5),a1
	moveq	#1,d1
	bsr	.turn
	PRW	4(a3),d0
	neg.w	d0
	lea	O_TOP+12*$45(a5),a0
	lea	O_FRONT+12*$45(a5),a1
	moveq	#0,d1
	bsr	.turn
	PRW	6(a3),d0
	lea	O_RIGHT+12*$45(a5),a0
	lea	O_TOP+12*$45(a5),a1
	moveq	#0,d1
	bsr	.turn
	lea	O_FRONT+12*$45(a5),a0
	move.w	d7,d0
	mulu.w	#12,d0
	lea	O_POS(a5,d0.l),a2
	move.l	#$753000,d0
	bsr	v_times
	clr.w	$4880(a5,d7.w*2)
	clr.w	O_IMAGE(a5,d7.w*2)
	clr.w	O_W641E(a5,d7.w*2)
	move.w	#$ff,$4c0e(a5,d7.w*2)
	PRW	(a3),d0
	addq.w	#1,d0
	move.w	d5,d1
	moveq	#5,d2
	bsr	ms_fake
	move.l	d0,O_POINTER(a5,d7.w*4)
	movem.l	(sp)+,d0/d4-d6/a3
	rts
.turn:	movem.l	d4-d7/a3,-(sp)		; (f.turn : a0, a1 turned by d0.w (d1 : yaw), object 45h's axes made orthonormal)
	bsr	flight_rotate
	move.w	#$45,d0
	bsr	flight_object
	bsr	flight_reorthonormalise
	movem.l	(sp)+,d4-d7/a3
	rts

; 0x3ab66 : OBJECTS.VGA's blocks of the shots, explosions... (8854), the classes that share them, slot 4 : MISSILE.V01
ms_common_classes:
	lea	$8854(a5),a3
	lea	.objects(pc),a2
	bsr	ms_load_table
	lea	.pairs1(pc),a0
	bsr	.copy
	moveq	#1,d0
	moveq	#$10,d1
	moveq	#$b,d2
	moveq	#4,d3
	bsr	ms_load_class
	lea	.pairs2(pc),a0
.copy:	moveq	#0,d0
	moveq	#0,d1
	move.w	(a0)+,d0
	beq.s	.r
	move.w	(a0)+,d1
	move.l	(a5,d1.l),(a5,d0.l)
	bra.s	.copy
.r:	rts
.pairs1:	dc.w	$35ed,$36e0, $34fa,$36e0, $3221,$36e0, $312e,$36e0, $210b,$1c4c, $204e,$1b8f, 0
.pairs2:	dc.w	$27b0,$24d7, $23e4,$24d7, $26bd,$24d7, $25ca,$24d7, $26f3,$241a, $2327,$241a, $2600,$241a, $250d,$241a, 0
.objects:	dc.b	"objects.vga",0
	even

; 0x399f0 : a3 = a table of 8 bytes (where, far name or 0 : a2's, block ; the PC's order) : each pointer still 0 loaded (a fake
; one) ; -> d0.w 0 : a block empty (the table's end), 1 : all. Destroys d1-d3, a0, a3.
ms_load_table:
.e:	PRW	(a3),d3
	tst.w	d3
	beq.s	.all
	and.l	#$ffff,d3
	tst.l	(a5,d3.l)
	bne.s	.n
	move.l	a2,a0
	PRL	2(a3),d0
	tst.l	d0
	beq.s	.nm
	and.l	#$ffff,d0
	lea	(a5,d0.l),a0
.nm:	PRW	6(a3),d0
	bsr	ms_name_fake
	move.l	d0,(a5,d3.l)
	beq.s	.r
.n:	addq.l	#8,a3
	bra.s	.e
.all:	moveq	#1,d0
.r:	rts

; a0 = a file's name (mission.FILE_TAGS), d0.w = block -> d0.l = a fake far pointer to it (0 : an empty block : MS_EMPTY's).
; Destroys d1, d2, a0.
ms_name_fake:
	movem.l	d3-d4/a1-a2,-(sp)
	move.w	d0,d4
	lea	.tags(pc),a1
.t:	move.b	(a1)+,d2		; (tag, its name's start, 0)
	beq.s	.none
	move.l	a0,a2
.c:	move.b	(a1)+,d1
	beq.s	.f
	move.b	(a2)+,d0
	cmp.b	#'A',d0
	blo.s	.lc
	cmp.b	#'Z',d0
	bhi.s	.lc
	add.b	#'a'-'A',d0
.lc:	cmp.b	d0,d1
	beq.s	.c
.s:	tst.b	(a1)+
	bne.s	.s
	bra.s	.t
.f:	moveq	#0,d1			; nn : the digits after the start
.d:	move.b	(a2)+,d0
	sub.b	#'0',d0
	cmp.b	#9,d0
	bhi.s	.got
	mulu.w	#10,d1
	ext.w	d0
	add.w	d0,d1
	bra.s	.d
.got:	ext.w	d2
	cmp.w	#4,d2			; (PCSHIP.Vnn : its empty blocks)
	bne.s	.g1
	cmp.w	#32,d4
	bhs.s	.g1
	movem.l	d1/d3/a1,-(sp)
	moveq	#MS_COCKPITS,d3
	bsr	ms_part
	mulu.w	#MS_CP,d1
	move.l	44(a1,d1.l),d3
	btst	d4,d3
	movem.l	(sp)+,d1/d3/a1
	bne.s	.none
.g1:	move.w	d4,d0
	bsr	ms_fake
	bra.s	.r
.none:	moveq	#0,d0
.r:	movem.l	(sp)+,d3-d4/a1-a2
	rts
.tags:
ms_tags:	dc.b	1,"ship.v",0, 2,"objects.vga",0, 3,"pilotanm.vga",0, 4,"pcship.v",0, 5,"planets.v",0, 6,"cockpit.vga",0
	dc.b	7,"missile.v",0, 8,"fonts.fnt",0, 9,"message.v",0, 10,"xship.v",0, 0
	even

; 0x349d0 : MODULE.nnn's 7 blocks : a record per mission (4 per series) or per series
ms_module:
	lea	.tab(pc),a3
	moveq	#0,d3			; (the block)
.b:	move.w	d0,d4			; record : 4 series + mission, or series
	tst.w	4(a3)
	beq.s	.s
	lsl.w	#2,d4
	add.w	d1,d4
.s:	mulu.w	(a3),d4
	move.w	d3,-(sp)
	bsr	ms_part
	move.w	(sp)+,d3
	add.l	d4,a1
	moveq	#0,d4
	move.w	2(a3),d4
	lea	(a5,d4.l),a2
	move.w	(a3),d4
	subq.w	#1,d4
.c:	move.b	(a1)+,(a2)+
	dbra	d4,.c
	addq.l	#6,a3
	addq.w	#1,d3
	cmp.w	#7,d3
	blo.s	.b
	rts
.tab:	dc.w	$18,$c1ae,1, $3f2,$71dc,1, $200,$becc,1, $3c0,$75ce,1, $28,$bea2,1, $28,$c1c6,0, $de,$c0d0,1

	section	bss
ms_v:		ds.l	3
ms_v6:		ds.l	1
ms_have_v:	ds.b	1
ms_np:		ds.b	62
ms_one:		ds.b	2
ms_digits:	ds.b	12
	even
ms_area:	ds.w	4
ms_tb:		ds.b	TB_SIZE
	even
ms_fl:		ds.l	112
ms_fli:		ds.w	112
ms_files:	ds.l	2
ms_fname:	ds.b	12
	even
	section	text

	ifd	MSTART_TEST
; the test (scripts/mstart68_test.sh) : C:\MSTART.IN (count, stage, then per mission series, mission, the gameflow's 64 bytes, the
; seed) -> C:\MSTART.OUT (the state after each)
ms_test:
	clr.w	-(sp)
	pea	.in(pc)
	move.w	#$3d,-(sp)		; Fopen
	trap	#1
	addq.l	#8,sp
	move.w	d0,d7
	bmi	.r
	clr.w	-(sp)
	pea	.out(pc)
	move.w	#$3c,-(sp)		; Fcreate
	trap	#1
	addq.l	#8,sp
	move.w	d0,d6
	bmi	.r
	lea	ms_test_buf,a4
	moveq	#4,d0
	bsr	.read
	move.w	(a4),d5			; (the count)
	move.w	2(a4),d4		; (the stage)
	bra.s	.next
.one:	moveq	#72,d0
	bsr	.read
	move.w	(a4),d0
	move.w	2(a4),d1
	lea	4(a4),a0
	move.l	68(a4),d2
	bsr	ms_start
	pea	(a5)
	move.l	#$10000,-(sp)
	move.w	d6,-(sp)
	move.w	#$40,-(sp)		; Fwrite
	trap	#1
	lea	12(sp),sp
	cmp.w	#100,d4			; (the whole start : its tables too, ms_tables)
	bne.s	.next
	bsr	ms_tables
	pea	ms_tb
	move.l	#TB_SIZE,-(sp)
	move.w	d6,-(sp)
	move.w	#$40,-(sp)
	trap	#1
	lea	12(sp),sp
	pea	ms_fli
	move.l	#2*112,-(sp)
	move.w	d6,-(sp)
	move.w	#$40,-(sp)
	trap	#1
	lea	12(sp),sp
.next:	dbra	d5,.one
	move.w	d6,-(sp)
	move.w	#$3e,-(sp)
	trap	#1
	addq.l	#4,sp
	move.w	d7,-(sp)
	move.w	#$3e,-(sp)
	trap	#1
	addq.l	#4,sp
.r:	rts
.read:	pea	(a4)			; d0 bytes into ms_test_buf
	move.l	d0,-(sp)
	move.w	d7,-(sp)
	move.w	#$3f,-(sp)		; Fread
	trap	#1
	lea	12(sp),sp
	rts
.in:	dc.b	"C:\MSTART.IN",0
.out:	dc.b	"C:\MSTART.OUT",0
	even
	section	bss
ms_test_buf:	ds.b	72
	section	text
	endc
