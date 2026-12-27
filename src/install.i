; install.i - the installer : the player's copy (WC2.EXE, GAMEDAT\ next to the program) -> our data (DATA\*.DAT). Each piece does
; what a Python tool does, to the bit (scripts/install_test.sh). Needs gamedat.i (gd_lzw).
;   in_load : a file of the copy read whole (in_fbuf) ; in_block : one of its blocks (container.py : raw, empty, LZW).
;   in_music : DATA\MUSIC.DAT (tools-py/wc/make_music.py).
;   in_install : CAMP.PRG's first start (campinst.i, TOS text) : the files missing made.

; a long in the PC's order -> the 68000's
INL	macro
	ror.w	#8,\1
	swap	\1
	ror.w	#8,\1
	endm

IN_FBUF		equ	$80000		; (the largest file read whole)
IN_DGROUP	equ	$1a00+$19760	; (WC2.EXE : its data segment, make_music.DGROUP)
IN_ADLIB	equ	$2e8		; (make_music.ADLIB_STATE)
IN_OUT		equ	$100000		; (the output's room)
IN_WBUF		equ	$10000		; (in_put's buffer : the writes gathered)
IN_ALL		equ	IN_OUT+IN_FBUF+$14000+$40000+IN_SETMAX*4+IN_WBUF	; (in_setup's memory : the output, a file, two blocks, the segment, a block (128 KB), a temp, the sets' offsets, the writes' buffer)
IN_COCKPITS	equ	42		; (mstart68.COCKPITS : PCSHIP.V00 to V41)
IN_PILOTS	equ	40		; (make_fly.PILOTS)
IN_SETMAX	equ	512		; (image sets, at most)
IN_KNOWN	equ	16		; (in_known : name 12 bytes, block, set number)
IN_EXE_DGROUP	equ	$1b160		; (mstart.EXE_DGROUP : WC2.EXE's data segment in the file)
IN_CLASSES	equ	$14bc		; (flight.CLASSES)

	section	text

; a0 = IN_ALL bytes of memory -> a5 the output's room, the installer's buffers after it
in_setup:
	move.l	a0,a5
	move.l	a0,in_a5
	lea	IN_OUT(a0),a0
	move.l	a0,in_fbuf
	add.l	#IN_FBUF,a0
	move.l	a0,in_drv
	lea	$4000(a0),a0
	move.l	a0,in_tim
	add.l	#$10000,a0
	move.l	a0,in_seg
	add.l	#$10000,a0
	move.l	a0,in_blk
	add.l	#$20000,a0
	move.l	a0,in_tmp
	add.l	#$10000,a0
	move.l	a0,in_sets
	add.l	#IN_SETMAX*4,a0
	move.l	a0,in_wbuf
	clr.w	in_nsets
	clr.l	in_pos
	clr.l	in_wn
	clr.b	in_lname
	bra	in_dir

; ---- the copy's files on a FAT disk (TOS : each name looked up reads the directory again ; GAMEDAT\ holds 332) --------------------
; in_dir : GAMEDAT\'s directory read once (names, sizes) ; in_exists, in_size, in_open answer from it. in_open : the files kept open
; (IN_NOPEN, the oldest closed), until in_closeall ; without in_dir (CAMP's own reads) : opened and closed each time.

IN_NOPEN	equ	8
IN_DIRMAX	equ	512

; -> in_dirtab : GAMEDAT\'s files (14 bytes of name, the size), in_ndir ; in_dirok = 1
in_dir:
	movem.l	d0-d2/a0-a3,-(sp)
	clr.w	in_ndir
	move.w	#$2f,-(sp)		; Fgetdta : kept
	trap	#1
	addq.l	#2,sp
	move.l	d0,a3
	pea	in_dta
	move.w	#$1a,-(sp)		; Fsetdta
	trap	#1
	addq.l	#6,sp
	move.w	#0,-(sp)
	pea	in_n_dirall(pc)
	move.w	#$4e,-(sp)		; Fsfirst
	trap	#1
	addq.l	#8,sp
.l:	tst.l	d0
	bmi.s	.e
	cmp.w	#IN_DIRMAX,in_ndir
	bhs.s	.e
	moveq	#0,d0
	move.w	in_ndir,d0
	mulu.w	#18,d0
	lea	in_dirtab,a1
	add.l	d0,a1
	lea	in_dta+30,a0		; d_fname
	moveq	#14-1,d1
.c:	move.b	(a0)+,(a1)+
	dbra	d1,.c
	move.l	in_dta+26,(a1)		; d_length
	addq.w	#1,in_ndir
	move.w	#$4f,-(sp)		; Fsnext
	trap	#1
	addq.l	#2,sp
	bra.s	.l
.e:	move.l	a3,-(sp)		; Fsetdta : given back
	move.w	#$1a,-(sp)
	trap	#1
	addq.l	#6,sp
	st	in_dirok
	movem.l	(sp)+,d0-d2/a0-a3
	rts

; a0 = a name -> d0.l = its size (GAMEDAT\'s table), -1 : not there, -2 : not in GAMEDAT\ or no table (ask the disk). Keeps the others.
in_lookup:
	movem.l	d1/a0-a2,-(sp)
	moveq	#-2,d0
	tst.b	in_dirok
	beq.s	.r
	lea	in_n_dirall(pc),a1	; "GAMEDAT\" first
	moveq	#8-1,d1
.p:	cmpm.b	(a0)+,(a1)+
	bne.s	.r
	dbra	d1,.p
	lea	in_dirtab,a2
	move.w	in_ndir,d1
	bra.s	.n9
.n:	move.l	a0,-(sp)
	move.l	a2,a1
.c:	move.b	(a0)+,d0
	cmp.b	(a1)+,d0
	bne.s	.no
	tst.b	d0
	bne.s	.c
	move.l	(sp)+,a0
	move.l	14(a2),d0
	bra.s	.r
.no:	move.l	(sp)+,a0
	lea	18(a2),a2
.n9:	dbra	d1,.n
	moveq	#-1,d0
.r:	movem.l	(sp)+,d1/a0-a2
	rts

; a0 = a name, d0.l = an offset -> d0.l = a handle there (Fseek done), < 0 : an error. Keeps the others. in_done after its reads.
in_open:
	movem.l	d1-d5/a0-a4,-(sp)
	move.l	a0,a4			; (the name : GEMDOS may change d0-d2/a0-a2)
	move.l	d0,d5
	bsr	in_lookup
	cmp.l	#-1,d0			; (known not there : no lookup on the disk)
	beq	.r
	tst.b	in_dirok
	beq	.new
	lea	in_oname,a2		; already open ?
	moveq	#0,d3
.f:	tst.w	in_oh(d3.w*2)
	beq.s	.fn
	move.l	a4,a1
	move.l	a2,a3
.fc:	move.b	(a1)+,d0
	cmp.b	(a3)+,d0
	bne.s	.fn
	tst.b	d0
	bne.s	.fc
	moveq	#0,d4			; found
	move.w	in_oh(d3.w*2),d4
	subq.w	#1,d4
	bra	.seek
.fn:	lea	64(a2),a2
	addq.w	#1,d3
	cmp.w	#IN_NOPEN,d3
	blo.s	.f
	moveq	#0,d3			; a slot : a free one, else the oldest (closed)
	moveq	#0,d1
	move.l	#$7fffffff,d2
.v:	tst.w	in_oh(d1.w*2)
	beq.s	.vf
	cmp.l	in_oage(d1.w*4),d2
	bls.s	.vn
	move.l	in_oage(d1.w*4),d2
	move.w	d1,d3
.vn:	addq.w	#1,d1
	cmp.w	#IN_NOPEN,d1
	blo.s	.v
	move.w	in_oh(d3.w*2),d0	; the oldest closed
	subq.w	#1,d0
	move.w	d0,-(sp)
	move.w	#$3e,-(sp)		; Fclose
	trap	#1
	addq.l	#4,sp
	clr.w	in_oh(d3.w*2)
	bra.s	.op
.vf:	move.w	d1,d3
.op:	bsr	.fopen
	bmi.s	.r
	move.l	d0,d4
	addq.w	#1,d0
	move.w	d0,in_oh(d3.w*2)
	move.w	d3,d0			; its name kept
	mulu.w	#64,d0
	lea	in_oname,a2
	add.l	d0,a2
	move.l	a4,a1
	moveq	#64-2,d1
.nm:	move.b	(a1)+,(a2)+
	dbeq	d1,.nm
	clr.b	(a2)
.seek:	addq.l	#1,in_otick
	move.l	in_otick,in_oage(d3.w*4)
.sk:	clr.w	-(sp)			; Fseek(offset)
	move.w	d4,-(sp)
	move.l	d5,-(sp)
	move.w	#$42,-(sp)
	trap	#1
	lea	10(sp),sp
	tst.l	d0
	bmi.s	.r
	move.l	d4,d0
.r:	movem.l	(sp)+,d1-d5/a0-a4
	rts
.new:	bsr	.fopen			; (no table : opened, closed by in_done)
	bmi.s	.r
	move.l	d0,d4
	bra.s	.sk
.fopen:	clr.w	-(sp)			; Fopen
	move.l	a4,-(sp)
	move.w	#$3d,-(sp)
	trap	#1
	addq.l	#8,sp
	tst.l	d0
	rts

; d7.w = a handle of in_open -> closed if no table (else kept open). Keeps the registers.
in_done:
	tst.b	in_dirok
	bne.s	.r
	movem.l	d0-d2/a0-a2,-(sp)
	move.w	d7,-(sp)
	move.w	#$3e,-(sp)		; Fclose
	trap	#1
	addq.l	#4,sp
	movem.l	(sp)+,d0-d2/a0-a2
.r:	rts

; -> the files kept open closed, the table forgotten (in_install's end, INSTT's). Keeps the registers.
in_closeall:
	movem.l	d0-d3/a0-a2,-(sp)
	moveq	#0,d3
.c:	move.w	in_oh(d3.w*2),d0
	beq.s	.n
	clr.w	in_oh(d3.w*2)
	subq.w	#1,d0
	move.w	d0,-(sp)
	move.w	#$3e,-(sp)		; Fclose
	trap	#1
	addq.l	#4,sp
.n:	addq.w	#1,d3
	cmp.w	#IN_NOPEN,d3
	blo.s	.c
	clr.b	in_dirok
	clr.b	in_lname
	movem.l	(sp)+,d0-d3/a0-a2
	rts


in_n_dirall:	dc.b	"GAMEDAT\*.*",0
	even

; a0 = a file's name -> d0.l = the number of its blocks (its head only read, into in_fbuf), < 0 : an error. Keeps the others.
in_head:
	movem.l	d1-d7/a0-a6,-(sp)
	move.l	a0,a4			; (the name : GEMDOS may change d0-d2/a0-a2)
	clr.b	in_lname
	moveq	#0,d0
	bsr	in_open
	tst.l	d0
	bmi.s	.r
	move.w	d0,d7
	move.l	in_fbuf,a3
	clr.l	4(a3)
	move.l	a3,-(sp)		; Fread : 1024 bytes (the tables : $1d0 at most)
	move.l	#1024,-(sp)
	move.w	d7,-(sp)
	move.w	#$3f,-(sp)
	trap	#1
	lea	12(sp),sp
	bsr	in_done
	tst.l	d0
	bmi.s	.r
	cmp.l	#8,d0
	blo.s	.e
	move.l	a4,a0
	bsr	in_size			; (in_fsize : its size, for in_blen)
	bmi.s	.e
	move.l	d0,in_fsize
	bsr	in_count
	bra.s	.r
.e:	moveq	#-1,d0
.r:	movem.l	(sp)+,d1-d7/a0-a6
	rts

; a0 = the file whose head in_head read, d0.w = a block -> d0.l = its length (in_block's ; LZW : decoded by in_get). Keeps the others.
in_blen:
	movem.l	d1-d6/a2,-(sp)
	move.w	d0,d6
	move.l	in_fbuf,a2
	moveq	#0,d0
	move.w	d6,d0
	move.l	4(a2,d0.l*4),d1
	INL	d1
	move.l	d1,d5
	rol.l	#8,d5			; (the kind)
	and.l	#$ffffff,d1
	moveq	#0,d0
	cmp.b	#$ff,d5
	beq.s	.r
	move.l	in_fsize,d2
	cmp.l	d2,d1
	bhs.s	.r
	move.l	d0,d3
	bsr	in_count
	move.l	d0,d4
	moveq	#0,d3
.e:	cmp.l	d4,d3
	bhs.s	.got
	move.l	4(a2,d3.l*4),d0
	INL	d0
	and.l	#$ffffff,d0
	cmp.l	d1,d0
	bls.s	.n
	cmp.l	d2,d0
	bhs.s	.n
	move.l	d0,d2
.n:	addq.l	#1,d3
	bra.s	.e
.got:	sub.l	d1,d2
	move.l	d2,d0
	beq.s	.r
	cmp.b	#$01,d5
	beq.s	.lzw
	cmp.b	#$20,d5
	bne.s	.r
.lzw:	move.w	d6,d0
	bsr	in_get
.r:	movem.l	(sp)+,d1-d6/a2
	rts

; a0 = a file's name -> in_fbuf, in_fsize ; d0.l = its size, < 0 : an error. Keeps the other registers.
in_load:
	movem.l	d1-d7/a0-a6,-(sp)
	move.l	a0,a2			; the file already there : not read again
	lea	in_lname,a3
.cmp:	move.b	(a2)+,d0
	cmp.b	(a3)+,d0
	bne.s	.rd
	tst.b	d0
	bne.s	.cmp
	tst.b	in_lname
	beq.s	.rd
	move.l	in_fsize,d0
	bra	.r
.rd:	clr.b	in_lname
	moveq	#0,d0
	bsr	in_open			; (Fseek 0)
	tst.l	d0
	bmi	.r
	move.w	d0,d7
	move.l	in_fbuf,-(sp)
	move.l	#IN_FBUF,-(sp)
	move.w	d7,-(sp)
	move.w	#$3f,-(sp)		; Fread
	trap	#1
	lea	12(sp),sp
	move.l	d0,d6
	bsr	in_done
	move.l	d6,d0
	bmi	.r
	cmp.l	#IN_FBUF,d0
	blo.s	.ok
	moveq	#-1,d0			; (too large)
	bra.s	.r
.ok:	move.l	d0,in_fsize
	lea	in_lname,a3		; (its name kept : 64 bytes at most)
	moveq	#64-2,d1
.nm:	move.b	(a0)+,(a3)+
	dbeq	d1,.nm
	clr.b	(a3)
.r:	movem.l	(sp)+,d1-d7/a0-a6
	rts

; INL dn : the little-endian long in dn -> its value

; -> d0.l = the number of the blocks of the file in in_fbuf (container.read : the table stops at the first entry's offset)
in_count:
	movem.l	a0,-(sp)
	move.l	in_fbuf,a0
	move.l	4(a0),d0
	INL	d0
	and.l	#$ffffff,d0
	subq.l	#4,d0
	lsr.l	#2,d0
	movem.l	(sp)+,a0
	rts

; d0.w = a block of the file in in_fbuf, a1 = where -> d0.l = its length (decompressed : LZW kinds 01h, 20h ; FFh : empty ; else raw).
; Keeps the other registers.
in_block:
	movem.l	d1-d7/a0-a6,-(sp)
	move.w	d0,d7
	bsr	in_count
	move.l	d0,d6			; (the entries)
	move.l	in_fbuf,a2
	moveq	#0,d0
	move.w	d7,d0
	move.l	4(a2,d0.l*4),d1
	INL	d1
	move.l	d1,d5
	rol.l	#8,d5			; (the kind : the high byte)
	and.l	#$ffffff,d1		; off
	cmp.b	#$ff,d5
	beq.s	.none
	move.l	in_fsize,d2		; its end : the next offset above it, or the file's end
	cmp.l	d2,d1
	bhs.s	.none
	moveq	#0,d3
.e:	cmp.l	d6,d3
	bhs.s	.got
	move.l	4(a2,d3.l*4),d4
	INL	d4
	and.l	#$ffffff,d4
	cmp.l	d1,d4
	bls.s	.n
	cmp.l	d2,d4
	bhs.s	.n
	move.l	d4,d2
.n:	addq.l	#1,d3
	bra.s	.e
.got:	sub.l	d1,d2			; raw length
	beq.s	.none
	lea	(a2,d1.l),a0
	cmp.b	#$01,d5
	beq.s	.lzw
	cmp.b	#$20,d5
	beq.s	.lzw
	move.l	d2,d0
	subq.l	#1,d2
.c:	move.b	(a0)+,(a1)+
	subq.l	#1,d2
	bpl.s	.c
	bra.s	.r
.lzw:	lea	(a0,d2.l),a2
	bsr	gd_lzw
	bra.s	.r
.none:	moveq	#0,d0
.r:	movem.l	(sp)+,d1-d7/a0-a6
	rts

; a5 = where -> d0.l = the length of MUSIC.DAT (make_music.py), < 0 : a file missing or unreadable
in_music:
	movem.l	d1-d7/a0-a6,-(sp)
	lea	in_n_a00(pc),a0
	bsr	in_load
	tst.l	d0
	bmi	.e
	bsr	in_count
	move.l	d0,d7			; the pieces
	move.l	d0,(a5)
	lea	20(a5,d0.l*4),a3	; (the first : after the count, their offsets and 4 more)
	moveq	#0,d6
.p:	cmp.w	d7,d6
	bhs.s	.m
	move.l	a3,d0
	sub.l	a5,d0
	move.l	d0,4(a5,d6.w*4)
	move.w	d6,d0
	move.l	a3,a1
	bsr	in_block
	add.l	d0,a3
	bsr	.even
	addq.w	#1,d6
	bra.s	.p
.m:	move.l	a3,d0			; the start's messages (music.start_messages)
	sub.l	a5,d0
	move.l	d0,4(a5,d7.w*4)
	lea	in_n_strax(pc),a0
	bsr	in_load
	tst.l	d0
	bmi	.e
	moveq	#0,d0
	move.l	in_drv,a1
	bsr	in_block
	lea	in_n_tim(pc),a0
	bsr	in_load
	tst.l	d0
	bmi	.e
	moveq	#0,d0
	move.l	in_tim,a1
	bsr	in_block
	move.l	in_tim,a4
	moveq	#0,d5
	move.b	(a4)+,d5		; timbres
	move.w	d5,d0
	add.w	d0,d0
	addq.w	#2,d0
	move.w	d0,(a3)+		; the messages' number
	move.l	in_drv,a2
	move.l	#$7f007f,d2		; the driver's byte 1 to 7F007F
	lea	1(a2),a0
	moveq	#1,d1
	bsr	.msg
	move.l	#$200000,d2		; its text to the display
	lea	$2b(a2),a0
	moveq	#$14,d1
	bsr	.msg
	moveq	#0,d6			; i
	bra.s	.t2
.t:	move.w	d6,d4
	and.w	#$3f,d4			; n
	moveq	#0,d2			; the timbre memory : 08 2n 00
	move.w	d4,d2
	add.w	d2,d2
	lsl.l	#8,d2
	or.l	#$080000,d2
	move.l	a4,a0
	move.w	#$f6,d1
	bsr	.msg
	lea	in_patch,a0		; the patch : the driver's template, timbre n
	moveq	#8-1,d0
.c:	move.b	$3f(a2,d0.w),(a0,d0.w)
	dbra	d0,.c
	move.b	d4,1(a0)
	moveq	#0,d0			; p = ((program - 1) & 7F) << 4 : 05 (p >> 8) ((p & FF) >> 1)
	move.b	$f6(a4),d0
	subq.b	#1,d0
	and.w	#$7f,d0
	lsl.w	#4,d0
	moveq	#0,d2
	move.w	d0,d2
	lsr.w	#8,d2
	lsl.l	#8,d2
	and.w	#$ff,d0
	lsr.w	#1,d0
	or.w	d0,d2
	or.l	#$050000,d2
	moveq	#8,d1
	bsr	.msg
	lea	$f7(a4),a4
	addq.w	#1,d6
.t2:	cmp.w	d5,d6
	blo.s	.t
	move.l	a3,d0			; the AdLib's : its offset
	sub.l	a5,d0
	move.l	d0,8(a5,d7.w*4)
	lea	in_n_strax(pc),a0	; the driver's first bytes (STRAX.DRV block 1)
	bsr	in_load
	tst.l	d0
	bmi	.e
	moveq	#1,d0
	move.l	in_drv,a1
	bsr	in_block
	move.l	in_drv,a0
	move.w	#IN_ADLIB-1,d0
.ad:	move.b	(a0)+,(a3)+
	dbra	d0,.ad
	lea	in_n_tim(pc),a0		; the timbres (WING2.TIM block 1)
	bsr	in_load
	tst.l	d0
	bmi	.e
	moveq	#1,d0
	move.l	a3,a1
	bsr	in_block
	add.l	d0,a3
	bsr	.even
	move.l	a3,d0			; WC2.EXE's A70C-A800, then a zero
	sub.l	a5,d0
	move.l	d0,12(a5,d7.w*4)
	lea	in_n_exe(pc),a0
	move.l	#IN_DGROUP+$a70c,d0
	move.l	#$a801-$a70c,d1
	move.l	a3,a1
	bsr	in_read
	cmp.l	d1,d0
	bne	.e
	add.l	d0,a3
	clr.b	(a3)+
	move.l	a3,d0			; the Roland's pieces (MUSIC.R00)
	sub.l	a5,d0
	move.l	d0,16(a5,d7.w*4)
	lea	in_n_r00(pc),a0
	bsr	in_load
	tst.l	d0
	bmi	.e
	bsr	in_count
	cmp.l	d7,d0
	bne	.e
	move.l	a3,a4			; (their table)
	lea	(a3,d7.l*4),a3
	moveq	#0,d6
.rp:	cmp.w	d7,d6
	bhs.s	.rf
	move.l	a3,d0
	sub.l	a5,d0
	move.l	d0,(a4,d6.w*4)
	move.w	d6,d0
	move.l	a3,a1
	bsr	in_block
	add.l	d0,a3
	bsr	.even
	addq.w	#1,d6
	bra.s	.rp
.rf:	move.l	a3,d0
	sub.l	a5,d0
	bra.s	.f
.e:	moveq	#-1,d0
.f:	movem.l	(sp)+,d1-d7/a0-a6
	rts
.even:	move.l	a3,d0			; (a3 even : a zero byte)
	btst	#0,d0
	beq.s	.ev
	clr.b	(a3)+
.ev:	rts
; d2.l = an address (3 bytes), a0 = data, d1.w = their length : a Roland DT1 message (F0 41 10 16 12, the address, the data, the
; checksum, F7) at a3 after its length (word), then a3 even (music.sysex)
.msg:	movem.l	d0-d4/a0-a1,-(sp)
	move.l	a3,a1
	addq.l	#2,a3
	move.b	#$f0,(a3)+
	move.b	#$41,(a3)+
	move.b	#$10,(a3)+
	move.b	#$16,(a3)+
	move.b	#$12,(a3)+
	moveq	#0,d3			; (the sum)
	moveq	#16,d4			; (the address : bytes 2, 1, 0 of d2, each & 7F)
.ma:	move.l	d2,d0
	lsr.l	d4,d0
	and.b	#$7f,d0
	move.b	d0,(a3)+
	add.b	d0,d3
	subq.w	#8,d4
	bpl.s	.ma
	bra.s	.md2
.md:	move.b	(a0)+,d0
	move.b	d0,(a3)+
	add.b	d0,d3
.md2:	dbra	d1,.md
	neg.b	d3
	and.b	#$7f,d3
	move.b	d3,(a3)+
	move.b	#$f7,(a3)+
	move.l	a3,d0			; its length
	sub.l	a1,d0
	subq.w	#2,d0
	move.w	d0,(a1)
	bsr	.even
	movem.l	(sp)+,d0-d4/a0-a1
	rts

; a0 = a file's name, d0.l = an offset, d1.l = a length, a1 = where -> d0.l = the bytes read, < 0 : an error. Keeps the others.
in_read:
	movem.l	d1-d7/a0-a6,-(sp)
	move.l	d0,d5
	move.l	d1,d6
	move.l	a1,a5
	move.l	d5,d0
	move.l	d5,d0
	bsr	in_open			; (Fseek offset)
	tst.l	d0
	bmi	.r
	move.w	d0,d7
	move.l	a5,-(sp)		; Fread
	move.l	d6,-(sp)
	move.w	d7,-(sp)
	move.w	#$3f,-(sp)
	trap	#1
	lea	12(sp),sp
	move.l	d0,d5
	bsr	in_done
	move.l	d5,d0
.r:	movem.l	(sp)+,d1-d7/a0-a6
	rts

; a0 = a file's name, a1 = the data, d0.l = their length -> d0.l = 0 : written, else an error
in_write:
	movem.l	d1-d7/a0-a6,-(sp)
	move.l	d0,d6
	move.l	a1,a5
	clr.w	-(sp)			; Fcreate
	move.l	a0,-(sp)
	move.w	#$3c,-(sp)
	trap	#1
	addq.l	#8,sp
	tst.l	d0
	bmi	.r
	move.w	d0,d7
	move.l	a5,-(sp)
	move.l	d6,-(sp)
	move.w	d7,-(sp)
	move.w	#$40,-(sp)		; Fwrite
	trap	#1
	lea	12(sp),sp
	move.l	d0,d5
	move.w	d7,-(sp)
	move.w	#$3e,-(sp)
	trap	#1
	addq.l	#4,sp
	moveq	#0,d0
	cmp.l	d6,d5
	beq.s	.r
	moveq	#-1,d0
.r:	movem.l	(sp)+,d1-d7/a0-a6
	rts

; ---- FLIGHT.DAT's pieces (make_flight.py, make_fly.py, mstart68.py) ----------------------------------------------------------------

; a0 = a data segment (64 KB) : the PC's order <-> the 68000's (state68.convert : it_map's fields reversed). Keeps the registers.
in_convert:
	movem.l	d0-d4/a0-a2,-(sp)
	lea	it_map,a1
.f:	move.w	(a1)+,d0		; address
	cmp.w	#-1,d0
	beq.s	.r
	moveq	#0,d1
	move.w	(a1)+,d1		; count
	move.w	(a1)+,d2		; size
	and.l	#$ffff,d0
	lea	(a0,d0.l),a2
	subq.w	#1,d1
	cmp.w	#4,d2
	beq.s	.l
.w:	move.b	(a2),d3
	move.b	1(a2),(a2)+
	move.b	d3,(a2)+
	dbra	d1,.w
	bra.s	.f
.l:	move.b	(a2),d3
	move.b	3(a2),(a2)
	move.b	d3,3(a2)
	move.b	1(a2),d3
	move.b	2(a2),1(a2)
	move.b	d3,2(a2)
	addq.l	#4,a2
	dbra	d1,.l
	bra.s	.f
.r:	movem.l	(sp)+,d0-d4/a0-a2
	rts

; a0 = bytes, d0.l = their length, d1.l = an address of the segment, a1 = where -> those bytes as they are in the 68030's state at that
; address (make_fly.record68 : zeros around them). Keeps the registers.
in_place:
	movem.l	d0-d6/a0-a3,-(sp)
	move.l	in_tmp,a2
	move.l	d1,d5			; [d5, d6[ : the bytes, the neighbours a field may take (zeros)
	add.l	d0,d1
	move.l	d1,d6
	move.l	d5,d1
	subq.l	#4,d5
	bpl.s	.z0
	moveq	#0,d5
.z0:	addq.l	#4,d6
	cmp.l	#$10000,d6
	bls.s	.z1
	move.l	#$10000,d6
.z1:	lea	(a2,d5.l),a3
	move.l	d6,d2
	sub.l	d5,d2
	bra.s	.z3
.z2:	clr.b	(a3)+
.z3:	subq.l	#1,d2
	bpl.s	.z2
	lea	(a2,d1.l),a3
	move.l	d0,d2
	bra.s	.c2
.c:	move.b	(a0)+,(a3)+
.c2:	subq.l	#1,d2
	bpl.s	.c
	move.l	a2,a0
	bsr	in_convert_r
	lea	(a2,d1.l),a0
	bra.s	.d2
.d:	move.b	(a0)+,(a1)+
.d2:	subq.l	#1,d0
	bpl.s	.d
	movem.l	(sp)+,d0-d6/a0-a3
	rts

; a0 = a data segment, [d5, d6[ = addresses : in_convert on the fields that meet them only. Keeps the registers.
in_convert_r:
	movem.l	d0-d4/a0-a2,-(sp)
	lea	it_map,a1
.f:	move.w	(a1)+,d0		; address
	cmp.w	#-1,d0
	beq.s	.r
	moveq	#0,d1
	move.w	(a1)+,d1		; count
	move.w	(a1)+,d2		; size
	and.l	#$ffff,d0
	cmp.l	d6,d0
	bhs.s	.f
	move.l	d1,d3
	mulu.w	d2,d3
	add.l	d0,d3
	cmp.l	d5,d3
	bls.s	.f
	lea	(a0,d0.l),a2
	subq.w	#1,d1
	cmp.w	#4,d2
	beq.s	.l
.w:	move.b	(a2),d3
	move.b	1(a2),(a2)+
	move.b	d3,(a2)+
	dbra	d1,.w
	bra.s	.f
.l:	move.b	(a2),d3
	move.b	3(a2),(a2)
	move.b	d3,3(a2)
	move.b	1(a2),d3
	move.b	2(a2),1(a2)
	move.b	d3,2(a2)
	addq.l	#4,a2
	dbra	d1,.l
	bra.s	.f
.r:	movem.l	(sp)+,d0-d4/a0-a2
	rts

; a0 = a name (GAMEDAT\..., a file of the copy), d0.w = a block -> in_blk : the block, d0.l its length (< 0 : no file). Keeps the others.
in_get:
	movem.l	d1-d7/a0-a6,-(sp)
	move.w	d0,d7			; (the block)
	move.l	a0,a2			; the whole file already read (in_load) : from it
	lea	in_lname,a3
.cmp:	move.b	(a2)+,d0
	cmp.b	(a3)+,d0
	bne.s	.part
	tst.b	d0
	bne.s	.cmp
	tst.b	in_lname
	bne	.blk
.part:	clr.b	in_lname		; else only its table and that block read, at their places in in_fbuf (FAT : no 82 MB read)
	moveq	#0,d0
	bsr	in_open
	tst.l	d0
	bmi	.r
	move.w	d0,d6
	move.w	#2,-(sp)		; Fseek(0, from the end) : its size
	move.w	d6,-(sp)
	clr.l	-(sp)
	move.w	#$42,-(sp)
	trap	#1
	lea	10(sp),sp
	move.l	d0,d5
	ble	.bad
	cmp.l	#IN_FBUF,d5
	bhs	.bad
	clr.w	-(sp)			; Fseek(0)
	move.w	d6,-(sp)
	clr.l	-(sp)
	move.w	#$42,-(sp)
	trap	#1
	lea	10(sp),sp
	move.l	in_fbuf,a4
	move.l	#1024,d3		; the head (the tables : $1d0 bytes at most ; d3, a3 : kept by GEMDOS)
	cmp.l	d5,d3
	bls.s	.h
	move.l	d5,d3
.h:	move.l	a4,-(sp)		; Fread
	move.l	d3,-(sp)
	move.w	d6,-(sp)
	move.w	#$3f,-(sp)
	trap	#1
	lea	12(sp),sp
	cmp.l	d3,d0
	bne	.bad
	move.l	4(a4),d4		; the table's end : the first entry's offset
	INL	d4
	and.l	#$ffffff,d4
	cmp.l	d3,d4
	bhi	.bad
	moveq	#0,d0
	move.w	d7,d0
	lsl.l	#2,d0
	addq.l	#4,d0
	cmp.l	d3,d0			; (an entry past the head : in_block as it is)
	bhs.s	.done
	move.l	(a4,d0.l),d1
	INL	d1
	move.l	d1,d3
	rol.l	#8,d3
	cmp.b	#$ff,d3			; empty
	beq.s	.done
	and.l	#$ffffff,d1		; off
	cmp.l	d5,d1
	bhs.s	.done
	move.l	d5,d2			; its end : as in_block
	moveq	#4,d3
.e:	cmp.l	d4,d3
	bhs.s	.got
	move.l	(a4,d3.l),d0
	INL	d0
	and.l	#$ffffff,d0
	cmp.l	d1,d0
	bls.s	.n
	cmp.l	d2,d0
	bhs.s	.n
	move.l	d0,d2
.n:	addq.l	#4,d3
	bra.s	.e
.got:	sub.l	d1,d2			; its length
	move.l	d2,a3
	lea	(a4,d1.l),a6
	clr.w	-(sp)			; Fseek(off)
	move.w	d6,-(sp)
	move.l	d1,-(sp)
	move.w	#$42,-(sp)
	trap	#1
	lea	10(sp),sp
	move.l	a6,-(sp)		; Fread at its place
	move.l	a3,-(sp)
	move.w	d6,-(sp)
	move.w	#$3f,-(sp)
	trap	#1
	lea	12(sp),sp
	cmp.l	a3,d0
	bne.s	.bad
.done:	move.l	d5,in_fsize
	bsr.s	.cl
.blk:	move.w	d7,d0
	move.l	in_blk,a1
	bsr	in_block
	bra.s	.r
.bad:	bsr.s	.cl
	moveq	#-1,d0
.r:	movem.l	(sp)+,d1-d7/a0-a6
	rts
.cl:	move.l	d7,-(sp)		; (d7 : the block)
	move.w	d6,d7
	bsr	in_done
	move.l	(sp)+,d7
	rts

; PAL16 (make_flight.palette, start_state.rgb565) : BRIEF.PAL block 0 / 4, colour 248 (0, 0, 8), 5-6-5 -> a5, d0.l its length
in_pal16:
	movem.l	d1-d4/a0-a1,-(sp)
	lea	in_n_brief(pc),a0
	moveq	#0,d0
	bsr	in_get
	tst.l	d0
	bmi	.r
	move.l	in_blk,a0
	move.l	a5,a1
	moveq	#0,d4
.c:	moveq	#0,d1
	move.b	(a0)+,d1
	lsr.b	#2,d1
	moveq	#0,d2
	move.b	(a0)+,d2
	lsr.b	#2,d2
	moveq	#0,d3
	move.b	(a0)+,d3
	lsr.b	#2,d3
	cmp.w	#248,d4
	bne.s	.n
	moveq	#0,d1
	moveq	#0,d2
	moveq	#8,d3
.n:	lsr.w	#1,d1
	lsl.w	#8,d1
	lsl.w	#3,d1
	lsl.w	#5,d2
	or.w	d2,d1
	lsr.w	#1,d3
	or.w	d3,d1
	move.w	d1,(a1)+
	addq.w	#1,d4
	cmp.w	#256,d4
	blo.s	.c
	move.l	#512,d0
.r:	movem.l	(sp)+,d1-d4/a0-a1
	rts

; TRIG (scale.tables_trigo) : SUPERTM.DRV block 0's |cos| (10h) and |sin| (6Ah), 360 bytes each -> a5, d0.l its length
in_trig:
	movem.l	d1/a0-a1,-(sp)
	lea	in_n_stm(pc),a0
	moveq	#0,d0
	bsr	in_get
	tst.l	d0
	bmi	.r
	move.l	in_blk,a0
	move.l	a5,a1
	move.w	#360-1,d1
.c:	move.b	$10(a0),(a1)+
	addq.l	#1,a0
	dbra	d1,.c
	move.l	in_blk,a0
	move.w	#360-1,d1
.s:	move.b	$6a(a0),(a1)+
	addq.l	#1,a0
	dbra	d1,.s
	move.l	#720,d0
.r:	movem.l	(sp)+,d1/a0-a1
	rts

; d0.w = a block of FONTS.FNT -> a5 : FONT or VFONT (make_fly.font : the height, the widths, the characters' offsets, their pixels as
; 0 (FFh), 2 (the font's byte 3), 1 (else)), d0.l its length
in_font:
	movem.l	d1-d7/a0-a4,-(sp)
	lea	in_n_fonts(pc),a0
	bsr	in_get
	tst.l	d0
	bmi	.r
	move.l	d0,d7			; (the block's length)
	move.l	in_blk,a0
	move.b	1(a0),(a5)		; height (big-endian)
	move.b	(a0),1(a5)
	moveq	#0,d6
	move.w	(a5),d6
	lea	2(a5),a1
	moveq	#0,d0
.w:	move.b	4(a0,d0.w),(a1)+	; the widths
	addq.w	#1,d0
	cmp.w	#256,d0
	blo.s	.w
	lea	2+256(a5),a2		; the offsets
	lea	2+256+512(a5),a3	; the pixels
	move.b	3(a0),d5		; (the font's colour 2)
	moveq	#0,d4			; c
.ch:	move.l	a3,d0
	sub.l	a5,d0
	move.w	d0,(a2)+
	moveq	#0,d1
	move.b	$204(a0,d4.w),d1	; at
	lsl.w	#8,d1
	move.b	$104(a0,d4.w),d1
	moveq	#0,d2
	move.b	4(a0,d4.w),d2
	mulu.w	d6,d2			; high x width
	add.l	d1,d2			; (its end, cut at the block's)
	cmp.l	d7,d2
	bls.s	.e
	move.l	d7,d2
.e:	sub.l	d1,d2
	ble.s	.nx
	lea	(a0,d1.l),a4
	subq.l	#1,d2
.px:	move.b	(a4)+,d0
	moveq	#0,d3
	cmp.b	#$ff,d0
	beq.s	.p1
	moveq	#2,d3
	cmp.b	d5,d0
	beq.s	.p1
	moveq	#1,d3
.p1:	move.b	d3,(a3)+
	dbra	d2,.px
.nx:	addq.w	#1,d4
	cmp.w	#256,d4
	blo.s	.ch
	move.l	a3,d0
	sub.l	a5,d0
.r:	movem.l	(sp)+,d1-d7/a0-a4
	rts

; MISSION (make_fly.mission_data) -> a5, d0.l its length : 6 tables of 64 longs (offsets from the start, 0 : none) : SHIP.Vnn's class
; record (block 3 of a fighter's file, of 5 blocks ; block 26h of a big ship's) made for CLASSES, INTEL.nnn, INTELSHP.nnn, ALTINT.nnn (block
; 0, 81 bytes ; 1 if a block 1 ; it, or 12 zeros, made for 717E ; its words 8 and 10 big-endian), ALTSHIPS.000's and .001's blocks made for CLASSES (at 16n + k).
in_mission:
	movem.l	d1-d7/a0-a4,-(sp)
	move.l	a5,a0
	move.w	#6*64-1,d0
.z:	clr.l	(a0)+
	dbra	d0,.z
	lea	6*64*4(a5),a3		; the body
	moveq	#0,d7			; nn
.sh:	lea	in_n_ship(pc),a0
	move.w	d7,d0
	moveq	#2,d1
	bsr	in_named
	bsr	in_load
	tst.l	d0
	bmi.s	.sn
	bsr	in_count
	moveq	#0,d6			; (table 0, block 3)
	moveq	#3,d5
	cmp.l	#5,d0
	beq.s	.sr
	moveq	#1,d6			; (table 1, block 26h)
	moveq	#$26,d5
	cmp.l	#$26,d0
	bls.s	.sn
.sr:	move.w	d5,d0
	move.l	in_blk,a1
	bsr	in_block
	move.l	in_blk,a0
	move.l	#IN_CLASSES,d1
	move.l	a3,a1
	bsr	.add
	bsr	in_place
	add.l	d0,a3
	bsr	.even
.sn:	addq.w	#1,d7
	cmp.w	#64,d7
	blo.s	.sh
	moveq	#2,d6			; INTEL, INTELSHP, ALTINT
	lea	in_n_intel(pc),a4
.it:	moveq	#0,d7
.in:	move.l	a4,a0
	move.w	d7,d0
	moveq	#3,d1
	bsr	in_named
	bsr	in_load
	tst.l	d0
	bmi	.inn
	bsr	in_count
	move.l	d0,d4			; (its blocks)
	move.l	a3,a1
	bsr	.add
	moveq	#0,d0			; block 0 (81 bytes)
	bsr	in_block
	lea	81(a3),a3
	cmp.l	#1,d4
	shi	d0
	neg.b	d0
	move.b	d0,(a3)+
	move.l	in_blk,a0		; block 1, or 12 zeros
	clr.l	(a0)
	clr.l	4(a0)
	clr.l	8(a0)
	cmp.l	#1,d4
	bls.s	.i0
	moveq	#1,d0
	move.l	a0,a1
	bsr	in_block
.i0:	move.l	in_blk,a0
	moveq	#12,d0
	move.l	#$717e,d1
	move.l	a3,a1
	bsr	in_place
	lea	12(a3),a3
	move.b	9(a0),(a3)+		; (its words 8 and 10 big-endian)
	move.b	8(a0),(a3)+
	move.b	11(a0),(a3)+
	move.b	10(a0),(a3)+
	bsr	.even
.inn:	addq.w	#1,d7
	cmp.w	#64,d7
	blo	.in
.is:	tst.b	(a4)+			; (the next name)
	bne.s	.is
	addq.w	#1,d6
	cmp.w	#5,d6
	blo	.it
	moveq	#5,d6			; ALTSHIPS.00n's blocks (n : 0, 1, 2 the campaigns ; block k at 16n + k : make_fly.ALT_STRIDE)
	moveq	#0,d5
.an0:	move.b	#'0',in_n_altsh+19
	move.w	d5,d0
	lsr.w	#4,d0
	add.b	d0,in_n_altsh+19
	lea	in_n_altsh(pc),a0
	bsr	in_load
	tst.l	d0
	bmi.s	.f
	bsr	in_count
	move.l	d0,d4
	moveq	#0,d7
.al:	cmp.w	d4,d7
	bhs.s	.anx
	move.w	d7,d0
	move.l	in_blk,a1
	bsr	in_block
	tst.l	d0
	beq.s	.an
	move.l	in_blk,a0
	move.l	#IN_CLASSES,d1
	move.l	a3,a1
	add.w	d5,d7
	bsr	.add
	sub.w	d5,d7
	bsr	in_place
	add.l	d0,a3
	bsr	.even
.an:	addq.w	#1,d7
	bra.s	.al
.anx:	add.w	#16,d5
	cmp.w	#48,d5
	blo.s	.an0
	move.b	#'0',in_n_altsh+19
.f:	move.l	a3,d0
	sub.l	a5,d0
	movem.l	(sp)+,d1-d7/a0-a4
	rts
; d6.w = table, d7.w = nn : its offset = a3's
.add:	move.l	d0,-(sp)
	move.l	a3,d0
	sub.l	a5,d0
	move.w	d6,d2
	lsl.w	#6,d2
	add.w	d7,d2
	move.l	d0,(a5,d2.w*4)
	move.l	(sp)+,d0
	rts
.even:	move.l	a3,d0
	btst	#0,d0
	beq.s	.ev
	clr.b	(a3)+
.ev:	rts

; a0 = a name's start (GAMEDAT\XXX.), d0.w = a number, d1.w = its digits -> a0 = in_name : the name and the number. Keeps the others.
in_named:
	movem.l	d0-d2/a1,-(sp)
	lea	in_name,a1
.c:	move.b	(a0)+,(a1)+
	bne.s	.c
	subq.l	#1,a1
	add.w	d1,a1
	clr.b	(a1)
	subq.w	#1,d1
	and.l	#$ffff,d0
.d:	divu.w	#10,d0
	swap	d0
	add.b	#'0',d0
	move.b	d0,-(a1)
	clr.w	d0
	swap	d0
	dbra	d1,.d
	lea	in_name,a0
	movem.l	(sp)+,d0-d2/a1
	rts

; BASE (mstart68.base_piece : mstart.base in the 68000's order) -> a5 (64 KB), d0.l its length
in_base:
	movem.l	d1-d3/a0-a1,-(sp)
	tst.w	in_campaign
	beq.s	.wc2
	lea	it_so1,a0		; (Special Operations 1 : BASE1 ; 2 : BASE2)
	cmp.w	#1,in_campaign
	beq.s	.so
	lea	it_so2,a0
.so:	bsr	in_base_so
	tst.l	d0
	bmi	.e
	bra.s	.all
.wc2:	lea	in_n_exe(pc),a0
	move.l	#IN_EXE_DGROUP,d0
	move.l	#$10000,d1
	move.l	a5,a1
	bsr	in_read
	cmp.l	d1,d0
	bne	.e
.all:	clr.w	$bc(a5)			; (00BC : not the "Origin" argument)
	lea	it_views,a0		; the views' axes
	lea	$b47c(a5),a1
	move.w	#3*62*12/4-1,d0
.v:	move.l	(a0)+,(a1)+
	dbra	d0,.v
	move.l	#$53aa0000,$c994(a5)	; (MACHINE : far memory left, AA53h, 4D0D3h ; the PC's order)
	move.l	#$d3d00400,$c998(a5)
	move.l	#-1,$7b81(a5)		; (no ship talks)
	move.w	#$0100,$d0ff(a5)	; (D0FF = 1 ; B3CE = 13Fh, B3D0 = C7h)
	move.w	#$3f01,$b3ce(a5)
	move.w	#$c700,$b3d0(a5)
	moveq	#0,d0			; STARS.000 block 0 at E366 (SO1 too : it has no STARS.001)
	lea	in_n_stars(pc),a0
	moveq	#1,d1
	bsr	in_named
	moveq	#0,d0
	bsr	in_get
	tst.l	d0
	bmi.s	.e
	move.l	in_blk,a0
	lea	$e366(a5),a1
	bra.s	.s2
.s:	move.b	(a0)+,(a1)+
.s2:	subq.l	#1,d0
	bpl.s	.s
	move.w	#$66e3,$c6e2(a5)	; (C6E2 = E366, CF98 = E56A)
	move.w	#$6ae5,$cf98(a5)
	move.l	a5,a0
	bsr	in_convert
	move.l	#$10000,d0
	bra.s	.r
.e:	moveq	#-1,d0
.r:	movem.l	(sp)+,d1-d3/a0-a1
	rts

; a0 = it_so1 or it_so2 (make_insttab.so_map : its tables, the segment's place in the file, the segment, n) -> a5 : SOn.EXE's data segment
; in WC2's layout (somap.to_wc2 : the runs of it_sonmap, what has no place 0 ; the words of it_sonnear, the tables of it_sontab and the far
; pointers of it_sonfar whose segment is the data segment's : the offsets they hold translated through the inverse, somap.back), then C9AE = n
; and a new pilot's rank 5 (4687 ; mstart.base). Temporary : a5 + 10000h (SOn's), + 20000h (the inverse, a word per SOn offset). d0.l < 0 :
; an error. Keeps the others.
in_base_so:
	movem.l	d1-d7/a0-a4,-(sp)
	move.l	a0,in_so
	move.l	16(a0),d0
	lea	in_n_so1(pc),a0
	move.l	in_so,a1
	cmp.w	#2,22(a1)
	bne.s	.n1
	lea	in_n_so2(pc),a0
.n1:
	move.l	#$10000,d1
	lea	$10000(a5),a1
	bsr	in_read
	cmp.l	d1,d0
	bne	.e
	move.l	a5,a0			; what has no place : 0
	move.w	#$10000/4-1,d0
.z:	clr.l	(a0)+
	dbra	d0,.z
	lea	$20000(a5),a4		; the inverse : none yet (-1)
	move.l	a4,a0
	move.w	#$10000/2-1,d0
.i:	move.l	#-1,(a0)+
	dbra	d0,.i
	move.l	in_so,a2
	move.l	(a2),a2			; (it_sonmap)
	lea	$10000(a5),a3
.r:	moveq	#0,d4
	move.w	(a2)+,d4		; WC2's offset, the length, SO1's
	cmp.w	#-1,d4
	beq.s	.rx
	moveq	#0,d5
	move.w	(a2)+,d5
	subq.w	#1,d5
	moveq	#0,d6
	move.w	(a2)+,d6
.c:	move.b	(a3,d6.l),(a5,d4.l)
	move.w	d4,(a4,d6.l*2)
	addq.l	#1,d4
	addq.l	#1,d6
	dbra	d5,.c
	bra.s	.r
.rx:	moveq	#0,d5			; an offset without a WC2 byte : the one before's, plus the distance
	moveq	#0,d6
	move.l	a4,a0
.f:	move.w	(a0),d0
	cmp.w	#-1,d0
	beq.s	.g
	sub.w	d6,d0
	move.w	d0,d7
	moveq	#1,d5
	bra.s	.n
.g:	tst.w	d5
	beq.s	.n
	move.w	d6,d0
	add.w	d7,d0
	move.w	d0,(a0)
.n:	addq.l	#2,a0
	addq.w	#1,d6
	bne.s	.f
	move.l	in_so,a2		; the near words
	move.l	4(a2),a2
.p:	moveq	#0,d0
	move.w	(a2)+,d0
	beq.s	.t
	bsr	.tr
	bra.s	.p
.t:	move.l	in_so,a2		; the tables : each entry's word 0, its far name
	move.l	8(a2),a2
.t1:	moveq	#0,d0
	move.w	(a2)+,d0
	beq.s	.fa
.t2:	move.w	(a5,d0.l),d1
	beq.s	.t1
	bsr	.tr
	addq.l	#2,d0
	bsr	.far
	addq.l	#6,d0
	bra.s	.t2
.fa:	move.l	in_so,a2		; the far pointers
	move.l	12(a2),a2
.fa1:	moveq	#0,d0
	move.w	(a2)+,d0
	beq.s	.so
	bsr	.far
	bra.s	.fa1
.so:	move.l	in_so,a0		; (C9AE = n ; 4687 = 5 : the PC's order)
	move.b	23(a0),$c9ae(a5)
	clr.b	$c9af(a5)
	move.b	#5,$4687(a5)
	clr.b	$4688(a5)
	moveq	#0,d0
	bra.s	.x
.e:	moveq	#-1,d0
.x:	movem.l	(sp)+,d1-d7/a0-a4
	rts
; d0.l = a far pointer's offset : translated if its segment is the data segment's. Keeps d0.
.far:	move.l	d0,-(sp)
	moveq	#0,d1
	move.b	3(a5,d0.l),d1
	lsl.w	#8,d1
	move.b	2(a5,d0.l),d1
	move.l	in_so,a1
	cmp.w	20(a1),d1
	bne.s	.fx
	bsr	.tr
.fx:	move.l	(sp)+,d0
	rts
; d0.l = a word's offset (the PC's order) : its value, if not 0, through the inverse. Keeps d0.
.tr:	moveq	#0,d1
	move.b	1(a5,d0.l),d1
	lsl.w	#8,d1
	move.b	(a5,d0.l),d1
	tst.w	d1
	beq.s	.trx
	move.w	(a4,d1.l*2),d1
	move.b	d1,(a5,d0.l)
	lsr.w	#8,d1
	move.b	d1,1(a5,d0.l)
.trx:	rts

; ---- the stream : FLIGHT.DAT written as it is made (in_pos : the offset of the next byte) ----------------------------------------------

; a0 = a name -> the file created, in_pos = 0 ; d0.l < 0 : an error
in_create:
	clr.l	in_pos
	clr.l	in_wn
	clr.w	in_err
	clr.w	-(sp)
	move.l	a0,-(sp)
	move.w	#$3c,-(sp)
	trap	#1
	addq.l	#8,sp
	move.w	d0,in_wh
	tst.l	d0
	rts

; a0 = bytes, d0.l = their length -> written, in_pos advanced (in_err set if it failed). Keeps the registers.
in_put:
	movem.l	d0-d3/a0-a2,-(sp)
	add.l	d0,in_pos
	move.l	d0,d2
	beq.s	.r
	move.l	in_wn,d1		; room left in the buffer ?
	add.l	d0,d1
	cmp.l	#IN_WBUF,d1
	bls.s	.cp
	bsr	in_flush
	cmp.l	#IN_WBUF,d2		; larger than the buffer : written at once
	blo.s	.cp
	move.l	d2,d3
	move.l	a0,-(sp)
	move.l	d2,-(sp)
	move.w	in_wh,-(sp)
	move.w	#$40,-(sp)		; Fwrite
	trap	#1
	lea	12(sp),sp
	cmp.l	d3,d0
	beq.s	.r
	st	in_err
	bra.s	.r
.cp:	move.l	in_wbuf,a1
	add.l	in_wn,a1
	add.l	d2,in_wn
	subq.l	#1,d2
.c:	move.b	(a0)+,(a1)+
	subq.l	#1,d2
	bpl.s	.c
.r:	movem.l	(sp)+,d0-d3/a0-a2
	rts

; -> in_put's buffer written (in_wn bytes). Keeps the registers.
in_flush:
	movem.l	d0-d3/a0-a2,-(sp)
	move.l	in_wn,d3
	beq.s	.r
	clr.l	in_wn
	move.l	in_wbuf,-(sp)
	move.l	d3,-(sp)
	move.w	in_wh,-(sp)
	move.w	#$40,-(sp)		; Fwrite
	trap	#1
	lea	12(sp),sp
	cmp.l	d3,d0
	beq.s	.r
	st	in_err
.r:	movem.l	(sp)+,d0-d3/a0-a2
	rts

; -> the file closed ; d0.l = 0 : all written, else an error
in_close:
	bsr	in_flush
	move.w	in_wh,-(sp)
	move.w	#$3e,-(sp)
	trap	#1
	addq.l	#4,sp
	moveq	#0,d0
	tst.w	in_err
	beq.s	.r
	moveq	#-1,d0
.r:	rts

; ---- image sets (make_flight.image_set : test_scale.image_preparee) ----------------------------------------------------------------

; a0 = an image of a block (images.py's format), a1 = where -> a1 after it : the prepared format (scale.i : its 4 words, then each line's
; length, x, y, pixels (RLE undone), a 0 if the length is odd ; a word 0). Keeps the others.
in_image:
	movem.l	d0-d4/a0,-(sp)
	moveq	#4-1,d0
.e:	move.b	1(a0),(a1)+
	move.b	(a0),(a1)+
	addq.l	#2,a0
	dbra	d0,.e
.ln:	moveq	#0,d0
	move.b	1(a0),d0
	lsl.w	#8,d0
	move.b	(a0),d0			; key
	tst.w	d0
	beq.s	.end
	move.w	d0,d1
	lsr.w	#1,d1			; n
	move.w	d1,(a1)+
	move.b	3(a0),(a1)+		; x, y
	move.b	2(a0),(a1)+
	move.b	5(a0),(a1)+
	move.b	4(a0),(a1)+
	addq.l	#6,a0
	move.w	d1,d2			; (left to write)
	btst	#0,d0
	bne.s	.rle
	bra.s	.r2
.r1:	move.b	(a0)+,(a1)+
.r2:	dbra	d2,.r1
	bra.s	.pad
.rle:	tst.w	d2
	ble.s	.pad
	moveq	#0,d3
	move.b	(a0)+,d3
	lsr.w	#1,d3			; (count ; carry : a run)
	bcs.s	.run
	bra.s	.l2
.l1:	move.b	(a0)+,d4
	subq.w	#1,d2
	bmi.s	.l2
	move.b	d4,(a1)+
.l2:	dbra	d3,.l1
	tst.w	d2
	bpl.s	.rle
	moveq	#0,d2
	bra.s	.rle
.run:	move.b	(a0)+,d4
	bra.s	.u2
.u1:	subq.w	#1,d2
	bmi.s	.u2
	move.b	d4,(a1)+
.u2:	dbra	d3,.u1
	tst.w	d2
	bpl.s	.rle
	moveq	#0,d2
	bra.s	.rle
.pad:	btst	#0,d1
	beq.s	.ln
	clr.b	(a1)+
	bra.s	.ln
.end:	clr.w	(a1)+
	movem.l	(sp)+,d0-d4/a0
	rts

; a0 = a block, d0.l = its length -> Z clear : a block of images (images.collection : its size first, then its offsets, each in it)
in_is_images:
	movem.l	d0-d3/a0,-(sp)
	cmp.l	#8,d0
	blo.s	.no
	move.l	d0,d1
	bsr	in_le
	cmp.l	d1,d2
	bne.s	.no
	addq.l	#4,a0
	bsr	in_le
	move.l	d2,d3			; first
	cmp.l	#8,d3
	blo.s	.no
	cmp.l	d1,d3
	bhi.s	.no
	btst	#0,d3
	bne.s	.no
	btst	#1,d3
	bne.s	.no
	lsr.l	#2,d3
	subq.l	#2,d3			; (the offsets but the first, checked too)
.o:	bsr	in_le
	cmp.l	d1,d2
	bhi.s	.no
	addq.l	#4,a0
	dbra	d3,.o
	moveq	#1,d0
	bra.s	.r
.no:	moveq	#0,d0
.r:	movem.l	(sp)+,d0-d3/a0		; (movem keeps the flags)
	rts

; a0 = a little-endian long -> d2.l
in_le:
	move.b	3(a0),d2
	lsl.w	#8,d2
	move.b	2(a0),d2
	swap	d2
	move.b	1(a0),d2
	lsl.w	#8,d2
	move.b	(a0),d2
	rts

; a0 = a file of GAMEDAT ("GAMEDAT\NAME"), d0.w = its block (-1 : the file, the first image of its first 17 blocks, or 37 : make_fly.whole_blocks) -> d0.w = the set's
; number (in_nsets ; one already made : its number), its images and its table (count, their offsets : longs) put in the stream, in_sets
; its offset ; d0.l < 0 : the file is missing. a5 : the room for its images. Keeps the others.
in_set:
	movem.l	d1-d7/a0-a4,-(sp)
	move.w	d0,d7			; block
	lea	8(a0),a1		; (the name after GAMEDAT\, 12 bytes)
	lea	in_setname,a2
	moveq	#12-1,d1
.nm:	move.b	(a1),(a2)+
	beq.s	.nz
	addq.l	#1,a1
.nz:	dbra	d1,.nm
	lea	in_known,a2		; made already ?
	move.w	in_nsets,d6
	bra.s	.k3
.k1:	lea	in_setname,a1
	moveq	#12-1,d1
.k2:	cmpm.b	(a1)+,(a2)+
	dbne	d1,.k2
	bne.s	.kn
	cmp.w	(a2),d7
	bne.s	.kn
	moveq	#0,d0
	move.w	2(a2),d0
	bra	.r
.kn:	lea	in_known,a3		; (the next entry)
	move.l	a2,d0
	sub.l	a3,d0
	add.l	#IN_KNOWN-1,d0
	and.w	#-IN_KNOWN,d0
	lea	(a3,d0.l),a2
.k3:	dbra	d6,.k1
	bsr	in_load
	tst.l	d0
	bmi	.r
	bsr	in_count
	move.l	d0,d5			; (its blocks)
	move.l	in_tmp,a4		; the offsets of its images
	move.l	a5,a1
	moveq	#0,d6			; (their count)
	tst.w	d7
	bpl.s	.one
	moveq	#17,d0		; (the first 17 blocks : the views of a big ship of type 14 ; 37 if block 17 has images : the
	cmp.l	#37,d5			;  views of type 13 and 12, as a fighter's (the Concordia of mission 020, a Broadsword), 2026-12-27)
	blo.s	.w17
	move.l	a1,-(sp)
	move.l	in_blk,a1
	move.w	d0,-(sp)
	bsr	in_block
	tst.l	d0
	movem.w	(sp)+,d0
	move.l	(sp)+,a1
	beq.s	.w17
	moveq	#37,d0
.w17:	cmp.l	d0,d5
	bls.s	.w0
	move.l	d0,d5
.w0:	moveq	#0,d4
.w1:	cmp.w	d5,d4
	bhs.s	.put
	move.w	d4,d0
	move.l	a1,-(sp)
	move.l	in_blk,a1
	bsr	in_block
	move.l	(sp)+,a1
	move.l	in_blk,a0
	addq.l	#4,a0
	bsr	in_le
	move.l	in_blk,a0
	add.l	d2,a0
	bsr	.add
	addq.w	#1,d4
	bra.s	.w1
.one:	move.w	d7,d0
	move.l	a1,-(sp)
	move.l	in_blk,a1
	bsr	in_block
	move.l	(sp)+,a1
	move.l	in_blk,a3
	lea	4(a3),a0
	bsr	in_le
	move.l	d2,d4
	lsr.l	#2,d4
	subq.l	#1,d4			; (its images)
	moveq	#0,d3
.o1:	cmp.l	d4,d3
	bhs.s	.put
	lea	4(a3,d3.l*4),a0
	bsr	in_le
	lea	(a3,d2.l),a0
	bsr	.add
	addq.l	#1,d3
	bra.s	.o1
.put:	move.l	d6,d0			; the table first (make_flight.set_bytes) : the images after it
	lsl.l	#2,d0
	addq.l	#4,d0
	move.l	in_tmp,a0
	move.l	d6,d1
	bra.s	.p2
.p1:	add.l	d0,(a0)+
.p2:	dbra	d1,.p1
	move.w	in_nsets,d0		; the table
	move.l	in_sets,a0
	move.l	in_pos,(a0,d0.w*4)
	move.l	d6,-(sp)
	move.l	sp,a0
	moveq	#4,d0
	bsr	in_put
	addq.l	#4,sp
	move.l	in_tmp,a0
	move.l	d6,d0
	lsl.l	#2,d0
	bsr	in_put
	move.l	a5,a0			; the images
	move.l	a1,d0
	sub.l	a5,d0
	bsr	in_put
	move.w	in_nsets,d0		; known
	mulu.w	#IN_KNOWN,d0
	lea	in_known,a2
	add.l	d0,a2
	lea	in_setname,a0
	moveq	#12-1,d1
.c:	move.b	(a0)+,(a2)+
	dbra	d1,.c
	move.w	d7,(a2)+
	move.w	in_nsets,(a2)
	moveq	#0,d0
	move.w	in_nsets,d0
	addq.w	#1,in_nsets
.r:	movem.l	(sp)+,d1-d7/a0-a4
	rts
; a0 = an image -> at a1, its offset in the stream at a4
.add:	move.l	a1,d0
	sub.l	a5,d0
	add.l	in_pos,d0
	move.l	d0,(a4)+
	addq.l	#1,d6
	bra	in_image

; ---- the recipe (make_flight.recipe) : every set a flight may use, in its order --------------------------------------------------

; -> the sets of the recipe made (in_set), d0.l < 0 : an error. a5 : the room for a set's images.
in_recipe:
	movem.l	d1-d7/a0-a4,-(sp)
	lea	in_n_objects(pc),a0	; OBJECTS.VGA, PLANETS.Vnn : their blocks of images
	bsr	in_all_blocks
	moveq	#0,d7
.pl:	lea	in_n_planets(pc),a0
	move.w	d7,d0
	moveq	#2,d1
	bsr	in_named
	bsr	in_all_blocks
	addq.w	#1,d7
	cmp.w	#100,d7
	blo.s	.pl
	moveq	#0,d7			; SHIP.Vnn
.sh:	lea	in_n_ship(pc),a0
	move.w	d7,d0
	moveq	#2,d1
	bsr	in_named
	move.l	a0,a4
	bsr	in_load
	tst.l	d0
	bmi.s	.shn
	bsr	in_count
	cmp.l	#5,d0
	bne.s	.big
	move.l	a4,a0
	moveq	#0,d0
	bsr	in_set
	moveq	#1,d0
	bsr	in_set
	tst.w	d7
	bne.s	.shn
	moveq	#4,d0
	bsr	in_set
	bra.s	.shn
.big:	move.l	a4,a0
	moveq	#-1,d0
	bsr	in_set
	moveq	#37,d0
	bsr	in_set
.shn:	addq.w	#1,d7
	cmp.w	#100,d7
	blo	.sh
	moveq	#0,d7			; MISSILE.Vnn block 0
.mi:	lea	in_n_missile(pc),a0
	move.w	d7,d0
	moveq	#2,d1
	bsr	in_named
	bsr	in_exists
	bmi.s	.min
	moveq	#0,d0
	bsr	in_set
.min:	addq.w	#1,d7
	cmp.w	#100,d7
	blo.s	.mi
	lea	in_n_pilotanm(pc),a0
	moveq	#2,d0
	bsr	in_set
	tst.l	d0
	bmi.s	.e
	lea	in_n_cockpit(pc),a0
	moveq	#4,d0
	bsr	in_set
	tst.l	d0
	bmi.s	.e
	moveq	#0,d7			; PCSHIP.Vnn (the cockpits) : blocks 10, 12 if images
.pc:	lea	in_n_pcship(pc),a0
	move.w	d7,d0
	moveq	#2,d1
	bsr	in_named
	move.l	a0,a4
	moveq	#10,d0
	bsr	in_get
	tst.l	d0
	bmi.s	.pcn
	move.l	in_blk,a0
	bsr	in_is_images
	beq.s	.p12
	move.l	a4,a0
	moveq	#10,d0
	bsr	in_set
.p12:	move.l	a4,a0
	moveq	#12,d0
	bsr	in_get
	move.l	in_blk,a0
	bsr	in_is_images
	beq.s	.pcn
	move.l	a4,a0
	moveq	#12,d0
	bsr	in_set
.pcn:	addq.w	#1,d7
	cmp.w	#IN_COCKPITS,d7
	blo.s	.pc
	moveq	#0,d0
	bra.s	.r
.e:	moveq	#-1,d0
.r:	movem.l	(sp)+,d1-d7/a0-a4
	rts

; a0 = a name -> its blocks of images made sets (none : nothing). Keeps the registers.
in_all_blocks:
	movem.l	d0-d2/a0-a1,-(sp)
	move.l	a0,a1
	bsr	in_load
	tst.l	d0
	bmi.s	.r
	bsr	in_count
	move.l	d0,d2
	moveq	#0,d1
.b:	cmp.w	d2,d1
	bhs.s	.r
	move.l	a1,a0
	move.w	d1,d0
	bsr	in_get
	move.l	in_blk,a0
	bsr	in_is_images
	beq.s	.n
	move.l	a1,a0
	move.w	d1,d0
	bsr	in_set
.n:	addq.w	#1,d1
	bra.s	.b
.r:	movem.l	(sp)+,d0-d2/a0-a1
	rts

; a0 = a name -> N clear : the file is there (Fsfirst). Keeps the registers but d0.
in_exists:
	bsr	in_lookup		; (GAMEDAT\ : the table)
	cmp.l	#-2,d0
	bne.s	.t
	movem.l	d1-d2/a0-a2,-(sp)
	move.w	#0,-(sp)
	move.l	a0,-(sp)
	move.w	#$4e,-(sp)
	trap	#1
	addq.l	#8,sp
	movem.l	(sp)+,d1-d2/a0-a2
.t:	tst.l	d0
	rts

in_n_objects:	dc.b	"GAMEDAT\OBJECTS.VGA",0
in_n_planets:	dc.b	"GAMEDAT\PLANETS.V",0
in_n_missile:	dc.b	"GAMEDAT\MISSILE.V",0
in_n_pilotanm:	dc.b	"GAMEDAT\PILOTANM.VGA",0
in_n_cockpit:	dc.b	"GAMEDAT\COCKPIT.VGA",0
in_n_pcship:	dc.b	"GAMEDAT\PCSHIP.V",0
	even

; ---- FLIGHT.DAT whole (make_flight.main's order) ---------------------------------------------------------------------------------

; a0 = bytes, d0.l = their length, d1.w = a piece's number (IP_..., -1 : none) -> put in the stream, padded to even, in_at[d1] = its
; offset ; d0.l = that offset. Keeps the others.
in_piece:
	move.l	d2,-(sp)
	move.l	in_pos,d2
	tst.w	d1
	bmi.s	.n
	move.l	d2,in_at(d1.w*4)
.n:	bsr	in_put
	btst	#0,d0
	beq.s	.e
	move.l	a0,-(sp)
	pea	0.w
	move.l	sp,a0
	moveq	#1,d0
	bsr	in_put
	addq.l	#4,sp
	move.l	(sp)+,a0
.e:	move.l	d2,d0
	move.l	(sp)+,d2
	rts

; a0 = pixels in the file (raw or RLE : images.py), d0.w = the line's key (bit 0 : RLE), d1.w = n, a1 = where -> n bytes there,
; a0 after the line's bytes, a1 after them. Keeps the others.
in_line:
	movem.l	d2-d4,-(sp)
	move.w	d1,d2			; (left to write)
	btst	#0,d0
	bne.s	.rle
	bra.s	.r2
.r1:	move.b	(a0)+,(a1)+
.r2:	dbra	d2,.r1
	bra.s	.x
.rle:	tst.w	d2
	ble.s	.x
	moveq	#0,d3
	move.b	(a0)+,d3
	lsr.w	#1,d3
	bcs.s	.run
	bra.s	.l2
.l1:	move.b	(a0)+,d4
	subq.w	#1,d2
	bmi.s	.l2
	move.b	d4,(a1)+
.l2:	dbra	d3,.l1
	bra.s	.rle
.run:	move.b	(a0)+,d4
	bra.s	.u2
.u1:	subq.w	#1,d2
	bmi.s	.u2
	move.b	d4,(a1)+
.u2:	dbra	d3,.u1
	bra.s	.rle
.x:	movem.l	(sp)+,d2-d4
	rts

; a0 -> d0.w = the little-endian word there. Keeps the others.
in_lew:
	move.b	1(a0),d0
	lsl.w	#8,d0
	move.b	(a0),d0
	rts

; a0 = a block of images, d0.w = an image's number, a1 = where -> make_fly.picture : words -left, -top, width, height, the key (the
; first colour the image does not use), its pixels (the key where none) ; a1 after it. Keeps the others.
in_picture:
	movem.l	d0-d7/a0/a2-a6,-(sp)
	lea	4(a0,d0.w*4),a2
	exg	a0,a2
	bsr	in_le
	exg	a0,a2
	add.l	d2,a0			; the image
	bsr	in_lew
	move.w	d0,d4			; dr
	addq.l	#2,a0
	bsr	in_lew
	move.w	d0,d5			; ga
	addq.l	#2,a0
	bsr	in_lew
	move.w	d0,d6			; ha
	addq.l	#2,a0
	bsr	in_lew			; ba
	addq.l	#2,a0
	add.w	d6,d0
	addq.w	#1,d0
	move.w	d0,d7			; height
	add.w	d5,d4
	addq.w	#1,d4			; width
	move.w	d5,d0
	neg.w	d0
	move.w	d0,(a1)+
	move.w	d6,d0
	neg.w	d0
	move.w	d0,(a1)+
	move.w	d4,(a1)+
	move.w	d7,(a1)+
	move.l	a1,a3			; (the key)
	addq.l	#2,a1
	move.l	a1,a2			; the pixels
	move.w	d4,d3
	mulu.w	d7,d3			; (their count)
	move.l	in_tmp,a4		; the mask : 0 none
	move.l	a4,a6
	move.l	d3,d0
	bra.s	.c2
.c1:	clr.b	(a6)+
.c2:	subq.l	#1,d0
	bpl.s	.c1
	lea	in_used,a5
	move.l	a5,a6
	moveq	#256/4-1,d0
.c3:	clr.l	(a6)+
	dbra	d0,.c3
.ln:	bsr	in_lew			; key
	tst.w	d0
	beq.s	.done
	move.w	d0,d1
	lsr.w	#1,d1			; n
	move.l	d0,-(sp)
	addq.l	#2,a0
	bsr	in_lew
	move.w	d0,d2
	add.w	d5,d2			; x + ga
	ext.l	d2
	addq.l	#2,a0
	bsr	in_lew
	add.w	d6,d0			; y + ha
	muls.w	d4,d0
	add.l	d0,d2			; (the offset in the picture)
	addq.l	#2,a0
	move.l	(sp)+,d0
	lea	(a2,d2.l),a1
	bsr	in_line
	lea	(a2,d2.l),a1
	lea	(a4,d2.l),a6
	move.w	d1,d2
	bra.s	.m2
.m1:	moveq	#0,d0
	move.b	(a1)+,d0
	st	(a5,d0.w)
	st	(a6)+
.m2:	dbra	d2,.m1
	bra.s	.ln
.done:	moveq	#0,d0			; the key
.k:	tst.b	(a5,d0.w)
	beq.s	.kf
	addq.w	#1,d0
	bra.s	.k
.kf:	move.w	d0,(a3)
	move.l	a2,a1
	move.l	a4,a6
	bra.s	.p2
.p1:	tst.b	(a6)+
	bne.s	.p3
	move.b	d0,(a1)
.p3:	addq.l	#1,a1
.p2:	subq.l	#1,d3
	bpl.s	.p1
	move.l	a1,d0
	movem.l	(sp)+,d0-d7/a0/a2-a6
	rts

; RADIO (make_fly.radio_data, here = none) : per pilot (40) : COMMUNIC.Snn's blocks' lengths (table : longs, length, 0), COMMUNIC.Tnn's
; blocks (each a piece ; table : length, offset), VDU.V00 block nn's set (-1 : none) ; COMMUNIC.YOU's 32 texts (each a piece : up to its
; first 0, a 0 after) -> the pieces, then RADIO. d0.l < 0 : an error.
in_radio:
	movem.l	d1-d7/a0-a4,-(sp)
	lea	in_n_vdu(pc),a0
	bsr	in_load
	tst.l	d0
	bmi	.r
	bsr	in_count
	move.l	d0,in_nfaces
	move.l	in_seg,a4		; RADIO's head
	moveq	#0,d7			; pilot
.p:	lea	in_n_comms(pc),a3
	moveq	#0,d6			; (0 : S, 1 : T)
.k:	move.l	a3,a0
	move.w	d7,d0
	moveq	#2,d1
	bsr	in_named
	tst.w	d6			; (COMMUNIC.Snn : its head only, the speech's lengths from it)
	bne.s	.ft
	bsr	in_head
	bra.s	.f0
.ft:	bsr	in_load
	tst.l	d0
	bmi.s	.f0
	bsr	in_count
.f0:	tst.l	d0
	bpl.s	.f
	move.w	#-1,(a4,d6.w*2)		; (no file : -1, 0)
	clr.l	8(a4,d6.w*4)
	bra.s	.kn
.f:	move.l	d0,d5
	move.w	d5,(a4,d6.w*2)
	move.l	in_tmp,a2		; its table
	moveq	#0,d4
.b:	cmp.l	d5,d4
	bhs.s	.bt
	move.w	d4,d0
	tst.w	d6
	bne.s	.bb
	bsr	in_blen
	bra.s	.bl
.bb:	move.l	in_blk,a1
	bsr	in_block
.bl:	move.l	d0,(a2)+
	clr.l	(a2)
	tst.w	d6
	beq.s	.bn
	tst.l	d0
	beq.s	.bn
	move.l	in_blk,a0
	moveq	#-1,d1
	bsr	in_piece
	move.l	d0,(a2)
.bn:	addq.l	#4,a2
	addq.l	#1,d4
	bra.s	.b
.bt:	clr.l	8(a4,d6.w*4)
	tst.l	d5
	beq.s	.kn
	move.l	in_tmp,a0
	move.l	d5,d0
	lsl.l	#3,d0
	moveq	#-1,d1
	bsr	in_piece
	move.l	d0,8(a4,d6.w*4)
.kn:	tst.b	(a3)+			; (the next name)
	bne.s	.kn
	addq.w	#1,d6
	cmp.w	#2,d6
	blo	.k
	move.w	#-1,4(a4)		; the face
	clr.w	6(a4)
	cmp.l	in_nfaces,d7
	bhs.s	.pn
	lea	in_n_vdu(pc),a0
	move.w	d7,d0
	bsr	in_get
	tst.l	d0
	beq.s	.pn
	lea	in_n_vdu(pc),a0
	move.w	d7,d0
	bsr	in_set
	move.w	d0,4(a4)
.pn:	lea	16(a4),a4
	addq.w	#1,d7
	cmp.w	#IN_PILOTS,d7
	blo	.p
	lea	in_n_you(pc),a0		; the VID-COM's texts
	bsr	in_load
	tst.l	d0
	bmi.s	.r
	bsr	in_count
	move.l	d0,d5
	moveq	#0,d7
.y:	clr.l	(a4)
	cmp.l	d5,d7
	bhs.s	.yn
	move.w	d7,d0
	move.l	in_blk,a1
	bsr	in_block
	tst.l	d0
	beq.s	.yn
	move.l	in_blk,a0		; (up to its first 0)
	moveq	#0,d1
.y1:	cmp.l	d0,d1
	bhs.s	.y2
	tst.b	(a0,d1.l)
	beq.s	.y2
	addq.l	#1,d1
	bra.s	.y1
.y2:	clr.b	(a0,d1.l)
	move.l	d1,d0
	addq.l	#1,d0
	moveq	#-1,d1
	bsr	in_piece
	move.l	d0,(a4)
.yn:	addq.l	#4,a4
	addq.w	#1,d7
	cmp.w	#32,d7
	blo.s	.y
	move.l	in_seg,a0		; RADIO
	move.l	#IN_PILOTS*16+32*4,d0
	moveq	#IP_RADIO,d1
	bsr	in_piece
	moveq	#0,d0
.r:	movem.l	(sp)+,d1-d7/a0-a4
	rts

; MAPFRAME, MAPBACK (COCKPIT.VGA blocks 1, 2 : picture 0), ARROW (ARROW.VGA block 0's pictures : count, offsets, each picture),
; SECTORS (SECTOR.00k, k < 10 : 10 offsets, 0 none ; the files, a 0 after) (make_fly.navmap_data). d0.l < 0 : an error.
in_navmap:
	movem.l	d1-d7/a0-a4,-(sp)
	moveq	#1,d7
.fr:	lea	in_n_cockpit(pc),a0
	move.w	d7,d0
	bsr	in_get
	tst.l	d0
	bmi	.r
	move.l	in_blk,a0
	moveq	#0,d0
	move.l	a5,a1
	bsr	in_picture
	move.l	a1,d0
	sub.l	a5,d0
	move.l	a5,a0
	moveq	#IP_MAPFRAME-1,d1
	add.w	d7,d1
	bsr	in_piece
	addq.w	#1,d7
	cmp.w	#2,d7
	bls.s	.fr
	lea	in_n_arrow(pc),a0
	moveq	#0,d0
	bsr	in_get
	tst.l	d0
	bmi	.r
	move.l	in_blk,a0
	addq.l	#4,a0
	bsr	in_le
	lsr.l	#2,d2
	subq.l	#1,d2
	move.l	d2,d6			; (the pictures)
	move.w	d6,(a5)
	lea	2(a5),a2		; (their offsets)
	lea	(a2,d6.l*4),a1
	moveq	#0,d7
.ar:	cmp.l	d6,d7
	bhs.s	.ae
	move.l	a1,d0
	sub.l	a5,d0
	move.l	d0,(a2)+
	move.l	in_blk,a0
	move.w	d7,d0
	bsr	in_picture
	move.l	a1,d0
	btst	#0,d0
	beq.s	.an
	clr.b	(a1)+
.an:	addq.l	#1,d7
	bra.s	.ar
.ae:	move.l	a1,d0
	sub.l	a5,d0
	move.l	a5,a0
	moveq	#IP_ARROW,d1
	bsr	in_piece
	lea	40(a5),a1		; SECTORS
	moveq	#0,d7
.se:	clr.l	(a5,d7.w*4)
	lea	in_n_sector(pc),a0
	move.w	d7,d0
	moveq	#1,d1
	bsr	in_named
	bsr	in_load
	tst.l	d0
	bmi.s	.sn
	move.l	a1,d1
	sub.l	a5,d1
	move.l	d1,(a5,d7.w*4)
	move.l	in_fbuf,a0
	bra.s	.s2
.s1:	move.b	(a0)+,(a1)+
.s2:	subq.l	#1,d0
	bpl.s	.s1
	clr.b	(a1)+
	move.l	a1,d0
	btst	#0,d0
	beq.s	.sn
	clr.b	(a1)+
.sn:	addq.w	#1,d7
	cmp.w	#10,d7
	blo.s	.se
	move.l	a1,d0
	sub.l	a5,d0
	move.l	a5,a0
	moveq	#IP_SECTORS,d1
	bsr	in_piece
	moveq	#0,d0
.r:	movem.l	(sp)+,d1-d7/a0-a4
	rts

; SETS (the sets' offsets : longs) and SETDIR (a word, the count ; per set its file's name, 12 bytes, and its block, -1 : the file or none)
in_setspiece:
	movem.l	d1-d2/a0-a2,-(sp)
	move.l	in_sets,a0
	moveq	#0,d0
	move.w	in_nsets,d0
	lsl.l	#2,d0
	moveq	#IP_SETS,d1
	bsr	in_piece
	movem.l	(sp)+,d1-d2/a0-a2
	rts
in_setdir:
	movem.l	d1-d2/a0-a2,-(sp)
	move.l	a5,a1
	move.w	in_nsets,d2
	move.w	d2,(a1)+
	lea	in_known,a0
	bra.s	.e2
.e1:	moveq	#14-1,d1
.c:	move.b	(a0)+,(a1)+
	dbra	d1,.c
	addq.l	#IN_KNOWN-14,a0
.e2:	dbra	d2,.e1
	move.l	a1,d0
	sub.l	a5,d0
	move.l	a5,a0
	moveq	#IP_SETDIR,d1
	bsr	in_piece
	movem.l	(sp)+,d1-d2/a0-a2
	rts

; START (mstart68.start_piece) -> a5, d0.l its length : 14 longs (the parts' offsets), then the parts : MODULE.nnn's 7 blocks (records
; made for their places : in_mod), DIFFLEVL.000 block 0 (67h bytes at 4340), OBJECTS.VGA's blocks' lengths, it_nopilot, the cockpits
; (in_cpits), it_patch, FONTS.FNT block 2's height and widths, the flames' directory (in_flames). d0.l < 0 : an error.
IN_NPARTS	equ	14
in_start:
	movem.l	d1-d7/a0-a4,-(sp)
	lea	IN_NPARTS*4(a5),a1
	moveq	#0,d7			; (the part)
	lea	in_n_exe(pc),a0		; MODULE.nnn : nnn = C9AE
	move.l	#IN_EXE_DGROUP+$c9ae,d0
	moveq	#2,d1
	move.l	a1,-(sp)
	lea	in_c9ae,a1
	bsr	in_read
	move.l	(sp)+,a1
	moveq	#0,d0
	move.b	in_c9ae+1,d0
	lsl.w	#8,d0
	move.b	in_c9ae,d0
	tst.w	in_campaign		; (Special Operations 1 : MODULE.001, START1 ; 2 : MODULE.002)
	beq.s	.mw
	move.w	in_campaign,d0
.mw:	lea	in_n_module(pc),a0
	moveq	#3,d1
	bsr	in_named
	move.l	a0,a4
	lea	in_mod(pc),a3
.m:	bsr	.part
	move.l	a4,a0
	move.w	d7,d0
	subq.w	#1,d0
	bsr	in_get
	tst.l	d0
	bmi	.e
	moveq	#0,d1
	moveq	#0,d2
	move.w	(a3)+,d2		; size
	move.w	(a3)+,d1		; at
	move.l	in_blk,a0
	move.l	d0,d3
.mr:	cmp.l	d2,d3
	blo.s	.mn
	move.l	d2,d0
	bsr	in_place
	add.l	d2,a1
	add.l	d2,a0
	sub.l	d2,d3
	bra.s	.mr
.mn:	bsr	.even
	cmp.w	#7,d7
	blo.s	.m
	bsr	.part			; DIFFLEVL.000
	lea	in_n_diff(pc),a0
	moveq	#0,d0
	bsr	in_get
	tst.l	d0
	bmi	.e
	move.l	in_blk,a0
	moveq	#$67,d0
	move.l	#$4340,d1
	bsr	in_place
	lea	$67(a1),a1
	bsr	.even
	bsr	.part			; OBJECTS.VGA's lengths
	lea	in_n_objects(pc),a0
	bsr	in_load
	tst.l	d0
	bmi	.e
	bsr	in_count
	move.l	d0,d3
	moveq	#0,d4
.o:	cmp.l	d3,d4
	bhs.s	.on
	move.w	d4,d0
	move.l	a1,-(sp)
	move.l	in_blk,a1
	bsr	in_block
	move.l	(sp)+,a1
	move.l	d0,(a1)+
	addq.l	#1,d4
	bra.s	.o
.on:	bsr	.part			; no_pilot
	lea	it_nopilot,a0
	moveq	#62-1,d0
.np:	move.b	(a0)+,(a1)+
	dbra	d0,.np
	bsr	.part			; the cockpits
	bsr	in_cpits
	tst.l	d0
	bmi.s	.e
	bsr	.even
	bsr	.part			; flight_patch
	lea	it_patch,a0
.fp:	move.w	(a0)+,(a1)+
	cmp.l	#it_patch_end,a0
	blo.s	.fp
	bsr	.part			; the screens' font
	lea	in_n_fonts(pc),a0
	moveq	#2,d0
	bsr	in_get
	tst.l	d0
	bmi.s	.e
	move.l	in_blk,a0
	move.b	1(a0),(a1)+
	move.b	(a0),(a1)+
	addq.l	#4,a0
	move.w	#256-1,d0
.fw:	move.b	(a0)+,(a1)+
	dbra	d0,.fw
	bsr	.part			; the flames
	bsr	in_flames
	tst.l	d0
	bmi.s	.e
	bsr	.even
	move.l	a1,d0
	sub.l	a5,d0
	bra.s	.r
.e:	moveq	#-1,d0
.r:	movem.l	(sp)+,d1-d7/a0-a4
	rts
; part d7 starts at a1 (d7 + 1)
.part:	move.l	a1,d0
	sub.l	a5,d0
	move.l	d0,(a5,d7.w*4)
	addq.w	#1,d7
	rts
.even:	move.l	a1,d0
	btst	#0,d0
	beq.s	.ev
	clr.b	(a1)+
.ev:	rts

in_mod:	dc.w	$18,$c1ae,$3f2,$71dc,$200,$becc,$3c0,$75ce,$28,$bea2,$28,$c1c6,$de,$c0d0	; (mstart.MODULE : size, address)

; a1 = where -> mstart68.cockpits : per PCSHIP.Vnn (nn < IN_COCKPITS ; none : zeros) 20 longs : offsets (from the part) and lengths of
; block 0Dh made for 754, of blocks 0Fh to 12h made for 9024 ; the largest of blocks 4 to 7 ; the empty blocks (a bit each) ; per
; view its window (width, height, left, top : words) ; then the blocks. a1 after them ; d0.l < 0 : an error.
in_cpits:
	movem.l	d1-d7/a0/a2-a4,-(sp)
	move.l	a1,a3			; (the part's start, its head)
	move.w	#IN_COCKPITS*20-1,d0
.z:	clr.l	(a1)+
	dbra	d0,.z
	moveq	#0,d7			; nn
.c:	lea	in_n_pcship(pc),a0
	move.w	d7,d0
	moveq	#2,d1
	bsr	in_named
	move.l	a0,a4
	bsr	in_load
	tst.l	d0
	bmi	.cn
	bsr	in_count
	move.l	d0,d6			; (its blocks)
	move.l	d7,d0
	mulu.w	#80,d0
	lea	(a3,d0.l),a2		; (its head)
	moveq	#0,d5			; (the empty blocks)
	moveq	#0,d4			; k
.b:	cmp.l	d6,d4
	bhs	.bw
	move.w	d4,d0
	move.l	a1,-(sp)
	move.l	in_blk,a1
	bsr	in_block
	move.l	(sp)+,a1
	tst.l	d0
	bne.s	.b1
	cmp.w	#32,d4
	bhs.s	.b1
	bset	d4,d5
.b1:	cmp.w	#4,d4			; (blocks 4 to 7 : the largest ; their windows)
	blo.s	.b2
	cmp.w	#7,d4
	bhi.s	.b2
	cmp.l	40(a2),d0
	bls.s	.b3
	move.l	d0,40(a2)
.b3:	move.l	in_blk,a0
	moveq	#0,d1
	move.b	3(a0),d1
	lsl.w	#8,d1
	move.b	2(a0),d1
	add.l	d1,a0
	move.w	d4,d1
	subq.w	#4,d1
	lsl.w	#3,d1
	move.b	1(a0),48(a2,d1.w)
	move.b	(a0),49(a2,d1.w)
	move.b	3(a0),50(a2,d1.w)
	move.b	2(a0),51(a2,d1.w)
	move.b	5(a0),52(a2,d1.w)
	move.b	4(a0),53(a2,d1.w)
	move.b	7(a0),54(a2,d1.w)
	move.b	6(a0),55(a2,d1.w)
.b2:	tst.l	d0			; blocks 0Dh, 0Fh to 12h
	beq.s	.bn
	moveq	#-1,d2
	cmp.w	#$d,d4
	bne.s	.b4
	moveq	#0,d2
	move.l	#$754,d1
	bra.s	.b5
.b4:	cmp.w	#$f,d4
	blo.s	.bn
	cmp.w	#$12,d4
	bhi.s	.bn
	move.w	d4,d2
	sub.w	#$e,d2
	move.l	#$9024,d1
.b5:	move.l	a1,d3
	sub.l	a3,d3
	move.l	d3,(a2,d2.w*8)
	move.l	d0,4(a2,d2.w*8)
	move.l	in_blk,a0
	bsr	in_place
	add.l	d0,a1
	move.l	a1,d3
	btst	#0,d3
	beq.s	.bn
	clr.b	(a1)+
.bn:	addq.l	#1,d4
	bra	.b
.bw:	move.l	d5,44(a2)
.cn:	addq.w	#1,d7
	cmp.w	#IN_COCKPITS,d7
	blo	.c
	moveq	#0,d0
	movem.l	(sp)+,d1-d7/a0/a2-a4
	rts

; a1 = where -> mstart68.flame_dir : a word, the count ; per table its fake pointer (F0, tag, nn, block) and offset (from the part) ; the
; tables (words) : SHIP.Vnn's block 2 (5 blocks) or 40, MISSILE.Vnn's block 2, if not empty. a1 after it ; d0.l < 0 : an error.
in_flames:
	movem.l	d1-d7/a0/a2-a4,-(sp)
	move.l	a5,a3			; (the tables, for now : a5 + $c0000)
	add.l	#$c0000,a3
	move.l	a3,a4
	move.l	in_tmp,a2		; (fake pointer, offset in the tables)
	moveq	#0,d6			; (their count)
	moveq	#1,d5			; tag
.t:	moveq	#0,d7			; nn
.n:	lea	in_n_ship(pc),a0
	cmp.w	#1,d5
	beq.s	.n1
	lea	in_n_missile(pc),a0
.n1:	move.w	d7,d0
	moveq	#2,d1
	bsr	in_named
	bsr	in_head			; (its table only)
	tst.l	d0
	bmi.s	.nn
	move.l	d0,d3
	moveq	#2,d4
	cmp.w	#7,d5
	beq.s	.k
	cmp.l	#5,d3
	beq.s	.k
	moveq	#40,d4
.k:	cmp.l	d3,d4
	bhs.s	.nn
	move.w	d4,d0
	bsr	in_get			; (that block only)
	tst.l	d0
	ble.s	.nn
	lsr.l	#1,d0			; (its words)
	moveq	#0,d1			; F0, tag, nn, block
	move.w	d5,d1
	lsl.l	#8,d1
	or.b	d7,d1
	lsl.l	#8,d1
	or.b	d4,d1
	or.l	#$f0000000,d1
	move.l	d1,(a2)+
	move.l	a3,d1
	sub.l	a4,d1
	move.l	d1,(a2)+
	addq.l	#1,d6
	move.l	in_blk,a0
	bra.s	.w2
.w1:	move.b	1(a0),(a3)+
	move.b	(a0),(a3)+
	addq.l	#2,a0
.w2:	subq.l	#1,d0
	bpl.s	.w1
.nn:	addq.w	#1,d7
	cmp.w	#100,d7
	blo	.n
	addq.w	#6,d5
	cmp.w	#7,d5
	beq	.t
	move.l	a1,a0			; the directory
	move.w	d6,(a1)+
	move.l	d6,d2
	lsl.l	#3,d2
	addq.l	#2,d2			; (the tables' start)
	move.l	in_tmp,a2
	move.l	d6,d0
	bra.s	.d2
.d1:	move.l	(a2)+,(a1)+
	move.l	(a2)+,d1
	add.l	d2,d1
	move.l	d1,(a1)+
.d2:	subq.l	#1,d0
	bpl.s	.d1
	move.l	a3,d0			; the tables
	sub.l	a4,d0
	bra.s	.c2
.c1:	move.b	(a4)+,(a1)+
.c2:	subq.l	#1,d0
	bpl.s	.c1
	moveq	#0,d0
	movem.l	(sp)+,d1-d7/a0/a2-a4
	rts

; ---- the cockpits : DATA\CPITnn.DAT (make_fly.cockpit_data), made as if read right after FLIGHT.DAT, and COCKPITS's entries ----------

IN_CANVAS	equ	64000		; (320 x 200)

; a0 = a block of images, d0.w = an image's number -> in_dimg : its pixels, in_dmsk : 1 where one (images.image : -1 elsewhere), in_dw,
; in_dh, in_dga, in_dha (width, height, left and top of the hot spot). Keeps the registers.
in_decode:
	movem.l	d0-d7/a0-a6,-(sp)
	lea	4(a0,d0.w*4),a2
	exg	a0,a2
	bsr	in_le
	exg	a0,a2
	add.l	d2,a0
	bsr	in_lew
	move.w	d0,d4			; dr
	addq.l	#2,a0
	bsr	in_lew
	move.w	d0,d5			; ga
	addq.l	#2,a0
	bsr	in_lew
	move.w	d0,d6			; ha
	addq.l	#2,a0
	bsr	in_lew			; ba
	addq.l	#2,a0
	add.w	d6,d0
	addq.w	#1,d0
	move.w	d0,in_dh
	add.w	d5,d4
	addq.w	#1,d4
	move.w	d4,in_dw
	move.w	d5,in_dga
	move.w	d6,in_dha
	move.l	in_dimg,a2
	move.l	in_dmsk,a4
	move.l	a4,a6
	move.w	d4,d3
	mulu.w	in_dh,d3
	bra.s	.c2
.c1:	clr.b	(a6)+
.c2:	subq.l	#1,d3
	bpl.s	.c1
.ln:	bsr	in_lew
	tst.w	d0
	beq.s	.r
	move.w	d0,d1
	lsr.w	#1,d1
	move.l	d0,-(sp)
	addq.l	#2,a0
	bsr	in_lew
	move.w	d0,d2
	add.w	d5,d2
	ext.l	d2
	addq.l	#2,a0
	bsr	in_lew
	add.w	d6,d0
	muls.w	d4,d0
	add.l	d0,d2
	addq.l	#2,a0
	move.l	(sp)+,d0
	lea	(a2,d2.l),a1
	bsr	in_line
	lea	(a4,d2.l),a6
	move.w	d1,d2
	bra.s	.m2
.m1:	st	(a6)+
.m2:	dbra	d2,.m1
	bra.s	.ln
.r:	movem.l	(sp)+,d0-d7/a0-a6
	rts

; a1 = where, d0.b = a colour -> its 16-bit colour (in_pal) there, a1 after it
in_rgb:
	move.l	d0,-(sp)
	and.w	#$ff,d0
	move.w	(in_pal,d0.w*2),(a1)+
	move.l	(sp)+,d0
	rts

; the canvas (in_dimg, in_dmsk : 320 x 200), d6.w = the windows' height -> make_fly.tiles : the tiles of 16 x 8 pieces, then their table
; (opaque, mixed : IN_TLROWS longs each ; where : IN_TLROWS x 20 longs) ; d0.l = the table's offset
in_tiles:
	movem.l	d1-d7/a0-a4,-(sp)
	lea	in_tiletab,a0
	move.w	#IN_TLROWS*22-1,d0
.z:	clr.l	(a0)+
	dbra	d0,.z
	moveq	#0,d7			; r
.r:	move.w	d7,d0
	lsl.w	#3,d0
	cmp.w	d6,d0
	bhs	.done
	move.w	d6,d5			; (the tile's lines : min(8, height - 8r))
	sub.w	d0,d5
	cmp.w	#8,d5
	bls.s	.r1
	moveq	#8,d5
.r1:	moveq	#0,d4			; c
.c:	move.w	d7,d0			; (the tile's first pixel : a2 ; its mask's : a3)
	mulu.w	#320*8,d0
	moveq	#0,d1
	move.w	d4,d1
	lsl.w	#4,d1
	add.l	d1,d0
	move.l	in_dimg,a2
	add.l	d0,a2
	move.l	in_dmsk,a3
	add.l	d0,a3
	moveq	#0,d2			; (its opaque pixels)
	move.w	d5,d1
	subq.w	#1,d1
	move.l	a3,a0
.cy:	moveq	#16-1,d0
.cx:	tst.b	(a0,d0.w)
	beq.s	.cn
	addq.w	#1,d2
.cn:	dbra	d0,.cx
	lea	320(a0),a0
	dbra	d1,.cy
	tst.w	d2
	beq	.next
	move.l	#$80000000,d3
	lsr.l	d4,d3
	move.l	a5,a1
	cmp.w	#128,d2
	bne.s	.mixed
	or.l	d3,in_tiletab(d7.w*4)	; opaque : its 128 colours
	moveq	#8-1,d1
	move.l	a2,a0
.oy:	moveq	#0,d2
.ox:	move.b	(a0,d2.w),d0
	bsr	in_rgb
	addq.w	#1,d2
	cmp.w	#16,d2
	blo.s	.ox
	lea	320(a0),a0
	dbra	d1,.oy
	move.l	a5,a0
	move.l	#256,d0
	moveq	#-1,d1
	bsr	in_piece
	addq.l	#1,d0
	bra	.where
.mixed:	or.l	d3,in_tiletab+4*IN_TLROWS(d7.w*4)	; mixed : words count - 1 ; per run 640 y + 2 x, n, its colours
	addq.l	#2,a1
	moveq	#-1,d3			; (count - 1)
	moveq	#0,d1			; y
.my:	moveq	#0,d2			; x
.mx:	move.w	d1,d0
	mulu.w	#320,d0
	add.w	d2,d0
	tst.b	(a3,d0.w)
	beq.s	.mn
	move.w	d2,a4			; (a run from x)
.ml:	addq.w	#1,d2
	cmp.w	#16,d2
	bhs.s	.me
	move.w	d1,d0
	mulu.w	#320,d0
	add.w	d2,d0
	tst.b	(a3,d0.w)
	bne.s	.ml
.me:	addq.w	#1,d3
	move.w	d1,d0
	mulu.w	#640,d0
	add.w	a4,d0
	add.w	a4,d0
	move.w	d0,(a1)+
	move.w	d2,d0
	sub.w	a4,d0
	move.w	d0,(a1)+
	move.l	d2,-(sp)
	move.w	a4,d2
.mc:	move.w	d1,d0
	mulu.w	#320,d0
	add.w	d2,d0
	move.b	(a2,d0.w),d0
	bsr	in_rgb
	addq.w	#1,d2
	cmp.w	2(sp),d2
	blo.s	.mc
	move.l	(sp)+,d2
	bra.s	.mx2
.mn:	addq.w	#1,d2
.mx2:	cmp.w	#16,d2
	blo.s	.mx
	addq.w	#1,d1
	cmp.w	d5,d1
	blo.s	.my
	move.w	d3,(a5)
	move.l	a1,d0
	sub.l	a5,d0
	move.l	a5,a0
	moveq	#-1,d1
	bsr	in_piece
.where:	move.w	d7,d1
	mulu.w	#20,d1
	add.w	d4,d1
	move.l	d0,in_tiletab+8*IN_TLROWS(d1.w*4)
.next:	addq.w	#1,d4
	cmp.w	#20,d4
	blo	.c
	addq.w	#1,d7
	cmp.w	#IN_TLROWS,d7
	blo	.r
.done:	lea	in_tiletab,a0
	move.l	#IN_TLROWS*22*4,d0
	moveq	#-1,d1
	bsr	in_piece
	movem.l	(sp)+,d1-d7/a0-a4
	rts

; the canvas's mask, d6.w = the height -> make_fly.windows_runs : (skipped, length) words for the transparent runs of its first d6
; lines (pieces of 4000h at most), 0, 0 -> a piece, d0.l its offset
in_wruns:
	movem.l	d1-d7/a0-a2,-(sp)
	move.l	in_dmsk,a0
	move.w	d6,d7
	mulu.w	#320,d7			; (the pixels)
	move.l	a5,a1
	moveq	#0,d1			; i
	moveq	#0,d3			; at
.s:	cmp.l	d7,d1
	bhs.s	.e
	tst.b	(a0,d1.l)
	beq.s	.run
	addq.l	#1,d1
	bra.s	.s
.run:	move.l	d1,d2			; a
.rl:	addq.l	#1,d1
	cmp.l	d7,d1
	bhs.s	.rp
	tst.b	(a0,d1.l)
	beq.s	.rl
.rp:	move.l	d1,d4
	sub.l	d2,d4			; n
.rk:	move.l	d4,d5
	cmp.l	#$4000,d5
	bls.s	.rk1
	move.l	#$4000,d5
.rk1:	move.l	d2,d0
	sub.l	d3,d0
	move.w	d0,(a1)+
	move.w	d5,(a1)+
	add.l	d5,d2
	sub.l	d5,d4
	move.l	d2,d3
	tst.l	d4
	bne.s	.rk
	bra.s	.s
.e:	clr.l	(a1)+
	move.l	a1,d0
	sub.l	a5,d0
	move.l	a5,a0
	moveq	#-1,d1
	bsr	in_piece
	movem.l	(sp)+,d1-d7/a0-a2
	rts

; in_views's entry at a1 for a window (d1 w, d2 h, d3 x, d4 y), d6 its height, d0 whole's offset : the words of a view (y + h, x + w/2,
; y + h/2, y), whole, tiles, runs (longs), the original's (w, h, w/2, h/2, x, y). a1 after it.
in_view:
	movem.l	d0-d5,-(sp)
	move.w	d6,(a1)+
	move.w	d1,d5
	lsr.w	#1,d5
	add.w	d3,d5
	move.w	d5,(a1)+
	move.w	d2,d5
	lsr.w	#1,d5
	add.w	d4,d5
	move.w	d5,(a1)+
	move.w	d4,(a1)+
	move.l	d0,(a1)+
	bsr	in_tiles
	move.l	d0,(a1)+
	bsr	in_wruns
	move.l	d0,(a1)+
	movem.l	(sp),d0-d5
	move.w	d1,(a1)+
	move.w	d2,(a1)+
	move.w	d1,d5
	lsr.w	#1,d5
	move.w	d5,(a1)+
	move.w	d2,d5
	lsr.w	#1,d5
	move.w	d5,(a1)+
	move.w	d3,(a1)+
	move.w	d4,(a1)+
	movem.l	(sp)+,d0-d5
	rts

; d7.w = nn (PCSHIP.Vnn, a cockpit) -> DATA\CPITnn.DAT : the views (blocks 0 to 3 in their windows, blocks 4 to 7 ; the outside view ;
; the whole screen's),
; VIEWS, HITS (block 0's colours F9h to FEh : runs), the pilot burning (PILOTANM.VGA block 0's 8 pictures over block 3, PILOT) ; in_pos
; starts at in_base0 (FLIGHT.DAT's length) ; its COCKPITS entry in in_cptab. d0.l < 0 : an error, 0 : no such file.
in_cpit:
	movem.l	d1-d7/a0-a4,-(sp)
	lea	in_n_pcship(pc),a0
	move.w	d7,d0
	moveq	#2,d1
	bsr	in_named
	lea	in_cpname,a1
	moveq	#32/4-1,d0
.cp:	move.l	(a0)+,(a1)+
	dbra	d0,.cp
	lea	in_cpname,a0
	bsr	in_exists
	bmi	.none
	lea	in_cpwin,a2		; the windows (blocks 4 to 7)
	moveq	#4,d5
.w:	lea	in_cpname,a0
	move.w	d5,d0
	bsr	in_get
	tst.l	d0
	bmi	.e
	move.l	in_blk,a0
	moveq	#0,d1
	move.b	3(a0),d1
	lsl.w	#8,d1
	move.b	2(a0),d1
	add.l	d1,a0
	moveq	#4-1,d1
.ww:	bsr	in_lew
	move.w	d0,(a2)+
	addq.l	#2,a0
	dbra	d1,.ww
	addq.w	#1,d5
	cmp.w	#8,d5
	blo.s	.w
	lea	in_cpfile,a0		; the file : DATA\CPITnn.DAT
	move.l	#'DATA',(a0)
	move.l	#'\CPI',4(a0)
	move.w	d7,d0
	ext.l	d0
	divu.w	#10,d0
	add.b	#'0',d0
	move.b	#'T',8(a0)
	move.b	d0,9(a0)
	swap	d0
	add.b	#'0',d0
	move.b	d0,10(a0)
	move.l	#'.DAT',11(a0)
	clr.b	15(a0)
	bsr	in_create
	bmi	.e
	move.l	in_base0,in_pos
	lea	in_views,a4		; (VIEWS)
	moveq	#0,d5			; v
.v:	lea	in_cpname,a0
	move.w	d5,d0
	bsr	in_get
	tst.l	d0
	bmi	.ce
	move.l	in_blk,a0
	moveq	#0,d0
	bsr	in_decode
	move.l	a5,a1			; whole : its colours, 0 where none
	move.l	in_dimg,a2
	move.l	in_dmsk,a3
	move.w	#IN_CANVAS-1,d0
.wh:	move.b	(a2)+,d1
	tst.b	(a3)+
	bne.s	.wh1
	moveq	#0,d1
.wh1:	move.b	d1,(a1)+
	dbra	d0,.wh
	move.l	a5,a0
	move.l	#IN_CANVAS,d0
	moveq	#-1,d1
	bsr	in_piece
	lea	in_cpwin,a0
	lea	(a0,d5.w*8),a0
	movem.w	(a0),d1-d4		; (w, h, x, y)
	move.w	d4,d6
	add.w	d2,d6
	move.l	a4,a1
	bsr	in_view
	move.l	a1,a4
	addq.w	#1,d5
	cmp.w	#4,d5
	blo	.v
	move.l	in_dimg,a0		; the outside view : 320 x 128 at line 24 (OUTSIDE), black around
	move.l	in_dmsk,a1
	move.l	a5,a2
	moveq	#0,d1			; (line)
.ol:	moveq	#0,d2
	moveq	#1,d3
	cmp.w	#$18,d1
	blo.s	.o1
	cmp.w	#$18+$80,d1
	bhs.s	.o1
	moveq	#-1,d2
	moveq	#0,d3
.o1:	move.w	#320-1,d0
.o2:	clr.b	(a0)+
	move.b	d3,(a1)+
	move.b	d2,(a2)+
	dbra	d0,.o2
	addq.w	#1,d1
	cmp.w	#200,d1
	blo.s	.ol
	move.l	a5,a0
	move.l	#IN_CANVAS,d0
	moveq	#-1,d1
	bsr	in_piece
	move.w	#$140,d1
	move.w	#$80,d2
	moveq	#0,d3
	moveq	#$18,d4
	move.w	#$18+$80,d6
	move.l	a4,a1
	bsr	in_view
	move.l	a1,a4
	move.l	in_dmsk,a0		; the wing's view, 5 : the whole screen, no cockpit (its picture : the outside view's, d0, never read)
	move.w	#IN_CANVAS/4-1,d1
.wm:	clr.l	(a0)+
	dbra	d1,.wm
	move.w	#$140,d1
	move.w	#200,d2
	moveq	#0,d3
	moveq	#0,d4
	move.w	#200,d6
	move.l	a4,a1
	bsr	in_view
	lea	in_views,a0		; VIEWS
	move.l	#6*32,d0
	moveq	#-1,d1
	bsr	in_piece
	move.l	d0,in_cpat
	lea	in_cpname,a0		; HITS
	moveq	#0,d0
	bsr	in_get
	tst.l	d0
	bmi	.ce
	move.l	in_blk,a0
	moveq	#0,d0
	bsr	in_decode
	move.l	a5,a1
	move.b	#$f9,d5
.h:	move.l	a1,a3			; (the count)
	addq.l	#2,a1
	moveq	#0,d3
	move.l	in_dimg,a0
	move.l	in_dmsk,a2
	moveq	#0,d1
.h1:	cmp.l	#IN_CANVAS,d1
	bhs.s	.he
	bsr	.hit
	beq.s	.h3
	move.l	d1,d2
.h2:	addq.l	#1,d1
	cmp.l	#IN_CANVAS,d1
	bhs.s	.h4
	bsr	.hit
	bne.s	.h2
.h4:	move.w	d2,(a1)+
	move.l	d1,d0
	sub.l	d2,d0
	move.w	d0,(a1)+
	addq.w	#1,d3
	bra.s	.h1
.h3:	addq.l	#1,d1
	bra.s	.h1
.he:	move.w	d3,(a3)
	addq.b	#1,d5
	cmp.b	#$ff,d5
	bne.s	.h
	move.l	a1,d0
	sub.l	a5,d0
	move.l	a5,a0
	moveq	#-1,d1
	bsr	in_piece
	move.l	d0,in_cpat+4
	bsr	in_pilot
	tst.l	d0
	bmi	.ce
	move.l	d0,in_cpat+8
	move.w	d7,d0			; COCKPITS's entry : VIEWS, HITS, PILOT ; the sets of the gauges (block 10), outline (block 12),
	mulu.w	#IN_CPSIZE,d0		;  arcs (COCKPIT.VGA block 4), 4 : none ; the flags (3 : an outline and arcs)
	lea	in_cptab,a3
	add.l	d0,a3
	move.l	in_cpat,(a3)+
	move.l	in_cpat+4,(a3)+
	move.l	in_cpat+8,(a3)+
	lea	in_cpname,a0
	moveq	#10,d0
	bsr	in_set
	move.w	d0,(a3)+
	move.l	#$00040004,(a3)
	clr.w	4(a3)
	lea	in_cpname,a0
	moveq	#12,d0
	bsr	in_get
	move.l	in_blk,a0
	bsr	in_is_images
	beq.s	.c3
	lea	in_cpname,a0
	moveq	#12,d0
	bsr	in_set
	move.w	d0,(a3)
	lea	in_n_cockpit(pc),a0
	moveq	#4,d0
	bsr	in_set
	move.w	d0,2(a3)
	move.w	#3,4(a3)
.c3:	bsr	in_close
	bne.s	.e
	moveq	#1,d0
	bra.s	.r
.ce:	bsr	in_close
.e:	moveq	#-1,d0
	bra.s	.r
.none:	moveq	#0,d0
.r:	movem.l	(sp)+,d1-d7/a0-a4
	rts
; pixel d1 : Z clear if it is colour d5
.hit:	tst.b	(a2,d1.l)
	beq.s	.hn
	cmp.b	(a0,d1.l),d5
	bne.s	.hn
	moveq	#1,d0
	rts
.hn:	moveq	#0,d0
	rts

; make_fly.pilot_data : the base (block 3 of in_cpname, 248 where none) ; PILOTANM.VGA block 0's first 8 pictures, each over it (the 8th
; over colour 15) at 160, 199 from its hot spot : x, y, width, height of its box (words), the box ; the base ; then PILOT (the base's
; offset, the pictures') -> d0.l PILOT's offset, < 0 : an error
in_pilot:
	movem.l	d1-d7/a0-a4,-(sp)
	lea	in_cpname,a0
	moveq	#3,d0
	bsr	in_get
	tst.l	d0
	bmi	.e
	move.l	in_blk,a0
	moveq	#0,d0
	bsr	in_decode
	move.l	in_dimg,a0		; the base, kept at a5 + $80000
	move.l	in_dmsk,a1
	move.l	a5,a2
	add.l	#$80000,a2
	move.w	#IN_CANVAS-1,d0
.b:	move.b	(a0)+,d1
	tst.b	(a1)+
	bne.s	.b1
	move.b	#248,d1
.b1:	move.b	d1,(a2)+
	dbra	d0,.b
	lea	in_n_pilotanm(pc),a0
	moveq	#0,d0
	bsr	in_get
	tst.l	d0
	bmi	.e
	lea	in_cpat+12,a4		; (the pictures' offsets)
	moveq	#0,d7
.p:	move.l	in_blk,a0
	move.w	d7,d0
	bsr	in_decode
	move.w	#160,d1			; x0, y0
	sub.w	in_dga,d1
	move.w	#199,d2
	sub.w	in_dha,d2
	move.w	d1,d3			; x1, y1
	bpl.s	.p1
	moveq	#0,d3
.p1:	move.w	d2,d4
	bpl.s	.p2
	moveq	#0,d4
.p2:	move.w	d1,d5			; x2, y2
	add.w	in_dw,d5
	cmp.w	#320,d5
	ble.s	.p3
	move.w	#320,d5
.p3:	move.w	d2,d6
	add.w	in_dh,d6
	cmp.w	#200,d6
	ble.s	.p4
	move.w	#200,d6
.p4:	move.l	a5,a1
	move.w	d3,(a1)+
	move.w	d4,(a1)+
	move.w	d5,d0
	sub.w	d3,d0
	move.w	d0,(a1)+
	move.w	d6,d0
	sub.w	d4,d0
	move.w	d0,(a1)+
	movem.l	d1-d2,in_p0		; (x0, y0)
.py:	cmp.w	d6,d4
	bge.s	.pe
	move.w	d3,d1			; x
.px:	cmp.w	d5,d1
	bge.s	.pyn
	move.w	d4,d0			; the picture's pixel : (y - y0) w + x - x0
	sub.w	in_p0+6,d0
	mulu.w	in_dw,d0
	add.w	d1,d0
	sub.w	in_p0+2,d0
	and.l	#$ffff,d0
	move.l	in_dmsk,a0
	tst.b	(a0,d0.l)
	beq.s	.pb
	move.l	in_dimg,a0
	move.b	(a0,d0.l),(a1)+
	bra.s	.pn
.pb:	moveq	#15,d2
	cmp.w	#7,d7
	beq.s	.pw
	move.w	d4,d0
	mulu.w	#320,d0
	add.w	d1,d0
	and.l	#$ffff,d0
	move.l	a5,a0
	add.l	#$80000,a0
	move.b	(a0,d0.l),d2
.pw:	move.b	d2,(a1)+
.pn:	addq.w	#1,d1
	bra.s	.px
.pyn:	addq.w	#1,d4
	bra.s	.py
.pe:	move.l	a1,d0
	sub.l	a5,d0
	move.l	a5,a0
	moveq	#-1,d1
	bsr	in_piece
	move.l	d0,(a4)+
	addq.w	#1,d7
	cmp.w	#8,d7
	blo	.p
	move.l	a5,a0			; the base
	add.l	#$80000,a0
	move.l	#IN_CANVAS,d0
	moveq	#-1,d1
	bsr	in_piece
	move.l	d0,in_cpat+8		; (its offset first)
	lea	in_cpat+8,a0		; PILOT
	moveq	#9*4,d0
	moveq	#-1,d1
	bsr	in_piece
	bra.s	.r
.e:	moveq	#-1,d0
.r:	movem.l	(sp)+,d1-d7/a0-a4
	rts

; the cockpits (PCSHIP.Vnn, nn < IN_COCKPITS) : their files, then COCKPITS (in_cpat_flight : its offset) written into FLIGHT.DAT
; (handle in_flwh). d0.l < 0 : an error.
in_cpits_all:
	movem.l	d1-d7/a0-a4,-(sp)
	lea	in_cptab,a0
	move.w	#IN_CPSIZE*64/2-1,d0
.z:	clr.w	(a0)+
	dbra	d0,.z
	move.l	a5,d0			; (the canvas : a5 + $a0000, its mask + $b0000)
	add.l	#$a0000,d0
	move.l	d0,in_dimg
	add.l	#$10000,d0
	move.l	d0,in_dmsk
	moveq	#0,d7
.c:	bsr	in_cpit
	tst.l	d0
	bmi.s	.r
	addq.w	#1,d7
	cmp.w	#IN_COCKPITS,d7
	blo.s	.c
	moveq	#0,d0
.r:	movem.l	(sp)+,d1-d7/a0-a4
	rts

; ---- the scenes' memory : SCENE.IN, SCENE.INR, FLYSCENE.IN, FLYSCENE.INR (make_scene.py's, through scene_recipe.py's recipes) --------

IN_SCSIZE	equ	$a0400		; (a dump : 772 + A0000 bytes, rounded)
IN_RIMG		equ	$a2000		; (a5 + : WC2.EXE's image relocated)
IN_BASESEG	equ	$830		; (scene_recipe.BASE : the bench's segment of the image)

; ---- the copy's recognition (make_insttab.manifest) : before anything is made ------------------------------------------------------

IN_CHUNK	equ	$80000		; (a file read by pieces of 512 KB at a5)

; -> d0.l = 0 : the copy is the one we know ; else a0 = a message naming the file (missing, or another version).
; it_crc : each file the installer reads, its size and CRC32 (read whole : ~15 MB) ; it_sizes : the others, their size (Fsfirst).
in_check:
	movem.l	d1-d7/a1-a6,-(sp)
	lea	in_crc,a1		; the CRC32's table (polynomial $edb88320, reflected)
	moveq	#0,d1
.t:	move.l	d1,d0
	moveq	#8-1,d2
.tb:	lsr.l	#1,d0
	bcc.s	.tn
	eor.l	#$edb88320,d0
.tn:	dbra	d2,.tb
	move.l	d0,(a1)+
	addq.w	#1,d1
	cmp.w	#256,d1
	bne.s	.t
	lea	it_sizes,a4		; the sizes first (quick : a file missing is said at once)
.s:	move.l	(a4)+,d5
	bmi.s	.c
	move.l	a4,a3
	bsr	in_skipname
	move.l	a3,a0
	bsr	in_size
	bmi	.miss
	cmp.l	d5,d0
	bne	.bad
	bra.s	.s
.c:	lea	it_crc,a4		; then the CRC32 of those read
.f:	move.l	(a4)+,d5		; size
	bmi	.ok
	move.l	(a4)+,d6		; CRC32
	move.l	a4,a3
	bsr	in_skipname
	move.l	a3,a0
	bsr	in_size
	bmi	.miss
	cmp.l	d5,d0
	bne	.bad
	clr.w	-(sp)			; Fopen
	move.l	a3,-(sp)
	move.w	#$3d,-(sp)
	trap	#1
	addq.l	#8,sp
	tst.l	d0
	bmi.s	.miss
	move.w	d0,d4			; (the handle)
	moveq	#-1,d0			; (the CRC)
	lea	in_crc,a1
.p:	move.l	d0,-(sp)
	move.l	a5,-(sp)		; Fread(a piece)
	move.l	#IN_CHUNK,-(sp)
	move.w	d4,-(sp)
	move.w	#$3f,-(sp)
	trap	#1
	lea	12(sp),sp
	move.l	d0,d7
	move.l	(sp)+,d0
	tst.l	d7
	ble.s	.pe
	lea	in_crc,a1
	move.l	a5,a0
	moveq	#0,d2
	subq.l	#1,d7
	move.l	d7,d3
	swap	d3
.b:	move.b	(a0)+,d2		; (d7 : the low word, d3 : the high one, for dbra)
	eor.b	d0,d2
	lsr.l	#8,d0
	move.l	(a1,d2.w*4),d1
	eor.l	d1,d0
	dbra	d7,.b
	dbra	d3,.b
	bra.s	.p
.pe:	move.l	d0,d7
	move.w	d4,-(sp)		; Fclose
	move.w	#$3e,-(sp)
	trap	#1
	addq.l	#4,sp
	not.l	d7
	cmp.l	d6,d7
	beq	.f
.bad:	lea	in_t_bad(pc),a2
	bra.s	.m
.miss:	lea	in_t_miss(pc),a2
.m:	lea	in_msg,a1		; the name, then what is wrong
.n:	move.b	(a3)+,(a1)+
	bne.s	.n
	subq.l	#1,a1
.n2:	move.b	(a2)+,(a1)+
	bne.s	.n2
	lea	in_msg,a0
	moveq	#-1,d0
	bra.s	.r
.ok:	moveq	#0,d0
.r:	movem.l	(sp)+,d1-d7/a1-a6
	rts

; a4 = a name in a table -> a4 after its 0, even
in_skipname:
	tst.b	(a4)+
	bne.s	in_skipname
	move.l	a4,d0
	addq.l	#1,d0
	and.b	#$fe,d0
	move.l	d0,a4
	rts

; a0 = a file's name -> d0.l = its size (Fsfirst's DTA), N = 1 : not there
in_size:
	bsr	in_lookup		; (GAMEDAT\ : the table)
	cmp.l	#-2,d0
	beq.s	.disk
	tst.l	d0
	rts
.disk:	movem.l	d1-d2/a0-a2,-(sp)
	move.w	#0,-(sp)		; Fsfirst
	move.l	a0,-(sp)
	move.w	#$4e,-(sp)
	trap	#1
	addq.l	#8,sp
	tst.l	d0
	bmi.s	.r
	move.w	#$2f,-(sp)		; Fgetdta
	trap	#1
	addq.l	#2,sp
	move.l	d0,a0
	move.l	26(a0),d0		; (d_length)
	moveq	#0,d1			; (N = 0)
.r:	movem.l	(sp)+,d1-d2/a0-a2
	rts

in_t_miss:	dc.b	" : missing. The GOG copy's files are needed.",0
in_t_bad:	dc.b	" : not the GOG copy's (another version, or damaged).",0
	even

; -> DATA\TEXTS.DAT : CAMP's texts, WC2.EXE's range CT_AT, CT_LEN (make_cmtext.py). d0.l = 0 : made, else an error.
in_texts:
	movem.l	d1/a0-a1,-(sp)
	lea	in_n_exe(pc),a0
	move.l	#CT_AT,d0
	lea	in_n_texts(pc),a1
	bsr.s	in_texts_of
	movem.l	(sp)+,d1/a0-a1
	rts
; DATA\TEXTS1.DAT, DATA\TEXTS2.DAT : the same range of SO1.EXE, SO2.EXE (make_cmtext.ATS).
in_texts1:
	movem.l	d1/a0-a1,-(sp)
	lea	in_n_so1(pc),a0
	move.l	#CT_AT1,d0
	lea	in_n_texts1(pc),a1
	bsr.s	in_texts_of
	movem.l	(sp)+,d1/a0-a1
	rts
in_texts2:
	movem.l	d1/a0-a1,-(sp)
	lea	in_n_so2(pc),a0
	move.l	#CT_AT2,d0
	lea	in_n_texts2(pc),a1
	bsr.s	in_texts_of
	movem.l	(sp)+,d1/a0-a1
	rts
; a0 = the program, d0.l = where, a1 = the file made -> d0.l = 0 : written.
in_texts_of:
	movem.l	d1/a0-a2,-(sp)
	move.l	a1,a2
	move.l	#CT_LEN,d1
	move.l	a5,a1
	bsr	in_read
	cmp.l	#CT_LEN,d0
	bne.s	.e
	move.l	a2,a0
	move.l	a5,a1
	move.l	#CT_LEN,d0
	bsr	in_write
	bra.s	.r
.e:	moveq	#-1,d0
.r:	movem.l	(sp)+,d1/a0-a2
	rts

; -> WC2.EXE's image at a5 + IN_RIMG, its far pointers relocated for segment IN_BASESEG. d0.l < 0 : an error.
in_reloc:
	movem.l	d1-d7/a0-a4,-(sp)
	lea	in_n_exe(pc),a0		; the header
	moveq	#0,d0
	moveq	#$20,d1
	move.l	in_tmp,a1
	bsr	in_read
	cmp.l	#$20,d0
	bne	.e
	move.l	in_tmp,a2
	moveq	#0,d3			; (the image : from hdr x 16, (pages - 1) x 512 + last - hdr x 16 bytes)
	move.b	9(a2),d3
	lsl.w	#8,d3
	move.b	8(a2),d3
	lsl.l	#4,d3			; (hdr x 16)
	moveq	#0,d1
	move.b	5(a2),d1
	lsl.w	#8,d1
	move.b	4(a2),d1
	subq.l	#1,d1
	moveq	#9,d0
	lsl.l	d0,d1
	moveq	#0,d0
	move.b	3(a2),d0
	lsl.w	#8,d0
	move.b	2(a2),d0
	add.l	d0,d1
	sub.l	d3,d1			; (its length)
	moveq	#0,d6
	move.b	7(a2),d6		; nrel
	lsl.w	#8,d6
	move.b	6(a2),d6
	moveq	#0,d7
	move.b	$19(a2),d7		; (its table)
	lsl.w	#8,d7
	move.b	$18(a2),d7
	move.l	d1,d4
	lea	in_n_exe(pc),a0
	move.l	d3,d0
	move.l	a5,a1
	add.l	#IN_RIMG,a1
	bsr	in_read
	cmp.l	d4,d0
	bne.s	.e
	lea	in_n_exe(pc),a0		; the table
	move.l	d7,d0
	move.l	d6,d1
	lsl.l	#2,d1
	move.l	in_tmp,a1
	bsr	in_read
	move.l	in_tmp,a2
	move.l	a5,a3
	add.l	#IN_RIMG,a3
	bra.s	.r2
.r1:	moveq	#0,d0			; offset
	move.b	1(a2),d0
	lsl.w	#8,d0
	move.b	(a2),d0
	moveq	#0,d1			; segment
	move.b	3(a2),d1
	lsl.w	#8,d1
	move.b	2(a2),d1
	addq.l	#4,a2
	lsl.l	#4,d1
	add.l	d1,d0
	move.b	1(a3,d0.l),d1		; += IN_BASESEG (a little-endian word)
	lsl.w	#8,d1
	move.b	(a3,d0.l),d1
	add.w	#IN_BASESEG,d1
	move.b	d1,(a3,d0.l)
	lsr.w	#8,d1
	move.b	d1,1(a3,d0.l)
.r2:	dbra	d6,.r1
	moveq	#0,d0
	bra.s	.r
.e:	moveq	#-1,d0
.r:	movem.l	(sp)+,d1-d7/a0-a4
	rts

; in_scg = the first : -> four files of the scenes' memory made (sr_dumps : each its size, its pieces sorted by source, its literal bytes). d0.l < 0 : an error.
in_scenes:
	movem.l	d1-d7/a0-a6,-(sp)
	bsr	in_reloc
	tst.l	d0
	bmi	.e0
	move.l	#4*IN_SCSIZE,-(sp)	; the four together (each source read once : FAT)
	move.w	#$48,-(sp)		; Malloc
	trap	#1
	addq.l	#6,sp
	tst.l	d0
	beq	.e0
	move.l	d0,in_scbuf
	lea	sr_dumps,a4
	move.w	in_scg,d0
	lea	(a4,d0.w*8),a4		; each : its buffer zeroed, its pieces' pointer and count
	lea	in_scp,a2
	moveq	#0,d7
.d:	move.l	(a4),a3
	addq.l	#8,a4
	move.l	(a3)+,d6		; size
	move.l	d7,d0
	mulu.l	#IN_SCSIZE,d0
	add.l	in_scbuf,d0
	move.l	d0,a0
	move.l	d6,d0
	bsr	in_zero
	moveq	#0,d0
	move.w	(a3)+,d0
	move.l	a3,(a2)+		; (its next piece)
	move.l	d0,(a2)+		; (left)
	addq.w	#1,d7
	cmp.w	#4,d7
	blo.s	.d
	moveq	#0,d4			; the sources in turn
.s:	cmp.w	#SR_NSRC,d4
	bhs	.lit
	lea	in_scp,a2		; used by a dump ?
	moveq	#4-1,d7
.u:	tst.l	4(a2)
	beq.s	.u1
	move.l	(a2),a3
	cmp.w	12(a3),d4
	beq.s	.load
.u1:	addq.l	#8,a2
	dbra	d7,.u
	bra	.sn
.load:	move.w	d4,d0
	mulu.w	#26,d0
	lea	sr_srcs,a0
	add.l	d0,a0
	move.w	(a0)+,d0		; (its block ; a0 : its name)
	cmp.w	#-2,d0
	bne.s	.l1
	move.l	a5,a6
	add.l	#IN_RIMG,a6
	bra.s	.cp
.l1:	tst.w	d0
	bpl.s	.l2
	bsr	in_load
	tst.l	d0
	bmi	.e
	move.l	in_fbuf,a6
	bra.s	.cp
.l2:	bsr	in_get
	tst.l	d0
	bmi	.e
	move.l	in_blk,a6
.cp:	lea	in_scp,a2		; its pieces in each dump
	moveq	#0,d7
.cd:	move.l	(a2),a3
	move.l	4(a2),d5
	move.l	d7,d0
	mulu.l	#IN_SCSIZE,d0
	add.l	in_scbuf,d0
	move.l	d0,a1			; (the dump)
.cq:	tst.l	d5
	beq.s	.cn
	cmp.w	12(a3),d4
	bne.s	.cn
	move.l	(a3)+,d1		; at
	move.l	(a3)+,d2		; length
	move.l	(a3)+,d3		; offset
	addq.l	#2,a3
	subq.l	#1,d5
	lea	(a6,d3.l),a0
	lea	(a1,d1.l),a5		; (a5 : borrowed, given back below)
	bra.s	.c2
.c1:	move.b	(a0)+,(a5)+
.c2:	subq.l	#1,d2
	bpl.s	.c1
	bra.s	.cq
.cn:	move.l	a3,(a2)+
	move.l	d5,(a2)+
	addq.w	#1,d7
	cmp.w	#4,d7
	blo.s	.cd
	move.l	in_a5,a5
.sn:	addq.w	#1,d4
	bra	.s
.lit:	lea	in_scp,a2		; the literal bytes, then the files
	lea	sr_dumps,a4
	move.w	in_scg,d0
	lea	(a4,d0.w*8),a4
	moveq	#0,d7
.dl:	move.l	(a2),a3
	addq.l	#8,a2
	move.l	d7,d0
	mulu.l	#IN_SCSIZE,d0
	add.l	in_scbuf,d0
	move.l	d0,a6
.l:	move.l	(a3)+,d1
	bmi.s	.w
	lea	(a6,d1.l),a1
	move.w	(a3)+,d2
	bmi.s	.f
	subq.w	#1,d2
.lb:	move.b	(a3)+,(a1)+
	dbra	d2,.lb
	move.l	a3,d0
	addq.l	#1,d0
	and.b	#$fe,d0
	move.l	d0,a3
	bra.s	.l
.f:	neg.w	d2
	move.w	(a3)+,d0
	subq.w	#1,d2
.fb:	move.b	d0,(a1)+
	dbra	d2,.fb
	bra.s	.l
.w:	move.l	(a4)+,a0		; the file : its size, its name
	move.l	(a0),d0
	move.l	(a4)+,a0
	move.l	a6,a1
	bsr	in_write
	tst.l	d0
	bne.s	.e
	addq.w	#1,d7
	cmp.w	#4,d7
	blo.s	.dl
	moveq	#0,d6
	bra.s	.fr
.e:	moveq	#-1,d6
.fr:	move.l	in_scbuf,-(sp)		; Mfree
	move.w	#$49,-(sp)
	trap	#1
	addq.l	#6,sp
	move.l	d6,d0
	bra.s	.r
.e0:	moveq	#-1,d0
.r:	movem.l	(sp)+,d1-d7/a0-a6
	rts

; DATA\FLIGHT.DAT (make_flight.main) : the head, PAL16, TRIG, the fixed sets (FIXED_SETS : those of the cockpit empty), COCKPITS (zeros :
; written with the cockpits' files), the recipe's sets, FONT, VFONT, RADIO, the map, SETS, MISSION, SETDIR, BASE, START ; then the head.
; d0.l = 0 : written, else an error.
in_flight:
	movem.l	d1-d7/a0-a4,-(sp)
	clr.w	in_nsets
	lea	in_at,a0
	moveq	#IN_NPIECES-1,d0
.z:	clr.l	(a0)+
	dbra	d0,.z
	lea	in_n_flight(pc),a0
	bsr	in_create
	bmi	.e
	move.l	a5,a0			; the head (later)
	move.l	#IN_HEAD,d0
	moveq	#-1,d1
	bsr	in_zero
	bsr	in_piece
	bsr	in_pal16
	lea	in_pal,a0		; (kept : the cockpits' tiles)
	move.l	a5,a1
	moveq	#512/4-1,d1
.pl:	move.l	(a1)+,(a0)+
	dbra	d1,.pl
	moveq	#IP_PAL16,d1
	bsr	.pc
	bsr	in_trig
	moveq	#IP_TRIG,d1
	bsr	.pc
	lea	in_fixed(pc),a3		; the fixed sets
.fx:	move.l	(a3)+,d0
	beq.s	.fe
	bmi.s	.fv
	move.l	d0,a0
	move.w	(a3)+,d0
	bsr	in_set
	tst.l	d0
	bmi	.c
	bra.s	.fx
.fv:	addq.l	#2,a3			; (an empty set : a long 0, no file)
	move.w	in_nsets,d0
	move.l	in_sets,a0
	move.l	in_pos,(a0,d0.w*4)
	mulu.w	#IN_KNOWN,d0
	lea	in_known,a0
	add.l	d0,a0
	moveq	#12/4-1,d1
.fz:	clr.l	(a0)+
	dbra	d1,.fz
	move.w	#-1,(a0)+
	move.w	in_nsets,(a0)
	addq.w	#1,in_nsets
	move.l	a5,a0
	clr.l	(a0)
	moveq	#4,d0
	moveq	#-1,d1
	bsr	in_piece
	bra.s	.fx
.fe:	move.l	a5,a0			; COCKPITS
	move.l	#IN_CPSIZE*64,d0
	bsr	in_zero
	moveq	#IP_COCKPITS,d1
	bsr	in_piece
	move.w	in_nsets,in_rsv		; the recipe's sets : their numbers kept, made in the area at the end (IMAGES)
	move.w	#IN_NRECIPE-1,d1
	move.w	in_nsets,d0
	mulu.w	#IN_KNOWN,d0
	lea	in_known,a0
	add.l	d0,a0
.rz:	moveq	#IN_KNOWN-1,d0		; (no name : never found until made)
.rz1:	clr.b	(a0)+
	dbra	d0,.rz1
	addq.w	#1,in_nsets
	dbra	d1,.rz
	moveq	#2,d0			; FONT, VFONT
	bsr	in_font
	moveq	#IP_FONT,d1
	bsr	.pc
	moveq	#1,d0
	bsr	in_font
	moveq	#IP_VFONT,d1
	bsr	.pc
	bsr	in_radio
	tst.l	d0
	bmi	.c
	bsr	in_navmap
	tst.l	d0
	bmi	.c
	bsr	in_setspiece
	bsr	in_mission
	moveq	#IP_MISSION,d1
	bsr	.pc
	bsr	in_setdir
	bsr	in_base
	moveq	#IP_BASE,d1
	bsr	.pc
	bsr	in_start
	moveq	#IP_START,d1
	bsr	.pc
	move.w	#1,in_campaign		; Special Operations 1's : BASE1, START1
	bsr	in_base
	moveq	#IP_BASE1,d1
	bsr	.pc
	bsr	in_start
	moveq	#IP_START1,d1
	bsr	.pc
	move.w	#2,in_campaign		; Special Operations 2's : BASE2, START2
	bsr	in_base
	moveq	#IP_BASE2,d1
	bsr	.pc
	bsr	in_start
	moveq	#IP_START2,d1
	bsr	.pc
	clr.w	in_campaign
	lea	in_n_so2(pc),a0		; SO2VIEWS : SO2.EXE's own views (loop.so2_views)
	move.l	#IT_SO2VIEWS,d0
	moveq	#$3e,d1
	move.l	a5,a1
	bsr	in_read
	cmp.l	d1,d0
	bne	.c
	moveq	#IP_SO2VIEWS,d1
	bsr	.pc
	move.l	in_pos,in_base0		; the cockpits' files, made for the place after what FLIGHT reads whole
	move.l	in_pos,in_at+IP_IMAGES*4
	move.w	in_nsets,-(sp)		; the area : the recipe's sets (table first), then SETS and SETDIR written again
	move.w	in_rsv,in_nsets
	bsr	in_recipe
	move.w	(sp)+,d1
	tst.l	d0
	bmi	.c
	move.w	in_rsv,d0
	add.w	#IN_NRECIPE,d0
	cmp.w	in_nsets,d0
	bne	.c0
	move.w	d1,in_nsets
	move.l	in_at+IP_SETS*4,d0
	bsr	.seek
	bsr	in_setspiece
	move.l	in_at+IP_SETDIR*4,d0
	bsr	.seek
	bsr	in_setdir
	bsr	in_flush
	move.w	in_wh,in_flwh
	move.w	in_err,in_flerr
	bsr	in_cpits_all
	move.w	in_flwh,in_wh
	move.w	in_flerr,d1
	or.w	d1,in_err
	tst.l	d0
	bmi	.c
	bsr	in_flush
	clr.w	-(sp)			; COCKPITS
	move.w	in_wh,-(sp)
	move.l	in_at+IP_COCKPITS*4,-(sp)
	move.w	#$42,-(sp)		; Fseek
	trap	#1
	lea	10(sp),sp
	lea	in_cptab,a0
	move.l	#IN_CPSIZE*64,d0
	bsr	in_put
	bsr	in_flush
	clr.w	-(sp)			; the head
	move.w	in_wh,-(sp)
	clr.l	-(sp)
	move.w	#$42,-(sp)		; Fseek(0)
	trap	#1
	lea	10(sp),sp
	move.l	#'WC2F',(a5)
	move.w	#IN_VERSION,4(a5)
	clr.w	6(a5)
	lea	8(a5),a1
	lea	in_at,a0
	moveq	#IN_NPIECES-1,d0
.h:	move.l	(a0)+,(a1)+
	dbra	d0,.h
	move.l	a5,a0
	move.l	#IN_HEAD,d0
	bsr	in_put
.c:	move.l	d0,d7
	bsr	in_close
	tst.l	d7
	bmi.s	.e
	tst.l	d0
	bne.s	.e
	moveq	#0,d0
	bra.s	.r
.e:	moveq	#-1,d0
.r:	movem.l	(sp)+,d1-d7/a0-a4
	rts
.c0:	moveq	#-1,d0			; (the recipe's count not IN_NRECIPE)
	bra	.c
; d0.l = a place in the file : the buffer written, the file and in_pos there
.seek:	bsr	in_flush
	move.l	d0,in_pos
	clr.w	-(sp)
	move.w	in_wh,-(sp)
	move.l	d0,-(sp)
	move.w	#$42,-(sp)		; Fseek
	trap	#1
	lea	10(sp),sp
	rts
; a piece made at a5, d0.l its length (< 0 : an error, kept), d1.w its number
.pc:	tst.l	d0
	bmi.s	.pe
	move.l	a5,a0
	bra	in_piece
.pe:	addq.l	#4,sp			; (out of in_flight's call)
	bra.s	.c

; a0 = where, d0.l = a length -> zeros. Keeps the registers.
in_zero:
	movem.l	d0/a0,-(sp)
	bra.s	.c2
.c1:	clr.b	(a0)+
.c2:	subq.l	#1,d0
	bpl.s	.c1
	movem.l	(sp)+,d0/a0
	rts

in_fixed:	dc.l	in_n_planets0		; (make_flight.FIXED : scenery, gauges, cross, flame, outline, arcs, static, hand)
		dc.w	0
		dc.l	-1
		dc.w	0
		dc.l	in_n_cockpit
		dc.w	0
		dc.l	in_n_objects
		dc.w	0
		dc.l	-1
		dc.w	0
		dc.l	-1
		dc.w	0
		dc.l	in_n_vdu
		dc.w	$1c
		dc.l	in_n_pilotanm
		dc.w	3
		dc.l	0

in_n_flight:	dc.b	"DATA\FLIGHT.DAT",0
in_n_planets0:	dc.b	"GAMEDAT\PLANETS.V00",0
in_n_vdu:	dc.b	"GAMEDAT\VDU.V00",0
in_n_comms:	dc.b	"GAMEDAT\COMMUNIC.S",0,"GAMEDAT\COMMUNIC.T",0
in_n_you:	dc.b	"GAMEDAT\COMMUNIC.YOU",0
in_n_arrow:	dc.b	"GAMEDAT\ARROW.VGA",0
in_n_sector:	dc.b	"GAMEDAT\SECTOR.00",0
in_n_module:	dc.b	"GAMEDAT\MODULE.",0
in_n_diff:	dc.b	"GAMEDAT\DIFFLEVL.000",0
	even

in_n_brief:	dc.b	"GAMEDAT\BRIEF.PAL",0
in_n_stm:	dc.b	"GAMEDAT\SUPERTM.DRV",0
in_n_fonts:	dc.b	"GAMEDAT\FONTS.FNT",0
in_n_ship:	dc.b	"GAMEDAT\SHIP.V",0
in_n_intel:	dc.b	"GAMEDAT\INTEL.",0,"GAMEDAT\INTELSHP.",0,"GAMEDAT\ALTINT.",0
in_n_altsh:	dc.b	"GAMEDAT\ALTSHIPS.000",0
in_n_stars:	dc.b	"GAMEDAT\STARS.00",0
	even

	include	"insttab.i"
	include	"scenerec.i"

; The installation (CAMP.PRG, before any video change, TOS text) : nothing if DATA\MUSIC.DAT is there ; else each file made and
; written, its name on the console -> Z set : failed (its message shown, a key waited for).
; -> N clear : DATA\FLIGHT.DAT is there and of this version ("WC2F", IN_VERSION ; 4 : a player's big ship with its 37 views,
; 2026-12-27 : an older one is made again with the CPITs). Keeps the registers but d0.
in_flight_ok:
	movem.l	d1-d2/a0-a2,-(sp)
	subq.l	#8,sp
	clr.l	(sp)
	clr.w	-(sp)			; Fopen(name, 0)
	pea	in_n_flight(pc)
	move.w	#$3d,-(sp)
	trap	#1
	addq.l	#8,sp
	move.w	d0,d2
	bmi.s	.no
	pea	(sp)			; Fread(6)
	move.l	#6,-(sp)
	move.w	d2,-(sp)
	move.w	#$3f,-(sp)
	trap	#1
	lea	12(sp),sp
	move.w	d2,-(sp)		; Fclose
	move.w	#$3e,-(sp)
	trap	#1
	addq.l	#4,sp
	cmp.l	#'WC2F',(sp)
	bne.s	.no
	cmp.w	#IN_VERSION,4(sp)
	bne.s	.no
	moveq	#0,d0
	bra.s	.r
.no:	moveq	#-1,d0
.r:	addq.l	#8,sp
	movem.l	(sp)+,d1-d2/a0-a2
	tst.l	d0
	rts

in_install:
	movem.l	d1-d7/a0-a6,-(sp)
	lea	in_n_texts(pc),a0	; all there : nothing to do
	bsr	in_exists
	bmi.s	.go
	lea	in_n_music(pc),a0
	bsr	in_exists
	bmi.s	.go
	bsr	in_flight_ok		; (FLIGHT.DAT of another version : made again)
	bmi.s	.go
	lea	in_n_scenes(pc),a0
	bsr	in_exists
	bmi.s	.go
	lea	in_n_texts2(pc),a0
	bsr	in_exists
	bmi.s	.go
	lea	in_n_scenes2(pc),a0
	bsr	in_exists
	bpl	.ok
.go:	lea	in_t_first(pc),a0
	bsr	in_print
	pea	in_n_data(pc)		; Dcreate("DATA") (already there : an error, without effect)
	move.w	#$39,-(sp)
	trap	#1
	addq.l	#6,sp
	move.l	#IN_ALL,-(sp)		; Malloc : the output, the buffers
	move.w	#$48,-(sp)
	trap	#1
	addq.l	#6,sp
	lea	in_t_memory(pc),a0
	tst.l	d0
	beq	.fail
	move.l	d0,a0
	bsr	in_setup
	lea	in_t_check(pc),a0	; the copy recognised first
	bsr	in_print
	bsr	in_check
	tst.l	d0
	bne	.free
	lea	in_n_texts(pc),a0	; DATA\TEXTS.DAT
	bsr	in_exists
	bpl.s	.mu
	lea	in_n_texts(pc),a0
	bsr	in_print
	bsr	in_texts
	lea	in_t_copy(pc),a0
	tst.l	d0
	bne	.free
.mu:	lea	in_n_texts1(pc),a0	; DATA\TEXTS1.DAT, TEXTS2.DAT (Special Operations 1, 2)
	bsr	in_exists
	bpl.s	.t2
	lea	in_n_texts1(pc),a0
	bsr	in_print
	bsr	in_texts1
	lea	in_t_copy(pc),a0
	tst.l	d0
	bne	.free
.t2:	lea	in_n_texts2(pc),a0
	bsr	in_exists
	bpl.s	.mu0
	lea	in_n_texts2(pc),a0
	bsr	in_print
	bsr	in_texts2
	lea	in_t_copy(pc),a0
	tst.l	d0
	bne	.free
.mu0:	lea	in_n_music(pc),a0	; DATA\MUSIC.DAT
	bsr	in_exists
	bpl.s	.fl
	lea	in_n_music(pc),a0
	bsr	in_print
	bsr	in_music
	lea	in_t_copy(pc),a0
	tst.l	d0
	bmi	.free
	lea	in_n_music(pc),a0
	move.l	a5,a1
	bsr	in_write
	lea	in_t_write(pc),a0
	tst.l	d0
	bne.s	.free
.fl:	bsr	in_flight_ok		; DATA\FLIGHT.DAT, DATA\CPITnn.DAT (there, of this version : kept)
	bpl.s	.sc
	lea	in_t_flight(pc),a0
	bsr	in_print
	bsr	in_flight
	lea	in_t_flight_err(pc),a0
	tst.l	d0
	beq.s	.sc
	pea	in_n_flight(pc)		; (a FLIGHT.DAT not whole : removed, made again next time)
	move.w	#$41,-(sp)		; Fdelete
	trap	#1
	addq.l	#6,sp
	lea	in_t_flight_err(pc),a0
	bra.s	.free
.sc:	lea	in_n_scenes(pc),a0	; DATA\SCENE.IN(R), DATA\FLYSCENE.IN(R) (the last one written last)
	bsr	in_exists
	bpl.s	.sc2
	lea	in_t_scenes(pc),a0
	bsr	in_print
	clr.w	in_scg
	bsr	in_scenes
	lea	in_t_flight_err(pc),a0
	tst.l	d0
	bne.s	.free
.sc2:	lea	in_n_scenes2(pc),a0	; DATA\SCENE1.IN(R), DATA\SCENE2.IN(R) (Special Operations 1, 2 ; the last one last)
	bsr	in_exists
	bpl.s	.done
	lea	in_t_scenes2(pc),a0
	bsr	in_print
	move.w	#4,in_scg
	bsr	in_scenes
	lea	in_t_flight_err(pc),a0
	tst.l	d0
	bne.s	.free
.done:	sub.l	a0,a0
.free:	bsr	in_closeall
	move.l	a0,-(sp)		; Mfree
	move.l	a5,-(sp)
	move.w	#$49,-(sp)
	trap	#1
	addq.l	#6,sp
	move.l	(sp)+,a0
	move.l	a0,d0
	bne.s	.fail
	lea	in_t_done(pc),a0
	bsr	in_print
.ok:	moveq	#1,d0
	bra.s	.r
.fail:	bsr	in_print
	lea	in_t_key(pc),a0
	bsr	in_print
	move.w	#7,-(sp)		; Crawcin
	trap	#1
	addq.l	#2,sp
	moveq	#0,d0
.r:	movem.l	(sp)+,d1-d7/a0-a6
	rts

; a0 = a text : on the console, then a new line. Keeps the registers.
in_print:
	movem.l	d0-d2/a0-a2,-(sp)
	move.l	a0,-(sp)
	move.w	#9,-(sp)		; Cconws
	trap	#1
	addq.l	#6,sp
	pea	in_t_nl(pc)
	move.w	#9,-(sp)
	trap	#1
	addq.l	#6,sp
	movem.l	(sp)+,d0-d2/a0-a2
	rts

in_t_first:	dc.b	"Wing Commander II 030 : first start, your copy's files converted (WC2.EXE, GAMEDAT\) :",0
in_t_done:	dc.b	"Done.",0
in_t_check:	dc.b	"Your copy's files checked (WC2.EXE, SO1.EXE, SO2.EXE, GAMEDAT\ : the GOG version)",0
in_t_memory:	dc.b	"Not enough memory.",0
in_t_copy:	dc.b	"WC2.EXE or GAMEDAT\ missing, or not the GOG version.",0
in_t_write:	dc.b	"The file could not be written (disk full or protected ?).",0
in_t_key:	dc.b	"Press a key.",0
in_t_flight:	dc.b	"DATA\FLIGHT.DAT, DATA\CPITnn.DAT (the flights : a few minutes)",0
in_t_scenes:	dc.b	"DATA\SCENE.IN(R), DATA\FLYSCENE.IN(R) (the scenes)",0
in_n_scenes:	dc.b	"DATA\FLYSCENE.INR",0
in_t_scenes2:	dc.b	"DATA\SCENE1.IN(R), DATA\SCENE2.IN(R) (Special Operations)",0
in_n_scenes2:	dc.b	"DATA\SCENE2.INR",0
in_t_flight_err: dc.b	"WC2.EXE or GAMEDAT\ missing or not the GOG version, or the disk full.",0
in_t_nl:	dc.b	13,10,0
in_n_data:	dc.b	"DATA",0
in_n_exe:	dc.b	"WC2.EXE",0
in_n_so1:	dc.b	"SO1.EXE",0
in_n_so2:	dc.b	"SO2.EXE",0
in_n_texts:	dc.b	"DATA\TEXTS.DAT",0
in_n_texts1:	dc.b	"DATA\TEXTS1.DAT",0
in_n_texts2:	dc.b	"DATA\TEXTS2.DAT",0
in_n_a00:	dc.b	"GAMEDAT\MUSIC.A00",0
in_n_r00:	dc.b	"GAMEDAT\MUSIC.R00",0
in_n_strax:	dc.b	"GAMEDAT\STRAX.DRV",0
in_n_tim:	dc.b	"GAMEDAT\WING2.TIM",0
in_n_music:	dc.b	"DATA\MUSIC.DAT",0
	even

	section	bss
in_fsize:	ds.l	1
in_fbuf:	ds.l	1		; (a file read whole : IN_FBUF bytes)
in_wbuf:	ds.l	1		; (in_put's buffer : IN_WBUF bytes)
in_wn:		ds.l	1		; (the bytes in it)
in_lname:	ds.b	64		; (in_load : the file in in_fbuf, 0 : none)
in_dirok:	ds.b	1		; (in_dir : the table made)
		even
in_ndir:	ds.w	1
in_dirtab:	ds.b	IN_DIRMAX*18	; (name 14 bytes, size)
in_dta:		ds.b	44
in_oh:		ds.w	IN_NOPEN	; (in_open : handle + 1, 0 : free)
in_oage:	ds.l	IN_NOPEN
in_otick:	ds.l	1
in_oname:	ds.b	IN_NOPEN*64
in_drv:		ds.l	1		; (STRAX.DRV block 0, then 1 : $4000)
in_tim:		ds.l	1		; (WING2.TIM block 0 : $10000)
in_seg:		ds.l	1		; (a data segment : $10000)
in_blk:		ds.l	1		; (a block : $10000)
in_tmp:		ds.l	1		; (in_place's : $10000)
in_name:	ds.b	32
in_sets:	ds.l	1		; (the sets' offsets in FLIGHT.DAT : IN_SETMAX longs)
in_nsets:	ds.w	1
in_rsv:		ds.w	1
in_pos:		ds.l	1		; (the stream : its position)
in_wh:		ds.w	1		; (its handle)
in_err:		ds.w	1		; (a write failed)
in_known:	ds.b	IN_SETMAX*IN_KNOWN
in_setname:	ds.b	12
in_at:		ds.l	IN_NPIECES	; (FLIGHT.DAT's head : the pieces' offsets)
in_used:	ds.b	256		; (in_picture : the colours used)
in_nfaces:	ds.l	1
in_c9ae:	ds.w	1
in_campaign:	ds.w	1		; (1 : in_base, in_start make Special Operations 1's BASE1, START1 ; 2 : SO2's)
in_so:		ds.l	1		; (in_base_so : it_so1 or it_so2)
in_pal:		ds.w	256		; (PAL16)
in_dimg:	ds.l	1		; (in_decode's canvas)
in_dmsk:	ds.l	1
in_dw:		ds.w	1
in_dh:		ds.w	1
in_dga:		ds.w	1
in_dha:		ds.w	1
in_tiletab:	ds.l	IN_TLROWS*22
in_cpwin:	ds.w	16
in_views:	ds.b	6*32
in_cpat:	ds.l	12
in_cpname:	ds.b	32
in_cpfile:	ds.b	16
in_base0:	ds.l	1
in_flwh:	ds.w	1
in_flerr:	ds.w	1
in_p0:		ds.l	2
in_cptab:	ds.b	IN_CPSIZE*64
in_scg:		ds.w	1		; (in_scenes : the first of its four dumps in sr_dumps)
in_scbuf:	ds.l	1		; (in_scenes : the four dumps, IN_SCSIZE each)
in_scp:		ds.l	8		; (each : its next piece, the pieces left)
in_a5:		ds.l	1		; (in_setup's a5)
in_crc:		ds.l	256		; (in_check : the CRC32's table)
in_msg:		ds.b	128		; (in_check : its message)		; (in_scenes : the source loaded)
in_patch:	ds.b	8
	section	text
