; scenekeys.i - the scenes' keyboard on the Falcon (with ikbd.i and sceneinput.i ; not in SCENET, which has no keyboard)

; in_keys : the Falcon's keyboard driver (D124's place, called by the poll) : the key codes that came (ikbd.i : kb_take)
; queued as the original's driver (0x11b00) does : a press : kind 4 (its character, its scan code), Escape also sets
; 1801:1BA (the scene ends) ; a release : kind 5 (the same words). A poll stops after a press : its release comes with a
; later one, as the original's (one state a key and a poll) ; both at once : 0x4b28a's next poll would empty the queue
; and wait for a release already gone. Unlike the original : a tap between two polls is not lost (there : its release
; only). Left out : the repeats (kind 6), the shift state (D148), the mouse moved by the arrows and Enter as its button :
; the scenes look for the kinds 1, 2, 4 and 5 only. Before a scene : kb_flush (the flight's keys).
in_keys:
	movem.l	d0-d2/a0,-(sp)
.l:	bsr	kb_take
	tst.w	d0
	bmi	.r
	moveq	#$7f,d2
	and.w	d0,d2				; the scan code (the PC's, for these keys)
	moveq	#0,d1
	move.b	in_chars(pc,d2.w),d1
	tst.b	d0
	bmi	.up
	cmp.b	#$1b,d1
	bne	.d
	move.l	pc_base,a0
	move.b	#1,IN_END_KEY(a0)
.d:	moveq	#4,d0
	bsr	in_add
	bra	.r				; (a press : the rest at the next poll)
.up:	moveq	#5,d0
	bsr	in_add
	bra	.l
.r:	movem.l	(sp)+,d0-d2/a0
	rts
; the characters of the keys the scenes may meet (0 : none)
in_chars:
	dc.b	0,$1b,'1','2','3','4','5','6','7','8','9','0','-','=',8,9		; $00-$0f
	dc.b	'q','w','e','r','t','y','u','i','o','p','[',']',13,0,'a','s'	; $10-$1f
	dc.b	'd','f','g','h','j','k','l',';',39,'`',0,'\','z','x','c','v'	; $20-$2f
	dc.b	'b','n','m',',','.','/',0,'*',0,' ',0,0,0,0,0,0			; $30-$3f
	dcb.b	$40,0
	even
