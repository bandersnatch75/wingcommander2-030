#!/usr/bin/env python3
# Radio and message line of WC2.EXE (docs/analysis.md, "Radio and messages") : the message line at the top of the view, the
# radio's queue (what the ships say), the talking ship's face in the centre screen, its speech, else its text. The game as the
# GOG copy runs it, with expanded memory (A92A) and speech (C9A8) : the bench with BENCH_EMS=1. Checked against the original by
# test_radio.py ; reference of src/radio.i.
# Far pointers of the original (the line's text 894/896, the faces 7B78 and 7B7C) : here tokens (LINE_ON, FACE_ON) and the meaning
# in the model (m.line_text : the text shown ; the face : FACE_OF, the pilot).
from pathlib import Path
import flight as f
from container import blocks
from flight import TYPE, STATE, SIDE, m16
from loop import VIEW

ROOT = Path(__file__).resolve().parents[2]
GAMEDAT = ROOT / "orig/gog/GAMEDAT"

QUEUE = 0x6E96                       # byte per ship : the message it will say (-1 : none)
PILOTS = 0x6E8C                      # byte per ship : its pilot (-1 : none)
TALKER, TALKER2, PILOT, SPOKEN = 0x7B81, 0x7B83, 0x7B85, 0x7B87      # the ship that talks, its pilot ; 1 : by speech
ENDING = 0x74C                       # 1-3 : the face goes out (2 steps each)
FACE, STATIC, FACE_OF = 0x7B78, 0x7B7C, 0x4420                        # faces loaded (far pointers) ; the pilot of FACE
NO_FACE = 0x7B77                     # (a key) : no face
MOUTH = 0xB376
ASK_PILOT, ASK_MSG = 0x7DA5, 0x7DA6  # a message asked out of turn (a pilot, not a ship)
LINE, LINE_COLOUR, LINE_TIME = 0x894, 0xB18C, 0xB17A                  # the message line : text (far), colour, steps (-1 : a speech)
PLAYING = 0x738                      # blocks of speech playing (the sound card's interrupt : 0 at the end)
EMS, SPEECH = 0xA92A, 0xC9A8
SLOT, SLOT_N, SLOT_SHOWN = 0x46A6, 0x46BE, 0x46C1
PANS = 0x88E                         # pan of each screen's sounds
CALLSIGNS, KNOWN = 0x6EA0, 0x70E4
FACE_MODE = 6
LINE_ON, FACE_ON = 0x0001, 0x0001    # tokens of the far pointers (low words ; high words 0)
PULSE = 0x43C5
ERRNO = 0xA51A                       # the C library's errno


def _blocks(name):
    p = GAMEDAT / name
    return [b[3] for b in blocks(p.read_bytes())] if p.exists() else []


_files = {}


def block(name, n):
    """Block n of a COMMUNIC file (b"" : none)."""
    if name not in _files:
        _files[name] = _blocks(name)
    b = _files[name]
    return b[n] if 0 <= n < len(b) else b""


def cstr(m, a):
    s = b""
    while m.d[a]:
        s += bytes([m.d[a]])
        a += 1
    return s


# --- the message line ------------------------------------------------------------------------------------
def talking(m):
    """0x9a4c : a line or a talk on ?"""
    return m.w(LINE_TIME) != 0


def line(m, text, colour, time):
    """0xc4bb : the line shows text (bytes) in colour for time steps."""
    if talking(m):
        line_end(m, 1)
    m.sw(LINE, LINE_ON)
    m.sw(LINE + 2, 0)
    m.line_text = text
    m.sw(LINE_COLOUR, colour)
    m.sw(LINE_TIME, time)


def line_speech(m):
    """0xc4ea : the line cleared for a speech (time -1)."""
    if talking(m):
        line_end(m, 1)
    m.sw(LINE_TIME, -1)


def line_end(m, talk):
    """0xb768 (its logic ; the rest erases the line on the screen)."""
    if talk:
        talk_end(m)
    assert m.w(0x4696) == 0, "4696 : the target screen asked during a talk (0xd694), not modelled"


def talk_end(m):
    """0x2ac6a (overlay 0x1751, entry 0x25)."""
    m.sw(LINE_TIME, 0)
    if slot(m, 1) == FACE_MODE:
        face_off(m)
    m.sw(LINE, 0)
    m.sw(LINE + 2, 0)
    m.line_text = None


def face_off(m):
    """0x2ac2d (entry 0x89)."""
    if face_loaded(m):
        switch(m, 1, 1, m.b(0x8A87) & 0xFF, 0x17, 1)
    m.sw(TALKER2, -1)
    m.sw(TALKER, -1)
    m.sw(PILOT, -1)
    if slot(m, 1) == FACE_MODE:
        pop_slot(m, 1)


