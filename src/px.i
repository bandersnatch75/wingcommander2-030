; px.i - the flight's pixels (src/fly.s) : PX bytes a pixel (2 : RGB565, the Falcon ; 1 : the palette's index, the TT's -DSCREEN8),
; LINE bytes a line. In the 8-bit program P_PAL16 is a table of the indexes themselves (tt8.i) : a colour read from it is its index.

; PXW src,dst : a pixel written
PXW	macro
	ifeq	PX-2
	move.w	\1,\2
	else
	move.b	\1,\2
	endc
	endm
; PXC table,dN,dst : the colour of index dN (P_PAL16 in the table's register) written ; 8 bits : the index itself
PXC	macro
	ifeq	PX-2
	move.w	(\1,\2.w*2),\3
	else
	move.b	\2,\3
	endc
	endm
; PXZ dst : a black pixel (RGB565 0 ; the index 0, black in every palette of the flight : make_fly.py)
PXZ	macro
	ifeq	PX-2
	clr.w	\1
	else
	clr.b	\1
	endc
	endm
