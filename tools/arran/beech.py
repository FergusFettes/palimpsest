import numpy as np,os,json
from pathlib import Path
from wold.store import fetch
H=Path(os.environ["SCRATCH"]); F=H/"fast/k4/gb1"; m=np.load(F/"meta.npz"); T=[str(t) for t in m["taxa"]]; L=m["land"]>0
f=fetch((0,0,660000,1230000),"open",H/"arran/out/natural").fields
s=(slice(3,None,6),slice(3,None,6)); g={k:np.asarray(f[k])[s].astype(float) for k in ("elevation","tas","pr","pet","site_fraction[class]","wetness[class]","base_status")}
print("shapes",L.shape,g["elevation"].shape)
days=np.array([31,28.25,31,30,31,30,31,31,30,31,30,31]); tw=g["tas"].max(-1); gdd=(np.maximum(g["tas"]-5,0)*days).sum(-1); tc=g["tas"].min(-1)
fr=g["site_fraction[class]"]; low=fr[...,1:4].sum(-1)/np.maximum(fr[...,1:].sum(-1),1e-9); base=g["base_status"]
with np.load(H/"arran/out/sweet-share-open/sweet-share-hadcm3-land.npz") as z: ss=z["sweet_share"][int(np.argmin(np.abs(z["age"])))][s]
N=1230-(np.arange(L.shape[0])*6+3); y=np.broadcast_to(N[:,None],L.shape); hi=y>690
def table(bp):
    z=np.load(F/f"frame_{bp:05d}.npz"); ba=z["ba"].astype(float); tot=ba.sum(-1)
    print(f"\n{bp} BP: squares | m2/ha beech birch alder pine | beech % of trunk")
    def row(n,q):
        q=q&L&np.isfinite(tot)
        if q.sum()<8: return
        v=[ba[q][:,T.index(k)].mean() for k in ("beech","birch","alder","pine")]
        print(f"  {n:28} {q.sum():5d} | "+" ".join(f"{x:5.1f}" for x in v)+f" | {100*v[0]/tot[q].mean():4.0f}")
    for a,b in ((0,100),(100,200),(200,300),(300,450),(450,600),(600,1300)): row(f"height {a}-{b} m",(g["elevation"]>=a)&(g["elevation"]<b))
    for a,b in ((0,11),(11,12),(12,13),(13,14),(14,15),(15,16),(16,20)): row(f"warmest month {a}-{b} C",(tw>=a)&(tw<b))
    for a,b in ((0,600),(600,720),(720,900),(900,1100),(1100,1400),(1400,1800),(1800,2600)): row(f"day-degrees {a}-{b}",(gdd>=a)&(gdd<b))
    for a,b in ((0,.05),(.05,.2),(.2,.4),(.4,1.01)): row(f"valley floor & bank {a:.2f}-{b:.2f}",(low>=a)&(low<b))
    for a,b in ((-1,.05),(.05,.12),(.12,.3),(.3,.6),(.6,2)): row(f"base status {a}-{b}",(base>a)&(base<=b))
    for a,b in ((-1,.02),(.02,.2),(.2,.5),(.5,2)): row(f"sweet share {a}-{b}",(ss>a)&(ss<=b))
    pass
    row("Highlands over 450 m",hi&(g["elevation"]>=450)); row("Highlands under 200 m",hi&(g["elevation"]<200)); row("Highlands, warmest <12 C",hi&(tw<12))

q=L; print("land: warmest month 5,50,95 %",np.percentile(tw[q],[5,50,95]).round(1),"day-degrees",np.percentile(gdd[q],[1,5,50,95]).round(0),"coldest",np.percentile(tc[q],[1,5,50]).round(1),"share under beech's 720:",round(float((gdd[q]<720).mean()),3),"under 10 C warmest:",round(float((tw[q]<10).mean()),3),"coldest under -3.5:",round(float((tc[q]<-3.5).mean()),4))
# spread: when beech first >1 % crown, by northing
print("\nBeech reaching: share of land squares with >1 % crown, median northing km, and mean age since >1 % at 0 BP by share")
fr_=sorted(F.glob("frame_*.npz"),reverse=True); bps=np.array([int(p.stem[6:]) for p in fr_]); i=T.index("beech"); C=np.stack([np.load(p)["ca"][...,i].astype(float) for p in fr_]); B=[np.load(p)["ba"].astype(float) for p in fr_]
on=C>.01; first=np.where(on.any(0),bps[on.argmax(0)],-1); print({b:round(float((on[bps==b][0][L]).mean()),2) for b in (4000,3500,3000,2500,2000,1500,1000,0)}, "northing 95 % by date",{b:int(np.percentile(y[L&on[bps==b][0]],95)) for b in (3500,3000,2500,2000,1500)})
print("years from first 1 % of ground to half of trunk, by day-degrees")
sh=np.stack([b[...,i]/np.maximum(b.sum(-1),1e-9) for b in B]); half=np.where((sh>=.5).any(0),bps[(sh>=.5).argmax(0)],-1)
for a,b in ((600,720),(720,900),(900,1100),(1100,1400),(1400,1800),(1800,2600)):
    q=L&(gdd>=a)&(gdd<b)&(first>0)&(half>=0); d=(first-half)[q]; print(f"  {a}-{b}: {q.sum()} squares, median {np.median(d) if q.sum() else None}, 10-90 % {np.percentile(d,[10,90]) if q.sum() else None}")
gm={"beech":720,"birch":350,"pine":500,"elm":850,"lime":1100,"alder":700,"oak":1100}
print("warmth's brake on growth (1 none) at day-degrees 600 750 900 1100 1400 1800:"); [print(f"  {k:6}",[round(float(np.clip(1-np.exp((v-x)*.0013),0,1)),2) for x in (600,750,900,1100,1400,1800)]) for k,v in gm.items()]