def tick(m):
    """0x9a6a (each image, before the line is drawn) : the line's time ; the end of a speech."""
    if not talking(m):
        return
    if m.w(LINE_TIME) == -1:
        if m.w(PLAYING):
            return
        m.sw(LINE_TIME, 0)
        if m.w(STATE + 2 * m.w(TALKER)) == 9 and face_loaded(m):
            m.sw(ENDING, 1)
        else:
            talk_end(m)
    else:
        m.sw(LINE_TIME, m.w(LINE_TIME) - 1)
        if m.w(LINE_TIME) != 0:
            return
        talk_end(m)
    assert m.w(0x7C5A) == 0, "7C5A : not modelled"


# --- the screens -----------------------------------------------------------------------------------------
def slot(m, s):
    """0x98ad."""
    return m.w(SLOT + 8 * s + 2 * m.b(SLOT_N + s))


# --- the messages of the screens (a line at the bottom of a screen that blinks) ----------------------------
FIELD = 0xB200                       # 15 bytes per screen : its text's context (word), x, y, colour, colour now, blinks left (byte ;
FIELD_TEXT = 0xB1D7                  #  -1 : for ever), the text (far : offset, segment) ; B1D7 : the weapons screen's text, copied
CLOCK = 0xD130                       # the 60 Hz clock (long : the interrupt's ; in the 68030 : 4 a step)
DSEG = 1                             # the segment of the texts' far pointers (the bench's : set by the tests ; the 68030 : 1)
BLACK = 0x8A82


def s8(x):
    return x - 256 if x & 0x80 else x


