"""DAMS (Quine & White 1993) and AT5 on Rannoch's 100 m cells: weald's script of 26 Dec 2026 (its 6bb47df), kept as it ran. Its result, dams.npz, is sha 78a926b568c3."""
import numpy as np
from palimpsest.build import build
w = build(dict(world="place", box=[253000, 749000, 264000, 760000], size=100, name="Rannoch", precision="float32", seed=1, bog="dry", deer=-1))
parts = {p.name: p for p in w.parts}
tr, g = parts["trees"], parts["ground"]
E = np.asarray(g.publish()["elevation"], float)
tas = np.asarray(tr.ground.now["tas"], float)
gdd5 = np.asarray(tr.ground.now["gdd5"], float)
ny, nx = E.shape
cell, reach = 100.0, 2000.0
dirs = {"N": (-1, 0), "NE": (-1, 1), "E": (0, 1), "SE": (1, 1), "S": (1, 0), "SW": (1, -1), "W": (0, -1), "NW": (-1, -1)}
sector = {}
for k, (dy, dx) in dirs.items():
    step = cell * np.hypot(dy, dx)
    best = np.zeros_like(E)
    for i in range(1, int(reach / step) + 1):
        sh = np.full_like(E, np.nan)
        ys, xs = slice(max(0, -dy * i), ny - max(0, dy * i)), slice(max(0, -dx * i), nx - max(0, dx * i))
        yt, xt = slice(max(0, dy * i), ny - max(0, -dy * i) if max(0, -dy * i) else ny), slice(max(0, dx * i), nx - max(0, -dx * i) if max(0, -dx * i) else nx)
        sh[ys, xs] = E[yt, xt]
        ang = np.degrees(np.arctan2(sh - E, i * step))
        best = np.fmax(best, np.nan_to_num(ang, nan=0.0))
    sector[k] = best  # skyline angle, negative counted 0
topex = sum(sector.values())
ZONE = 5.0  # Quine & White 1993 Fig. 1 at Rannoch (NN 258 754): between the 4 and 5 lines
elev_s = 0.0173 * np.maximum(E, 0)  # Fig. 2, DAMS line: 2.6 at 150 m (Table 4)
topex_s = np.interp(topex, [0, 20, 40, 60, 100], [8.8, 5.2, 2.2, 0.3, 0.0])  # Fig. 3, DAMS curve, read off
C = {"N": 49, "NE": -19, "E": -17, "SE": 48, "S": 27, "SW": -63, "W": -59, "NW": 34}  # Table 2A
aspect = sum(sector[k] * C[k] for k in C) / 1000
funnel = 0.1074 * np.sqrt((sector["N"] - sector["E"] + sector["S"] - sector["W"]) ** 2 + (sector["NE"] - sector["SE"] + sector["SW"] - sector["NW"]) ** 2)
dams = ZONE + elev_s + topex_s + aspect + funnel
days = np.array([31, 28.25, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31])
at5_month = (np.maximum(tas - 5.0, 0) * days).sum(-1)
from weald.processes import water
import jax.numpy as jnp
forclim = np.asarray(water.forclim_degree_days(jnp.asarray(tas), xp=jnp))
land = E > 0
for b in (300, 500, 650, 750, 900):
    s = land & (np.abs(E - b) < 50)
    q = lambda a: round(float(np.median(a[s])), 1)
    print(f"{b} m: AT5 field (wold gdd5) {q(gdd5)}, plain monthly sum {q(at5_month)}, ForClim 1994 {q(forclim)} | DAMS {q(dams)} (topex {q(topex)}, elev {q(elev_s)}, topex score {q(topex_s)}, aspect+funnel {q(aspect + funnel)}) 10-90% {np.percentile(dams[s], [10, 90]).round(1).tolist()}")
np.savez("dams.npz", dams=dams.astype("f4"), at5=gdd5.astype("f4"), elev=E.astype("f4"), topex=topex.astype("f4"))
