; say_t.s - the scenes' speech and effects through the Falcon's player (scenesay.i, sound.i) : the slots filled (0x4b6ce), the lines said
; one after the other, effects over them ; the times, the lines as read and the effects' slots in C:\SAYT.OUT (scripts/say_test.sh, with
; the sound recorded). C:\SAYT.IN (the PC's memory, made by tools-py/wc/test_say68.py) and the player's GAMEDAT : never distributed.

	include	"falcon.i"
	include	"scene.i"
SCL_BPP		equ	2
SCL_LINE	equ	640
	include	"scale.i"
SOUND		equ	1
	include	"sound.i"
	include	"music.i"
	include	"adlib.i"

PC_SIZE		equ	$100000
T_LINES		equ	4

CALL	macro				; a function of the original, its arguments in sc_args
	move.l	#\1,d0
	moveq	#\2,d1
	bsr	sc_ext
	endm

main:
	move.l	#pc_mem,pc_base
	move.w	#$2000,ds_seg
	bsr	en_draw_init
	clr.w	-(sp)
	pea	name_in
	move.w	#$3d,-(sp)
	trap	#1
	addq.l	#8,sp
	move.w	d0,h_io
	bmi	t_end
	move.l	#pc_mem,-(sp)
	move.l	#PC_SIZE,-(sp)
	move.w	h_io,-(sp)
	move.w	#$3f,-(sp)
	trap	#1
	lea	12(sp),sp
	bsr	t_close
	lea	pc_mem+$20000,a5
	move.w	#$fe00,pc_sp
	bsr	snd_install
	move.w	#25,d7				; (the DSP's sound settled)
	bsr	t_pause
	lea	t_times,a6
	moveq	#0,d7				; the lines 0 to 2 read ahead, the last one not (said from its file)
.r:	bsr	t_stamp
	ARG	0,d7
	ARG	1,d7
	CALL	$4b6ce,2
	addq.w	#1,d7
	cmp.w	#T_LINES,d7
	blo	.r
	bsr	t_stamp
	lea	sy_recs,a0			; (the lines as they are in memory : their records, then their buffers)
	lea	t_recs,a1
	move.w	#SY_AHEAD*SY_REC/2-1,d0
.cr:	move.w	(a0)+,(a1)+
	dbra	d0,.cr
	clr.l	sy_recs+3*SY_REC+2
	ifnd	NO_EFFECTS
	ARG	0,#8				; two effects (records of FX.000, at 9100:0), one of them stopped by its number
	bsr	t_effect
	ARG	0,#3
	bsr	t_effect
	endc
	lea	t_slots,a1
	bsr	t_copy
	moveq	#0,d7
.s:	tst.w	SY_PLAYING(a5)			; (as op B0)
	beq	.go
	bsr	sy_wait
.go:	bsr	t_stamp
	lea	SY_NAME(a5),a1
	lea	(a1,d7.w*4),a1
	RW	(a1),d0
	ARG	0,d0
	RW	2(a1),d0
	ARG	1,d0
	lea	SY_BLOCK(a5),a1
	RW	(a1,d7.w*2),d0
	ARG	2,d0
	CALL	$88c2,3
	cmp.w	#1,d7
	bne	.n
	ARG	0,#8
	CALL	$4b626,1
	lea	t_slots+14*32,a1
	bsr	t_copy
.n:	addq.w	#1,d7
	cmp.w	#T_LINES,d7
	blo	.s
	bsr	sy_wait
	bsr	t_stamp
	ARG	0,#$ffff
	CALL	$4b626,1
	lea	t_slots+2*14*32,a1
	bsr	t_copy
	move.w	SY_EFFECTS(a5),t_list
	CALL	$4bdc8,0
	move.w	#25,d7
	bsr	t_pause
	bsr	snd_remove
	clr.w	-(sp)
	pea	name_out
	move.w	#$3c,-(sp)
	trap	#1
	addq.l	#8,sp
	move.w	d0,h_io
	bmi	t_end
	move.l	#t_out,-(sp)
	move.l	#t_out_end-t_out,-(sp)
	move.w	h_io,-(sp)
	move.w	#$40,-(sp)
	trap	#1
	lea	12(sp),sp
	move.l	#sy_bufs,-(sp)
	move.l	#T_LINES*SY_BUF,-(sp)
	move.w	h_io,-(sp)
	move.w	#$40,-(sp)
	trap	#1
	lea	12(sp),sp
	bsr	t_close
t_end:	rts
t_close:
	move.w	h_io,-(sp)
	move.w	#$3e,-(sp)
	trap	#1
	addq.l	#4,sp
	rts
t_stamp:
	move.l	$4ba.w,(a6)+
	rts
t_pause:				; d7.w : 1/200 s
	move.l	$4ba.w,d0
	ext.l	d7
	add.l	d0,d7
.l:	cmp.l	$4ba.w,d7
	bhi	.l
	rts
t_copy:	move.l	snd_a5,a0			; the player's slots -> (a1)
	lea	MU_SLOTS(a0),a0
	move.w	#14*32/2-1,d0
.l:	move.w	(a0)+,(a1)+
	dbra	d0,.l
	rts
; t_effect : sc_args = n : as op 91 : 0x13f4d, then 0x4b587
t_effect:
	move.w	sc_args,d3
	move.w	d3,d0
	lsl.w	#3,d0
	ARG	0,d0
	ARG	1,#$9100
	ARG	2,#0
	ARG	3,#255
	ARG	4,#64
	ARG	5,d3
	ARG	6,#1
	CALL	$13f4d,7
	ARG	0,d3
	ARG	1,d0
	ARG	2,d1
	CALL	$4b587,3
	rts

; sc_ext : the functions of the Falcon (their arguments copied : their own calls use sc_args)
sc_ext:	movem.l	d2-d7/a0-a6,-(sp)
	lea	-16(sp),sp
	lea	sc_args,a1
	move.l	sp,a0
	movem.l	(a1),d2-d5
	movem.l	d2-d5,(a0)
	lea	t_table,a1
.l:	move.l	(a1)+,d2
	beq	.bad
	move.l	(a1)+,a2
	cmp.l	d2,d0
	bne	.l
	jsr	(a2)
	lea	16(sp),sp
	movem.l	(sp)+,d2-d7/a0-a6
	rts
.bad:	move.l	d0,t_bad
	lea	16(sp),sp
	movem.l	(sp)+,d2-d7/a0-a6
	moveq	#0,d0
	moveq	#0,d1
	rts
sc_fail:
	move.l	d0,t_bad
	rts
sc_clockw:
	moveq	#0,d0
	rts
t_table:
	dc.l	$4b6ce,sy_line,$4bdc8,sy_empty,$4b587,sy_kept,$4b626,sy_stop,$1cd9,sy_calloc,$508d,sy_nfree,$50550,hp_free
	dc.l	$577f0,hf_size,$86df,sy_read,$88c2,sy_say,$13f4d,sy_effect,$14324,sy_effect_stop,$1436f,sy_effects_off,0

	include	"sceneload.i"
	include	"scenevm.i"
	include	"sceneeng.i"
	include	"scenedraw.i"
	include	"sceneinput.i"
	include	"sceneheap.i"
	include	"scenesay.i"
	include	"scenerare.i"

	section	data
name_in:	dc.b	"SAYT.IN",0
name_out:	dc.b	"SAYT.OUT",0
	even
	section	bss
pc_base:	ds.l	1
ds_seg:		ds.w	1
h_io:		ds.w	1
sc_args:	ds.w	10
sc_low:		ds.w	1
t_out:						; (SAYT.OUT)
t_bad:		ds.l	1
t_list:		ds.w	1
t_times:	ds.l	2*T_LINES+2
t_recs:		ds.b	SY_AHEAD*SY_REC
t_slots:	ds.b	3*14*32
t_out_end:
pc_mem:		ds.b	PC_SIZE
