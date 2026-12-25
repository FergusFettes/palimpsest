"""What the ring's trees send to Arran, a century a record: near seed (weald's own kernel to 12 km) in seeds a m2 a year, far seed (its log-sech tail past 12 km) in seeds a square a year. cross.py RING_FRAMES OUT
The ring's worked squares stand for 16 km2; their seed is laid on that ground's land km by km. Seed of the ring's own Arran is left out."""
import numpy as np,sys,os
from pathlib import Path
from wold.store import fetch
from weald.core.spatial import kernels
from weald.run.national import FAR_GROUPS,FAR_MODE,far_kernel,fftconv
from weald.taxa.library import load
F,out=Path(sys.argv[1]),sys.argv[2]; B=(160000,602000,240000,690000); A=(185000,619000,207000,653000)
land=np.nan_to_num(fetch(B,"open",Path(os.environ["WOLD_OUT"])/"natural").fields["land_fraction"].astype(float)); assert land.shape==(88,80),land.shape
m=np.load(F/"meta.npz"); T=[str(t) for t in m["taxa"]]; fr=sorted(F.glob("frame_*.npz"),reverse=True); bp=np.array([int(p.stem[6:]) for p in fr])
inn=np.zeros_like(land,bool); a=(slice((B[3]-A[3])//1000,(B[3]-A[1])//1000),slice((A[0]-B[0])//1000,(A[2]-B[0])//1000)); inn[a]=True
sq=lambda v:np.repeat(np.repeat(v,4,0),4,1)
tot=land.reshape(22,4,20,4).sum((1,3)); w=np.where(sq(tot)>0,land/np.maximum(sq(tot),1e-9),0)
lib=load("british15").subset(T); K,_=kernels("two_dt",np.asarray(lib.value("disp_m")),1000.,12000.)
g={k:far_kernel("logsech",*ab,1000.,12000.,300.,(87,79)) for k,ab in FAR_GROUPS["logsech"].items()}
near=np.zeros((len(fr),34,22,len(T)),"f4"); far=np.zeros_like(near)
for i,p in enumerate(fr):
    P=np.load(p)["sent"].astype(float)
    for t,k in enumerate(T):
        if P[...,t].any():
            v=sq(P[...,t])*w; v[inn]=0
            near[i,...,t]=np.maximum(fftconv(v,K[t]),0)[a]/1e6; far[i,...,t]=np.maximum(fftconv(v,g[FAR_MODE.get(k,"wind")]),0)[a]
near[near<1e-12]=0
np.savez_compressed(out+".tmp.npz",bp=bp,taxa=np.array(T),cell_m=1000.,seed=near,far=far); os.replace(out+".tmp.npz",out)
print("near, seeds a m2 a year, island mean; far, seeds a year on the island; at the last record:",{k:(float(f"{near[-1,...,t].mean():.2g}"),float(f"{far[-1,...,t].sum():.2g}")) for t,k in enumerate(T)})
