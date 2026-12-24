#!/usr/bin/env python3
# The scenes' keyboard on the Falcon (src/ikbd.i's decoder and kb_take, src/scenekeys.i, in_add) run in Unicorn (68030) : the
# IKBD's bytes given one by one, then polls : the events queued. No data of the copy. From the project's folder.
import os, sys, subprocess, re, tempfile
from pathlib import Path
from unicorn import *
from unicorn.m68k_const import *
os.chdir(Path(__file__).resolve().parents[2])
S = tempfile.mkdtemp()
src = """	org	$10000
	bra.w	t_byte
	bra.w	t_keys
t_byte:	bsr	ikbd_byte
	stop	#$2700
t_keys:	bsr	in_keys
	stop	#$2700
machine_tt: dc.w 0
pc_base: dc.l $100000
	include	"scene.i"
	include	"ikbd.i"
	include	"sceneinput.i"
	include	"scenekeys.i"
"""
for f in ('scene.i','ikbd.i','sceneinput.i','scenekeys.i'):
    t=open('src/'+f).read(); t=re.sub(r'(?m)^\s+section\s+\w+.*$','',t); open(f'{S}/k_{f}','w').write(t); src=src.replace(f'"{f}"',f'"k_{f}"')
src+='\n\teven\nsc_ext: rts\nsc_clockw: rts\nsc_fail: rts\nvm_pair: rts\nsc_args: ds.w 16\npc_end:\n'
open(S+'/keys2.s','w').write(src)
r=subprocess.run(['tools/bin/vasmm68k_mot','-m68030','-Fbin','-quiet','-I'+S,'-o',S+'/keys.bin',S+'/keys2.s'],capture_output=True,text=True)
if r.returncode: print(r.stdout[:1500],r.stderr[:1500]); sys.exit(1)
mu=Uc(UC_ARCH_M68K,UC_MODE_BIG_ENDIAN); mu.ctl_set_cpu_model(UC_CPU_M68K_M68030) if hasattr(mu,'ctl_set_cpu_model') else None
mu.mem_map(0,0x300000); mu.mem_write(0x10000,open(S+'/keys.bin','rb').read())
DS=0x100000+0x20000
w=lambda a,v: mu.mem_write(DS+a,v.to_bytes(2,'little')); g=lambda a:int.from_bytes(mu.mem_read(DS+a,2),'little')
def clear():
    for a,v in ((0xD12E,0xD000),(0xCFE6,0xD100),(0xCFE4,0xD000),(0xCFEA,0xD000),(0xD11E,0)): w(a,v)
def call(at,d0=0):
    mu.reg_write(UC_M68K_REG_SR,0x2700); mu.reg_write(UC_M68K_REG_A7,0x2F0000); mu.reg_write(UC_M68K_REG_A5,DS); mu.reg_write(UC_M68K_REG_D0,d0)
    end=0x2E0000; mu.mem_write(0x2F0000,end.to_bytes(4,'big'))
    mu.emu_start(at,0,count=5000)
def poll():
    clear(); call(0x10004); return [(g(0xD000+16*i),hex(g(0xD002+16*i)),hex(g(0xD004+16*i))) for i in range(g(0xD11E))]
def byte(*b):
    for x in b: call(0x10000,x)
ok=True
def want(n,got,exp):
    global ok; ok&=got==exp; print('ok ' if got==exp else 'BAD',n,got)
byte(0x39,0xB9); want('tap of Space, poll 1',poll(),[(4,'0x20','0x39')]); want('poll 2',poll(),[(5,'0x20','0x39')]); want('poll 3',poll(),[])
want('no Escape flag',mu.mem_read(0x100000+0x181CA,1)[0],0)
byte(0x01); want('Escape',poll(),[(4,'0x1b','0x1')]); want('Escape flag',mu.mem_read(0x100000+0x181CA,1)[0],1)
byte(0x81,0xFF,0x80,0x02,0x82,0x03); want('release, joystick, 1, 2',poll(),[(5,'0x1b','0x1'),(4,'0x31','0x2')]); want('next',poll(),[(5,'0x31','0x2'),(4,'0x32','0x3')])
byte(0x83,0x3B,0xBB); want('F1 (no character)',poll(),[(5,'0x32','0x3'),(4,'0x0','0x3b')]); want('next',poll(),[(5,'0x0','0x3b')])
for i in range(40): byte(0x10,0x90)
n=0
while poll(): n+=1
want('80 codes at once : the FIFO keeps 31, no loop',n<=32 and n>0,True); want('busy flag',bytes(mu.mem_read(0x100000+0x181CC,2)).hex(),'0000')
print('ALL OK' if ok else 'FAILED')
sys.exit(not ok)
