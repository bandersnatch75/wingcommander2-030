; flycamp.i - the flight as a mission of the campaign (fly.s -DCAMP_CHILD : FLIGHT.PRG, run by CAMP.PRG : campaign.i) : its command line : the
; address of the gameflow's variables (two hexadecimal words), the card, the mission (series in the high byte, the campaign in its top 4 bits :
; w_campaign, 1 Special Operations 1 : FLIGHT.DAT's BASE1, START1). At the start : the pilots' table from them (0x52677) ; at the end :
; the results into them (0x524d7), and three words after them (68000 order : 4685 the sector's number, SIDE, 7C6A) ; the exit code : B0
; (1 landed, 2 and 3 a script's, 4 dead, 5 given up), 15 : Escape, the mission left, nothing written.
CP_EXTRA	equ	2*770

; the command line -> camp_vars, snd_card (3 : 1 and the music with samples, sampler.i), the mission, the samples' bank
camp_args:
	move.l	basepage,a0
	lea	$80(a0),a0
	tst.b	(a0)+				; (run alone, a test : variables of its own, every pilot there)
	bne	.line
	lea	camp_own,a1
	move.l	a1,camp_vars
	lea	2*80(a1),a1
	moveq	#32-1,d1
.o:	move.w	#$0100,(a1)+
	dbra	d1,.o
	rts
.line:
	bsr	.word
	move.w	d0,camp_vars
	bsr	.word
	move.w	d0,camp_vars+2
	bsr	.word
	ifd	SOUND
	cmp.w	#3,d0
	bne.s	.cd
	move.w	#1,snd_samples
	moveq	#1,d0
.cd:	move.w	d0,snd_card
	endc
	cmp.b	#' ',-1(a0)			; (the mission : series in the high byte, mission in the low one)
	bne.s	.r
	bsr	.word
	move.w	d0,d1				; (the campaign in its top 4 bits : 1 Special Operations 1)
	lsr.w	#8,d1
	lsr.w	#4,d1
	move.w	d1,w_campaign
	and.w	#$0fff,d0
	move.w	d0,camp_mission
	cmp.b	#' ',-1(a0)			; (the samples' bank : high, low)
	bne.s	.r
	bsr	.word
	ifd	SOUND
	move.w	d0,sm_bank
	endc
	bsr	.word
	ifd	SOUND
	move.w	d0,sm_bank+2
	endc
.r:	rts
.word:	moveq	#0,d0
	moveq	#4-1,d2
.d:	move.b	(a0)+,d1
	sub.b	#'0',d1
	cmp.b	#9,d1
	bls	.n
	subq.b	#7,d1
.n:	lsl.w	#4,d0
	and.w	#15,d1
	or.w	d1,d0
	dbra	d2,.d
	addq.l	#1,a0				; (the space)
	rts

; DATA\FLIGHT.DAT (make_flight.py : what the missions share) -> a0, with room right after it for the largest DATA\CPITnn.DAT (a cockpit's :
; made for that place ; read by camp_cockpit once the start has named it) ; Z set : one missing
camp_load:
	movem.l	d1-d7/a1-a6,-(sp)
	lea	camp_common,a4
	bsr	.size
	beq	.r
	move.l	d6,d4				; (FLIGHT.DAT's size)
	moveq	#0,d3				; the largest cockpit
	clr.w	-(sp)				; (Fsfirst, Fsnext)
	pea	camp_cpits
	move.w	#$4e,-(sp)
	trap	#1
	addq.l	#8,sp
.cp:	tst.l	d0
	bne.s	.cpe
	move.w	#$2f,-(sp)			; (Fgetdta)
	trap	#1
	addq.l	#2,sp
	move.l	d0,a0
	move.l	26(a0),d0
	cmp.l	d3,d0
	bls.s	.cn
	move.l	d0,d3
.cn:	move.w	#$4f,-(sp)
	trap	#1
	addq.l	#2,sp
	bra.s	.cp
.cpe:	tst.l	d3
	beq	.no
	move.l	d4,d6
	add.l	d3,d6
	bsr	.alloc
	beq	.r
	move.l	d4,d6
	bsr	.read
	beq	.r
	move.l	a5,camp_base
	move.l	d4,camp_size
	move.l	d3,camp_room
	move.l	a5,a0
	moveq	#1,d0
.r:	movem.l	(sp)+,d1-d7/a1-a6
	rts
; a4 = a file's name -> d6 = its size ; Z set : none
.size:	clr.w	-(sp)				; Fsfirst
	move.l	a4,-(sp)
	move.w	#$4e,-(sp)
	trap	#1
	addq.l	#8,sp
	tst.l	d0
	bne.s	.no
	move.w	#$2f,-(sp)			; (Fgetdta)
	trap	#1
	addq.l	#2,sp
	move.l	d0,a0
	move.l	26(a0),d6
	moveq	#1,d0
	rts
; d6 = a size -> a5 = memory of its own ; Z set : none
.alloc:	move.w	#3,-(sp)			; Mxalloc(size, any memory)
	move.l	d6,-(sp)
	move.w	#$44,-(sp)
	trap	#1
	addq.l	#8,sp
	move.l	d0,a5
	tst.l	d0
	rts
; a4 = a file's name, d6 = its size -> read at a5 ; Z set : not all
.read:	clr.w	-(sp)				; Fopen, Fread, Fclose
	move.l	a4,-(sp)
	move.w	#$3d,-(sp)
	trap	#1
	addq.l	#8,sp
	tst.l	d0
	bmi.s	.no
	move.w	d0,d7
	move.l	a5,-(sp)
	move.l	d6,-(sp)
	move.w	d7,-(sp)
	move.w	#$3f,-(sp)
	trap	#1
	lea	12(sp),sp
	move.l	d0,d5
	move.w	d7,-(sp)
	move.w	#$3e,-(sp)
	trap	#1
	addq.l	#4,sp
	cmp.l	d6,d5
	bne.s	.no
	moveq	#1,d0
	rts
.no:	moveq	#0,d0
	rts

; the mission's own pieces (ms_tables) into pp_tab, its state's flag (the top of the loop) ; its cockpit (PCSHIP.Vnn, nn its
; player's class's +16h) : DATA\CPITnn.DAT read right after FLIGHT.DAT, its VIEWS, HITS, PILOT (COCKPITS), its sets in SETS
; (make_fly.VARIABLE_SETS : 1, 4, 5), its flags ; Z set : none
camp_cockpit:
	movem.l	d1-d7/a0-a4,-(sp)
	move.l	a5,pp_tab+P_STATE
	move.l	#ms_tb+TB_KINDS,pp_tab+P_KINDS
	move.l	#ms_tb+TB_SHIPS,pp_tab+P_SHIPS
	move.l	#ms_tb+TB_CLASSES,pp_tab+P_CLASSES
	move.l	#ms_tb+TB_OBJECTS,pp_tab+P_OBJECTS
	move.l	#ms_tb+TB_POINTS,pp_tab+P_POINTS
	move.l	#ms_fl,pp_tab+P_FLAMES
	move.l	#ms_fl,flames_data
	or.b	#4,pp_flags+1			; (the state at the loop's top : no image before the first step)
	moveq	#0,d0
	move.b	$4b3c(a5),d0
	mulu.w	#$f3,d0
	move.w	$14bc+$16(a5,d0.l),d7		; nn
	cmp.w	#64,d7
	bhs	.no
	lea	camp_cpit+9,a0			; DATA\CPITnn.DAT
	moveq	#0,d0
	move.w	d7,d0
	divu.w	#10,d0
	add.b	#'0',d0
	move.b	d0,(a0)+
	swap	d0
	add.b	#'0',d0
	move.b	d0,(a0)
	clr.w	-(sp)				; (Fopen, Fread, Fclose)
	pea	camp_cpit
	move.w	#$3d,-(sp)
	trap	#1
	addq.l	#8,sp
	move.w	d0,d6
	bmi	.no
	move.l	camp_base,a0
	add.l	camp_size,a0
	move.l	a0,-(sp)
	move.l	camp_room,-(sp)
	move.w	d6,-(sp)
	move.w	#$3f,-(sp)
	trap	#1
	lea	12(sp),sp
	move.l	d0,d5
	move.w	d6,-(sp)
	move.w	#$3e,-(sp)
	trap	#1
	addq.l	#4,sp
	tst.l	d5
	ble	.no
	move.w	d7,d0				; its entry of COCKPITS
	mulu.w	#COCKPIT_SIZE,d0
	move.l	pp_tab+P_COCKPITS,a2
	add.l	d0,a2
	tst.l	(a2)
	beq.s	.no
	move.l	pp_base,a0
	moveq	#3-1,d1
	lea	pp_tab+P_VIEWS,a1		; (VIEWS, HITS, PILOT : one after the other in PIECES)
.c:	move.l	(a2)+,d0
	add.l	a0,d0
	move.l	d0,(a1)+
	dbra	d1,.c
	move.l	pp_tab+P_SETS,a1		; its sets
	moveq	#1,d1
	bsr.s	.set
	moveq	#4,d1
	bsr.s	.set
	moveq	#5,d1
	bsr.s	.set
	move.w	(a2),d0				; its flags
	and.w	#3,d0
	and.w	#~3,pp_flags
	or.w	d0,pp_flags
	moveq	#1,d0
	bra.s	.r
.no:	moveq	#0,d0
.r:	movem.l	(sp)+,d1-d7/a0-a4
	rts
.set:	move.w	(a2)+,d0			; d1 = the slot <- the set of the next word
	move.l	(a1,d0.w*4),(a1,d1.w*4)
	rts

; the start : the player's names (CAMP's : 60h bytes in front of its variables, as 4629 : the radio's $C, $N, $R), the pilots' table,
; and the wingman gone if his pilot is
camp_start:
	move.l	camp_vars,a0
	lea	camp_own,a1
	cmp.l	a1,a0
	beq	.own
	lea	-$60(a0),a1
	lea	$4629(a5),a2
	moveq	#$3f-1,d1			; (the three names)
.nm:	move.b	(a1)+,(a2)+
	dbra	d1,.nm
	move.b	1(a1),d0			; 4668 the rank (state68 : 68000 order)
	lsl.w	#8,d0
	move.b	(a1),d0
	move.w	d0,$4668(a5)
	lea	2*80(a0),a0
	moveq	#0,d0
	move.w	$cf98(a5),d0
	lea	(a5,d0.l),a1
	moveq	#32-1,d1
.t:	move.w	(a0)+,d0
	ror.w	#8,d0
	move.w	d0,(a1)+
	dbra	d1,.t
.own:	rts

; the mission's start (mstart.i ms_start) into the state a5 (its tables : ms_tables) : CAMP's gameflow words (alone : camp_own's ;
; -DCAMP_MISSION, the tests : the bench's words and seed, camp_inputs.i : tools-py/wc/mstart68.py) ; the random generator's seed : the
; 200 Hz clock's..
camp_mstart:
	movem.l	d0-d7/a0-a4,-(sp)
	move.l	camp_vars,a0
	lea	2*80(a0),a0
	moveq	#0,d0
	move.b	camp_mission,d0
	moveq	#0,d1
	move.b	camp_mission+1,d1
	move.l	$4ba.w,d2
	add.l	#$87654321,d2
	ifd	CAMP_MISSION
	lea	camp_inputs,a1			; (the tests : the bench's, if it has this mission)
.in:	move.w	(a1)+,d3
	bmi.s	.go
	cmp.w	camp_mission,d3
	beq.s	.inf
	lea	64+4(a1),a1
	bra.s	.in
.inf:	move.l	a1,a0
	move.l	64(a1),d2
	endc
.go:
	ifd	MSTART_SEED		; (the start's own seed)
	move.l	#MSTART_SEED,d2
	endc
	bsr	ms_start
	bsr	ms_tables
	movem.l	(sp)+,d0-d7/a0-a4
	rts
	ifd	CAMP_MISSION
	section	data
camp_inputs:
	include	"camp_inputs.i"
	section	text
	endc

; RES n : d0.w -> the variable n
RES	macro
	ror.w	#8,d0
	move.w	d0,2*(\1)(a4)
	endm
; the results so far (0x524d7). Keeps all.
camp_results:
	movem.l	d0-d7/a0-a4,-(sp)
	move.l	camp_vars,a4
	moveq	#0,d0				; the pilots' table
	move.w	$cf98(a5),d0
	lea	(a5,d0.l),a0
	lea	2*80(a4),a1
	moveq	#32-1,d1
.t:	move.w	(a0)+,d0
	ror.w	#8,d0
	move.w	d0,(a1)+
	dbra	d1,.t
	lea	NAVS(a5),a0			; the points : 14 on : done, seen or visited (none : 1) ; 22 on : seen
	moveq	#0,d3
.n:	moveq	#0,d0
	move.b	4(a0),d1
	and.b	#7,d1
	bne	.n1
	cmp.w	#-1,(a0)
	bne	.n2
.n1:	moveq	#1,d0
.n2:	ror.w	#8,d0
	move.w	d0,2*14(a4,d3.w*2)
	moveq	#0,d0
	btst	#2,4(a0)
	beq	.n3
	moveq	#1,d0
.n3:	ror.w	#8,d0
	move.w	d0,2*22(a4,d3.w*2)
	lea	26(a0),a0
	addq.w	#1,d3
	cmp.w	#8,d3
	blo	.n
	lea	PILOTS(a5),a0			; 38 on : 1 : dead
	moveq	#0,d3
.p:	moveq	#0,d0
	cmp.b	#3,$37(a0)
	bne	.p1
	moveq	#1,d0
.p1:	ror.w	#8,d0
	move.w	d0,2*38(a4,d3.w*2)
	lea	60(a0),a0
	addq.w	#1,d3
	cmp.w	#16,d3
	blo	.p
	move.b	$cc88(a5),d0			; the kills
	ext.w	d0
	RES	54
	bsr	snd_danger			; the wear
	moveq	#3,d1
	cmp.w	#70,d0
	bge	.w
	moveq	#2,d1
	cmp.w	#40,d0
	bge	.w
	moveq	#1,d1
	cmp.w	#5,d0
	bge	.w
	moveq	#0,d1
.w:	move.w	d1,d0
	RES	8
	move.w	$b0(a5),d0
	move.w	d0,d3
	RES	9
	moveq	#0,d0
	cmp.w	#2,d3
	bne	.f1
	or.w	#2,d0
.f1:	cmp.w	#1,O_SIDE(a5)
	bne	.f2
	or.w	#4,d0
.f2:	cmp.w	#3,d3
	blt	.f3
	or.w	#1,d0
.f3:	RES	62
	moveq	#1,d3				; the formation's
.s:	move.b	$cc91(a5,d3.w),d0
	ext.w	d0
	ror.w	#8,d0
	move.w	d0,2*54(a4,d3.w*2)
	move.b	$cc88(a5,d3.w),d0
	ext.w	d0
	cmp.w	#1,d3
	bne	.s1
	tst.w	$cd5a(a5)
	beq	.s1
	or.w	#8,d0
.s1:	ror.w	#8,d0
	move.w	d0,2*62(a4,d3.w*2)
	move.w	$c1b6(a5,d3.w*2),d0
	cmp.w	#-1,d0
	beq	.s2
	muls.w	#60,d0
	lea	PILOTS(a5,d0.l),a0
	moveq	#$63,d0
	cmp.w	#6,$35(a0)			; (0x52460)
	blt	.s3
	moveq	#0,d0
	move.b	$3b(a0),d0
.s3:	add.w	d0,d0
.s2:	ror.w	#8,d0
	move.w	d0,2*70(a4,d3.w*2)
	addq.w	#1,d3
	cmp.w	#8,d3
	blo	.s
	move.w	$4683(a5),d0
	RES	78
	move.w	$4685(a5),CP_EXTRA(a4)
	move.w	O_SIDE(a5),CP_EXTRA+2(a4)
	move.w	$7c6a(a5),CP_EXTRA+4(a4)
	movem.l	(sp)+,d0-d7/a0-a4
	rts

; the end : B0 -> the exit code, the results
camp_end:
	move.w	$b0(a5),d0
	cmp.w	#1,d0				; (landed : the home's point done : 0x30440, 0x0a253)
	bne	.r
	lea	NAVS(a5),a0
	moveq	#8-1,d1
.h:	cmp.w	#1,(a0)
	beq	.hf
	lea	26(a0),a0
	dbra	d1,.h
	bra	.r
.hf:	or.b	#2,4(a0)
.r:	move.w	d0,exit_code
	bra	camp_results

; F10 : the mission over, as if carried out (to go through the campaign without its fights) : every point visited, seen, done, landed
camp_skip:
	lea	NAVS(a5),a0
	moveq	#8-1,d1
.n:	or.b	#7,4(a0)
	lea	26(a0),a0
	dbra	d1,.n
	move.w	#1,$b0(a5)
	rts

	section	bss
camp_vars:	ds.l	1
camp_base:	ds.l	1			; DATA\FLIGHT.DAT in memory, its size, the room after it (a cockpit's)
camp_size:	ds.l	1
camp_room:	ds.l	1
camp_state:	ds.b	$10000			; the flight's state (ms_start)
camp_auto:	ds.w	1
camp_own:	ds.w	773
camp_gf:	ds.w	32
	section	text

	section	data
camp_common:	dc.b	"DATA\FLIGHT.DAT",0
camp_cpit:	dc.b	"DATA\CPIT00.DAT",0
camp_cpits:	dc.b	"DATA\CPIT*.DAT",0
	even
	ifd	CAMP_MISSION
camp_mission:	dc.w	CAMP_MISSION		; (run alone : -DCAMP_MISSION=$ssm, series and mission : scripts/mission_shots.sh)
	else
camp_mission:	dc.w	$0100			; (run alone : the first mission)
	endc
	section	text
