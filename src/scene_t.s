; scene_t.s - test of the scenes on the 68030 (scene*.i) against the original : reads C:\SCENET.IN (tools-py/wc/test_scene68.py
; case), writes C:\SCENET.OUT, compared by test_scene68.py compare (scripts/scene68_test.sh). Both contain data of the player's
; copy : never distributed. Formats : test_scene68.py. The PC's memory : a 1 MB image (B = pc_mem : the original's segments).

	include	"falcon.i"
	include	"scene.i"
	ifnd	SCL_BPP
SCL_BPP		equ	2			; (the flight's scaler : scenedraw.i draws through it)
	endc
SCL_LINE	equ	320*SCL_BPP
	include	"scale.i"

PC_SIZE		equ	$100000

main:
	lea	pc_mem,a0
	move.l	a0,pc_base
	bsr	en_draw_init
	move.l	#t_dir,hf_dir
	clr.w	-(sp)
	pea	name_in
	move.w	#$3d,-(sp)		; Fopen
	trap	#1
	addq.l	#8,sp
	move.w	d0,h_in
	bmi	t_end
	clr.w	-(sp)
	pea	name_out
	move.w	#$3c,-(sp)		; Fcreate
	trap	#1
	addq.l	#8,sp
	move.w	d0,h_out
	bmi	t_end
	lea	ds_seg,a0
	moveq	#2,d0
	bsr	read
	moveq	#0,d0
	move.w	ds_seg,d0
	lsl.l	#4,d0
	add.l	pc_base,d0
	move.l	d0,a5			; DGROUP
t_case:	lea	op,a0
	moveq	#22,d0
	bsr	read
	tst.w	op
	beq	t_end
	lea	pc_shadow,a0		; the image : the changes into the shadow, the shadow into the PC's memory
	bsr	read_runs
	lea	pc_shadow,a0
	move.l	pc_base,a1
	move.l	#PC_SIZE/16-1,d0
.cp:	move.l	(a0)+,(a1)+
	move.l	(a0)+,(a1)+
	move.l	(a0)+,(a1)+
	move.l	(a0)+,(a1)+
	subq.l	#1,d0
	bpl	.cp
	lea	calls_n,a0		; the original's calls : kept as they are, read by sc_ext
	moveq	#2,d0
	bsr	read
	lea	calls_buf,a2
	lea	calls_at,a3
	move.w	calls_n,d2
	bra	.cn
.c:	move.l	a2,(a3)+
	move.l	a2,a0
	moveq	#28,d0
	bsr	read
	lea	28(a2),a0
	move.l	a0,d3
	moveq	#4,d0
	bsr	read
	move.l	d3,a0
	move.l	(a0)+,d4		; its writes : count, then address, length, bytes
.w:	subq.l	#1,d4
	bmi	.wd
	moveq	#8,d0
	move.l	a0,-(sp)
	bsr	read
	move.l	(sp)+,a0
	move.l	4(a0),d0
	addq.l	#1,d0
	and.l	#-2,d0
	addq.l	#8,a0
	move.l	a0,-(sp)
	move.l	d0,-(sp)
	bsr	read
	move.l	(sp)+,d0
	move.l	(sp)+,a0
	add.l	d0,a0
	bra	.w
.wd:	move.l	a0,a2
.cn:	dbra	d2,.c
	lea	clk_n,a0		; the clock as the original's op read it, then the clock after
	moveq	#2,d0
	bsr	read
	lea	clk_list,a0
	move.l	a0,clk_ptr
	moveq	#0,d0
	move.w	clk_n,d0
	lsl.l	#2,d0
	bsr	read
	lea	clk_now,a0
	moveq	#4,d0
	bsr	read
	clr.l	clk_over
	clr.w	calls_made
	clr.w	status
	clr.l	wrong
	move.w	#-1,ret
	move.l	sp,case_sp
	movem.l	d0-a6,-(sp)
	move.w	op,d0			; the function
	cmp.w	#1,d0
	bne	.n1
	move.w	args+2,d0		; 0x5110f (off, seg)
	swap	d0
	move.w	args,d0
	bsr	sl_load
	move.w	d0,ret
	bra	.n9
.n1:	bsr	en_flush		; (a new memory : its images prepared again)
	move.l	args+16,d1		; (args 8, 9 : the original's sp at its entry)
	swap	d1
	cmp.w	#3,d0
	bne	.n3
	subq.l	#2,d1			; 0x4d320 : its frame : sp - 2
	move.l	pc_base,a4
	add.l	d1,a4
	bsr	vm_run
	move.w	d0,ret
	bra	.n9
.n3:	cmp.w	#4,d0			; the engine's functions, the drivers' entries
	blo	.n2
	cmp.w	#11,d0
	bne	.n4
	movem.l	d0-d1,-(sp)		; DF16 : the trig tables of the SUPERTM.DRV in the memory (entry 0x15e9)
	move.w	$df16(a5),d0
	ror.w	#8,d0
	move.w	$df18(a5),d1
	ror.w	#8,d1
	bsr	vm_lin
	lea	-$15e9(a0),a0
	lea	t_trig,a1
	move.l	a1,scl_trig
	moveq	#0,d0
.tr:	move.b	$10(a0,d0.w),(a1)
	move.b	$6a(a0,d0.w),360(a1)
	addq.l	#1,a1
	addq.w	#1,d0
	cmp.w	#360,d0
	bne	.tr
	movem.l	(sp)+,d0-d1
.n4:	cmp.w	#75,d0
	bhi	.n9
	moveq	#0,d2
	move.w	ds_seg,d2
	lsl.l	#4,d2
	sub.l	d2,d1
	move.w	d1,pc_sp
	lea	t_funcs,a1
	move.l	-16(a1,d0.w*4),a1
	lea	args,a0
	jsr	(a1)
	move.w	d0,ret
	move.w	d1,ret_dx
	bra	.n9
.n2:	cmp.w	#2,d0
	bne	.n9
	move.l	args,d0			; vm_step (bp : the PC's linear address)
	swap	d0
	move.l	pc_base,a4
	add.l	d0,a4
	bsr	vm_step
	move.w	d0,ret
.n9:	movem.l	(sp)+,d0-a6
case_done:
	move.l	case_sp,sp
	bsr	write_out
	bra	t_case
t_end:
	move.w	h_out,-(sp)
	move.w	#$3e,-(sp)		; Fclose
	trap	#1
	addq.l	#4,sp
	rts

; sc_ext : the original's next call : the same function and arguments (d0.l, d1.w words in sc_args) : its writes, ax, dx.
; Else : status, the case stops. Keeps d2-d7/a0-a6.
sc_ext:	movem.l	d2-d7/a0-a6,-(sp)
	move.w	calls_made,d2
	cmp.w	calls_n,d2
	bhs	.bad
	lea	calls_at,a0
	move.l	(a0,d2.w*4),a0
	cmp.l	(a0),d0
	bne	.bad
	cmp.l	#$50550,d0		; (free : its argument is an address on the original's stack)
	bne	.cmp
	cmp.w	#45,op			; (the rare functions : real addresses)
	blo	.ok
.cmp:	lea	4(a0),a1
	lea	sc_args,a2
	moveq	#0,d3
	move.w	sc_low,d6
	bra	.an
.a:	move.w	(a1)+,d4
	move.w	(a2)+,d5
	btst	d3,d6			; (sc_low : this one on its low byte : pushed with a leftover ah)
	beq	.full
	and.w	#$ff,d4
	and.w	#$ff,d5
.full:	cmp.w	d4,d5
	bne	.bad
	addq.w	#1,d3
.an:	dbra	d1,.a
.ok:	clr.w	sc_low
	addq.w	#1,calls_made
	move.w	24(a0),d6		; ax
	move.w	26(a0),d7		; dx
	lea	28(a0),a0
	move.l	(a0)+,d4
.w:	subq.l	#1,d4
	bmi	.r
	move.l	(a0)+,d0
	move.l	(a0)+,d1
	move.l	pc_base,a1
	add.l	d0,a1
	move.l	d1,d0
.b:	move.b	(a0)+,(a1)+
	subq.l	#1,d0
	bne	.b
	btst	#0,d1
	beq	.w
	addq.l	#1,a0
	bra	.w
.r:	move.w	d6,d0
	move.w	d7,d1
	movem.l	(sp)+,d2-d7/a0-a6
	rts
.bad:	clr.w	sc_low
	move.w	calls_made,d2
	addq.w	#1,d2
	move.w	d2,status
	move.l	d0,wrong
	bra	case_done

t_funcs:
	dc.l	en_sprite_show,en_plane_show,en_sprite_run,en_plane_run,en_sequence_run,en_image_show,en_text_window
	dc.l	en_draw,en_fill,en_copy,en_text
	dc.l	en_text_context,en_text_fill,en_text_reset,en_text_expand,en_shown_reset,en_voices_on,en_palette_check
	dc.l	en_kind_run
	dc.l	in_clear,in_find,in_poll,in_reinstall,in_wait_release,t_in_add
	dc.l	hp_alloc,hp_give,hp_free,hp_calloc,hf_block,hp_image,hp_image_free,hp_sprite_free,hp_block_free
	dc.l	sy_calloc,sy_nfree,sy_kept,sy_stop,sy_line,sy_empty,hf_size
	dc.l	rr_music_load,rr_music_free,rr_music_find,rr_film_start,rr_film_next,rr_films_free,rr_text_at
	dc.l	rr_windows_ready,rr_scene_run,rr_window_new,rr_window_free,rr_tables_free,rr_kind_free,rr_resources_free
	dc.l	rr_texts_free,rr_level_end,rr_first_level,rr_pictures_put,rr_pictures_load,rr_bytes_out,rr_sprite_copy
	dc.l	rr_sprite_script,rr_font_free,rr_lzw_buffer,rr_heap_check,rr_memory_log,rr_window_make,rr_window_end
	dc.l	tr_begin,tr_step,tr_end

; t_in_add : in_add, its registers from the arguments
t_in_add:
	movem.w	(a0),d0-d2
	bra	in_add

; sc_fail : the original's error message (d0 : the op) : the case stops
sc_fail:
	move.w	#-1,status
	move.l	d0,wrong
	bra	case_done

; sc_clockw : d0.w = a word of the clock (DS) -> d0.w : the original's next read if it is that word ; else the memory's
; (the clock after the op). Reads past the original's, 10000 : the 68030 waits for ever : an error.
sc_clockw:
	movem.l	d1/a0,-(sp)
	tst.w	clk_n
	beq	.m
	move.l	clk_ptr,a0
	cmp.w	(a0),d0
	bne	.m
	move.w	2(a0),d0
	addq.l	#4,clk_ptr
	subq.w	#1,clk_n
	bra	.r
.m:	addq.l	#1,clk_over
	cmp.l	#10000,clk_over
	bhs	.bad
	and.l	#$ffff,d0
	RW	(a5,d0.l),d0
.r:	movem.l	(sp)+,d1/a0
	rts
.bad:	move.l	#$c10c,d0
	bra	sc_fail

; read_runs : a0 = an image : count (long), then address, length, bytes (even) : into it
read_runs:
	move.l	a0,a3
	lea	run_n,a0
	moveq	#4,d0
	bsr	read
	move.l	run_n,d4
.l:	subq.l	#1,d4
	bmi	.r
	lea	run_h,a0
	moveq	#8,d0
	bsr	read
	move.l	a3,a0
	add.l	run_h,a0
	move.l	run_h+4,d0
	bsr	read
	btst	#0,run_h+7
	beq	.l
	lea	run_pad,a0
	moveq	#1,d0
	bsr	read
	bra	.l
.r:	rts

; write_out : status, calls made, the wrong call, then the PC's memory's changes from the shadow
write_out:
	lea	status,a0
	moveq	#32,d0
	bsr	write
	move.l	pc_base,a0		; count the runs first
	lea	pc_shadow,a1
	bsr	runs
	move.l	d5,run_n
	lea	run_n,a0
	moveq	#4,d0
	bsr	write
	move.l	pc_base,a0
	lea	pc_shadow,a1
	st	runs_out
	bsr	runs
	sf	runs_out
	rts
; runs : a0 = the memory, a1 = the shadow -> d5 = the number of runs (changes closer than 8 bytes : one run) ; runs_out :
; each written (address, length, bytes)
runs:	moveq	#0,d5
	moveq	#0,d6			; offset
.s:	cmp.l	#PC_SIZE,d6
	bhs	.r
	move.b	(a0,d6.l),d0
	cmp.b	(a1,d6.l),d0
	bne	.d
	addq.l	#1,d6
	bra	.s
.d:	move.l	d6,d7			; a run from d7
	move.l	d6,d3			; its last change
.e:	addq.l	#1,d6
	cmp.l	#PC_SIZE,d6
	bhs	.x
	move.l	d6,d0
	sub.l	d3,d0
	cmp.l	#8,d0
	bhi	.x
	move.b	(a0,d6.l),d0
	cmp.b	(a1,d6.l),d0
	beq	.e
	move.l	d6,d3
	bra	.e
.x:	addq.l	#1,d5
	tst.b	runs_out
	beq	.n
	movem.l	d0-d7/a0-a1,-(sp)
	move.l	d7,run_h
	addq.l	#1,d3
	sub.l	d7,d3
	move.l	d3,run_h+4
	lea	run_h,a0
	moveq	#8,d0
	bsr	write
	movem.l	(sp),d0-d7/a0-a1
	add.l	d7,a0
	addq.l	#1,d3
	sub.l	d7,d3
	move.l	d3,d0
	bsr	write
	movem.l	(sp)+,d0-d7/a0-a1
	btst	#0,run_h+7
	beq	.n
	movem.l	d0-d7/a0-a1,-(sp)
	lea	run_pad,a0
	moveq	#1,d0
	bsr	write
	movem.l	(sp)+,d0-d7/a0-a1
.n:	move.l	d3,d6
	addq.l	#1,d6
	bra	.s
.r:	rts

read:	movem.l	d1-d2/a0-a2,-(sp)	; (GEMDOS destroys d0-d2/a0-a2)
	move.l	a0,-(sp)
	move.l	d0,-(sp)
	move.w	h_in,-(sp)
	move.w	#$3f,-(sp)
	trap	#1
	lea	12(sp),sp
	movem.l	(sp)+,d1-d2/a0-a2
	rts
write:	movem.l	d1-d2/a0-a2,-(sp)	; (GEMDOS destroys d0-d2/a0-a2)
	move.l	a0,-(sp)
	move.l	d0,-(sp)
	move.w	h_out,-(sp)
	move.w	#$40,-(sp)
	trap	#1
	lea	12(sp),sp
	movem.l	(sp)+,d1-d2/a0-a2
	rts

	include	"sceneload.i"
	include	"scenevm.i"
	include	"sceneeng.i"
	include	"scenedraw.i"
	include	"sceneinput.i"
	include	"sceneheap.i"
	include	"scenesay.i"
	include	"scenerare.i"
	include	"scenetrans.i"

	section	data
t_dir:		dc.b	"GDTEST\",0			; (the files the cases read : test_scene68.py)
name_in:	dc.b	"SCENET.IN",0
name_out:	dc.b	"SCENET.OUT",0
	even
	section	bss
pc_base:	ds.l	1
h_in:		ds.w	1
h_out:		ds.w	1
ds_seg:		ds.w	1
op:		ds.w	1
args:		ds.w	10
t_trig:		ds.b	720
status:		ds.w	1		; (written : status, calls made, wrong)
calls_made:	ds.w	1
wrong:		ds.l	1
ret:		ds.w	1
sc_args:	ds.w	10
ret_dx:		ds.w	1			; (written : dx)
sc_low:		ds.w	1		; arguments compared on their low byte (bits), for the next sc_ext		; (written : the arguments of the wrong call)
clk_n:		ds.w	1		; the clock's reads left, where, the clock after
clk_ptr:	ds.l	1
clk_now:	ds.l	1
clk_over:	ds.l	1
clk_list:	ds.l	4096		; (test_scene68.py : MAX_READS)
calls_n:	ds.w	1
case_sp:	ds.l	1
run_n:		ds.l	1
run_h:		ds.l	2
run_pad:	ds.w	1
runs_out:	ds.b	1
	even
calls_at:	ds.l	4096		; (test_scene68.py : MAX_CALLS)
calls_buf:	ds.b	$180000		; (test_scene68.py : CALLS_BUF)
pc_shadow:	ds.b	PC_SIZE
pc_mem:		ds.b	PC_SIZE
