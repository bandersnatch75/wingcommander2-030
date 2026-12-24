; gamedat.i - the player's files of GAMEDAT (the container of docs/analysis.md : +0 the file's size, then a long per block : offset on 24
; bits, its kind in the high byte : low 6 bits 0 or high 2 bits set : raw (FFh : empty), else LZW ; little-endian) : gd_lzw (the LZW
; blocks : lzw.py ; the scenes' sceneheap.i and FLIGHT), gd_speech (FLIGHT in the campaign : the speech of the pilots here, read from
; COMMUNIC.Snn into the radio's tables : make_fly.radio_data, make_flight.py).
	section	text

; a0 = the LZW block (long : the decompressed size, then codes of 9 to 12 bits, least significant bit first ;
; $100 : the dictionary reset, $101 : end), a1 = destination, a2 = end of the data -> d0.l = length written
; (lzw.py ; the dictionary : prefix, last byte, length of each code)
gd_lzw:
	movem.l	d1-d7/a0-a6,-(sp)
	move.l	a1,a6			; (start of the output)
	move.l	(a0),d0			; (little-endian)
	ror.w	#8,d0
	swap	d0
	ror.w	#8,d0
	lea	(a1,d0.l),a5		; end of the output (the size announced)
	move.l	a2,d0
	sub.l	a0,d0
	lsl.l	#3,d0
	move.l	d0,a2			; (bits available)
	moveq	#32,d3			; position, in bits
	moveq	#9,d4			; span
	move.w	#$102,d5		; next code
	moveq	#-1,d6			; previous code (-1 : none)
	lea	gd_lzw_pre,a3
	lea	gd_lzw_len,a4
.l:	cmp.l	a5,a1
	bcc	.f
	move.l	d3,d0
	add.l	d4,d0
	cmp.l	a2,d0
	bhi	.f
	move.l	d3,d0			; code : 3 bytes from the byte of the position, shifted
	lsr.l	#3,d0
	moveq	#0,d1
	move.b	2(a0,d0.l),d1
	swap	d1
	move.b	1(a0,d0.l),d2
	lsl.w	#8,d2
	move.b	(a0,d0.l),d2
	move.w	d2,d1
	move.l	d3,d0
	and.w	#7,d0
	lsr.l	d0,d1
	moveq	#1,d0
	lsl.l	d4,d0
	subq.l	#1,d0
	and.l	d0,d1			; code
	add.l	d4,d3
	cmp.w	#$100,d1
	bne.s	.e
	moveq	#9,d4			; reset
	move.w	#$102,d5
	moveq	#-1,d6
	bra.s	.l
.e:	cmp.w	#$101,d1
	beq	.f
	cmp.w	d5,d1			; code known ?
	bcs.s	.k
	bne	.f			; (unknown : stop)
	tst.w	d6
	bmi	.f
	move.w	d6,d0			; the next one : previous + its first byte
	bsr	.str
	move.b	d2,(a1)+
	bra.s	.add
.k:	move.w	d1,d0
	bsr	.str
.add:	tst.w	d6			; new entry : previous + first byte of this one
	bmi.s	.nx
	cmp.w	#4096,d5
	bcc.s	.inc
	moveq	#0,d0
	move.w	d5,d0
	add.l	d0,d0
	move.w	d6,(a3,d0.l)		; prefix
	move.b	d2,8192(a4,d5.w)	; last byte (the first one of this string ; gd_lzw_last)
	moveq	#1,d7			; (a byte : 1)
	cmp.w	#$100,d6
	bcs.s	.a1
	moveq	#0,d7
	move.w	d6,d7
	add.l	d7,d7
	move.w	(a4,d7.l),d7
.a1:	addq.w	#1,d7
	move.w	d7,(a4,d0.l)		; length
.inc:	addq.w	#1,d5
	moveq	#1,d0
	lsl.w	d4,d0
	cmp.w	d0,d5
	bcs.s	.nx
	cmp.w	#12,d4
	bcc.s	.nx
	addq.w	#1,d4
.nx:	move.w	d1,d6
	bra	.l
.f:	move.l	a1,d0
	sub.l	a6,d0
	movem.l	(sp)+,d1-d7/a0-a6
	rts
; d0.w = code : its string written at a1 (a1 advanced) -> d2.b = its first byte ; a1 also in gd_lzw_out
.str:	movem.l	d0-d1/d7/a0,-(sp)
	moveq	#1,d7			; length
	cmp.w	#$100,d0
	bcs.s	.s1
	moveq	#0,d1
	move.w	d0,d1
	add.l	d1,d1
	move.w	(a4,d1.l),d7
.s1:	lea	(a1,d7.l),a0		; written from the end
	move.l	a0,gd_lzw_out
.s2:	cmp.w	#$100,d0
	bcs.s	.s3
	move.b	8192(a4,d0.w),-(a0)	; (gd_lzw_last)
	moveq	#0,d1
	move.w	d0,d1
	add.l	d1,d1
	move.w	(a3,d1.l),d0
	bra.s	.s2
.s3:	move.b	d0,-(a0)
	move.b	d0,d2
	move.l	gd_lzw_out,a1
	movem.l	(sp)+,d0-d1/d7/a0
	rts



	ifd	CAMP_CHILD
; GDL dn : the long at (a0) (little-endian) -> dn
GDL	macro
	move.l	(a0),\1
	ror.w	#8,\1
	swap	\1
	ror.w	#8,\1
	endm

; The speech of the pilots here (make_fly.speakers : the ships' 6E8C, the pilots' records' 7609 + 60 k) : their COMMUNIC.Snn read into one
; block of memory (raw blocks where they are in the file, LZW ones unpacked after the files), the offsets of the radio's speech tables
; (from rd_base) written ; none : 0, their texts on the message line. a5 = the state. Two passes : the room needed, then the reading.
gd_speech:
	movem.l	d0-d7/a0-a4,-(sp)
	lea	gd_here,a0			; the pilots here
	moveq	#RD_NPILOTS/4-1,d0
.z:	clr.l	(a0)+
	dbra	d0,.z
	lea	gd_here,a0
	moveq	#10-1,d1
	lea	$6e8c(a5),a1
.h1:	move.b	(a1)+,d0
	bsr	.mark
	dbra	d1,.h1
	moveq	#16-1,d1
	lea	$7609(a5),a1
.h2:	move.b	(a1),d0
	bsr	.mark
	lea	60(a1),a1
	dbra	d1,.h2
	ifd	SPEECH_ALL			; (tests : every pilot here, the LZW blocks too : scripts/speech_test.sh)
	lea	gd_here,a0
	moveq	#RD_NPILOTS-1,d0
.al:	st	(a0)+
	dbra	d0,.al
	endc
	moveq	#0,d7				; pass 0 : the room ; 1 : the reading
.pass:	moveq	#0,d6				; (the room so far)
	moveq	#0,d5				; pilot
.p:	lea	gd_here,a0
	tst.b	(a0,d5.w)
	beq	.np
	move.l	rd_table,a3
	move.w	d5,d0
	lsl.w	#4,d0
	add.w	d0,a3				; its record : +0 its blocks (-1 : no file), +8 its speech's table
	moveq	#0,d4
	move.w	(a3),d4
	ble	.np
	bsr	.open
	bmi	.np
	bsr	.room				; d3 : the file's size ; the LZW blocks' room added to d6 in pass 0
	tst.w	d7
	bne.s	.rd
	add.l	d3,d6
	addq.l	#1,d6
	and.b	#$fe,d6
	bra.s	.cl
.rd:	bsr	.read
.cl:	bsr	gd_close
.np:	addq.w	#1,d5
	cmp.w	#RD_NPILOTS,d5
	blo	.p
	tst.w	d7
	bne.s	.done
	tst.l	d6
	beq.s	.done
	move.w	#3,-(sp)			; Mxalloc(room, any memory)
	move.l	d6,-(sp)
	move.w	#$44,-(sp)
	trap	#1
	addq.l	#8,sp
	tst.l	d0
	beq.s	.done				; (none : no speech, the texts)
	move.l	d0,gd_at
	moveq	#1,d7
	bra	.pass
.done:
	ifd	SPEECH_SUM			; (tests : $3e0 the blocks here, $3e4 the sum of their bytes : scripts/speech_test.sh)
	moveq	#0,d6
	moveq	#0,d7
	moveq	#0,d5
.s1:	move.l	rd_table,a3
	move.w	d5,d0
	lsl.w	#4,d0
	add.w	d0,a3
	move.w	(a3),d4
	ble.s	.s4
	move.l	8(a3),a3
	add.l	rd_base,a3
.s2:	move.l	(a3)+,d2
	move.l	(a3)+,d0
	beq.s	.s3
	addq.l	#1,d6
	move.l	d0,a0
	add.l	rd_base,a0
	moveq	#0,d0
.sb:	subq.l	#1,d2
	bmi.s	.s3
	move.b	(a0)+,d0
	add.l	d0,d7
	bra.s	.sb
.s3:	subq.w	#1,d4
	bne.s	.s2
.s4:	addq.w	#1,d5
	cmp.w	#RD_NPILOTS,d5
	blo.s	.s1
	move.l	d6,$3e0.w
	move.l	d7,$3e4.w
	endc
	movem.l	(sp)+,d0-d7/a0-a4
	rts
.mark:	cmp.b	#RD_NPILOTS,d0			; d0.b = a pilot : here (0 to RD_NPILOTS - 1)
	bhs.s	.m1
	ext.w	d0
	st	(a0,d0.w)
.m1:	rts
; COMMUNIC.Snn of pilot d5 opened -> gd_file ; N set : none
.open:	lea	gd_name+18,a0
	move.w	d5,d0
	ext.l	d0
	divu.w	#10,d0
	add.b	#'0',d0
	move.b	d0,(a0)+
	swap	d0
	add.b	#'0',d0
	move.b	d0,(a0)
	clr.w	-(sp)
	pea	gd_name
	move.w	#$3d,-(sp)			; Fopen
	trap	#1
	addq.l	#8,sp
	move.w	d0,gd_file
	rts
; its table (d4 blocks) read into gd_table, d3 = the file's size ; pass 0 : each LZW block's size added to d6
.room:	lea	gd_table,a0
	moveq	#0,d0
	move.l	d4,d1
	addq.l	#1,d1
	lsl.l	#2,d1
	cmp.l	#GD_TABLE,d1
	bls.s	.r0
	move.l	#GD_TABLE,d1
.r0:	bsr	gd_read
	lea	gd_table,a0
	GDL	d3
	tst.w	d7
	bne.s	.r3
	moveq	#0,d2				; block
.r1:	bsr	.kind
	bne.s	.r2
	lea	4(a4),a0			; (a4 : the block's entry)
	GDL	d0
	and.l	#$ffffff,d0
	lea	gd_head,a0
	moveq	#4,d1
	bsr	gd_read
	lea	gd_head,a0
	GDL	d0
	addq.l	#1,d0
	and.b	#$fe,d0
	add.l	d0,d6
.r2:	addq.w	#1,d2
	cmp.w	d4,d2
	blo.s	.r1
.r3:	rts
; d2.w = a block -> a4 its entry - 4 (gd_table), Z : LZW
.kind:	lea	gd_table,a4
	move.w	d2,d0
	lsl.w	#2,d0
	add.w	d0,a4
	move.b	7(a4),d0			; (the kind : the entry's high byte)
	move.b	d0,d1
	and.b	#$3f,d1
	beq.s	.k1
	and.b	#$c0,d0
	bne.s	.k1
	moveq	#0,d0				; LZW
	rts
.k1:	moveq	#1,d0
	rts
; pass 1 : the file read at gd_at, its blocks into the table (offsets from rd_base), the LZW ones unpacked after it
.read:	move.l	gd_at,a2
	moveq	#0,d0
	move.l	d3,d1
	move.l	a2,a0
	bsr	gd_read
	move.l	a2,a1				; (the unpacked ones : after the file)
	add.l	d3,a1
	move.l	a1,d0
	addq.l	#1,d0
	and.b	#$fe,d0
	move.l	d0,a1
	move.l	8(a3),a3			; the speech's table
	add.l	rd_base,a3
	moveq	#0,d2
.b:	bsr	.kind
	move.w	d0,d1
	lea	4(a4),a0
	GDL	d0
	and.l	#$ffffff,d0
	tst.l	(a3)				; (empty : left)
	beq.s	.bn
	tst.w	d1
	bne.s	.braw
	lea	(a2,d0.l),a0			; LZW : unpacked at a1
	move.l	a1,d1
	sub.l	rd_base,d1
	move.l	d1,4(a3)
	move.l	a2,d1				; (its end : the next block's or the file's ; past it, the codes stop)
	add.l	d3,d1
	movem.l	a2,-(sp)
	move.l	d1,a2
	bsr	gd_lzw
	movem.l	(sp)+,a2
	add.l	d0,a1
	move.l	a1,d0
	addq.l	#1,d0
	and.b	#$fe,d0
	move.l	d0,a1
	bra.s	.bn
.braw:	add.l	a2,d0
	sub.l	rd_base,d0
	move.l	d0,4(a3)
.bn:	addq.l	#8,a3
	addq.w	#1,d2
	cmp.w	d4,d2
	blo	.b
	move.l	a1,gd_at
	rts

; gd_read : gd_file, d0.l = an offset, d1.l = a length, a0 = where -> Z : all read
gd_read:
	movem.l	d1-d2/a0-a2,-(sp)
	move.l	a0,a2
	clr.w	-(sp)
	move.w	gd_file,-(sp)
	move.l	d0,-(sp)
	move.w	#$42,-(sp)			; Fseek
	trap	#1
	lea	10(sp),sp
	move.l	a2,-(sp)
	move.l	4(sp),-(sp)
	move.w	gd_file,-(sp)
	move.w	#$3f,-(sp)			; Fread
	trap	#1
	lea	12(sp),sp
	movem.l	(sp)+,d1-d2/a0-a2
	cmp.l	d0,d1
	rts
gd_close:
	move.w	gd_file,-(sp)
	move.w	#$3e,-(sp)			; Fclose
	trap	#1
	addq.l	#4,sp
	rts
	endc

	section	data
	ifd	CAMP_CHILD
gd_name:	dc.b	"GAMEDAT\COMMUNIC.S00",0
	even
	endc
	section	bss
gd_lzw_out:	ds.l	1
gd_lzw_pre:	ds.w	4096
gd_lzw_len:	ds.w	4096
gd_lzw_last:	ds.b	4096			; (right after gd_lzw_len : 8192(a4))
	ifd	CAMP_CHILD
GD_TABLE	equ	4*256
gd_at:		ds.l	1
gd_here:	ds.b	RD_NPILOTS
gd_file:	ds.w	1
gd_head:	ds.l	1
gd_table:	ds.b	GD_TABLE
	endc
	section	text
