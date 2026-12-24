#!/usr/bin/env python3
# The scenes' drawing against the original : each call of the drivers' entries while the original plays a mission's script
# (test_scenevm.play) : the sprite drawer DF16 (SUPERTM.DRV's scaler = scale.draw), the window fill DEEA and copy DEE6
# (TM.DRV : sceneeng.fill, copy), the subtitle printed (0x15c76 "%s%P" in the text context A83A : radio.layout, the font
# drawn by instruments.Screen.text) ; the model on the memory at the call, compared to the destination window after it.
# test_scenedraw.py [N [TICKS]] ; SAVE=folder : the first wrong drawings (before / original / model).
import collections
import os
import struct
import sys
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).parent))
import test_weapons as t
import test_scenevm as tv
import scenevm as vm
import sceneeng as eng
import scale
import radio
import instruments
from unicorn import UC_HOOK_CODE
from unicorn.x86_const import UC_X86_REG_SS, UC_X86_REG_SP, UC_X86_REG_DS

L = 320


def s16(v):
    return v - 0x10000 if v & 0x8000 else v


def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 100
    ticks = int(sys.argv[2]) if len(sys.argv) > 2 else 2400
    o = t.start()
    b = o.b
    mu = b.mu
    w = lambda a: struct.unpack("<H", mu.mem_read(a, 2))[0]
    ptr = lambda p: w(o.ds + p + 2) * 16 + w(o.ds + p)
    entries = {ptr(0xDF16): "draw", ptr(0xDEEA): "fill", ptr(0xDEE6): "copy", o.lin(0x15C76): "text"}
    cstr = lambda a: bytes(mu.mem_read(a, 400)).split(b"\0")[0]
    st = {"pending": None, "bad": collections.Counter(), "n": collections.Counter(), "kinds": collections.Counter()}

    def window(dsl, d):
        """Rows (linear) and box of a descriptor."""
        seg, tab = w(dsl + d), w(dsl + d + 2)
        x0, y0, x1, y1 = (s16(w(dsl + d + 4 + 2 * k)) for k in range(4))
        return seg * 16, [w(dsl + tab + 2 * r) for r in range(y1 + 1)], (x0, y0, x1, y1)

    def grab(base, rows):
        return np.array([np.frombuffer(bytes(mu.mem_read(base + r, L)), np.uint8) for r in rows]).reshape(len(rows), L)

    def hook(mu, a, size, _):
        kind = entries.get(a)
        p = st["pending"]
        if kind and p is None:
            sp = mu.reg_read(UC_X86_REG_SS) * 16 + mu.reg_read(UC_X86_REG_SP)
            ret = w(sp + 2) * 16 + w(sp)
            args = [w(sp + 4 + 2 * i) for i in range(9)]
            dsl = mu.reg_read(UC_X86_REG_DS) * 16
            ctx = o.ds + w(o.ds + 0xA83A)
            dst = args[1] if kind == "copy" else w(ctx) if kind == "text" else args[0]
            base, rows, clip = window(dsl, dst)
            before = grab(base, rows)
            if kind == "draw":
                ia = args[4] * 16 + args[3]
                blk = bytes(mu.mem_read(ia, struct.unpack("<I", mu.mem_read(ia, 4))[0]))
                model = before.copy()
                sx = lambda v: v - 0x10000 if v & 0x8000 else v
                if args[5] < len(scale.collection(blk)):
                    scale.draw(model, blk, args[5], sx(args[1]), sx(args[2]), args[7], sx(args[6]), args[8], clip)
                else:
                    st["kinds"]["frame past the end"] += 1
                st["kinds"][(sx(args[6]) % 360, args[7], args[8])] += 1
            elif kind == "text":
                fmt = cstr(args[1] * 16 + args[0])
                if fmt != b"%s%P":
                    return
                model = before.copy().astype(int)
                font = bytes(mu.mem_read(w(ctx + 8) * 16 + w(ctx + 6), 0x8000))
                radio.layout(instruments.Screen(model), font, clip, w(ctx + 2), w(ctx + 4), cstr(o.ds + args[2]),
                             mu.mem_read(ctx + 0xA, 1)[0], mode=w(ctx + 0x10), back=mu.mem_read(ctx + 0xB, 1)[0])
                model = model.astype(np.uint8)
            else:
                m = vm.Mem(lambda x: mu.mem_read(x & 0xFFFFF, 1)[0], dsl)
                if kind == "fill":
                    eng.fill(m, args[0], args[1] & 0xFF)
                else:
                    eng.copy(m, args[0], args[1])
                model = before.copy()
                for x, v in m.writes.items():
                    for r, off in enumerate(rows):
                        if 0 <= x - base - off < L:
                            model[r, x - base - off] = v
            st["pending"] = (ret, kind, args, base, rows, before, model, mu.hook_add(UC_HOOK_CODE, hook, None, ret, ret))
            return
        if p and a == p[0]:
            ret, kind, args, base, rows, before, model, h = p
            st["pending"] = None
            mu.hook_del(h)
            after = grab(base, rows)
            st["n"][kind] += 1
            x1 = s16(w(o.ds + (args[1] if kind == "copy" else w(o.ds + w(o.ds + 0xA83A)) if kind == "text" else args[0]) + 8))
            model, after = model[:, :x1 + 1], after[:, :x1 + 1]      # (a buffer's lines may be narrower than 320)
            if not np.array_equal(model, after):
                st["bad"][kind] += 1
                if sum(st["bad"].values()) <= 5:
                    d = np.argwhere(model != after)
                    print(f"{kind} {st['n'][kind]} {args} : {len(d)} pixels, first {d[0].tolist()}")
                    if os.environ.get("SAVE"):
                        from PIL import Image
                        Path(os.environ["SAVE"]).mkdir(exist_ok=True)
                        Image.fromarray(np.hstack([before, after, model])).save(f"{os.environ['SAVE']}/{kind}{st['n'][kind]}.png")

    for e in entries:
        mu.hook_add(UC_HOOK_CODE, hook, None, e, e)
    run = type("R", (), {"inside": True})()
    tv.play(o, run, n, ticks)
    print(f"script {n} : " + ", ".join(f"{k} {st['n'][k]} ({st['bad'][k]} wrong)" for k in ("draw", "fill", "copy", "text")),
          "; drawings (angle, size, flags) :", st["kinds"].most_common(6))
    return 1 if st["bad"] else 0


if __name__ == "__main__":
    sys.exit(main())
