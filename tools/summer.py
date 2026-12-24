"""Do fires in broadleaves in leaf matter to a wood? The same kept wood, weather and fires started, with leafy at 0.2 and at 0.

  uv run python tools/summer.py run NAME [YEARS] [STARTS]    both arms from the start NAME (palimpsest.starts), kept in runs/summer
  uv run python tools/summer.py tell NAME...
All fires share one dryness (fire.BUILDUP), so neither arm shows what a great drought does."""

import json
import sys
import time

import numpy as np

from palimpsest import history, starts
from palimpsest.build import build
from palimpsest.parts import YEAR

ARMS = (0.2, 0.0)


def run(name, years=60, often=10.0):
    t0, out = time.time(), dict(name=name, years=int(years), starts=float(often), arms={})
    base = starts.settings(name) | {"seed": starts.head(name)["seed"], "deer": -1, "disturbance": "fire", "starts": float(often)}
    for leafy in ARMS:
        w = build(base | {"leafy": leafy})
        trees, fire = (next(p for p in w.parts if p.name == n) for n in ("trees", "fire"))
        land, fires, ba = w.grid.land, [], {}
        for y in range(int(years) + 1):
            if y:
                w.advance(y * YEAR)
                fires += [(y, f["month"], round(f["ha"], 2)) for f in fire.last]
            if y % 10 == 0 or y == int(years):
                ba[y] = np.round(trees._see()["ba"][land].mean(0), 4).tolist()
        out["arms"][leafy] = dict(fires=fires, ba=ba, started=int(fire.book[0]))
        print(f"{name} leafy {leafy}: {len(fires)} of {int(fire.book[0])} fires took, {sum(f[2] for f in fires):.0f} ha, basal area {sum(ba[int(years)]):.2f}, {time.time() - t0:.0f} s", flush=True)
    out |= dict(taxa=trees.taxa, km2=float(land.sum() * w.grid.cell_ha / 100), versions=w.settings["versions"])
    path = history.ROOT / "summer" / f"{name}.json"
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(out))


def tell(*names):
    for r in (json.loads((history.ROOT / "summer" / f"{n}.json").read_text()) for n in names):
        a, b = (r["arms"][str(v)] for v in ARMS)
        ha = lambda x, leaf: sum(f[2] for f in x["fires"] if (5 <= f[1] <= 10) == leaf)  # noqa: E731
        n = str(r["years"])
        p, q = np.array(a["ba"][n]), np.array(b["ba"][n])
        most = np.argmax(np.abs(q - p))
        print(f"{r['name']}: {r['starts']:g} starts per 100 km2 a year, {n} years. In leaf {ha(a, True):.0f} ha burned at 0.2 and {ha(b, True):.0f} at 0; rest of the year {ha(a, False):.0f} and {ha(b, False):.0f}. "
              f"Basal area {p.sum():.2f} and {q.sum():.2f}, {100 * (q.sum() / p.sum() - 1):+.2f} %; most moved {r['taxa'][most]} {q[most] - p[most]:+.3f}")


if __name__ == "__main__":
    {"run": run, "tell": tell}[sys.argv[1]](*sys.argv[2:])
