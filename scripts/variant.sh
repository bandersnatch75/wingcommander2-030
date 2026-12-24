#!/bin/bash
# A variant of the main program with other options and with its symbols (for scripts/profile.sh;
# the Makefile's VFLAGS, -nosym taken out): emu/hd/NAME.PRG.
# Usage: scripts/variant.sh NAME -DOPTION[=n] ...   (MAIN_SRC: the source, default demo.s)
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
N="$1"; shift
[ -n "$N" ] || { sed -n '2,4p' "$0"; exit 1; }
make -C "$ROOT" -s || exit 1
VFLAGS="$(printf 'kit-vflags:\n\t@echo $(VFLAGS)\n' | make -C "$ROOT" -s --no-print-directory -f Makefile -f - kit-vflags)"   # (the Makefile's)
cd "$ROOT" || exit 1
# shellcheck disable=SC2086
exec tools/bin/vasmm68k_mot ${VFLAGS//-nosym/} "$@" -o "emu/hd/$N.PRG" "src/${MAIN_SRC:-demo.s}"