def field_set(m, a, ctx, x, y, colour, text, count):
    """0x9268 : field a shows text (an offset of the data) in colour, count blinks."""
    if m.w(a + 0xB) or m.w(a + 0xD):
        blank(m, (a - FIELD) // 15)
    m.sw(a, ctx)
    m.sw(a + 2, x)
    m.sw(a + 4, y)
    m.sw(a + 6, colour)
    m.sw(a + 8, colour)
    m.sw(a + 0xD, DSEG)
    m.sw(a + 0xB, text)
    m.sb(a + 0xA, count)


def say_weapons(m, text, colour, count):
    """0x9c15 : a message at the bottom of the weapons screen (screen 0, if it has a mode) ; text : bytes, copied to B1D7."""
    if slot(m, 0) == 0:
        return
    if m.w(FIELD + 0xB) or m.w(FIELD + 0xD):
        blank(m, 0)
    m.d[FIELD_TEXT:FIELD_TEXT + len(text) + 1] = text + b"\0"
    field_set(m, FIELD, 0xB424, m.w(0xB45C), m16(m.w(0xB462) - 6), colour, FIELD_TEXT, count)


def say_centre(m, text, colour, count):
    """0x92de : a message at the bottom of the centre screen (screen 1) ; text : an offset of the data."""
    field_set(m, FIELD + 15, 0xB446, m.w(0xB470), m16(m.w(0xB476) - 6), colour, text, count)


def field_show(m, a):
    """0x90f7 (its logic ; it draws the text in the colour now) : the colour now, black 1 time in 3 (the clock / 40) ; a blink less
    when it turns black ; black once none is left. -> 1 : black (or not the front view : not drawn)."""
    if m.w(VIEW):
        return 1
    black, before = m.b(BLACK) & 0xFF, m.w(a + 8)
    m.sw(a + 8, black if (m.l(CLOCK) // 40) % 3 == 0 else m.w(a + 6))
    if m.b(a + 0xA) & 0xFF != 0xFF:
        if m.w(a + 8) == black and m.w(a + 6) == before:
            m.sb(a + 0xA, max(0, s8(m.b(a + 0xA)) - 1))
        if m.b(a + 0xA) == 0:
            m.sw(a + 8, black)
    return int(m.w(a + 8) == black)


def blank(m, s):
    """0x91c4 (B200 + 15 s : the screen's field) : cleared (its text drawn in black ; the weapons screen drawn again)."""
    a = FIELD + 15 * s
    m.sb(a + 0xA, 0)
    if m.w(a + 0xB) or m.w(a + 0xD):
        field_show(m, a)
        m.sw(a + 0xB, 0)
        m.sw(a + 0xD, 0)
        if m.w(VIEW) == 0 and slot(m, 0) == 1:
            m.weapons_again = True


def field_tick(m, a):
    """0x92af (each image) : the field shown ; cleared once black with no blink left."""
    if m.w(a + 0xB) or m.w(a + 0xD):
        if field_show(m, a) and m.b(a + 0xA) == 0:
            blank(m, (a - FIELD) // 15)


def field_of(m, s):
    """In 0xd428 (front view, each image) : screen s's field (0 : after screen 0's drawing ; 1 : after screen 1's) ; a screen without
    mode (0), or screen 1 with the face (6), loses its text."""
    if slot(m, s) == 0 or (s == 1 and slot(m, 1) == FACE_MODE):
        m.sl(FIELD + 15 * s + 0xB, 0)
    else:
        field_tick(m, FIELD + 15 * s)


def field_text(m, s):
    """The text of screen s's field (None : none) and its colour now."""
    a = FIELD + 15 * s
    if not (m.w(a + 0xB) or m.w(a + 0xD)):
        return None, 0
    return cstr(m, m.w(a + 0xB)), m.w(a + 8) & 0xFF


def push_slot(m, s, mode):
    """0x9951."""
    blank(m, s)
    m.sb(SLOT_N + s, m.b(SLOT_N + s) + 1)
    m.sw(SLOT + 8 * s + 2 * m.b(SLOT_N + s), mode)


def pop_slot(m, s):
    """0x9983."""
    blank(m, s)
    m.sb(SLOT_N + s, m.b(SLOT_N + s) - 1)


def switch(m, s, a8, colour, sound, redraw):
    """0xc505 : the screen's sound, the screen cleared (drawing), then given back (0x99a0)."""
    if sound != -1:
        f.play(m, 0x540 + 8 * sound, pan=m.w(PANS + 2 * s), ident=0, prio=1)
    if redraw:
        if slot(m, s) == 0:
            switch(m, s, 1, m.b(0x8A87) & 0xFF, 0x17, 0)
        m.sw(SLOT_SHOWN + 2 * s, slot(m, s))


# --- the radio -------------------------------------------------------------------------------------------
def face_loaded(m):
    return (m.w(FACE) | m.w(FACE + 2)) != 0


def load_face(m, pilot):
    """0x2a4a0 : the pilot's face (VDU.V00 block pilot), the static (block 1Ch) once ; only with expanded memory."""
    if m.w(EMS) == 0:
        return
    m.sw(FACE, FACE_ON if block_size("VDU.V00", pilot) else 0)
    m.sw(FACE + 2, 0)
    if (m.w(STATIC) | m.w(STATIC + 2)) == 0:
        m.sw(STATIC, FACE_ON)


def sized(name, n):
    """0x577f0 : size of block n of a file (-1 : none) ; DOS's error left in errno (0x13775 : 2 no file, 3 no such block)."""
    if not (GAMEDAT / name).exists():
        return -1, 2
    if name not in _files:
        _files[name] = _blocks(name)
    if n >= len(_files[name]):
        return -1, 3
    return len(_files[name][n]), 0


def block_size(name, n):
    if name not in _files:
        _files[name] = _blocks(name)
    b = _files[name]
    return len(b[n]) if 0 <= n < len(b) else 0


def say(m, i, n):
    """0x2add0 (overlay 0x1751, entry 0x3e) : ship i says message n."""
    m.sw(TALKER, i)
    pilot = m.b(PILOTS + i)
    m.sw(TALKER2, pilot)
    m.sw(PILOT, pilot)
    if pilot == -1:
        return
    m.sw(SPOKEN, 0)
    m.sw(ENDING, 0)
    if m.b(NO_FACE) == 0:
        if m.w(FACE_OF) != pilot:
            load_face(m, pilot)
            m.sw(FACE_OF, pilot)
        if face_loaded(m):
            push_slot(m, 1, FACE_MODE)
            switch(m, 1, 3, m.b(0x8A87) & 0xFF, 0x17, 1)
            m.sw(MOUTH, 0)
    m.sw(0x74E, n)
    name = f"COMMUNIC.S{pilot:02d}"
    size, e = sized(name, n)
    m.sw(ERRNO, e)
    limit = (m.w(0x732) & 0xFFFF) << 16 | m.w(0x730) & 0xFFFF
    if m.w(SPEECH) and 0 < size < limit:
        line_speech(m)
        m.speech.append((pilot, n))                         # (0x88c2 : the block read, played)
        m.sw(PLAYING, m.w(PLAYING) + 1)
        m.sw(SPOKEN, 1)
        return
    name = f"COMMUNIC.T{pilot:02d}"
    size, e = sized(name, n)
    m.sw(ERRNO, e)
    if size <= 0:
        return
    text = block(name, n)
    text = text.split(b"\0")[0]
    who = cstr(m, m.w(CALLSIGNS + 2 * i) & 0xFFFF) if m.w(KNOWN + 2 * i) else b"UNKNOWN"
    s = who + b": " + text
    line(m, codes(m, s), m.b(0x8A83) & 0xFF, read_time(m, s))


def read_time(m, s):
    """0x65ff : steps to read s (before its codes) ; 7B74 : the speed of the messages (an option)."""
    return (m.b(0x7B74) + 1) * (min(5, len(s) >> 1) + 5)


def codes(m, s):
    """0x2acba : $C the player's callsign, $N and $P his name, $R his rank (a final '.' not doubled)."""
    out = b""
    while b"$" in s:
        k = s.index(b"$")
        out += s[:k]
        c, s = s[k + 1:k + 2], s[k + 2:]
        if c == b"C":
            out += cstr(m, 0x465B)
        elif c in (b"N", b"P"):
            out += cstr(m, 0x4642)
        elif c == b"R":
            out += cstr(m, m.w((2 * m.w(0x4668) - 0x7E64) & 0xFFFF) & 0xFFFF)      # (ranks' names : 819C)
            if out.endswith(b".") and s.startswith(b"."):
                out = out[:-1]
    return out + s


def ask(m, n, i):
    """0xd278 : the message waiting, said if nothing stops it."""
    if slot(m, 1) == 4 or m.w(0xAE) or m.w(VIEW) or talking(m):
        return
    say(m, i, n)


def queue(m):
    """0xcc08 (in the instruments, each image) : the message asked out of turn, the ships' messages, the enemies' taunts."""
    if m.w(0xAE):
        return
    if m.b(ASK_PILOT) != -1:
        keep = m.b(PILOTS), m.b(0x6E1E), m.w(CALLSIGNS)
        m.sb(PILOTS, m.b(ASK_PILOT))
        k = 0
        while k < 16 and m.b(0x7609 + 60 * k) != m.b(ASK_PILOT):
            k += 1
        assert k != 16, "pilot not found (0x5227f)"
        m.sw(0x6E1E, k)
        m.sw(CALLSIGNS, k * 60 + 0x75CE)
        say(m, 0, m.b(ASK_MSG))
        m.sw(CALLSIGNS, m.w(0x6E1E) * 60 + 0x75CE)
        m.sb(PILOTS, keep[0])
        m.sw(0x6E1E, keep[1])
        m.sb(ASK_MSG, -1)
        m.sb(ASK_PILOT, -1)
    i = 1
    while not talking(m) and m.w(ENDING) == 0 and i <= 9:
        if m.w(TYPE + 2 * i) >= 12 and m.b(QUEUE + i) != -1:
            ask(m, m.b(QUEUE + i) & 0xFF, i)
            m.sb(QUEUE + i, -1)
        i += 1
    if m.random(5000) <= 0x1386:
        return
    i = 1
    while m.w(TALKER) == -1 and i <= 9:
        if m.w(TYPE + 2 * i) >= 12 and m.w(SIDE + 2 * i) == 1 and m.w(0x6FE0 + 2 * i) in (8, 4):
            if m.w(0x6E6E + 2 * i) == 5 or m.random(100) < 20:
                m.sb(QUEUE + i, 0x19 + m.random(2))
                return
        i += 1


def face(m):
    """0xd068 (the centre screen in mode 6, each image) : the face goes out (ENDING), or moves its mouth every other image."""
    e = m.w(ENDING)
    odd = m.w(PULSE) % 2
    if e:
        if e == 1 or odd and e in (2, 3):
            m.sw(ENDING, e + 1)
            m.face_frames = [(FACE, 0), (FACE, 5 if e == 1 else 6)] if e < 3 else [(STATIC, 0)]
        elif e > 3 and odd:
            face_off(m)
            m.sw(ENDING, 0)
        return
    if m.w(SPOKEN) == 0 and m.w(SIDE + 2 * m.w(TALKER)) == 2:
        talk_end(m)
        return
    if not odd or m.w(PILOT) == -1 or m.b(NO_FACE):
        return
    i = m.w(TALKER)
    if m.w(STATE + 2 * i) == 9 and m.w(SPOKEN) == 0 and m.w(0xC406 + 2 * i) < 7:
        d = m.w(0xC406 + 2 * i)
        if d >= 3:
            m.face_frames = [(FACE, 0), (FACE, 5 if d >= 5 else 6)]
        # (below 3 the original jumps into the middle of its call : a frame left on the stack ; here nothing drawn)
        return
    r = f.random3(m, 1, 8)
    m.sw(MOUTH, r)
    if r < 5:
        m.face_frames = [(FACE, 0), (FACE, r)]


# --- drawing ---------------------------------------------------------------------------------------------
LINE_X, LINE_Y = 0x754, 0x756        # the line's box : from (x, y) to (319 - x, y + 60)


def wrapped(s, per, y):
    """0xb530 : a line break every per characters (the box's width / 6). The original writes it at si + (count - last space),
    ahead of what it copies : it stays only when that character is the space itself, or past the end ; with no space yet, one
    more character, the break. Its stack frame, as here : the copy (bp-0xAC), the text (bp-0x5A, 90 bytes) whose end shares
    the words last space (bp-8), y (bp-6 : 0Eh 00h at the characters 84 and 85), per (bp-4), the count (bp-2)."""
    buf = bytearray(0x200)
    SRC, SPACE, Y, PER, K = 0x52, 0xA4, 0xA6, 0xA8, 0xAA
    word = lambda a: int.from_bytes(buf[a:a + 2], "little", signed=True)
    put = lambda a, v: buf.__setitem__(slice(a, a + 2), (v & 0xFFFF).to_bytes(2, "little"))
    put(SPACE, -1)
    buf[SRC:SRC + len(s) + 1] = s + b"\0"
    put(Y, y)
    put(PER, per)
    di, si = SRC, 0
    put(K, 0)
    while buf[di]:
        buf[si] = buf[di]
        if buf[si] == 0x20:
            put(SPACE, word(K))
        if (word(K) + 1) % word(PER) == 0:
            if word(SPACE) == -1:
                si += 1
                buf[si] = 10
            else:
                buf[si + word(K) - word(SPACE)] = 10
        di += 1
        si += 1
        put(K, word(K) + 1)
    buf[si] = 0
    return bytes(buf[:buf.index(0)])


def layout(scr, font, box, x, y, s, c, mode=2, clip=None, back=0xFF):
    """0x15626 : s from (x, y) in box (x0, y0, x1, y1) : lines cut at the spaces before x1, each centred (mode 2), a new line at x0.
    -> where it stopped."""
    s = s + b"\0"
    wide = lambda ch: font[4 + ch]
    high = font[0] | font[1] << 8
    at = 0
    while True:
        start = si = at
        if s[si]:                                           # the first word (always on its line)
            while True:
                ch = s[si]
                si += 1
                if ch in (0, 10):
                    break
                if ch == 0x20:
                    si -= 1
                    break
        end = si
        cx, si = x, at
        while True:                                         # the words that fit before x1
            ch = s[si]
            if ch in (0, 10):
                end = si + 1
                break
            if ch == 0x20:
                end = si
            si += 1
            cx = (cx + wide(ch)) & 0xFFFF
            if cx >= box[2] & 0xFFFF:
                break
        room = box[2] - x + 1
        width = sum(wide(ch) for ch in s[start:end])
        if mode == 2 and s[start] and width <= room:
            x += (room - width + 1) >> 1
        for ch in s[start:end]:
            if ch == 0:
                break
            x, y = scr.text(font, x, y, bytes([ch]), c, clip or box, back)
        at = end
        last = s[end - 1]
        if last not in (0, 10):
            x = box[0]                                      # (0x1598b : a new line)
            if y + high < box[3]:
                y += high
            while s[at] == 0x20:
                at += 1
        if last == 0:
            return x, y


ERASE, SAVED, OLD = 0x8A91, 0x918, 0x898  # colour of the erase, band saved, text drawn last (far pointer)


def erase_line(m, font, scr, text):
    """0xb768 (end of the line) : the old text drawn again in colour 8A91 (248, as the space behind the cockpit), then the 8 lines
    under its first line, saved at its start (0xb6d0), given back (0xb6ff). Its next lines stay in 248 : holes in the cockpit,
    as in the original, until the cockpit is drawn again."""
    if m.b(VIEW) & 0xFF != m.b(0xB396) & 0xFF or m.l(OLD) == 0 or m.w(SAVED) == 0:
        return
    draw_line(m, font, scr, text, m.b(ERASE) & 0xFF)


def draw_line(m, font, scr, text=None, colour=None):
    """0xb730 -> 0xb530 : the message line over the front view (and its cockpit), drawn last."""
    text = m.line_text if text is None else text
    if not text or (colour is None and m.l(LINE) == 0):
        return
    x0, y0 = m.w(LINE_X), m.w(LINE_Y)
    box = (x0, y0, 0x13F - x0, y0 + 0x3C)
    layout(scr, font, box, x0, y0, wrapped(text, (box[2] - box[0]) // 6, y0 + m.w(0xB20)),
           m.w(LINE_COLOUR) & 0xFF if colour is None else colour)
