"""Seed on the ring's south, east and north margins: the edge convention (1 seed a m2 a year) for a kind from the century in which all Britain's own run (4 stands, one square in 36, middle far seed) has it
over 1 % of the ground within 24 km outside that side. Our own model's dates, no pollen. Kinds that never come near stay away. The west is sea."""
import numpy as np,glob,sys,os
from pathlib import Path
F=Path(sys.argv[1]); out=sys.argv[2]
m=np.load(F/"meta.npz"); T=[str(t) for t in m["taxa"]]; km=float(m["cell_m"])/1000; W,N=float(m["west"])/1000,float(m["north"])/1000
fr=sorted(F.glob("frame_*.npz"),reverse=True); bps=np.array([int(p.stem[6:]) for p in fr]); assert bps[0]>=11500 and bps[-1]==0,(bps[0],bps[-1])
L=m["land"]>0; ny,nx=L.shape; x=W+(np.arange(nx)+.5)*km; y=N-(np.arange(ny)+.5)*km; X,Y=np.meshgrid(x,y); w,s,e,n=160,602,240,690; r=24
S={"south":(X>w)&(X<e)&(Y<s)&(Y>s-r),"east":(X>e)&(X<e+r)&(Y>s)&(Y<n),"north":(X>w)&(X<e)&(Y>n)&(Y<n+r)}
ca=np.stack([np.load(p)["ca"].astype(float) for p in fr])
G=np.zeros((len(fr),22,20,len(T)),"f4"); side={"south":(slice(20,22),slice(None)),"east":(slice(None),slice(18,20)),"north":(slice(0,2),slice(None))}
for k,q in S.items():
    c=ca[:,q&L].mean(1)
    for i,t in enumerate(T):
        h=np.flatnonzero(c[:,i]>=0.01)
        print(k,t,"from",int(bps[h[0]]) if len(h) else "never",flush=True)
        if len(h): G[(slice(h[0],None),)+side[k]+(i,)]=1
np.savez_compressed(out+".tmp.npz",bp=bps,taxa=np.array(T),cell_m=4000.,seed=G); os.replace(out+".tmp.npz",out)
