"""Seed blown to Arran from a mainland that stands as pollen says: pollen_seed.py CROP_RUN POLLEN.csv OUT CELL_M(100|1000) [share|low|high]
CROP_RUN: a run of the ring with all kinds sown and `sent` kept; it gives what a km2 of each kind's crowns sends a year, weald's own grown trees.
Every km2 of the ring's land but Arran's holds each kind at the century's share of ground. Near seed by weald's kernel to 12 km (seeds a m2 a year), far seed by its log-sech tail (seeds a cell a year)."""
import csv,json,os,sys
from pathlib import Path
import numpy as np
from scipy.ndimage import map_coordinates
from weald.core.spatial import kernels
from weald.run.national import FAR_GROUPS,FAR_MODE,far_kernel,fftconv
from weald.taxa.library import load
from wold.store import fetch
F,table,out,cell=Path(sys.argv[1]),sys.argv[2],sys.argv[3],int(sys.argv[4]); which=sys.argv[5] if len(sys.argv)>5 else "share"
B=(160000,602000,240000,690000); A=(185000,619000,207000,653000)
land=np.nan_to_num(fetch(B,"open",Path(os.environ["WOLD_OUT"])/os.environ.get("STORE","natural")).fields["land_fraction"].astype(float)); assert land.shape==(88,80)
m=np.load(F/"meta.npz"); T=[str(t) for t in m["taxa"]]; mid=(slice(2,None,4),slice(2,None,4)); on=(m["land"]>0)&(land[mid]>=.5)
fr=[np.load(p) for p in sorted(F.glob("frame_*.npz"))]  # the last first
sent,ca=(np.mean([f[k][on].astype(float) for f in fr[:2]],0) for k in ("sent","ca"))
per=sent/(16*land[mid][on][:,None])  # seeds a km2 of land a year, by square
crop={k:per[:,i].sum()/ca[:,i].sum() if ca[:,i].sum()>0 else 0. for i,k in enumerate(T)}
halves=[{k:per[h,i].sum()/max(ca[h,i].sum(),1e-9) for i,k in enumerate(T)} for h in (slice(0,None,2),slice(1,None,2))]
R=list(csv.DictReader(open(table))); bp=np.array(sorted({int(r["bp"]) for r in R},reverse=True)); S={(int(r["bp"]),r["kind"]):float(r[which]) for r in R}
share=np.array([[S.get((b,k),0.) for k in T] for b in bp])
a=(slice((B[3]-A[3])//1000,(B[3]-A[1])//1000),slice((A[0]-B[0])//1000,(A[2]-B[0])//1000)); w=land.copy(); w[a]=0
lib=load("british15").subset(T); K,_=kernels("two_dt",np.asarray(lib.value("disp_m")),1000.,12000.)
g={k:far_kernel("logsech",*ab,1000.,12000.,300.,(87,79)) for k,ab in FAR_GROUPS["logsech"].items()}
n=1000//cell; at=[(np.arange(s*n)+.5)/n-.5 for s in (34,22)]; fine=lambda v:v if n==1 else map_coordinates(v,np.meshgrid(*at,indexing="ij"),order=1,mode="nearest")
near=np.stack([fine(np.maximum(fftconv(w,K[i]),0)[a]/1e6)*crop[k] for i,k in enumerate(T)],-1); far=np.stack([fine(np.maximum(fftconv(w,g[FAR_MODE.get(k,"wind")]),0)[a])/n**2*crop[k] for k in T],-1)
near[near<1e-12]=0
np.savez_compressed(out+".tmp.npz",bp=bp,taxa=np.array(T),cell_m=float(cell),seed=(share[:,None,None]*near).astype("f4"),far=(share[:,None,None]*far).astype("f4")); os.replace(out+".tmp.npz",out)
print(f"mainland land sending, km2: {w.sum():.0f}; column: {which}")
for i,k in enumerate(T): print(f"{k:8s} seeds a m2 of crown a year {crop[k]/1e6:9.3g} (halves of the squares {halves[0][k]/1e6:.3g}, {halves[1][k]/1e6:.3g})  share now and at its most {share[-1,i]:.3f} {share[:,i].max():.3f}  most landing on the island: near {near[...,i].mean()*share[:,i].max():.2g} a m2, far {far[...,i].sum()*share[:,i].max():.3g} a year")
