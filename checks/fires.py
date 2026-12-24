"""Fires of many years on real ground under a cover held fixed, in the recorded weather of 2009 to 2020."""

import hashlib
import pickle

import numpy as np

from palimpsest.build import build
from palimpsest.models import engine, fire
from palimpsest.models.cuts import HOME
from palimpsest.parts import YEAR

COVERS = {"open": (0.0, 0.0), "pine": (0.9, 0.0), "broadleaf": (0.0, 0.9)}
FIRST, YEARS, ROUNDS, SEEDS, STARTS = 2009, 12, 16, range(5, 13), 100.0


def many(place: str, cover: str) -> list[dict]:
    """Every fire that took: month and hectares. Kept by the code that made it."""
    code = b"".join(open(m.__file__, "rb").read() for m in (fire, engine)) + open(__file__, "rb").read()
    kept = HOME / "checks" / f"fires-{place}-{cover}-{hashlib.sha256(code).hexdigest()[:12]}.pkl"
    if kept.exists():
        return pickle.loads(kept.read_bytes())
    w = build(dict(world=place, size=250, disturbance="fire", begins=FIRST))
    p = {x.name: x for x in w.parts}
    needle, broad = COVERS[cover]
    now = {k: np.array(w.board.now(k)) for k in p["fire"].reads} | {"cover_needle": np.full(w.grid.shape, needle), "cover_broad": np.full(w.grid.shape, broad)}
    crowns = np.full(p["water"].shape, needle + broad)
    years = []
    for y in range(YEARS):
        p["water"].accept(crowns)
        made = p["water"].year(y, {k: w.board.now(k) for k in ("tas", "pr", "pet")})
        years.append(now | {f"year_{k}": made[k] for k in ("tas", "pr", "wetness")})
    out = []
    for seed in SEEDS:
        f = fire.Fire(p["fire"].classes, STARTS, True, True)
        f.start(w.grid, seed)
        f.begin(years[0])
        for y in range(YEARS * ROUNDS):
            f.run(y * YEAR, (y + 1) * YEAR, years[y % YEARS])
            out += [dict(month=x["month"], ha=x["ha"], year=FIRST + y % YEARS, seed=seed) for x in f.last]
    kept.parent.mkdir(parents=True, exist_ok=True)
    kept.write_bytes(pickle.dumps(out))
    return out
