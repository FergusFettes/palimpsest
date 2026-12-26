"""The table of Arran's first runs: when each kind stands on the mainland round it, when it first stands on Arran, when it holds a twentieth of Arran's squares, and its share of trunk area. table.py > table.md"""
import numpy as np,os,itertools
from pathlib import Path
H=Path(os.environ["SCRATCH"])/"arran"; D=(9000,6000,3000,0)
def frames(d):
    fr=sorted(d.glob("frame_*.npz"),reverse=True); return np.array([int(p.stem[6:]) for p in fr]),[np.load(p) for p in fr]
def when(bp,on): h=np.flatnonzero(on); return int(bp[h[0]]) if len(h) else None
def rng(v):
    v=list(v); n=sum(x is None for x in v); g=[x for x in v if x is not None]
    return "never" if not g else (f"{max(g)}" if max(g)==min(g) else f"{max(g)} to {min(g)}")+(f", never in {n}" if n else "")
main,first,held,share,cover,full=({} for _ in range(6)); T=None
for g,f in itertools.product(("given","britain"),("low","high")):
    for s in (1,2,3):
        d=H/f"ring-{g}-{f}-{s}"
        if not (d/"frame_00000.npz").exists(): continue
        m=np.load(d/"meta.npz"); T=[str(t) for t in m["taxa"]]; bp,z=frames(d); L=m["land"]>0; e=160+(np.arange(20)+.5)*4; n=690-(np.arange(22)+.5)*4; E,N=np.meshgrid(e,n); q=L&~((E>185)&(E<207)&(N>619)&(N<653))
        ca=np.stack([a["ca"][q].astype(float).mean(0) for a in z])
        for i,t in enumerate(T): main[g,f,s,t]=when(bp,ca[:,i]>=.01)
    for s in (1,2,3):
        d=H/f"arran-{g}-{f}-{s}"
        if not (d/"frame_00000.npz").exists():
            if g=="given" or s==1: print(f"MISSING: {d.name}")
            continue
        m=np.load(d/"meta.npz"); T=[str(t) for t in m["taxa"]]; bp,z=frames(d); L=m["land"]>0
        st=np.stack([a["stems"][L] for a in z]); ba=np.stack([a["ba"][L].astype(float).sum(0) for a in z]); ca=np.stack([a["ca"][L].astype(float) for a in z])
        for i,t in enumerate(T):
            first[g,f,s,t]=when(bp,(st[...,i]>0).any(1)); held[g,f,s,t]=when(bp,(ca[...,i]>=.01).mean(1)>=.05)
            for b in D: share[g,f,s,t,b]=100*ba[bp==b][0,i]/max(ba[bp==b][0].sum(),1e-9)
        for b in D: cover[g,f,s,b]=100*np.minimum(ca[bp==b][0].sum(-1),1).mean()
print("# Arran at 1 km, first runs\n\nNo deer. Years before present. Dry bound of bog only (the wet one is still to run). GIVEN: from 10,000 BP every kind has one seed a m2 a year on every mainland square round Arran, a round date of ours and the same for all, so the mainland column is no result; three seeds, each with its own mainland, the range told. BRITAIN: the mainland as Britain-2 brings its kinds, on even light; one seed, a look. No pollen was used. Far seed low gives hazel, oak and beech none past 12 km.\n")
print("| kind | mainland | far seed | over 1 % round Arran | first stands on Arran | on a twentieth of its squares | share of trunk, % at "+", ".join(map(str,D))+" |\n|---|---|---|---|---|---|---|")
for t in T:
    if not any(v is not None for k,v in list(first.items())+list(main.items()) if k[-1]==t): print(f"| {t} | all | all | never | never | never | 0 |"); continue
    for g,f in itertools.product(("given","britain"),("low","high")):
        S=[s for s in (1,2,3) if (g,f,s,t) in first]
        if S: print(f"| {t} | {g} | {f} | {rng(main[g,f,s,t] for s in S if (g,f,s,t) in main)} | {rng(first[g,f,s,t] for s in S)} | {rng(held[g,f,s,t] for s in S)} | "+", ".join(f"{min(share[g,f,s,t,b] for s in S):.0f}-{max(share[g,f,s,t,b] for s in S):.0f}" for b in D)+" |")
print("\nGround under crowns, %, at "+", ".join(map(str,D))+":")
for g,f in itertools.product(("given","britain"),("low","high")):
    S=[s for s in (1,2,3) if (g,f,s,0) in cover]
    if S: print(f"- {g}, {f}: "+", ".join(f"{min(cover[g,f,s,b] for s in S):.0f}-{max(cover[g,f,s,b] for s in S):.0f}" for b in D))
