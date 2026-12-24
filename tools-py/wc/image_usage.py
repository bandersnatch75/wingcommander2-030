#!/usr/bin/env python3
# The images a mission really asks for (hdl_table's reads by the 68030, through aff68) : for the evaluation of a 4 MB
# version (docs/decisions.md 2026-11-06). A lower bound : aff68's quiet flight, the arrivals forced (NAV).
# Usage : image_usage.py SERIES MISSION TURNS OUT.json  (OUT : {"file:block": reads})
import os, sys, json
sys.path.insert(0,'tools-py/wc')
series,mis,turns,out=sys.argv[1],sys.argv[2],sys.argv[3],sys.argv[4]
os.environ.update(SERIES=series,MISSION=mis,NAV="150",QUIET="1")
sys.argv=['aff68.py','c',turns]
import aff68
from unicorn import UC_HOOK_CODE
import unicorn
from unicorn.m68k_const import UC_M68K_REG_D0
seen={}
cls=[c for c in vars(aff68).values() if isinstance(c,type) and hasattr(c,'function')][0]
orig=cls.__init__
def init(self,*a,**k):
    orig(self,*a,**k)
    syms={n:ad for ad,n in aff68.symbols()}
    base=syms['hdl_table']
    def h(mu,acc,ad,size,val,_):
        k=(ad-base)//4
        seen[k]=seen.get(k,0)+1
    from unicorn import UC_HOOK_MEM_READ
    self.mu.hook_add(UC_HOOK_MEM_READ,h,None,base,base+64*64*4-1)
cls.__init__=init
try:
    aff68.main()
except SystemExit: pass
except Exception as e: print('EXC',e)
json.dump({f'{k//64}:{k%64}':v for k,v in seen.items()},open(out,'w'))
print('images',len(seen))
