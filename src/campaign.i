; campaign.i - the game around the flight (play.s -DCAMPAIGN, CAMP.PRG) : title screen (0x38e51), personnel database (0x36ada : a new
; player's names ; 0x35d4a : load, save, delete), the pilots' room (0x37db3), and the campaign's loop (0x3c0de) : the story's scenes
; are the gameflow's (GAMEFLOW.S00, run by the scene VM : 0x52704), the series and mission its variables 2 and 3, the phase its variable 4
; (0 before the flight, 1 after it, 2 and 3 in it). The flight : a program of its own (FLIGHT.PRG, src/fly.s -DCAMP_CHILD, the mission's data
; DATA\Mssm.DAT : tools-py/make_missions.py), given the address of the variables (it writes its results there as 0x524d7 : flycamp.i) ; its exit code : B0.
; The variables : cm_vars, 769 words in the PC's order (TEMPGLOB.000 of the original ; STARTGLB.000 a new game's). Before each run of
; the gameflow the PC's memory is that of the dump SCENE.IN again (the original : its heaps emptied, the same file read again).
; The saved games : SAVEGAME.WC2, the original's file (9 records of 86h + 1538 bytes : used (word), names and counts (60h), comment (24h),
; the variables ; the last record : the current game, written before each flight and after it).
; Checked by the pixels of the original's screens : scripts/campaign.sh, tools-py/wc/check_menus.py.
; The opening (0x469e0, the orchestra) : opening.i, before the first title. The transfer of a Wing Commander I pilot : cm_transfer (0x36dad). Special Operations 1 : CM_CAMPAIGN=1 (its menus, its transfer of a WC2 pilot) ; Special Operations 2 : CM_CAMPAIGN=2 (SO1's menus ; its transfer : SAVEGAME.SO1's pilots, else SAVEGAME.WC2's).

CM_NVARS	equ	769
	ifnd	CM_CAMPAIGN		; the campaign (W[C9AE]) : 0 Wing Commander II, 1 Special Operations 1, 2 the second (-DCM_CAMPAIGN=n : its files
CM_CAMPAIGN	equ	0		;  STARTGLB.001, SAVEGAME.SO1 ; the gameflow's memory DATA\SCENE.IN : make_scene.py with CAMPAIGN=1)
	endc
	if	CM_CAMPAIGN>0
CM_RANKS	equ	6			; (the ranks' texts : SO1.EXE's six)
CM_RANK0	equ	5			; a new pilot's rank : SO1's colonel (0x36f58, 0x3708c ; WC2 : captain, 0x370f8, 0x37230)
	else
CM_RANKS	equ	5
CM_RANK0	equ	2
	endif
CM_NAMES	equ	$60			; (FIRSTNAME, LASTNAME, CALLSIGN : 25 bytes each at 0, 19h, 32h... as 4629)
CM_REC		equ	$86+2*CM_NVARS
CM_RANK		equ	$3f			; words of the names' block : 4668 the rank, 466A the missions, 466C the kills
CM_FLOWN	equ	$41
CM_KILLS	equ	$43

; V n,dn : a variable of the gameflow -> dn.w ; VW dn,n : written ; VI value,n
V	macro
	move.w	cm_vars+2*(\1),\2
	ror.w	#8,\2
	endm
VW	macro
	ror.w	#8,\1
	move.w	\1,cm_vars+2*(\2)
	ror.w	#8,\1
	endm
VI	macro
	move.w	#((\1)&$ff)<<8|(((\1)>>8)&$ff),cm_vars+2*(\2)
	endm

; --- the program ---------------------------------------------------------------------------------------------------
; the engine ready, the dump read : a copy of it kept ; the title, then the campaign, for ever (0x5933) ; Exit : cm_quit
cm_main:
	move.l	sp,cm_sp
	bsr	enable_mouse
	lea	pc_mem,a0
	lea	cm_dump,a1
	bsr	cm_copy_dump
	lea	n_fonts,a0			; the three fonts
	moveq	#0,d0
	lea	cm_font0,a3
	move.l	#CM_FONT0,d1
	bsr	hf_read_to
	lea	n_fonts,a0
	moveq	#1,d0
	lea	cm_font1,a3
	move.l	#CM_FONT1,d1
	bsr	hf_read_to
	lea	n_fonts,a0
	moveq	#2,d0
	lea	cm_font2,a3
	move.l	#CM_FONT1,d1
	bsr	hf_read_to
	lea	n_arrow,a0
	moveq	#0,d0
	lea	cm_arrow,a3
	move.l	#CM_ARROW,d1
	bsr	hf_read_to
	lea	cm_names,a0			; (0x580c : 8D7A, zeroes ; the default rank)
	moveq	#CM_NAMES/4-1,d0
.z:	clr.l	(a0)+
	dbra	d0,.z
	ifd	OPEN_TEST			; (OPENT.PRG : the opening against the original's, tools-py/wc/opening.py)
	bsr	op_test
	bra	cm_quit
	endc
	ifnd	CM_TEST
	ifnd	NO_OPENING
	bsr	op_main				; (0x38e51 : the first time, W[8DDC])
	endc
	endc
.title:	bsr	cm_title			; 0 : a new game, 1 : the saved one
	tst.w	d0
	bne	.go
	bsr	cm_new_vars			; 0x3be10 : the introduction, the gameflow's script 2000
	VI	1000,2
	VI	2000,3
	ifnd	NO_INTRO			; (tests)
	moveq	#0,d0
	bsr	cm_flow
	endc
	move.w	#1,cm_new
	bsr	cm_new_vars
	bsr	cm_enlist			; 0x36ada
	tst.w	d0
	beq	.title
	bra	.run
.go:	moveq	#8,d0				; 0x35150
	bsr	cm_load_slot
.run:	bsr	cm_campaign
	tst.w	d0
	bne	.run				; (0x5996 : 1 : again ; 0 : the title)
	bra	.title
cm_quit:
	move.l	cm_sp,sp
	bsr	cm_tune_off
	rts

; a0 -> a1 : the dump's bytes
cm_copy_dump:
	move.l	#PC_LOADED/16,d0
.c:	move.l	(a0)+,(a1)+
	move.l	(a0)+,(a1)+
	move.l	(a0)+,(a1)+
	move.l	(a0)+,(a1)+
	subq.l	#1,d0
	bne	.c
	rts

; the variables of a new game (0x3c531 : STARTGLB.000)
cm_new_vars:
	lea	n_start,a0
	lea	cm_vars,a1
	move.l	#2*CM_NVARS,d1
	bra	cm_read_file

; --- the gameflow run (0x52704) ------------------------------------------------------------------------------------
; d0.w = 1 : in silence, everything skipped (93D7 : it only sets its variables, before the room is shown) ; the variables : cm_vars
cm_flow:
	movem.l	d0-d7/a0-a4/a6,-(sp)
	move.w	d0,cm_silent
	bsr	cm_tune_off
	ARG	0,#$ffff			; (the voices and effects stopped)
	CALL	$4b626,1
	tst.w	cm_silent
	bne	.k
	bsr	cm_black			; (the picture faded out : 0x40220 ; the screen emptied : DEEA)
.k:
	lea	bss_engine,a0			; the engine as at the program's start
	move.l	#bss_engine_end,d0
	sub.l	a0,d0
	lsr.l	#2,d0
.z:	clr.l	(a0)+
	subq.l	#1,d0
	bne	.z
	lea	cm_dump,a0
	lea	pc_mem,a1
	bsr	cm_copy_dump
	bsr	pl_prepare
	clr.l	pl_failed
	move.l	#-1,poll_none
	lea	$cf3a(a5),a0
	bsr	vm_far
	lea	cm_vars,a1
	move.w	#CM_NVARS-1,d0
.v:	move.w	(a1)+,(a0)+
	dbra	d0,.v
	lea	cm_names,a1			; the player's names (4629 : first name, last name, callsign, rank, counts) and their copies
	lea	$4629(a5),a0			; that the scenes' texts read (9670, 9658, 9640 : codes 89h, 85h, 86h ; 0x361f0, 0x37180)
	moveq	#CM_NAMES-1,d0
.nm:	move.b	(a1)+,(a0)+
	dbra	d0,.nm
	lea	cm_names,a1
	lea	$9670(a5),a0
	bsr	.cpy
	lea	cm_names+$19,a1
	lea	$9658(a5),a0
	bsr	.cpy
	lea	cm_names+$32,a1
	lea	$9640(a5),a0
	bsr	.cpy
	move.b	cm_silent+1,$93d7(a5)
	move.w	#1,cm_early			; (pl_keys)
	clr.w	mouse_dx
	RL	$d130(a5),d0
	move.l	d0,clk_start
	move.l	$4ba.w,clk_t0
	clr.l	clk_raw
	bsr	pl_run
	ARG	0,#0
	CALL	$14e8b,1
	ARG	0,#$ffff
	CALL	$4b626,1
	lea	$cf3a(a5),a0
	bsr	vm_far
	lea	cm_vars,a1
	move.w	#CM_NVARS-1,d0
.w:	move.w	(a0)+,(a1)+
	dbra	d0,.w
	tst.w	cm_silent
	bne	.r
	bsr	cm_black
	bsr	kb_flush
.r:	ifd	TRACE
	addq.l	#1,$3d0.w
	move.w	cm_vars+4,$3d4.w
	move.w	cm_vars+6,$3d6.w
	move.w	cm_vars+18,$3d8.w
	move.l	pl_failed,$3dc.w
	endc
	movem.l	(sp)+,d0-d7/a0-a4/a6
	rts
.cpy:	moveq	#$18-1,d0			; (strcpy : 24 bytes at most, the space between them)
.c:	move.b	(a1)+,(a0)+
	dbeq	d0,.c
	rts

; the picture faded to black (one step a retrace), the screen emptied, then the menus' palette
cm_black:
	movem.l	d0-d7/a0-a4,-(sp)
	lea	used,a0
	moveq	#256/4-1,d0
.u:	move.l	#$01010101,(a0)+
	dbra	d0,.u
	lea	dac,a0
	lea	pal_from,a1
	bsr	pl_dac_copy
	lea	pal_to,a0
	move.w	#768/4-1,d0
.z:	clr.l	(a0)+
	dbra	d0,.z
	moveq	#1,d0
	bsr	pl_fade
	lea	pc_mem+PC_SCREEN,a0
	bsr	cm_clear
	bsr	cm_dirty
	lea	cm_dac,a0
	lea	dac,a1
	bsr	pl_dac_copy
	move.w	#1,pal_new
	bsr	pl_show
	movem.l	(sp)+,d0-d7/a0-a4
	rts
cm_dirty:
	clr.w	dirty0
	move.w	#199,dirty1
	move.w	#1,dirty
	rts
; a0 = 64000 bytes : 0
cm_clear:
	move.w	#64000/16-1,d0
.c:	clr.l	(a0)+
	clr.l	(a0)+
	clr.l	(a0)+
	clr.l	(a0)+
	dbra	d0,.c
	rts

; --- the campaign's loop (0x3c0de) -> d0 = 1 : again, 0 : back to the title -------------------------------------------
cm_campaign:
	VI	0,4
	VI	0,9
.loop:	moveq	#1,d0				; the room to show, the scenes there are : the gameflow in silence
	bsr	cm_flow
	bsr	cm_room_new			; 0x34ebc
	VI	0,8
.menu:	bsr	cm_room				; 0x37db3
	tst.w	d0
	beq	.left
	V	9,d0
	cmp.w	#4,d0
	blt	.menu
.left:	clr.w	cm_new
	bsr	cm_tune_off
	V	9,d0
	cmp.w	#4,d0
	blt	.fly
	VI	1,2				; (the story ended in the room's scenes : a new campaign, the title)
	VI	0,3
	VI	0,9
	moveq	#0,d0
	rts
.fly:	VI	0,9
.again:	moveq	#1,d0				; 0x352f4 (1) : the game kept, for another try
	bsr	cm_autosave
	bsr	cm_flight			; -> d0 = B0, cm_side, cm_7c6a ; the variables written (0x524d7)
	move.w	d0,cm_b0
	bmi	.nofly
	cmp.w	#2,d0
	beq	.dead
	cmp.w	#3,d0
	beq	.lost
	cmp.w	#4,d0
	beq	.died
	bra	.done
.nofly:	moveq	#1,d0				; (no such mission here : the room again)
	rts
.lost:	bsr	cm_sector
	add.w	#$1f4,d0
	bsr	cm_script			; 0x3897e
	move.w	#3,cm_b0
	bra	.done
.dead:	bsr	cm_sector
	add.w	#$19,d0
	bsr	cm_script			; 0x38940 : the ship's end ; its B0 : var 9
	V	9,d0
	move.w	d0,cm_b0
	cmp.w	#3,d0
	bne	.ask
	bsr	cm_sector
	add.w	#$1f4,d0
	bsr	cm_script
.died:	moveq	#0,d0				; (0x37fe0, the death seen : played by the flight before it ends, death.i)
	bra	.ask2
.ask:	moveq	#1,d0
.ask2:
	bsr	cm_continue			; 0x3bf11
	tst.w	d0
	beq	.stop
	moveq	#8,d0
	bsr	cm_load_slot			; (the game as before the flight)
	bra	.again
.stop:	cmp.w	#5,cm_b0
	bne	.done
	move.w	#$3e8,d0
	bsr	cm_script
	move.w	#5,cm_b0
.done:	moveq	#0,d0				; one more mission, its kills
	move.b	cm_names+CM_KILLS+1,d0
	lsl.w	#8,d0
	move.b	cm_names+CM_KILLS,d0
	V	54,d1				; (6Ch : CC88)
	add.w	d1,d0
	move.b	d0,cm_names+CM_KILLS
	lsr.w	#8,d0
	move.b	d0,cm_names+CM_KILLS+1
	move.b	cm_names+CM_FLOWN+1,d0
	lsl.w	#8,d0
	move.b	cm_names+CM_FLOWN,d0
	addq.w	#1,d0
	move.b	d0,cm_names+CM_FLOWN
	lsr.w	#8,d0
	move.b	d0,cm_names+CM_FLOWN+1
	move.w	cm_b0,d0
	VW	d0,9
	cmp.w	#4,d0
	bne	.n4
	V	2,d1				; (the player went over, or away : script 5000)
	VW	d1,12
	V	3,d1
	VW	d1,13
	VI	1000,2
	VI	5000,3
	VI	4,9
	cmp.w	#1,cm_side
	beq	.traitor
	tst.w	cm_7c6a
	beq	.scene
.traitor:
	VI	4,62
	bra	.scene
.n4:	cmp.w	#5,d0
	bne	.n5
	VI	1,2
	VI	0,3
	VI	5,9
	bra	.traitor
.n5:	V	6,d0				; the phase after the flight
	VW	d0,4
.scene:	cmp.w	#3,cm_b0
	beq	.over
	cmp.w	#5,cm_b0
	beq	.over
	moveq	#0,d0
	bsr	cm_flow
.over:	VI	0,4
	V	9,d0
	VI	0,9
	VI	0,8
	cmp.w	#2,d0
	ble	.next
	bsr	cm_new_vars			; (the campaign over)
	moveq	#0,d0
	rts
.next:	moveq	#0,d0
	bsr	cm_autosave
	bra	.loop

; 0x52fc3 (n, 0) out of the flight : d0.w = the script : the gameflow on it, the series and mission given back
cm_script:
	movem.l	d2-d4,-(sp)
	V	2,d2
	V	3,d3
	V	4,d4
	VW	d2,12
	VW	d3,13
	VI	1000,2
	VW	d0,3
	moveq	#0,d0
	bsr	cm_flow
	VW	d2,2
	VW	d3,3
	VW	d4,4
	movem.l	(sp)+,d2-d4
	rts
cm_sector:
	move.w	cm_navpoint,d0
	rts

; --- the flight ----------------------------------------------------------------------------------------------------
; -> d0.w = B0 (1 landed, 2 dead, 3 lost, 4 away), -1 : no program for this mission
cm_flight:
	movem.l	d1-d7/a0-a6,-(sp)
	lea	cm_cmd+1,a1			; the line : the variables' address (high, low), the card (3 : the music with samples)
	move.l	#cm_vars,d0
	swap	d0
	bsr	cm_hex
	move.l	#cm_vars,d0
	bsr	cm_hex
	move.w	snd_card,d0
	tst.w	snd_samples
	beq.s	.cd
	moveq	#3,d0
.cd:	bsr	cm_hex
	V	2,d0				; the mission (FLIGHT.PRG reads DATA\Mssm.DAT) : series, mission
	lsl.w	#8,d0
	move.w	d0,-(sp)
	V	3,d0
	or.w	(sp)+,d0
	or.w	#CM_CAMPAIGN<<12,d0		; (the campaign in its top 4 bits : FLIGHT's w_campaign, its BASE1 and START1)
	bsr	cm_hex
	move.l	sm_bank,d0			; the samples' bank (high, low ; sampler.i : FLIGHT's and FSCENE's)
	swap	d0
	bsr	cm_hex
	move.l	sm_bank,d0
	bsr	cm_hex
	clr.b	-(a1)
	move.l	a1,d0
	sub.l	#cm_cmd+1,d0
	move.b	d0,cm_cmd
	clr.w	cm_navpoint
	bsr	snd_remove
	bsr	remove_ikbd
	move.l	old_ssp,-(sp)			; (user mode for Pexec, on this stack : flyscene.i)
	move.w	#$20,-(sp)
	move.l	sp,a0
	move.l	a0,usp
	trap	#1
	addq.l	#6,sp
	clr.l	-(sp)
	pea	cm_cmd
	lea	cm_prg,a0			; (the TT : FLIGHT8.PRG, the flight in 8 bits)
	tst.w	machine_tt
	beq.s	.prg
	lea	cm_prg8,a0
.prg:	move.l	a0,-(sp)
	clr.w	-(sp)
	move.w	#$4b,-(sp)
	trap	#1
	lea	16(sp),sp
	move.l	d0,d7
	clr.l	-(sp)
	move.w	#$20,-(sp)
	trap	#1
	addq.l	#6,sp
	move.l	d0,old_ssp
	dc.w	$a00a
	bsr	install_ikbd
	bsr	ikbd_resync
	bsr	enable_mouse
	bsr	kb_flush
	lea	pc_mem,a5
	moveq	#0,d0
	move.w	ds_seg,d0
	lsl.l	#4,d0
	add.l	d0,a5
	bsr	snd_install
	bsr	cm_dirty
	move.w	#1,pal_new
	ifd	TRACE
	move.l	d7,$3cc.w
	endc
	cmp.l	#EX_CODE,d7			; (FLIGHT met an exception : CAMP leaves too, falcon.i)
	beq	ex_leave
	tst.l	d7
	bmi	.no
	moveq	#15,d0				; the code : B0, 15 : left
	and.w	d7,d0
	cmp.w	#15,d0
	beq	.no
	move.w	cm_extra,cm_navpoint
	move.w	cm_extra+2,cm_side
	move.w	cm_extra+4,cm_7c6a
	bra	.r
.no:	moveq	#-1,d0
.r:	movem.l	(sp)+,d1-d7/a0-a6
	rts
cm_hex:	moveq	#4-1,d2
.d:	rol.w	#4,d0
	moveq	#$f,d1
	and.w	d0,d1
	move.b	.h(pc,d1.w),(a1)+
	dbra	d2,.d
	move.b	#' ',(a1)+
	rts
.h:	dc.b	"0123456789ABCDEF"

; --- the title (0x38e51 ; its animation : cm_title_anim) -> d0 = 0 : a new game, 1 : the saved one -------------------------------
cm_title:
	bsr	cm_black
	lea	n_field,a0
	moveq	#1,d0
	lea	cm_imgb,a3
	move.l	#CM_IMGB,d1
	bsr	hf_read_to
	lea	n_buttons,a0
	moveq	#0,d0
	lea	cm_imgc,a3
	move.l	#CM_IMGC,d1
	bsr	hf_read_to
	lea	n_logo,a0
	moveq	#0,d0
	lea	cm_imga,a3
	move.l	#CM_IMGA,d1
	bsr	hf_read_to
	lea	cm_back,a0			; the ground : the field, the logo's three pictures, the button(s)
	bsr	cm_clear
	move.l	#cm_back,cm_page
	lea	cm_imgb,a0
	moveq	#0,d0
	moveq	#0,d1
	moveq	#0,d2
	bsr	cm_image
	move.l	#cm_layer,cm_page		; (what is over the stars : apart, 0 : nothing)
	lea	cm_layer,a0
	bsr	cm_clear
	moveq	#$19,d0
	bsr	.logo
	moveq	#$1f,d0
	bsr	.logo
	moveq	#$20,d0
	bsr	.logo
	lea	cm_imgc,a0
	moveq	#0,d0
	moveq	#0,d1
	moveq	#0,d2
	bsr	cm_image
	bsr	cm_saved			; a game saved : its button
	move.w	d0,cm_has
	beq	.n
	lea	cm_imgc,a0
	moveq	#1,d0
	moveq	#0,d1
	moveq	#0,d2
	bsr	cm_image
.n:	lea	n_planets,a0
	moveq	#0,d0
	lea	cm_imgb,a3
	move.l	#CM_IMGB,d1
	bsr	hf_read_to
	bsr	cm_stars_new
	moveq	#54,d0				; (0x0806d (36h, 1, 1))
	bsr	cm_tune
	ifnd	CM_TEST
	bsr	cm_title_anim			; (skipped with the opening, as the original : op_skip)
	endc
	move.w	#159,cm_x
	move.w	#159,cm_y
	clr.w	cm_shape
	bsr	cm_input_new
.l:	bsr	cm_stars_step
	lea	cm_back,a0
	lea	cm_draw,a1
	bsr	cm_page_copy
	move.l	#cm_draw,cm_page
	bsr	cm_stars_draw
	lea	cm_layer,a0
	bsr	cm_over
	bsr	cm_present
	bsr	cm_input
	tst.l	d0
	beq	.l
	lea	cm_imgc,a0
	bsr	cm_region
	cmp.w	#2,d0
	bne	.o
	tst.w	cm_has
	beq	.l
.o:	subq.w	#1,d0
	bmi	.l
	move.w	d0,-(sp)
	bsr	cm_tune_off
	bsr	cm_black
	move.w	(sp)+,d0
	rts
.logo:	lea	cm_imga,a0
	move.w	#160,d1
	move.w	#100,d2
	bra	cm_image

; the title's animation (0x38e51 before its menu) : WC2LOGO.VGA's 26 frames, the last one held, the six of the logo's light, held,
; then "Vengeance of the Kilrathi" through a circle growing from the centre (0x47750 kind 8, 60 ticks, mode 0 : drawn here, not the
; original's steps), the stars moving ; a picture each 4 ticks (0x12018) ; the effects 680h, 560h, 570h, 670h. A key : all skipped.
cm_title_anim:
	movem.l	d0-d7/a0-a6,-(sp)
	lea	pc_mem,a5
	moveq	#0,d0
	move.w	ds_seg,d0
	lsl.l	#4,d0
	add.l	d0,a5
	tst.b	op_skip
	bne	.r
	move.l	$4ba.w,cm_at
	move.w	#$680,d0
	moveq	#$40,d1
	bsr	cm_fx
	moveq	#0,d7
.a:	moveq	#-1,d6
	bsr	.pic
	bne	.end
	addq.w	#1,d7
	cmp.w	#$1a,d7
	blo	.a
	bsr	cm_fx_stop
	move.w	#$560,d0
	moveq	#$7f,d1
	bsr	cm_fx
	moveq	#10-1,d5
.b:	moveq	#$19,d7
	moveq	#-1,d6
	bsr	.pic
	bne	.end
	dbra	d5,.b
	bsr	cm_fx_stop
	move.w	#$570,d0
	moveq	#$40,d1
	bsr	cm_fx
	moveq	#$1a,d6
.c:	moveq	#$19,d7
	bsr	.pic
	bne	.end
	addq.w	#1,d6
	cmp.w	#$20,d6
	blo	.c
	bsr	cm_fx_stop
	move.w	#$560,d0
	moveq	#$7f,d1
	bsr	cm_fx
	moveq	#10-1,d5
.d:	moveq	#$19,d7
	moveq	#$1f,d6
	bsr	.pic
	bne	.end
	dbra	d5,.d
	bsr	cm_fx_stop
	move.w	#$670,d0
	moveq	#$78,d1
	bsr	cm_fx
	move.l	$4ba.w,d4			; the circle : 60 ticks (200 of the 200 Hz clock)
.e:	move.l	$4ba.w,d0
	sub.l	d4,d0
	cmp.l	#200,d0
	bhs	.end
	mulu.w	#189,d0
	divu.w	#200,d0
	addq.w	#1,d0
	mulu.w	d0,d0
	move.l	d0,cm_circle
	moveq	#$19,d7
	moveq	#$1f,d6
	bsr	.pic
	bne	.end
	bra	.e
.end:	clr.l	cm_circle
	bsr	cm_fx_stop
.r:	movem.l	(sp)+,d0-d7/a0-a6
	rts
; a picture : the field, the stars, frame d7, d6 (-1 : none), then 20h in the circle (cm_circle : 0 none) ; 4 ticks ; Z = 0 : a key
.pic:	bsr	cm_stars_step
	lea	cm_back,a0
	lea	cm_draw,a1
	bsr	cm_page_copy
	move.l	#cm_draw,cm_page
	bsr	cm_stars_draw
	lea	cm_imga,a0
	move.w	d7,d0
	move.w	#160,d1
	move.w	#100,d2
	bsr	cm_image
	tst.w	d6
	bmi	.p1
	move.w	d6,d0
	bsr	cm_image
.p1:	tst.l	cm_circle
	beq	.p2
	moveq	#$20,d0
	bsr	cm_image
.p2:	add.l	#13,cm_at			; (4 / 60 s : 13.3 ticks of 200 Hz)
.w:	move.l	$4ba.w,d0
	cmp.l	cm_at,d0
	blo	.w
	move.l	d0,cm_at
	bsr	cm_present_bare
	bsr	op_key
	tst.b	op_skip
	rts
; d0.w = an effect's record (DS), d1.w = its pan -> cm_fx_h (0x8548 (rec, 0, 7Fh, pan, 1, 1))
cm_fx:	movem.l	d0-d1,-(sp)
	tst.w	$70e(a5)
	beq	.r
	ARG	0,d0
	move.w	ds_seg,sc_args+2		; (ARGDS : scenevm.i, further on)
	ARG	2,#0
	ARG	3,#$7f
	ARG	4,d1
	ARG	5,#1
	ARG	6,#1
	CALL	$13f4d,7
	move.w	d0,cm_fx_h
	move.w	d1,cm_fx_h+2
.r:	movem.l	(sp)+,d0-d1
	rts
cm_fx_stop:
	movem.l	d0-d1,-(sp)
	tst.l	cm_fx_h
	beq	.r
	ARG	0,cm_fx_h
	ARG	1,cm_fx_h+2
	ARG	2,#0
	CALL	$14324,3
	clr.l	cm_fx_h
.r:	movem.l	(sp)+,d0-d1
	rts

; the stars of the title (0x383ef, 0x3852a, mode 0) : 16, out of the centre by quarters ; x, y, dx, dy, frame
CM_STARS	equ	16
cm_stars_new:
	lea	cm_star,a0
	moveq	#CM_STARS-1,d0
.l:	move.w	#-1,(a0)			; (out : a new one at the next step)
	clr.w	2(a0)
	clr.l	4(a0)
	clr.w	8(a0)
	lea	10(a0),a0
	dbra	d0,.l
	rts
cm_stars_step:
	movem.l	d2-d7/a2,-(sp)
	lea	cm_star,a2
	moveq	#CM_STARS-1,d7
.l:	move.w	4(a2),d0
	add.w	d0,(a2)
	move.w	6(a2),d0
	add.w	d0,2(a2)
	move.w	8(a2),d0			; the next of its four frames
	move.w	d0,d1
	addq.w	#1,d1
	and.w	#3,d1
	and.w	#$fc,d0
	or.w	d1,d0
	move.w	d0,8(a2)
	cmp.w	#319,(a2)
	bhi	.new
	cmp.w	#199,2(a2)
	bls	.n
.new:	move.w	#15,d0
	bsr	cm_random
	move.w	d0,d6			; (d6 = n)
	moveq	#8,d5			; the speed : 8 - n / 2 (86F6)
	move.w	d6,d1
	lsr.w	#1,d1
	sub.w	d1,d5
	move.w	#319,d0
	bsr	cm_random
	move.w	d0,(a2)
	move.w	#199,d0
	bsr	cm_random
	move.w	d0,2(a2)
	move.w	d5,d1
	cmp.w	#159,(a2)
	bge	.a
	neg.w	d1
.a:	move.w	d1,4(a2)
	move.w	d5,d1
	cmp.w	#99,2(a2)
	bge	.b
	neg.w	d1
.b:	move.w	d1,6(a2)
	moveq	#3,d0
	bsr	cm_random
	moveq	#0,d1			; its first frame : 4 x cm_star_f[n] (8716)
	move.b	cm_star_f(pc,d6.w),d1
	lsl.w	#2,d1
	add.w	d1,d0
	move.w	d0,8(a2)
.n:	lea	10(a2),a2
	dbra	d7,.l
	movem.l	(sp)+,d2-d7/a2
	rts
cm_star_f:	dc.b	0,4,4,0,1,1,5,5,6,2,2,6,7,3,3,7	; (x 4)
	even
cm_stars_draw:
	movem.l	d2-d7/a2,-(sp)
	lea	cm_star,a2
	moveq	#CM_STARS-1,d7
.l:	move.w	(a2),d1
	move.w	2(a2),d2
	move.w	8(a2),d0
	lea	cm_imgb,a0
	bsr	cm_image
	lea	10(a2),a2
	dbra	d7,.l
	movem.l	(sp)+,d2-d7/a2
	rts
; d0.w = n -> d0.w = 0 to n
cm_random:
	move.l	d1,-(sp)
	move.l	cm_seed,d1
	mulu.l	#1103515245,d1
	add.l	#12345,d1
	add.l	$4ba.w,d1
	move.l	d1,cm_seed
	swap	d1
	and.l	#$ffff,d1
	addq.w	#1,d0
	divu.w	d0,d1
	swap	d1
	move.w	d1,d0
	move.l	(sp)+,d1
	rts

; --- "continue ?" (0x3bf11) -> d0 = 1 : another try, 0 : no ------------------------------------------------------------
cm_continue:					; (d0.w : 0 died, 1 ejected : the first picture)
	move.w	d0,-(sp)
	bsr	cm_black
	lea	n_field,a0
	moveq	#1,d0
	lea	cm_imgb,a3
	move.l	#CM_IMGB,d1
	bsr	hf_read_to
	lea	n_continue,a0
	moveq	#0,d0
	lea	cm_imgc,a3
	move.l	#CM_IMGC,d1
	bsr	hf_read_to
	move.l	#cm_back,cm_page
	lea	cm_back,a0
	bsr	cm_clear
	lea	cm_imgb,a0
	moveq	#0,d0
	moveq	#0,d1
	moveq	#0,d2
	bsr	cm_image
	move.l	#cm_layer,cm_page		; (over the stars)
	lea	cm_layer,a0
	bsr	cm_clear
	lea	cm_imgc,a0
	move.w	(sp)+,d0
	move.w	#160,d1
	moveq	#66,d2
	bsr	cm_image
	lea	cm_imgc,a0
	moveq	#2,d0
	moveq	#0,d1
	moveq	#126,d2
	bsr	cm_image
	lea	n_planets,a0
	moveq	#0,d0
	lea	cm_imgb,a3
	move.l	#CM_IMGB,d1
	bsr	hf_read_to
	bsr	cm_stars_new
	move.w	#80,cm_x
	move.w	#170,cm_y
	clr.w	cm_shape
	bsr	cm_input_new
.l:	bsr	cm_stars_step
	lea	cm_back,a0
	lea	cm_draw,a1
	bsr	cm_page_copy
	move.l	#cm_draw,cm_page
	bsr	cm_stars_draw
	lea	cm_layer,a0
	bsr	cm_over
	bsr	cm_present
	bsr	cm_input
	tst.l	d0
	beq	.l
	lea	cm_imgc,a0
	bsr	cm_region
	tst.w	d0
	beq	.l
	move.w	d0,-(sp)
	bsr	cm_black
	move.w	(sp)+,d0
	subq.w	#2,d0
	neg.w	d0
	rts

; --- the pilots' room ----------------------------------------------------------------------------------------------
; 0x34ebc : its file, its picture : the way out lit (1 the flight, 2 the storyline)
cm_room_new:
	movem.l	d1-d7/a0-a4,-(sp)
	lea	n_options,a0
	V	7,d0
	and.w	#$ff,d0
	move.w	d0,cm_room_n			; (C71C)
	mulu.w	#3,d0
	lea	cm_imga,a3
	move.l	#CM_IMGA,d1
	bsr	hf_read_to
	V	4,d0
	V	5,d1
	moveq	#1,d2
	cmp.w	d0,d1
	bne	.two
	VI	0,4
	bra	.a
.two:	moveq	#2,d2
.a:	tst.w	cm_new
	beq	.b
	moveq	#1,d2
.b:	bsr	cm_room_draw
	bsr	cm_black
	move.w	#1,cm_shape
	bsr	cm_input_new
	moveq	#53,d0				; (0x0806d (35h, 2, 1))
	bsr	cm_tune
	movem.l	(sp)+,d1-d7/a0-a4
	rts
; d2.w = the region lit : the room's ground ; the cursor in its middle
cm_room_draw:
	movem.l	d2-d3,-(sp)
	move.w	d2,d3
	move.l	#cm_back,cm_page
	lea	cm_imga,a0
	moveq	#0,d0
	moveq	#0,d1
	moveq	#0,d2
	bsr	cm_image
	lea	cm_imga,a0
	move.w	d3,d0
	bsr	cm_region_at			; -> d0-d3 its box
	bmi	.r
	movem.w	d0-d3,-(sp)
	move.w	2+8(sp),d1			; (the image : its number)
	movem.w	(sp),d0-d3
	add.w	d0,d2
	lsr.w	#1,d2
	move.w	d2,cm_x
	add.w	d1,d3
	lsr.w	#1,d3
	move.w	d3,cm_y
	movem.w	(sp)+,d4-d7
	movem.l	(sp),d2-d3
	lea	cm_imga,a0
	move.w	d2,d0
	move.w	d4,d1
	move.w	d5,d2
	bsr	cm_image
.r:	movem.l	(sp)+,d2-d3
	rts

; 0x37db3 : the room's menu, once -> d0 = 0 : the flight, 1 : stay
cm_room:
.l:	lea	cm_back,a0
	lea	cm_draw,a1
	bsr	cm_page_copy
	move.l	#cm_draw,cm_page
	lea	cm_imga,a0
	moveq	#3,d0
	move.w	#58,d1
	move.w	#175,d2
	bsr	cm_image
	lea	cm_imga,a0
	bsr	cm_region
	bsr	cm_hide
	move.w	d0,d7
	beq	.nt
	lea	cm_imga,a0			; what it does
	bsr	cm_region_text
	tst.l	d0
	beq	.nt
	move.l	d0,a0
	lea	cm_font0,a1
	move.l	#$0fffffff,d3
	bsr	cm_centre
.nt:	bsr	cm_present
	bsr	cm_input
	tst.l	d0
	beq	.l
	cmp.b	#$1b,d1				; (Escape : nothing there ; Return and Space : the button)
	beq	.l
	tst.w	d7
	beq	.l
	cmp.w	#1,d7
	beq	.fly
	cmp.w	#2,d7
	beq	.story
	cmp.w	#3,d7
	beq	.data
	bsr	cm_tune_off			; 4 : the end
	bsr	cm_black
	bra	cm_quit
.data:	bsr	cm_database
	bsr	cm_room_new
	bra	.stay
.fly:	V	5,d0				; the scenes just before the flight, then the flight
	VW	d0,4
	moveq	#0,d0
	bsr	cm_flow
	VI	0,4
	moveq	#0,d0
	rts
.story:	moveq	#0,d0				; 0x37ee5 : the storyline, a phase after the other while var 11 is set
	bsr	cm_flow
	V	11,d0
	tst.w	d0
	beq	.end
	V	4,d0
	addq.w	#1,d0
	VW	d0,4
	VI	0,11
	V	9,d0
	cmp.w	#4,d0
	blt	.story
.end:	VI	0,11
	V	5,d0
	VW	d0,4
	bsr	cm_room_new
.stay:	moveq	#1,d0
	rts
; d0.w = a region : 0 if it is the storyline and there is none yet (86BC : var 5 = 0)
cm_hide:
	cmp.w	#2,d0
	bne	.r
	V	5,d1
	tst.w	d1
	bne	.r
	moveq	#0,d0
.r:	rts

; --- the personnel database ----------------------------------------------------------------------------------------
; its room : the ground in cm_back
cm_terminal:
	lea	n_options,a0
	move.w	cm_room_n,d0
	mulu.w	#3,d0
	addq.w	#1,d0
	lea	cm_imga,a3
	move.l	#CM_IMGA,d1
	bsr	hf_read_to
	move.l	#cm_back,cm_page
	lea	cm_back,a0
	bsr	cm_clear
	bsr	.two
	bra	cm_black
.two:	moveq	#0,d0
	bsr	.put
	moveq	#1,d0
.put:	lea	cm_imga,a0
	moveq	#0,d1
	moveq	#0,d2
	bra	cm_image
; the ground on the page
cm_form:
	lea	cm_back,a0
	lea	cm_draw,a1
	bsr	cm_page_copy
	move.l	#cm_draw,cm_page
	rts
; TXT string,x,y,colour : in the terminal's font
TXT	macro
	lea	\1,a0
	move.w	#\2,d1
	move.w	#\3,d2
	move.l	\4,d3
	bsr	cm_term
	endm
CM_DIM		equ	2
CM_LIT		equ	10
CM_BLOCK2	equ	6			; the cursor's height in font 2
CM_WLD		equ	$33c			; a record of WC1's saved games ; at 142h its pilot : last name,
CM_W_PILOT	equ	$142			;  0Eh the callsign, 1Eh the rank, 20h the missions, 22h the kills
TXT2	macro
	lea	\1,a0
	move.w	#\2,d1
	move.w	#\3,d2
	move.l	\4,d3
	bsr	cm_term2
	endm
cm_term:
	lea	cm_font1,a1
	or.l	#$ffffff00,d3
	ror.l	#8,d3
	bra	cm_text
cm_heads:
	TXT	t_navy,80,18,#CM_DIM
	TXT	t_base,96,28,#CM_DIM
	rts

; 0x36ada : a new player (his names) -> d0 = 1, 0 : Escape
cm_enlist:
	clr.w	cm_room_n
	bsr	cm_terminal
	move.w	#1,cm_shape
	move.w	#200,cm_x
	move.w	#54,cm_y
	bsr	cm_input_new
.l:	bsr	cm_form
	bsr	cm_heads
	moveq	#0,d7				; (1 : create, 2 : transfer)
	cmp.w	#40,cm_x
	bls	.d
	cmp.w	#234,cm_x
	bhs	.d
	cmp.w	#48,cm_y
	blo	.d
	moveq	#2,d7
	cmp.w	#67,cm_y
	bls	.d
	moveq	#1,d7
	cmp.w	#87,cm_y
	bls	.d
	moveq	#0,d7
.d:	moveq	#0,d0				; (the arrow, the cross over a line : 0x52d9f)
	tst.w	d7
	beq	.sh
	moveq	#1,d0
.sh:	move.w	d0,cm_shape
	moveq	#CM_DIM,d6
	cmp.w	#2,d7
	bne	.d2
	moveq	#CM_LIT,d6
.d2:	TXT	t_transfer,60,56,d6
	moveq	#CM_DIM,d6
	cmp.w	#1,d7
	bne	.d1
	moveq	#CM_LIT,d6
.d1:	TXT	t_create,60,76,d6
	bsr	cm_present
	bsr	cm_input
	tst.l	d0
	beq	.l
	cmp.b	#$1b,d1
	beq	.no
	cmp.b	#'t',d1
	beq	.tr
	cmp.b	#'c',d1
	beq	.go
	cmp.w	#2,d7
	beq	.tr
	cmp.b	#13,d1
	beq	.go
	tst.w	d7
	beq	.l
	bra	.go
.tr:	bsr	cm_transfer			; (0x36dad)
	tst.w	d0
	beq	.l
	bsr	cm_black
	moveq	#1,d0
	rts
.go:	bsr	cm_form				; the three names, on one page
	lea	cm_names,a0
	moveq	#CM_NAMES/4-1,d0
.z:	clr.l	(a0)+
	dbra	d0,.z
	moveq	#30,d5
	lea	t_first,a2
	lea	cm_names,a4
	bsr	.ask
	beq	.l
	lea	t_last,a2
	lea	cm_names+$19,a4
	bsr	.ask
	beq	.l
	lea	t_call,a2
	lea	cm_names+$32,a4
	bsr	.ask
	beq	.l
	move.b	#CM_RANK0,cm_names+CM_RANK	; (4668 = 2 ; SO1 : 5, 0x36f58, 0x3708c)
	bsr	cm_new_pilot
	moveq	#1,d0
	bsr	cm_autosave
	bsr	cm_black
	moveq	#1,d0
	rts
.no:	bsr	cm_black
	moveq	#0,d0
	rts
; a2 = the question, a4 = where, d5.w = its line -> Z : Escape
.ask:	move.l	a2,a0
	moveq	#50,d1
	move.w	d5,d2
	moveq	#CM_LIT,d3
	bsr	cm_term
	move.w	d1,d6
	moveq	#12,d7
	move.w	d5,d4
	bsr	cm_type
	add.w	#20,d5
	tst.w	d0
	rts
; a new pilot's variables : SO1 sets the campaign's number into variable 1 (0x36f97, 0x36e87 : W[CE0A]:2 = C880)
cm_new_pilot:
	if	CM_CAMPAIGN>0
	VI	CM_CAMPAIGN,1
	endif
	rts

	if	CM_CAMPAIGN>0
; SO1's transfer (0x36cce in 0x369d5) : a pilot of Wing Commander II's SAVEGAME.WC2 (in the game's folder : no path, no game asked)
; -> d0.w = 1, 0 : none. Its 8 records of CM_REC read (word 0 not 0 : listed ; the names at 2) ; none : 0x369a5's message ; the list
; 0x35d2a (0x35b68's) ; the one chosen : his names, rank 5, his missions and kills (names + 41h, 43h), no first name asked.
cm_transfer:
	movem.l	d2-d7/a2-a4,-(sp)
	lea	cm_saves,a0			; (a short file : the rest empty ; the original keeps its last record there)
	move.w	#8*CM_REC/4-1,d0
.z0:	clr.l	(a0)+
	dbra	d0,.z0
	if	CM_CAMPAIGN=2			; (SO2's 0x36e89 : SAVEGAME.SO1's pilots, else SAVEGAME.WC2's)
	lea	n_so1,a0
	lea	cm_saves,a1
	move.l	#8*CM_REC,d1
	bsr	cm_read_file
	tst.l	d0
	bne.s	.rd
	endif
	lea	n_wc2,a0
	lea	cm_saves,a1
	move.l	#8*CM_REC,d1
	bsr	cm_read_file
.rd:
	lea	cm_saves,a0
	lea	cm_tr_list,a1
	moveq	#0,d1				; (the record)
	moveq	#0,d2				; (the lines)
.f:	tst.w	(a0)
	beq	.f1
	move.w	d1,(a1)+
	addq.w	#1,d2
.f1:	add.w	#CM_REC,a0
	addq.w	#1,d1
	cmp.w	#8,d1
	blo	.f
	move.w	d2,cm_tr_n
	beq	.none
	bsr	cm_pick
	tst.w	d0
	bmi	.no
	bsr	cm_tr_pilot
	lea	cm_names,a0
	moveq	#CM_NAMES/4-1,d0
.z:	clr.l	(a0)+
	dbra	d0,.z
	move.l	a3,a0				; (9522, 4633 ; 950A, 464C ; 94F2, 4665 : the scenes' copies from cm_names, cm_flow)
	lea	cm_names,a1
	bsr	.name
	lea	$19(a3),a0
	lea	cm_names+$19,a1
	bsr	.name
	lea	$32(a3),a0
	lea	cm_names+$32,a1
	bsr	.name
	move.b	#CM_RANK0,cm_names+CM_RANK	; (4672 = 5)
	move.b	CM_FLOWN(a3),cm_names+CM_FLOWN	; (4674, 4676 : his missions, his kills)
	move.b	CM_FLOWN+1(a3),cm_names+CM_FLOWN+1
	move.b	CM_KILLS(a3),cm_names+CM_KILLS
	move.b	CM_KILLS+1(a3),cm_names+CM_KILLS+1
	bsr	cm_new_pilot
	moveq	#1,d0
	bsr	cm_autosave
	moveq	#1,d0
	bra	.r
.none:	bsr	cm_none
.no:	moveq	#0,d0
.r:	movem.l	(sp)+,d2-d7/a2-a4
	rts
.name:	moveq	#$19-2,d0
.n:	move.b	(a0)+,(a1)+
	dbeq	d0,.n
	rts
; d0.w = a line of the list -> a3 = its pilot's names (the record + 2)
cm_tr_pilot:
	add.w	d0,d0
	lea	cm_tr_list,a3
	move.w	(a3,d0.w),d0
	mulu.w	#CM_REC,d0
	lea	cm_saves+2,a3
	add.l	d0,a3
	rts
	else

; 0x36dad : a pilot of Wing Commander I (or of its Secret Missions) taken as the new player -> d0.w = 1, 0 : none
; (0x3678b the game, 0x3693a its file, the records read as 0x36e0c, 0x35b68 the list, then his first name)
cm_transfer:
	movem.l	d2-d7/a2-a4,-(sp)
	bsr	cm_from
	tst.w	d0
	bmi	.no
	move.w	d0,cm_game
	bsr	cm_path
	tst.w	d0
	beq	.none
	bsr	cm_wld_read
	tst.w	d0
	beq	.none
	bsr	cm_pick
	tst.w	d0
	bmi	.no
	add.w	d0,d0
	lea	cm_tr_list,a0
	move.w	(a0,d0.w),d0			; (its record)
	bra	.got
.none:	bsr	cm_none
.no:	moveq	#0,d0
	bra	.r
.got:	mulu.w	#CM_WLD,d0
	lea	cm_wld+CM_W_PILOT,a3
	add.l	d0,a3
	lea	cm_names,a0			; his rank, his last name : the question
	moveq	#CM_NAMES/4-1,d0
.z:	clr.l	(a0)+
	dbra	d0,.z
	bsr	cm_form
	lea	cm_line,a1
	bsr	cm_short
	move.b	#' ',(a1)+
	move.l	a3,a0
	bsr	cm_cat
	lea	t_firstq,a0
	bsr	cm_cat
	lea	cm_line,a0
	moveq	#50,d1
	moveq	#50,d2
	moveq	#CM_LIT,d3
	bsr	cm_term
	lea	cm_names,a4			; (Escape : no first name, as the original)
	moveq	#50,d6
	moveq	#60,d4
	moveq	#12,d7
	bsr	cm_type
	move.l	a3,a0				; 9658, 4642 : the last name ; 9640, 465B : the callsign
	lea	cm_names+$19,a1
	bsr	.name
	lea	$e(a3),a0
	lea	cm_names+$32,a1
	bsr	.name
	move.b	#CM_RANK0,cm_names+CM_RANK	; (4668 = 2)
	move.b	$20(a3),cm_names+CM_FLOWN	; 466A, 466C : his missions, his kills
	move.b	$21(a3),cm_names+CM_FLOWN+1
	move.b	$22(a3),cm_names+CM_KILLS
	move.b	$23(a3),cm_names+CM_KILLS+1
	moveq	#1,d0
	bsr	cm_autosave
	moveq	#1,d0
.r:	movem.l	(sp)+,d2-d7/a2-a4
	rts
.name:	moveq	#$19-2,d0
.n:	move.b	(a0)+,(a1)+
	dbeq	d0,.n
	rts
; a3 = a pilot -> his rank's short name at a1 (81A6)
cm_short:
	moveq	#0,d0
	move.b	$1e(a3),d0
	cmp.w	#4,d0
	bls	.k
	moveq	#4,d0
.k:	lea	t_short,a0
	move.l	(a0,d0.w*4),a0
	bra	cm_cat
	endif

; d7.w = the line under the cursor, -1 : none -> the cursor's shape (the cross over a line ; 0x52d9f)
cm_cross:
	moveq	#0,d0
	tst.w	d7
	bmi	.s
	moveq	#1,d0
.s:	move.w	d0,cm_shape
	rts

; 0x3678b : the game -> d0.w = 0 Wing Commander, 1 Secret Missions 1, 2 Secret Missions 2, -1 : none
cm_from:
	movem.l	d2-d7/a2-a4,-(sp)
	move.w	#200,cm_x
	move.w	#44,cm_y
	bsr	cm_input_new
.l:	bsr	cm_form
	TXT	t_from,60,30,#CM_DIM
	moveq	#-1,d7
	cmp.w	#30,cm_x
	bls	.o
	cmp.w	#224,cm_x
	bhs	.o
	move.w	cm_y,d0
	sub.w	#38,d0
	bmi	.o
	ext.l	d0
	divu.w	#20,d0
	cmp.w	#2,d0
	bhi	.o
	move.w	d0,d7
.o:	bsr	cm_cross
	moveq	#0,d5
.t:	lea	t_from3,a0
	move.l	(a0,d5.w*4),a0
	moveq	#CM_DIM,d3
	cmp.w	d5,d7
	bne	.u
	moveq	#CM_LIT,d3
.u:	moveq	#80,d1
	move.w	d5,d2
	mulu.w	#20,d2
	add.w	#46,d2
	bsr	cm_term
	addq.w	#1,d5
	cmp.w	#3,d5
	blo	.t
	bsr	cm_present
	bsr	cm_input
	tst.l	d0
	beq	.l
	moveq	#-1,d0
	cmp.b	#$1b,d1
	beq	.r
	moveq	#0,d0
	cmp.b	#'w',d1
	beq	.r
	moveq	#1,d0
	cmp.b	#'s',d1
	beq	.r
	moveq	#2,d0
	cmp.b	#'c',d1
	beq	.r
	move.w	d7,d0				; Enter or a click : the line lit, none : left
	cmp.b	#13,d1
	beq	.r
	tst.b	d1
	bne	.l
.r:	movem.l	(sp)+,d2-d7/a2-a4
	rts

; 0x3693a : the path of the game's saved games -> d0.w = 1 : the file there (cm_tr_name), 0 : not, or Escape
cm_path:
	movem.l	d2-d7/a2-a4,-(sp)
	bsr	cm_form
	TXT2	t_full,50,40,#CM_DIM
	lea	cm_line,a1
	lea	t_your,a0
	bsr	cm_cat
	lea	t_games,a0
	move.w	cm_game,d0
	move.l	(a0,d0.w*4),a0
	bsr	cm_cat
	lea	t_saved,a0
	bsr	cm_cat
	TXT2	cm_line,50,52,#CM_DIM
	TXT2	t_example,50,64,#CM_DIM
	TXT2	t_pathname,50,80,#CM_DIM
	move.w	d1,d6
	moveq	#80,d4
	moveq	#25,d7
	lea	cm_tr_path,a4
	move.b	#7,cm_typing
	bsr	cm_type
	clr.b	cm_typing
	tst.w	d0
	beq	.no
	lea	cm_tr_path,a0			; a backslash after a letter or digit at its end
	lea	cm_tr_name,a1
	bsr	cm_cat
	lea	cm_tr_name,a0
	move.l	a1,d0
	sub.l	a0,d0
	cmp.w	#2,d0
	blo	.f
.b:	move.b	-(a1),d1
	cmp.b	#$5c,d1
	beq	.e
	bsr	cm_alnum
	bne	.s
	cmp.l	a0,a1
	bhi	.b
	bra	.e
.s:	bsr	.end
	move.b	#$5c,(a1)+
	clr.b	(a1)
.e:	bsr	.end
.f:	lea	t_wlds,a0			; its file
	move.w	cm_game,d0
	move.l	(a0,d0.w*4),a0
	bsr	cm_cat
	cmp.b	#':',cm_tr_name			; (a drive : a letter before it)
	beq	.no
	clr.w	-(sp)				; (findfirst : a file there)
	pea	cm_tr_name
	move.w	#$3d,-(sp)			; Fopen
	trap	#1
	addq.l	#8,sp
	tst.l	d0
	bmi	.no
	move.w	d0,-(sp)
	move.w	#$3e,-(sp)			; Fclose
	trap	#1
	addq.l	#4,sp
	moveq	#1,d0
	bra	.r
.no:	moveq	#0,d0
.r:	movem.l	(sp)+,d2-d7/a2-a4
	rts
.end:	lea	cm_tr_name,a1
.ee:	tst.b	(a1)+
	bne	.ee
	subq.l	#1,a1
	rts
; d1.b -> NE : a letter or a digit
cm_alnum:
	cmp.b	#'0',d1
	blo	.n
	cmp.b	#'9',d1
	bls	.y
	cmp.b	#'A',d1
	blo	.n
	cmp.b	#'Z',d1
	bls	.y
	cmp.b	#'a',d1
	blo	.n
	cmp.b	#'z',d1
	bls	.y
.n:	cmp.b	d1,d1
	rts
.y:	tst.b	d1				; (never 0 here)
	rts

; 0x36e0c : the file's eight records into cm_wld (a short read : the record before kept, as the original's buffer) ;
; those of the game with a pilot -> cm_tr_list ; d0.w = their number
cm_wld_read:
	movem.l	d2-d7/a2-a4,-(sp)
	clr.w	cm_tr_n
	lea	cm_tr_rec,a0
	move.w	#CM_WLD/2-1,d0
.z:	clr.w	(a0)+
	dbra	d0,.z
	clr.w	-(sp)
	pea	cm_tr_name
	move.w	#$3d,-(sp)
	trap	#1
	addq.l	#8,sp
	tst.l	d0
	bmi	.r
	move.w	d0,d3
	moveq	#0,d6
	lea	cm_wld,a3
.l:	pea	cm_tr_rec
	move.l	#CM_WLD,-(sp)
	move.w	d3,-(sp)
	move.w	#$3f,-(sp)			; Fread
	trap	#1
	lea	12(sp),sp
	lea	cm_tr_rec,a0
	move.l	a3,a1
	move.w	#CM_WLD/2-1,d0
.c:	move.w	(a0)+,(a1)+
	dbra	d0,.c
	tst.b	$11(a3)
	beq	.n
	move.b	$1ab(a3),d0
	lsl.w	#8,d0
	move.b	$1aa(a3),d0
	cmp.w	cm_game,d0
	bne	.n
	move.w	cm_tr_n,d0
	add.w	d0,d0
	lea	cm_tr_list,a0
	move.w	d6,(a0,d0.w)
	addq.w	#1,cm_tr_n
.n:	lea	CM_WLD(a3),a3
	addq.w	#1,d6
	cmp.w	#8,d6
	blo	.l
	move.w	d3,-(sp)
	move.w	#$3e,-(sp)
	trap	#1
	addq.l	#4,sp
.r:	move.w	cm_tr_n,d0
	movem.l	(sp)+,d2-d7/a2-a4
	rts

; 0x36aaa : "No valid characters found.", until a key or a click
cm_none:
	bsr	cm_input_new
.l:	bsr	cm_form
	if	CM_CAMPAIGN>0			; (SO1's 0x369a5 : font 1, no cursor)
	TXT	t_none,80,60,#CM_DIM
	bsr	cm_present_bare
	else
	TXT2	t_none,80,60,#CM_DIM
	bsr	cm_present
	endif
	bsr	cm_input
	tst.l	d0
	beq	.l
	rts

; 0x35b68 : the pilots found -> d0.w = the one chosen (0 to cm_tr_n - 1), -1 : none
cm_pick:
	movem.l	d2-d7/a2-a4,-(sp)
	move.w	#220,cm_x
	move.w	#18,cm_y
	bsr	cm_input_new
.l:	bsr	cm_form
	TXT2	t_select,50,15,#CM_DIM
	TXT2	t_counts,186,22,#CM_DIM
	moveq	#-1,d7
	cmp.w	#40,cm_x
	bls	.o
	cmp.w	#236,cm_x
	bhs	.o
	move.w	cm_y,d0
	sub.w	#30,d0
	bmi	.o
	ext.l	d0
	divu.w	#10,d0
	cmp.w	cm_tr_n,d0
	bhs	.o
	move.w	d0,d7
.o:	bsr	cm_cross
	moveq	#0,d6
.e:	bsr	.one
	addq.w	#1,d6
	cmp.w	cm_tr_n,d6
	blo	.e
	bsr	cm_present
	bsr	cm_input
	tst.l	d0
	beq	.l
	moveq	#-1,d0
	cmp.b	#$1b,d1
	beq	.r
	cmp.b	#'0',d1				; (0x35b68 takes 0 to 7 : here only those shown)
	blo	.k
	cmp.b	#'7',d1
	bhi	.k
	moveq	#0,d0
	move.b	d1,d0
	sub.b	#'0',d0
	cmp.w	cm_tr_n,d0
	blo	.r
	bra	.l
.k:	move.w	d7,d0				; Enter or a click : the line lit, none : left
	cmp.b	#13,d1
	beq	.r
	tst.b	d1
	bne	.l
.r:	movem.l	(sp)+,d2-d7/a2-a4
	rts
; d6.w = a line (0x35a50) : its number, rank "callsign" last name, missions, kills
.one:	moveq	#CM_DIM,d4
	cmp.w	d6,d7
	bne	.d
	moveq	#CM_LIT,d4
.d:	move.w	d6,d5
	mulu.w	#10,d5
	add.w	#30,d5
	move.w	d6,d0
	bsr	cm_number
	moveq	#50,d1
	bsr	.at
	move.w	d6,d0
	if	CM_CAMPAIGN>0
	bsr	cm_tr_pilot			; (SO1 : a pilot of SAVEGAME.WC2 ; his rank : 81D2's, CAPT., whatever his)
	lea	cm_line,a1
	lea	t_s2,a0
	bsr	cm_cat
	move.b	#' ',(a1)+
	move.b	#'"',(a1)+
	lea	$32(a3),a0
	bsr	cm_cat
	move.b	#'"',(a1)+
	move.b	#' ',(a1)+
	lea	$19(a3),a0
	bsr	cm_cat
	moveq	#60,d1
	bsr	.at
	move.b	CM_FLOWN+1(a3),d0
	lsl.w	#8,d0
	move.b	CM_FLOWN(a3),d0
	bsr	cm_number
	move.w	#196,d1
	bsr	.at
	move.b	CM_KILLS+1(a3),d0
	lsl.w	#8,d0
	move.b	CM_KILLS(a3),d0
	else
	add.w	d0,d0
	lea	cm_tr_list,a0
	move.w	(a0,d0.w),d0
	mulu.w	#CM_WLD,d0
	lea	cm_wld+CM_W_PILOT,a3
	add.l	d0,a3
	lea	cm_line,a1
	bsr	cm_short
	move.b	#' ',(a1)+
	move.b	#'"',(a1)+
	lea	$e(a3),a0
	bsr	cm_cat
	move.b	#'"',(a1)+
	move.b	#' ',(a1)+
	move.l	a3,a0
	bsr	cm_cat
	moveq	#60,d1
	bsr	.at
	move.b	$21(a3),d0
	lsl.w	#8,d0
	move.b	$20(a3),d0
	bsr	cm_number
	move.w	#196,d1
	bsr	.at
	move.b	$23(a3),d0
	lsl.w	#8,d0
	move.b	$22(a3),d0
	endif
	bsr	cm_number
	move.w	#218,d1
.at:	lea	cm_line,a0
	move.w	d5,d2
	move.w	d4,d3
	bra	cm_term

; 0x37a77 : a4 = where, d6.w = x, d4.w = y, d7.w = the most letters -> d0 = 1, 0 : Escape. The page kept under it.
cm_type:
	movem.l	d2-d7/a2-a4,-(sp)
	move.l	cm_page,a0
	lea	cm_under,a1
	bsr	cm_page_copy
	moveq	#0,d5				; (its length ; cm_typing : bit 0 ':' and '\' too, bit 1 font 2)
	clr.b	(a4)
	bsr	kb_flush
.l:	lea	cm_under,a0
	lea	cm_draw,a1
	bsr	cm_page_copy
	bsr	.put
	bsr	cm_block			; (the cursor : d1, d2)
	bsr	cm_present_bare
.w:	ifd	CM_TEST
	moveq	#1,d0
	bsr	cm_test
	endc
	bsr	pl_show
	bsr	kb_take
	tst.w	d0
	bmi	.w
	tst.b	d0
	bmi	.w
	moveq	#$7f,d1
	and.w	d0,d1
	lea	in_chars,a0
	moveq	#0,d0
	move.b	(a0,d1.w),d0
	beq	.w
	cmp.b	#$1b,d0
	beq	.esc
	cmp.b	#13,d0
	beq	.enter
	cmp.b	#8,d0
	bne	.c
	tst.w	d5
	beq	.w
	subq.w	#1,d5
	clr.b	(a4,d5.w)
	bra	.l
.c:	cmp.w	d7,d5
	bge	.w
	cmp.b	#' ',d0
	bne	.k
	tst.w	d5
	beq	.w
	bra	.p
.k:	btst	#0,cm_typing			; (a path : ':', '\')
	beq	.k1
	cmp.b	#$5c,d0
	beq	.p
	cmp.b	#';',d0
	bne	.k1
	tst.b	keys+$2a
	bne	.col
	tst.b	keys+$36
	beq	.w
.col:	moveq	#':',d0
	bra	.p
.k1:	cmp.b	#'0',d0				; (letters and digits)
	blo	.w
	cmp.b	#'9',d0
	bls	.p
	cmp.b	#'a',d0
	blo	.w
	cmp.b	#'z',d0
	bhi	.w
	tst.b	keys+$2a
	bne	.up
	tst.b	keys+$36
	beq	.p
.up:	sub.b	#32,d0
.p:	move.b	d0,(a4,d5.w)
	addq.w	#1,d5
	clr.b	(a4,d5.w)
	bra	.l
.enter:	tst.w	d5				; (something, at least)
	beq	.w
	lea	cm_under,a0
	lea	cm_draw,a1
	bsr	cm_page_copy
	bsr	.put
	moveq	#1,d0
	bra	.r
.esc:	clr.b	(a4)
	moveq	#0,d0
.r:	movem.l	(sp)+,d2-d7/a2-a4
	rts
.put:	move.l	a4,a0
	move.w	d6,d1
	move.w	d4,d2
	bsr	cm_ink
	btst	#1,cm_typing
	bne	cm_term2
	bra	cm_term
; -> d3.l : the typing's colour (cm_typing bit 2 : dim, the path's)
cm_ink:
	moveq	#CM_LIT,d3
	btst	#2,cm_typing
	beq	.r
	moveq	#CM_DIM,d3
.r:	rts
; the text's cursor : a block of the letter's height at d1, d2
cm_block:
	movem.l	d0-d4/a0,-(sp)
	bsr	cm_ink
	move.b	d3,d4
	move.l	cm_page,a0
	mulu.w	#320,d2
	lea	1(a0,d2.l),a0
	add.w	d1,a0
	moveq	#8-1,d0
	btst	#1,cm_typing
	beq	.y
	moveq	#CM_BLOCK2-1,d0
.y:	moveq	#4-1,d3
.x:	move.b	d4,(a0)+
	dbra	d3,.x
	lea	320-4(a0),a0
	dbra	d0,.y
	movem.l	(sp)+,d0-d4/a0
	rts

; 0x35d4a : load, save, delete, until Escape or the terminal switched off (its button : region 1)
cm_database:
	bsr	cm_terminal
	move.w	#1,cm_shape
	move.w	#200,cm_x
	move.w	#54,cm_y
	bsr	cm_input_new
.l:	bsr	cm_form
	bsr	cm_heads
	moveq	#-1,d7				; the line under the cursor
	cmp.w	#40,cm_x
	bls	.o
	cmp.w	#234,cm_x
	bhs	.o
	move.w	cm_y,d0
	sub.w	#48,d0
	bmi	.o
	ext.l	d0
	divu.w	#20,d0
	cmp.w	#2,d0
	bhi	.o
	move.w	d0,d7
.o:	lea	t_menu,a3
	moveq	#0,d5
.t:	move.l	(a3)+,a0
	moveq	#CM_DIM,d3
	cmp.w	d5,d7
	bne	.u
	moveq	#CM_LIT,d3
.u:	moveq	#90,d1
	move.w	d5,d2
	mulu.w	#20,d2
	add.w	#56,d2
	bsr	cm_term
	addq.w	#1,d5
	cmp.w	#3,d5
	blo	.t
	bsr	cm_off_text
	bsr	cm_present
	bsr	cm_input
	tst.l	d0
	beq	.l
	cmp.b	#$1b,d1
	beq	.r
	moveq	#0,d6
	cmp.b	#'l',d1
	beq	.do
	moveq	#1,d6
	cmp.b	#'s',d1
	beq	.do
	moveq	#2,d6
	cmp.b	#'d',d1
	beq	.do
	move.w	d7,d6
	bpl	.do
	lea	cm_imga,a0
	bsr	cm_region
	cmp.w	#1,d0
	bne	.l
.r:	rts
.do:	move.w	d6,cm_what
	bsr	cm_slots			; -> d0 = a slot, -1
	tst.w	d0
	bmi	.l
	move.w	d0,d5
	tst.w	cm_what
	beq	.load
	cmp.w	#1,cm_what
	beq	.save
	bsr	cm_slot_used			; delete
	beq	.l
	bsr	cm_sure
	beq	.l
	move.w	d5,d0
	bsr	cm_slot_at
	clr.w	(a0)
	bsr	cm_write_saves
	bra	.l
.load:	bsr	cm_slot_used
	beq	.l
	move.w	d5,d0
	bsr	cm_load_slot
	rts					; (the room of the game read : the caller draws it)
.save:	bsr	cm_slot_used
	beq	.new
	bsr	cm_sure
	beq	.l
.new:	bsr	cm_form
	TXT	t_comment,50,70,#CM_DIM
	lea	cm_comment,a4
	moveq	#50,d6
	moveq	#76,d4
	moveq	#32,d7
	bsr	cm_type
	tst.w	d0
	beq	.l
	move.w	d5,d0
	bsr	cm_save_slot
	bra	.l
; the terminal's button, named at the bottom of the screen
cm_off_text:
	lea	cm_imga,a0
	bsr	cm_region
	tst.w	d0
	beq	.r
	lea	cm_imga,a0
	bsr	cm_region_text
	tst.l	d0
	beq	.r
	move.l	d0,a0
	lea	cm_font0,a1
	move.l	#$0fffffff,d3
	bra	cm_centre
.r:	rts

; "Are you sure ?" -> Z : no
cm_sure:
	movem.l	d2-d7,-(sp)
	moveq	#1,d7
.l:	bsr	cm_form
	TXT	t_sure,50,50,#CM_DIM
	lea	t_yes,a0
	tst.w	d7
	bne	.y
	lea	t_no,a0
.y:	moveq	#106,d1
	moveq	#50,d2
	moveq	#CM_LIT,d3
	bsr	cm_term
	bsr	cm_present
	bsr	cm_input
	tst.l	d0
	beq	.l
	cmp.b	#13,d1
	beq	.r
	tst.b	d1				; (a click : what is shown)
	beq	.r
	moveq	#0,d7
	cmp.b	#$1b,d1
	beq	.r
	cmp.b	#'y',d1
	bne	.l
	moveq	#1,d7
	bra	.l
.r:	tst.w	d7
	movem.l	(sp)+,d2-d7
	rts

; 0x358c2 : the eight games -> d0.w = the one chosen (a click, 0 to 7), -1 : Escape
cm_slots:
	movem.l	d2-d7/a2-a4,-(sp)
	bsr	cm_read_saves
	move.w	#220,cm_x
	move.w	#18,cm_y
	bsr	cm_input_new
.l:	bsr	cm_form
	lea	t_slots,a3
	move.w	cm_what,d0
	move.l	(a3,d0.w*4),a0
	moveq	#80,d1
	moveq	#12,d2
	moveq	#CM_DIM,d3
	bsr	cm_term2
	lea	t_counts,a0
	move.w	#184,d1
	moveq	#12,d2
	moveq	#CM_DIM,d3
	bsr	cm_term2
	moveq	#-1,d7
	cmp.w	#40,cm_x
	bls	.o
	cmp.w	#236,cm_x
	bhs	.o
	move.w	cm_y,d0
	sub.w	#17,d0
	bmi	.o
	ext.l	d0
	divu.w	#12,d0
	cmp.w	#7,d0
	bhi	.o
	move.w	d0,d7
.o:	moveq	#0,d6
.s:	bsr	.slot
	addq.w	#1,d6
	cmp.w	#8,d6
	blo	.s
	bsr	cm_present
	bsr	cm_input
	tst.l	d0
	beq	.l
	cmp.b	#$1b,d1
	beq	.no
	cmp.b	#'0',d1
	blo	.c
	cmp.b	#'7',d1
	bhi	.c
	moveq	#0,d7
	move.b	d1,d7
	sub.b	#'0',d7
.c:	tst.w	d7
	bmi	.l
	move.w	d7,d0
	bra	.r
.no:	moveq	#-1,d0
.r:	movem.l	(sp)+,d2-d7/a2-a4
	rts
; d6.w = a game : its two lines
.slot:	moveq	#CM_DIM,d4
	cmp.w	d6,d7
	bne	.sd
	moveq	#CM_LIT,d4
.sd:	move.w	d6,d5
	mulu.w	#12,d5
	add.w	#18,d5
	move.w	d6,d0
	bsr	cm_slot_at
	move.l	a0,a4
	lea	cm_line,a1
	move.b	d6,d0
	add.b	#'0',d0
	move.b	d0,(a1)+
	tst.w	(a4)
	bne	.used
	move.b	#' ',(a1)+
	moveq	#58-1,d0
.dash:	move.b	#'-',(a1)+
	dbra	d0,.dash
	clr.b	(a1)
	bra	.out
.used:	move.b	#'-',(a1)+
	move.b	#'-',(a1)+
	moveq	#0,d0
	move.b	2+CM_RANK(a4),d0
	cmp.w	#CM_RANKS-1,d0
	bls	.rk
	moveq	#CM_RANKS-1,d0
.rk:	lea	t_ranks,a2
	move.l	(a2,d0.w*4),a0
	bsr	cm_cat
	move.b	#' ',(a1)+
	moveq	#0,d0				; (22 letters in all at most ; else the first name's initial : 83D9)
	lea	2(a4),a0
	bsr	.len
	lea	2+$19(a4),a0
	bsr	.len
	lea	2+$32(a4),a0
	bsr	.len
	lea	2(a4),a0
	cmp.w	#22,d0
	bhi	.ini
	bsr	cm_cat
	bra	.nm
.ini:	move.b	(a0),(a1)+
	move.b	#'.',(a1)+
.nm:	move.b	#' ',(a1)+
	move.b	#'"',(a1)+
	lea	2+$32(a4),a0
	bsr	cm_cat
	move.b	#'"',(a1)+
	move.b	#' ',(a1)+
	lea	2+$19(a4),a0
	bsr	cm_cat
	clr.b	(a1)
.out:	moveq	#50,d1
	bsr	.at
	tst.w	(a4)
	beq	.sr
	move.b	2+CM_FLOWN+1(a4),d0
	lsl.w	#8,d0
	move.b	2+CM_FLOWN(a4),d0
	bsr	cm_number
	move.w	#198,d1
	bsr	.at
	move.b	2+CM_KILLS+1(a4),d0
	lsl.w	#8,d0
	move.b	2+CM_KILLS(a4),d0
	bsr	cm_number
	move.w	#222,d1
	bsr	.at
	lea	2+CM_NAMES(a4),a0
	moveq	#54,d1
	move.w	d5,d2
	addq.w	#6,d2
	move.w	d4,d3
	bsr	cm_term2
.sr:	rts
.len:	addq.w	#1,d0
	tst.b	(a0)+
	bne	.len
	subq.w	#1,d0
	rts
.at:	lea	cm_line,a0
	move.w	d5,d2
	move.w	d4,d3
	bra	cm_term2
cm_term2:
	lea	cm_font2,a1
	ext.l	d3
	or.l	#$ffffff00,d3
	ror.l	#8,d3
	bra	cm_text
cm_cat:	move.b	(a0)+,(a1)+
	bne	cm_cat
	subq.l	#1,a1
	rts
; d0.w -> cm_line
cm_number:
	movem.l	d0-d1/a1,-(sp)
	lea	cm_line+8,a1
	clr.b	-(a1)
	and.l	#$ffff,d0
.d:	divu.w	#10,d0
	swap	d0
	add.b	#'0',d0
	move.b	d0,-(a1)
	clr.w	d0
	swap	d0
	tst.w	d0
	bne	.d
	lea	cm_line,a0
.c:	move.b	(a1)+,(a0)+
	bne	.c
	movem.l	(sp)+,d0-d1/a1
	rts

; --- the saved games ------------------------------------------------------------------------------------------------
; the file into cm_saves (none, or another size : empty)
cm_read_saves:
	lea	n_saves,a0
	lea	cm_saves,a1
	move.l	#9*CM_REC,d1
	bsr	cm_read_file
	cmp.l	#9*CM_REC,d0
	beq	.r
	lea	cm_saves,a0
	move.w	#9*CM_REC/2-1,d0
.z:	clr.w	(a0)+
	dbra	d0,.z
.r:	rts
; -> d0 = 1 : a current game (0x35236)
cm_saved:
	bsr	cm_read_saves
	moveq	#8,d0
	bsr	cm_slot_at
	moveq	#0,d0
	tst.w	(a0)
	beq	.r
	moveq	#1,d0
.r:	rts
; d0.w = a slot -> a0 = its record
cm_slot_at:
	mulu.w	#CM_REC,d0
	lea	cm_saves,a0
	add.l	d0,a0
	rts
; d5.w = a slot -> Z : empty
cm_slot_used:
	move.w	d5,d0
	bsr	cm_slot_at
	tst.w	(a0)
	rts
; d0.w = a slot : the names and the variables taken from it
cm_load_slot:
	move.w	d0,-(sp)
	bsr	cm_read_saves
	move.w	(sp)+,d0
	bsr	cm_slot_at
	addq.l	#2,a0
	lea	cm_names,a1
	moveq	#CM_NAMES/2-1,d0
.n:	move.w	(a0)+,(a1)+
	dbra	d0,.n
	lea	$24(a0),a0
	lea	cm_vars,a1
	move.w	#CM_NVARS-1,d0
.v:	move.w	(a0)+,(a1)+
	dbra	d0,.v
	rts
; d0.w = a slot : the game written there (its comment : cm_comment)
cm_autosave:
	lea	t_copyright,a0
	lea	cm_comment,a1
	moveq	#$24-1,d0
.c:	move.b	(a0)+,(a1)+
	dbra	d0,.c
	moveq	#8,d0
cm_save_slot:
	move.w	d0,-(sp)
	bsr	cm_read_saves
	move.w	(sp)+,d0
	bsr	cm_slot_at
	move.w	#$0100,(a0)+
	lea	cm_names,a1
	moveq	#CM_NAMES/2-1,d0
.n:	move.w	(a1)+,(a0)+
	dbra	d0,.n
	lea	cm_comment,a1
	moveq	#$24/2-1,d0
.t:	move.w	(a1)+,(a0)+
	dbra	d0,.t
	lea	cm_vars,a1
	move.w	#CM_NVARS-1,d0
.v:	move.w	(a1)+,(a0)+
	dbra	d0,.v
cm_write_saves:
	clr.w	-(sp)
	pea	n_saves
	move.w	#$3c,-(sp)			; Fcreate
	trap	#1
	addq.l	#8,sp
	tst.l	d0
	bmi	.r
	move.w	d0,-(sp)
	pea	cm_saves
	move.l	#9*CM_REC,-(sp)
	move.w	8(sp),-(sp)
	move.w	#$40,-(sp)			; Fwrite
	trap	#1
	lea	12(sp),sp
	move.w	#$3e,-(sp)			; (the handle : there already)
	trap	#1
	addq.l	#4,sp
.r:	rts
; a0 = a file, a1 = where, d1.l = its size at most -> d0.l = read
cm_read_file:
	movem.l	d3-d4/a3,-(sp)
	move.l	a1,a3
	move.l	d1,d4
	clr.w	-(sp)
	move.l	a0,-(sp)
	move.w	#$3d,-(sp)
	trap	#1
	addq.l	#8,sp
	tst.l	d0
	bmi	.no
	move.w	d0,d3
	move.l	a3,-(sp)
	move.l	d4,-(sp)
	move.w	d3,-(sp)
	move.w	#$3f,-(sp)
	trap	#1
	lea	12(sp),sp
	move.l	d0,d4
	move.w	d3,-(sp)
	move.w	#$3e,-(sp)
	trap	#1
	addq.l	#4,sp
	move.l	d4,d0
	bra	.r
.no:	moveq	#0,d0
.r:	movem.l	(sp)+,d3-d4/a3
	rts

; --- music ----------------------------------------------------------------------------------------------------------
; d0.w = a piece of MUSIC.A00 (the MT-32 : MUSIC.R00) : played ; the one playing already : left
cm_tune:
	movem.l	d0-d7/a0-a6,-(sp)
	cmp.w	cm_tune_n,d0
	beq	.r
	move.w	d0,cm_tune_n
	move.l	snd_a5,d1
	beq	.r
	move.l	d1,a5
	SND_LOCK
	moveq	#0,d0
	bsr	mu_14e8b
	SND_UNLOCK
	move.w	cm_tune_n,d0
	lea	n_adlib,a0
	cmp.w	#1,snd_card
	bne	.a
	lea	n_roland,a0
.a:	lea	cm_piece,a3
	move.l	#CM_PIECE,d1
	bsr	hf_read_to
	tst.l	d0
	beq	.r
	lea	cm_piece,a0
	SND_LOCK
	bsr	mu_153f0
	SND_UNLOCK
.r:	movem.l	(sp)+,d0-d7/a0-a6
	rts
cm_tune_off:
	movem.l	d0-d7/a0-a6,-(sp)
	move.w	#-1,cm_tune_n
	move.l	snd_a5,d1
	beq	.r
	move.l	d1,a5
	SND_LOCK
	moveq	#0,d0
	bsr	mu_14e8b
	SND_UNLOCK
.r:	movem.l	(sp)+,d0-d7/a0-a6
	rts

; --- input ----------------------------------------------------------------------------------------------------------
; the mouse, the arrows or the joystick move the cursor ; -> d0.l = 0 nothing ; 1 : the button (mouse, fire, Return, Space : d1.b = 0
; or 13), or a key : its character in d1.b
cm_input_new:
	bsr	kb_flush
	clr.l	mouse_dx
	st	cm_held
	move.l	$4ba.w,cm_clock
	rts
cm_input:
	ifd	CM_TEST
	moveq	#1,d0
	bsr	cm_test
	endc
	movem.l	d2-d5/a0,-(sp)
	move.w	sr,d2				; the mouse
	or.w	#$700,sr
	move.w	mouse_dx,d0
	move.w	mouse_dy,d1
	clr.l	mouse_dx
	move.w	d2,sr
	add.w	d0,cm_x
	add.w	d1,cm_y
	move.l	$4ba.w,d3			; the arrows, the joystick : a pixel for 10 ms, then two
	move.l	d3,d4
	sub.l	cm_clock,d3
	cmp.l	#40,d3
	bls	.t
	moveq	#40,d3
.t:	move.l	d4,cm_clock
	bsr	controls_now
	move.b	d0,d5
	and.b	#$0f,d5
	bne	.mv
	clr.w	cm_speed
	bra	.nm
.mv:	add.w	d3,cm_speed
	cmp.w	#40,cm_speed
	bhs	.nm1
	lsr.w	#1,d3
	bne	.nm1
	moveq	#1,d3
.nm1:	btst	#JOY_LEFT,d5
	beq	.r1
	sub.w	d3,cm_x
.r1:	btst	#JOY_RIGHT,d5
	beq	.u1
	add.w	d3,cm_x
.u1:	btst	#JOY_UP,d5
	beq	.d1
	sub.w	d3,cm_y
.d1:	btst	#JOY_DOWN,d5
	beq	.nm
	add.w	d3,cm_y
.nm:	tst.w	cm_x
	bpl	.x1
	clr.w	cm_x
.x1:	cmp.w	#319,cm_x
	ble	.x2
	move.w	#319,cm_x
.x2:	tst.w	cm_y
	bpl	.y1
	clr.w	cm_y
.y1:	cmp.w	#199,cm_y
	ble	.y2
	move.w	#199,cm_y
.y2:	bsr	joy_all				; the button, once a press
	btst	#JOY_FIRE,d0
	sne	d3
	btst	#0,mouse_buttons
	sne	d2
	or.b	d2,d3
	ifd	CM_TEST
	lsr.w	cm_t_click			; (at the next call, the cursor there first)
	scs	d2
	or.b	d2,d3
	endc
	tst.b	d3
	beq	.up
	tst.b	cm_held
	bne	.key
	st	cm_held
	moveq	#0,d1
	moveq	#1,d0
	bra	.r
.up:	sf	cm_held
.key:	bsr	kb_take				; the keys pressed
	tst.w	d0
	bmi	.none
	tst.b	d0
	bmi	.key
	moveq	#$7f,d2
	and.w	d0,d2
	lea	in_chars,a0
	moveq	#0,d1
	move.b	(a0,d2.w),d1
	beq	.key
	cmp.b	#' ',d1
	bne	.k
	moveq	#13,d1
.k:	moveq	#1,d0
	bra	.r
.none:	moveq	#0,d0
	moveq	#0,d1
.r:	movem.l	(sp)+,d2-d5/a0
	rts

; --- the regions of a file of images (its form HOTR : 14 bytes in, records of 5 words : box, number ; HTXT : the names) -------
; a0 = the block -> a1 = the first record, 0 : none. The images' length is the first long.
cm_regions:
	move.l	a0,a1
	RL	(a1),d0
	add.l	d0,a1
	moveq	#32,d0
.l:	cmp.l	#'STRC',(a1)
	beq	.f
	addq.l	#2,a1
	dbra	d0,.l
	sub.l	a1,a1
	rts
.f:	lea	10(a1),a1			; (STRC, its length, 10 : a record's size)
	rts
; a0 = the block -> d0.w = the number of the region under the cursor, 0 : none
cm_region:
	movem.l	d1-d2/a1,-(sp)
	bsr	cm_regions
	move.l	a1,d0
	beq	.r
.l:	move.b	8(a1),d0
	and.w	#$ff,d0
	beq	.r				; (the last : the whole screen, 0)
	RW	(a1),d1
	cmp.w	cm_x,d1
	bgt	.n
	RW	2(a1),d1
	cmp.w	cm_y,d1
	bgt	.n
	RW	4(a1),d1
	cmp.w	cm_x,d1
	blt	.n
	RW	6(a1),d1
	cmp.w	cm_y,d1
	bge	.r
.n:	lea	10(a1),a1
	bra	.l
.r:	movem.l	(sp)+,d1-d2/a1
	rts
; a0 = the block, d0.w = a region -> d0-d3 : its box, N : none
cm_region_at:
	move.l	a1,-(sp)
	move.w	d0,d3
	bsr	cm_regions
.l:	move.b	8(a1),d0
	beq	.no
	cmp.b	d3,d0
	beq	.f
	lea	10(a1),a1
	bra	.l
.f:	RW	(a1),d0
	RW	2(a1),d1
	RW	4(a1),d2
	RW	6(a1),d3
	move.l	(sp)+,a1
	tst.w	d0
	rts
.no:	move.l	(sp)+,a1
	moveq	#-1,d0
	rts
; a0 = the block, d0.w = a region -> d0.l = its name, 0 : none
cm_region_text:
	movem.l	d1-d2/a1,-(sp)
	move.w	d0,d2
	bsr	cm_regions
	move.w	#200,d1
.l:	cmp.l	#'SYMB',(a1)
	beq	.f
	addq.l	#2,a1
	dbra	d1,.l
	moveq	#0,d0
	bra	.r
.f:	addq.l	#8,a1
.s:	subq.w	#1,d2
	beq	.e
.c:	tst.b	(a1)+
	bne	.c
	bra	.s
.e:	move.l	a1,d0
.r:	movem.l	(sp)+,d1-d2/a1
	rts

; --- drawing (bytes, 320 x 200, into cm_page) ------------------------------------------------------------------------
; a0 = a block of images, d0.w = the image, d1.w, d2.w = where (its hot spot). Clipped.
cm_image:
	movem.l	d0-d7/a0-a4,-(sp)
	ext.l	d0
	RL	4(a0,d0.l*4),d3
	and.l	#$ffffff,d3
	lea	8(a0,d3.l),a0			; (its extent skipped)
	move.w	d1,d6
	move.w	d2,d7
.line:	RW	(a0)+,d0
	tst.w	d0
	beq	.r
	RW	(a0)+,d1
	RW	(a0)+,d2
	add.w	d6,d1
	add.w	d7,d2
	move.w	d0,d4
	lsr.w	#1,d4				; (its pixels)
	move.l	cm_page,a1
	move.w	d2,d3
	muls.w	#320,d3
	add.l	d3,a1
	add.w	d1,a1
	cmp.w	#200,d2				; (out : read, not drawn)
	sls	d5
	bne	.in
	sf	d5
.in:	btst	#0,d0
	bne	.rle
	subq.w	#1,d4
.raw:	move.b	(a0)+,d0
	bsr	.pix
	dbra	d4,.raw
	bra	.line
.rle:	tst.w	d4
	ble	.line
	moveq	#0,d3
	move.b	(a0)+,d3
	lsr.w	#1,d3
	bcs	.rep
	sub.w	d3,d4
	subq.w	#1,d3
	bmi	.rle
.lit:	move.b	(a0)+,d0
	bsr	.pix
	dbra	d3,.lit
	bra	.rle
.rep:	move.b	(a0)+,d0
	sub.w	d3,d4
	subq.w	#1,d3
	bmi	.rle
.rp:	bsr	.pix
	dbra	d3,.rp
	bra	.rle
.r:	movem.l	(sp)+,d0-d7/a0-a4
	rts
.pix:	tst.b	d5
	beq	.skip
	cmp.w	#319,d1
	bhi	.skip
	tst.l	cm_circle
	bne	.circ
.put:	move.b	d0,(a1)
.skip:	addq.l	#1,a1
	addq.w	#1,d1
	rts
.circ:	movem.l	d1-d2,-(sp)			; (the title's circle : inside it only)
	sub.w	#160,d1
	muls.w	d1,d1
	sub.w	#100,d2
	muls.w	d2,d2
	add.l	d2,d1
	cmp.l	cm_circle,d1
	movem.l	(sp)+,d1-d2
	bls	.put
	bra	.skip

; a0 = a text, a1 = a font, d1.w, d2.w = where, d3.l = its colours (the first byte : the ink's, FF : the font's) -> d1.w = after it
cm_text:
	movem.l	d0/d2-d7/a0-a4,-(sp)
	move.b	2(a1),d5			; the ink of the font
	move.b	3(a1),d6			;  and its other colour, not drawn
	rol.l	#8,d3
	move.w	(a1),d7
	ror.w	#8,d7				; the height
.c:	moveq	#0,d0
	move.b	(a0)+,d0
	beq	.r
	moveq	#0,d4
	move.b	4(a1,d0.w),d4			; its width
	beq	.c
	lea	$104(a1,d0.w),a2
	moveq	#0,d0
	move.b	$100(a2),d0
	lsl.w	#8,d0
	move.b	(a2),d0
	lea	(a1,d0.l),a2			; its pixels
	move.l	cm_page,a3
	move.w	d2,d0
	mulu.w	#320,d0
	add.l	d0,a3
	add.w	d1,a3
	add.w	d4,d1
	movem.l	d1-d2/d7,-(sp)
	subq.w	#1,d7
.y:	move.w	d4,d2
	subq.w	#1,d2
	move.l	a3,a4
.x:	move.b	(a2)+,d0
	cmp.b	#$ff,d0
	beq	.n
	cmp.b	d6,d0
	beq	.n
	cmp.b	d5,d0
	bne	.p
	move.b	d3,d0
.p:	move.b	d0,(a4)
.n:	addq.l	#1,a4
	dbra	d2,.x
	lea	320(a3),a3
	dbra	d7,.y
	movem.l	(sp)+,d1-d2/d7
	bra	.c
.r:	movem.l	(sp)+,d0/d2-d7/a0-a4
	rts
; a0 = a text, a1 = a font, d3 = its colours : in the middle of line B4h
cm_centre:
	movem.l	d1-d2/a0/a2,-(sp)
	moveq	#0,d1
	move.l	a0,a2
.w:	moveq	#0,d0
	move.b	(a2)+,d0
	beq	.e
	moveq	#0,d2
	move.b	4(a1,d0.w),d2
	add.w	d2,d1
	bra	.w
.e:	neg.w	d1
	add.w	#320,d1
	asr.w	#1,d1
	move.w	#180,d2
	bsr	cm_text
	movem.l	(sp)+,d1-d2/a0/a2
	rts

; the page shown, with the cursor (cm_shape) ; cm_present_bare : without. Only the pixels that changed are converted (pl_show).
cm_present:
	movem.l	d0-d2/a0,-(sp)
	lea	cm_arrow,a0
	move.w	cm_shape,d0
	move.w	cm_x,d1
	move.w	cm_y,d2
	bsr	cm_image
	movem.l	(sp)+,d0-d2/a0
cm_present_bare:
	movem.l	d0-d7/a0-a4,-(sp)
	move.l	cm_page,a0
	lea	pc_mem+PC_SCREEN,a1
	bsr	cm_page_copy
	bsr	cm_dirty
	bsr	pl_show
	ifd	TRACE
	addq.l	#1,$3c8.w
	endc
	movem.l	(sp)+,d0-d7/a0-a4
	rts
; a0 -> a1 : 64000 bytes
cm_page_copy:
	movem.l	d0-d7/a0-a4,-(sp)
	move.w	#64000/32-1,d7
.c:	movem.l	(a0)+,d0-d6/a2
	move.l	d0,(a1)+
	move.l	d1,(a1)+
	move.l	d2,(a1)+
	move.l	d3,(a1)+
	move.l	d4,(a1)+
	move.l	d5,(a1)+
	move.l	d6,(a1)+
	move.l	a2,(a1)+
	dbra	d7,.c
	movem.l	(sp)+,d0-d7/a0-a4
	rts
; a0 = a layer (0 : nothing) over the page
cm_over:
	movem.l	d0-d2/a0-a1,-(sp)
	move.l	cm_page,a1
	move.w	#64000/4-1,d2
.l:	move.l	(a0)+,d0
	bne	.d
	addq.l	#4,a1
	dbra	d2,.l
	bra	.r
.d:	moveq	#4-1,d1
.b:	rol.l	#8,d0
	tst.b	d0
	beq	.s
	move.b	d0,(a1)
.s:	addq.l	#1,a1
	dbra	d1,.b
	dbra	d2,.l
.r:	movem.l	(sp)+,d0-d2/a0-a1
	rts

	ifd	CM_TEST
; cm_test (-DCM_TEST ; scripts/campaign.sh) : the events of cm_events (its file CAMPTEST.I) : words : place (1 a menu, 2 a scene), the wait
; in 200 Hz ticks since the last one, or since that place was entered, kind (0 the end, 1 a key : its scan code, 2 the cursor : x, y, 3 a
; click there, 4 the picture (the bytes, the DAC, the variables) written into C:\SHOTnn.BIN), two words. d0.w = the place calling.
cm_test:
	movem.l	d0-d3/a0-a2,-(sp)
	move.l	$4ba.w,d1
	cmp.w	cm_t_place,d0
	beq	.s
	move.w	d0,cm_t_place
	move.l	d1,cm_t_time
	cmp.w	#2,d0
	bne	.s
	move.w	#1,cm_t_seen			; (a scene polled since the last event)
.s:	move.l	cm_t_at,a2
	cmp.w	(a2),d0
	beq	.here
	cmp.w	#1,d0				; (a menu : the events left of a scene that ended before ; not before the scene : the
	bne	.r				;  title polls between the click and the introduction's first scene)
	cmp.w	#2,(a2)
	bne	.r
	tst.w	cm_t_seen
	beq	.r
	add.l	#10,cm_t_at
	bra	.s
.here:	cmp.w	#1,d0
	bne	.h2
	clr.w	cm_t_seen
.h2:	sub.l	cm_t_time,d1
	moveq	#0,d2
	move.w	2(a2),d2
	cmp.l	d2,d1
	blo	.r
	move.l	$4ba.w,cm_t_time
	add.l	#10,cm_t_at
	move.w	4(a2),d2
	beq	.end
	subq.w	#2,d2
	beq	.move
	bhs	.o
	lea	kb_fifo,a0			; (pressed, released)
	move.w	6(a2),d3
	bsr	.push
	bset	#7,d3
	bsr	.push
	bra	.r
.o:	subq.w	#1,d2
	bne	.shot
	move.w	#2,cm_t_click
.move:	move.w	6(a2),cm_x
	move.w	8(a2),cm_y
	bra	.r
.push:	moveq	#0,d2
	move.b	kb_in,d2
	move.b	d3,(a0,d2.w)
	addq.b	#1,d2
	and.b	#KB_FIFO-1,d2
	move.b	d2,kb_in
	rts
.end:	bra	cm_quit
.shot:	move.w	6(a2),d2
	ext.l	d2
	divu.w	#10,d2
	add.b	#'0',d2
	move.b	d2,cm_t_name+4
	swap	d2
	add.b	#'0',d2
	move.b	d2,cm_t_name+5
	clr.w	-(sp)
	pea	cm_t_name
	move.w	#$3c,-(sp)
	trap	#1
	addq.l	#8,sp
	move.w	d0,d3
	pea	shadow
	move.l	#64000,-(sp)
	move.w	d3,-(sp)
	move.w	#$40,-(sp)
	trap	#1
	lea	12(sp),sp
	pea	dac
	move.l	#768,-(sp)
	move.w	d3,-(sp)
	move.w	#$40,-(sp)
	trap	#1
	lea	12(sp),sp
	pea	cm_vars
	move.l	#2*CM_NVARS,-(sp)
	move.w	d3,-(sp)
	move.w	#$40,-(sp)
	trap	#1
	lea	12(sp),sp
	move.w	d3,-(sp)
	move.w	#$3e,-(sp)
	trap	#1
	addq.l	#4,sp
.r:	movem.l	(sp)+,d0-d3/a0-a2
	rts
	section	data
	even
cm_t_at:	dc.l	cm_events
cm_t_seen:	dc.w	0
cm_events:
	include	"CAMPTEST.I"
	dc.w	0,0,0,0,0
cm_t_name:	dc.b	"SHOT00.BIN",0
	even
	section	bss
cm_t_time:	ds.l	1
cm_t_place:	ds.w	1
cm_t_click:	ds.w	1
		even
	section	text
	endc

	section	data
n_fonts:	dc.b	"FONTS.FNT",0
n_arrow:	dc.b	"ARROW.VGA",0
n_field:	dc.b	"FIELD.V00",0
n_buttons:	dc.b	"BUTTONS.V00",0
n_logo:		dc.b	"WC2LOGO.VGA",0
n_planets:	dc.b	"PLANETS.V00",0
n_options:	dc.b	"OPTIONS.V00",0
n_continue:	dc.b	"CONTINUE.VGA",0
n_adlib:	dc.b	"MUSIC.A00",0
n_roland:	dc.b	"MUSIC.R00",0
n_start:	dc.b	"GAMEDAT\STARTGLB.00",'0'+CM_CAMPAIGN,0	; (0x3c531 : the campaign's digit)
	if	CM_CAMPAIGN>0
n_saves:	dc.b	"SAVEGAME.SO",'0'+CM_CAMPAIGN,0	; (SO1.EXE's, SO2.EXE's)
n_wc2:	dc.b	"SAVEGAME.WC2",0	; (its transfer : Wing Commander II's pilots, 8220)
n_so1:	dc.b	"SAVEGAME.SO1",0	; (SO2's transfer : Special Operations 1's pilots first)
	else
n_saves:	dc.b	"SAVEGAME.WC2",0
	endif
	if	CM_CAMPAIGN=1
	include	"cmtext1.i"		; (SO1.EXE's : DATA\TEXTS1.DAT ; the transfer of a Wing Commander I pilot's texts t_nil there)
	endif
	if	CM_CAMPAIGN=2
	include	"cmtext2.i"		; (SO2.EXE's : DATA\TEXTS2.DAT)
	endif
	if	CM_CAMPAIGN=0
	include	"cmtext.i"		; (the texts of WC2.EXE : DATA\TEXTS.DAT, read into cm_texts at the start)
	endif
t_your:		dc.b	"your ",0
	even
	section	bss
cm_texts:	ds.b	CT_LEN+2		; (+2 : a 0 after the last text)
	section	data
t_no:		dc.b	"No",0
cm_prg:		dc.b	"FLIGHT.PRG",0
cm_prg8:	dc.b	"FLIGHT8.PRG",0
	even
t_menu:		dc.l	t_load,t_save,t_delete
t_slots:	dc.l	t_loads,t_saves,t_deletes
t_ranks:	dc.l	t_r0,t_r1,t_r2,t_r3,t_r4
	if	CM_CAMPAIGN>0
	dc.l	t_r5			; (SO1's colonel)
	endif
t_nil:	dc.b	0
	even
t_short:	dc.l	t_s0,t_s1,t_s2,t_s3,t_s4		; (81A6)
t_from3:	dc.l	t_wc,t_sm1,t_sm2
t_games:	dc.l	t_g0,t_g1,t_g2			; (8212)
t_wlds:		dc.l	t_wld0,t_wld0,t_wld2		; (820B)
cm_seed:	dc.l	12345
cm_circle:	dc.l	0			; (the title's animation : r x r, 0 : none)
cm_fx_h:	dc.l	0
cm_at:		dc.l	0
cm_tune_n:	dc.w	-1

CM_IMGA		equ	72000			; (the logo's, the room's)
CM_IMGB		equ	12000
CM_IMGC		equ	12400
CM_FONT0	equ	13000
CM_FONT1	equ	6700
CM_ARROW	equ	512
CM_PIECE	equ	25000
	section	bss
cm_sp:		ds.l	1
cm_page:	ds.l	1
cm_clock:	ds.l	1
cm_x:		ds.w	1			; the cursor
cm_y:		ds.w	1
cm_shape:	ds.w	1			; ARROW.VGA's : 0 the arrow, 1 the cross
cm_speed:	ds.w	1
cm_has:		ds.w	1
cm_new:		ds.w	1			; 8DDA : just enlisted (the room : the flight first)
cm_silent:	ds.w	1
cm_early:	ds.w	1			; a run of the gameflow without a picture yet
cm_room_n:	ds.w	1
cm_what:	ds.w	1
cm_b0:		ds.w	1
cm_side:	ds.w	1
cm_7c6a:	ds.w	1
cm_navpoint:	ds.w	1
cm_held:	ds.b	1
cm_typing:	ds.b	1
cm_game:	ds.w	1			; the transfer's : 0 WC1, 1 SM1, 2 SM2
cm_tr_n:	ds.w	1
cm_tr_list:	ds.w	8			; the pilots shown : their records
cm_tr_path:	ds.b	26
cm_tr_name:	ds.b	48
cm_tr_rec:	ds.b	CM_WLD
cm_wld:		ds.b	8*CM_WLD		; (WC1's SAVEGAME.WLD, CRUSADE.WLD : 8 records)
		even
cm_cmd:		ds.b	48
cm_line:	ds.b	128
cm_comment:	ds.b	40
cm_star:	ds.w	5*CM_STARS
cm_names:	ds.b	CM_NAMES
cm_vars:	ds.w	CM_NVARS
		ds.w	1
cm_extra:	ds.w	3			; (the flight's : flycamp.i's CP_EXTRA)
cm_saves:	ds.b	9*CM_REC
cm_dac:		ds.b	768
cm_font0:	ds.b	CM_FONT0
cm_font1:	ds.b	CM_FONT1
cm_font2:	ds.b	CM_FONT1
cm_arrow:	ds.b	CM_ARROW
cm_piece:	ds.b	CM_PIECE
cm_imga:	ds.b	CM_IMGA
cm_imgb:	ds.b	CM_IMGB
cm_imgc:	ds.b	CM_IMGC
cm_back:	ds.b	64000
cm_layer:	ds.b	64000
cm_draw:	ds.b	64000
cm_under:	ds.b	64000
cm_dump:	ds.b	PC_LOADED
	section	text
