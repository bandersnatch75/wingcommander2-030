#!/usr/bin/env python3
# A test variant of src/opl.a56 for scripts/opl_realtime.sh : Hatari's DSP runs twice as fast as the real one (V34 : 1058
# ticks against 2120), so each piece of work burns what it costs ; and it counts, after each block's computation, the
# DAC's ring read past its writer. Usage : opl_realtime.py SRC OUT LOAD RING_WORDS (LOAD : factor on the burns, 1 : the
# real DSP ; RING_WORDS : 128, or 64 : the old ring, the control : underruns expected)
# X:$79 underruns (after the first 64 blocks), X:$7A the largest room seen (the ring's size - 1 : empty), X:$7B blocks.
import sys

src, out, load, ring = sys.argv[1], sys.argv[2], float(sys.argv[3]), int(sys.argv[4])
s = open(src).read()
k = 0


def burn(n):
    global k
    k += 1
    return f"\tdo\t#{max(1, (int(n * load) - 3) // 2)},bn{k}\n\tnop\n\tnop\nbn{k}\n"


def sub(a, b):
    global s
    assert s.count(a) == 1, a
    s = s.replace(a, b)


# (the costs : Hatari's profile, scripts/dspprof.sh)
sub("\tjsr\twr\n\tmove\tx:V_WN,a\n\tmove\t#>1,x0\n", "\tjsr\twr\n" + burn(60) + "\tmove\tx:V_WN,a\n\tmove\t#>1,x0\n")
sub("\tmove\tx:V_LEV,a\n\tjmp\teg_gain\n", burn(256) + "\tmove\tx:V_LEV,a\n\tjmp\teg_gain\n")
sub("\tclr\ta\n\tmove\ta,y:(r5+n5)\n\trts\n", "\tclr\ta\n\tmove\ta,y:(r5+n5)\n" + burn(145) + "\trts\n")
sub("\tjsr\tgen16\n\tmove\t#OUTB,r2\t\t; into the ring", "\tjsr\tgen16\n" + burn(5700) + """	move	r7,a
	move	x:V_WP,x0
	sub	x0,a
	move	#>RINGM,x0
	and	x0,a
	move	a1,a
	move	x:$7b,b
	move	#>1,x0
	add	x0,b
	move	b1,x:$7b
	move	#>64,x0
	cmp	x0,b
	jne	mz0
	clr	b
	move	b,x:$79
	move	b,x:$7a
mz0	move	x:$7a,x0
	cmp	x0,a
	jle	mz1
	move	a1,x:$7a
mz1	move	#>32,x0
	cmp	x0,a
	jge	mz2
	move	x:$79,b
	move	#>1,x0
	add	x0,b
	move	b1,x:$79
mz2
	move	#OUTB,r2		; into the ring""")
if ring == 64:
    sub("RING\tequ\t$80", "RING\tequ\t$c0")
    sub("RINGM\tequ\t127", "RINGM\tequ\t63")
open(out, "w").write(s)
