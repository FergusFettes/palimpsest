# the take-over square by square: stands of 720-1100 day-degrees that beech takes; m2/ha of each kind, stems and light, in steps of a century from beech's 1 %
import os
import numpy as np
from pathlib import Path
from wold.store import fetch
H=Path(os.environ["SCRATCH"]); F=H/"fast/k4/gb1"; m=np.load(F/"meta.npz"); T=[str(t) for t in m["taxa"]]; L=m["land"]>0
f=fetch((0,0,660000,1230000),"open",H/"arran/out/natural").fields; s=(slice(3,None,6),)*2
gdd=(np.maximum(np.asarray(f["tas"])[s].astype(float)-5,0)*np.array([31,28.25,31,30,31,30,31,31,30,31,30,31])).sum(-1)
fr=sorted(F.glob("frame_*.npz"),reverse=True); Z=[np.load(p) for p in fr]; bi=T.index("beech")
B=np.stack([z["ba"].astype(float) for z in Z]); S=np.stack([z["stems"].astype(float) for z in Z]); C=np.stack([z["ca"].astype(float) for z in Z]); FL=np.stack([z["floor"].astype(float) for z in Z]); print({k:Z[-1][k].shape for k in Z[-1].files}); LS=np.stack([z["lost"].astype(float) for z in Z]) if "lost" in Z[-1].files else None
on=C[...,bi]>.01; i0=on.argmax(0)
for a,b in ((720,900),(900,1100),(1400,1800)):
    q=np.argwhere(L&(gdd>=a)&(gdd<b)&on.any(0)&(i0<len(fr)-6)&(i0>2)); print(f"day-degrees {a}-{b}: {len(q)} squares; century from beech's first 1 %: beech, birch, elm, alder, pine m2/ha | beech stems /ha, crown % | floor light")
    for d in (-1,0,1,2,3,5):
        v=np.array([B[i0[y,x]+d,y,x] for y,x in q]).mean(0); st=np.mean([S[i0[y,x]+d,y,x,bi] for y,x in q])/3600; cr=100*np.mean([C[i0[y,x]+d,y,x,bi] for y,x in q]); fl=np.mean([FL[i0[y,x]+d,y,x] for y,x in q])
        print(f"  {d:+d}: "+" ".join(f"{v[T.index(k)]:5.1f}" for k in ("beech","birch","elm","alder","pine"))+f" | {st:7.0f} {cr:4.0f} | {fl:.3g}")
