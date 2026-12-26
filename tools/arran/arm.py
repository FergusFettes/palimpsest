"""One of Arran's runs, every setting named: arm.py KIND(ring|arran) GROUND(none|parts|usual) FAR(low|high) SEED YEARS [key=json ...]"""
import json,os,sys
H=os.path.expanduser("~"); kind,ground,far,seed,years=sys.argv[1:6]
d=json.load(open(H+"/wkt/palimpsest-newpins/tools/choices/britain-singles-quick.json"))
d["model"]["drought_end"]="hard"
d["mapground"]["sunshine"]=True  # each square's own light; without it weald prices all Britain at one 9.84 MJ
d.pop("edges",None)
run={"none":"peat/none-arran.npz","parts":"bogs-in-parts-68f4a91/arran-ring-warmth.npz","usual":"peat-nation-68f4a91/nation-washes-3.0-lakes.npz"}[ground]
d|=dict(label=f"arran/{kind}-{ground}-{far}-{seed}",seed=int(seed),years=int(years),start=11700,run=run,far_q=far,rivers=H+"/tmp/arran/out/rivers.npz",state_copy="device",
        every=4 if kind=="ring" else 1,bounds=[160000,602000,240000,690000] if kind=="ring" else [185000,619000,207000,653000],block=[22,20] if kind=="ring" else [34,22],sent=kind=="ring",whole_years=True,
        seed_file=H+("/tmp/arran/seed/margin.npz" if kind=="ring" else f"/tmp/arran/seed/{ground}-{far}-{seed}.npz"))
for a in sys.argv[6:]:
    k,v=a.split("=",1); d[k]=json.loads(v)
print(json.dumps(d))
