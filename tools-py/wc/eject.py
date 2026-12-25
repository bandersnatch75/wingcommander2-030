"""Ejection in Wing Commander II : the player's (Ctrl+E, case of 0x6658 at 0x675b) and a wingman's (0x46890, from the end of a
ship 0x2e589 ; his pod made at the end of the ship's life, 0x4693d from 0x49318).

The player : Ctrl (D148 & 1800h : Ctrl sets 2800h) and E just pressed, the ejection system (4694, a damaged system : 0 sound, 4
destroyed) not destroyed : 0x16ac7(0, 4694) = 0 -> B0 = 2 (the flight over : the gameflow plays the mission's script 4685 + 19h,
0x38940) ; else the sound 638h (it failed).
A wingman (a fighter of the first 10, not of side 1, his pilot able to eject : 7170 + i) destroyed : radio message 9, CDAA = him,
state 9 (dying), SPIN and C406 = 8 (4 without EMS), his pilot's record 7605 + 60 x pilot = 3, his explosion (0x2e1dc) and its
blast (0x2e034 with the class it now has), sound 4 if on the screen ; 9180 = 1, 9182 = 0. When his life is out (0x48e4b, B0 = 0,
9180 set, i = CDAA) : the pod (0x4693d) : PILOTANM.VGA block 2 (10 images) as the images of class 2Ch (its far pointer 3F6B, loaded once), an object
of class 2Ch in his slot, still, 9182 = 1, the pilots of the wing that are him flagged (CC89 + j | 2), the wingman gone if him.
Then, a wave over with 9180 and 9182 set : the mission's script 4685 + 12Ch (mission.py)."""
import flight as f
import weapons as w

EJECTING, POD = 0xCDAA, 0x9182
SYSTEM = 0x4694                                             # (the ejection system : its damage, 0 to 4)
CTRL = 0x1800


def key(m):
    """0x675b : Ctrl+E just pressed (the caller checks the press)."""
    if not m.w(f.SHIFTS) & CTRL or m.b(SYSTEM) == 4:
        return
    if f.random3(m, m.b(SYSTEM), 0) == 0:
        m.sw(0xB0, 2)
    else:
        f.play(m, 0x638, pan=0x64, ident=1, prio=1, volume=0x7F)    # (0x9b7c)


def wingman(m, i):
    """0x46890 : ship i ejects (instead of dying : 0x2e589)."""
    k = 2 * i
    w.radio(m, i, 9)
    m.sw(EJECTING, i)
    f.set_state(m, i, 9)
    n = 8 if m.l(0x39B9) else 4
    m.sw(w.SPIN + k, n)
    m.sw(0xC406 + k, n)
    m.sb((0x7605 + 60 * m.w(0x6E1E + k)) & 0xFFFF, 3)   # (16 bits : a ship without pilot, -1, writes 75C9h)
    w.fireball(m, i)
    w.blast(m, m.w(w.record(m, i) + 0x28), i)
    if m.w(w.SCREEN_X + k) != w.m16(w.HIDDEN):
        w.sound(m, 4, i, 10)
    m.sw(0x9180, 1)
    m.sw(POD, 0)


def pod(m, i):
    """0x4693d : the pilot's pod in slot i (class 2Ch : PILOTANM.VGA ; 0x79c0 loads it once : its far pointer 3F6B)."""
    a = f.CLASSES + f.RECORD * 0x2C + 0xEB
    if m.l(a) == 0:
        m.sl(a, 0x2C)                                       # (loaded : the 68030 finds the images by the class)
    w.create(m, i, 0x2C, -1)
    m.svec(f.SPEED + 12 * i, [0, 0, 0])
    m.sw(POD, 1)
    for j in range(8):
        if m.w(0xC1B6 + 2 * j) == m.w(0x6E1E + 2 * i):
            m.sb(0xCC89 + j, m.b(0xCC89 + j) | 2)
            if i == m.w(w.WINGMAN):
                m.sw(w.WINGMAN, -1)
