#!/usr/bin/env python3
# Copyright (C) 2026 plageman75. Licence : GNU LGPL, version 2.1 or later (LICENSE-LGPL), not the MIT licence of the rest.
# The tables of src/opl68.i (the TT's OPL2 on the 68030, opl2.Tt) : formulas only, nothing of the game.
# Usage : make_opl68.py OUT.i
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import opl2  # noqa: E402


def logw(wf, phase):
    """sample()'s log and sign, as one word : sign << 15 | log."""
    neg = 0
    if wf == 0:
        neg = phase & 0x200
        log = opl2.LOGSIN[(phase & 0xFF) ^ 0xFF if phase & 0x100 else phase & 0xFF]
    elif wf == 1:
        log = 0x1000 if phase & 0x200 else opl2.LOGSIN[(phase & 0xFF) ^ 0xFF if phase & 0x100 else phase & 0xFF]
    elif wf == 2:
        log = opl2.LOGSIN[(phase & 0xFF) ^ 0xFF if phase & 0x100 else phase & 0xFF]
    else:
        log = 0x1000 if phase & 0x100 else opl2.LOGSIN[phase & 0xFF]
    return (0x8000 if neg else 0) | log


def words(label, vals, size="w"):
    out = [f"{label}:"]
    for i in range(0, len(vals), 16):
        out.append(f"\tdc.{size}\t" + ",".join(str(v) for v in vals[i:i + 16]))
    return out


def main():
    m = opl2.Tt()
    lines = ["; opl68tab.i - made by tools-py/wc/make_opl68.py (opl2.Tt's tables : formulas only)",
             f"O68_RATE\tequ\t{opl2.RATE_TT}", f"O68_EG\tequ\t{m.eg_every}", f"O68_STEPQ\tequ\t{m.stepq}",
             f"O68_SCALE\tequ\t{m.scale}", f"O68_SILENT\tequ\t{opl2.TT_SILENT * 8}\t; (an attenuation << 3)",
             "\tsection\tdata", "\teven"]
    lines += words("o68_logw", [logw(w, p) for w in range(4) for p in range(1024)])
    lines += words("o68_exp", opl2.EXP)
    lines += words("o68_decay", m.decay, "l")
    lines += words("o68_attack", m.attack)
    lines += words("o68_mult", list(opl2.MULT))
    lines += words("o68_ksl", list(opl2.KSL))
    lines += ["\tsection\ttext", ""]
    Path(sys.argv[1]).write_text("\n".join(lines))


if __name__ == "__main__":
    main()
