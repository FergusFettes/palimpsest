"""Rannoch from today's cover under a held number of deer (tree-lib reports/rannoch-futures.md).
uv run --no-sync python tools/rannoch/futures.py check SEED [YEARS] [GROWN]     wights' 138 again on our trees: no bog, our own wild wood where the map has wood, its seed; deer 0, 2, 5, 10
uv run --no-sync python tools/rannoch/futures.py run SEED dry|wet [YEARS]       from the map's kinds of wood, on one bound of bog
PACE=12: years from seed to 1.3 m where nothing bites, 6 unless given. HARD=1: birch, willow, aspen and juniper die in shade by weald's hard pair. DEER="0 2": these numbers alone.
To {check,run}/SEED[-BOG][-paceN][-hard]-DEER.npz"""

import json
import os
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import jax.numpy as jnp
import numpy as np

from palimpsest.build import build
from palimpsest.models import drift
from palimpsest.models import trees as rules

HOME = Path(os.environ.get("RANNOCH", "rannoch")).expanduser()
MAP = Path("cover-today-100m.npz").expanduser()
BOX, CHECK = (253000, 749000, 264000, 760000), (253300, 749300, 263200, 759200)  # the second is wights' square to the hectare
WOOD = {"broadleaf": [("birch", 5, (10, 80)), ("rowan", 2, (10, 60)), ("willow", 2, (10, 50)), ("aspen", 1, (10, 80))], "native_pine": [("pine", 1, (20, 200))],
        "native_planted": [("pine", 1, (10, 40)), ("birch", 1, (10, 40))], "plantation": [("pine", 1, (15, 50))]}  # which trees and ages, and how thick: ours, for the map tells none
COVER = 70  # % under crowns
DEER = tuple(float(v) for v in os.environ.get("DEER", "0 2 5 10").split())
PACE, HARD = float(os.environ.get("PACE", 6)), bool(os.environ.get("HARD"))
STEP = 5  # years between the frames kept


def part(w, name):
    return next(p for p in w.parts if p.name == name)


def cover(box):
    with np.load(MAP) as z:
        head = json.loads(str(z["head"]))
        x0, _, _, y1 = head["box"]
        cut = slice((y1 - box[3]) // 100, (y1 - box[1]) // 100), slice((box[0] - x0) // 100, (box[2] - x0) // 100)
        return {k: z[k][cut].astype(float) for k in head["kinds"]}


def world(box, seed, **more):
    return build(dict(world="place", box=list(box), size=100, name="Rannoch", precision="float32", seed=seed) | more)


def seed_from(trees, amount):
    trees.arriving = trees.ground.seed_in = amount.astype("f4")


def silent(trees, where):
    """No seed leaves these cells, (rows, columns, trees). Before the first year is worked."""
    m, keep = trees.runner.model, jnp.asarray(~where, "f4")[:, :, None, :]
    was = m.seed_density
    m.seed_density = lambda seeds, area, tiled=None: was(seeds * keep, area, tiled)


def begun(box, seed, bog, grown):
    """The state all deer numbers start from: trees, water, the open cells, seed from outside, and cells that give none."""
    c = cover(box)
    w = world(box, seed, bog=bog, deer=-1)
    trees, dry = part(w, "trees"), w.grid.land & (c["water"] < 0.5)
    wood, none = sum(c[k] for k in WOOD), None
    if grown:  # as wights' 129 and 138: our wild wood, kept on as many whole cells as the map has wood
        w.advance(12 * grown)
        share = float((wood * dry).sum() / ((1 - c["water"]) * dry).sum())
        kept = np.zeros(dry.shape, bool)
        kept.flat[np.argsort(-np.where(dry, wood, -1.0), axis=None, kind="stable")[: round(share * dry.sum())]] = True
        s = trees.trees
        state = s | {k: s[k] * kept.reshape(kept.shape + (1,) * (s[k].ndim - 2)).astype(s[k].dtype) for k in ("n", "slow") if k in s}
        coming, told = trees.arriving * share, f"wild wood of {grown} years kept on {share:.2f} of the land"
    else:
        kept, first = dry & (wood >= 0.5), np.stack([c[k] for k in WOOD]).argmax(0)
        did = {}
        for i, (kind, mix) in enumerate(WOOD.items()):
            on = kept & (first == i)
            did[kind] = trees.paint(on.astype(float), {}, dict(mode="replace", amount=dict(cover=COVER), mix=[dict(what=t, share=n, ages=list(a)) for t, n, a in mix]))
        state = trees.trees
        none = np.zeros((*dry.shape, len(trees.taxa)), bool)
        none[kept & (first == list(WOOD).index("plantation")), trees.taxa.index("pine")] = True
        crown = (trees.crown_m2() * ~none)[dry].sum(0) / 1e4 / dry.sum()  # of the land, by tree, but for the plantations'
        lib = trees.runner.lib.arrays(("disp_m", "seed_m2"))
        how = dict(edges=["north", "east", "south", "west"], amount=dict(cover=100 * crown.sum()), mix={t: float(v) for t, v in zip(trees.taxa, crown, strict=True) if v > 0})
        coming, told = drift.arriving(w.grid, trees.taxa, lib["disp_m"], lib["seed_m2"], how), json.dumps(dict(set_down=did, beyond_the_edge=how))
    return {k: np.asarray(v) for k, v in state.items()}, part(w, "water").state(), dry & ~kept & ~(c["felled"] >= 0.5), kept, coming, none, told


def one(box, seed, bog, start, held, years):
    state, water, open_, kept, coming, none, told = start
    w = world(box, seed, bog=bog, deer=0, held=held, browsing="scottish", floor="weald")
    trees, deer = part(w, "trees"), part(w, "deer")
    seed_from(trees, coming)
    if none is not None:
        silent(trees, none)
    trees.take(SimpleNamespace(trees={k: jnp.asarray(v) for k, v in state.items()}))
    part(w, "water").load({k: v.copy() for k, v in water.items()})
    w.show(part(w, "water")), w.show(trees)
    deer.resettle({k: w.board.now(k) for k in deer.reads})
    walk = deer.herd.land.walkable.sum() / 100
    if held:
        deer.turn("release", round(1.2 * held * walk))
    rows = []
    for y in range(0, years + 1, STEP):
        if y:
            w.advance(w.t + 12 * STEP)
        out = trees.publish()
        rows.append(dict(cover=out["cover"], crown=trees.crown_m2() / 1e4, tall=np.where(out["young_height"] >= 2, out["young_stems"], 0).sum(-1), deer=deer.herd.n / walk))
        if not np.isfinite(rows[-1]["cover"]).all():
            raise SystemExit(f"not a number at year {y}")
    g = part(w, "ground")
    f = g.publish()
    return dict(years=np.arange(0, years + 1, STEP), taxa=np.array(trees.taxa), open=open_, wood=kept, bog=g.bog.on if g.bog else np.zeros_like(open_), height=f["elevation"], slope=g.steepness(),
                head=json.dumps(dict(seed=seed, bog=bog, held=held, pace=PACE, hard=HARD, start=told, label=g.bog.label if g.bog else "", versions={k: str(v)[:12] for k, v in w.settings["versions"].items()}))) \
        | {k: np.stack([r[k] for r in rows]).astype("f4") for k in rows[0]}


def main(what, seed, *more):
    from wights import browse

    browse.SEEDLING_YEARS = PACE  # read anew at every use
    if HARD:
        rules.TODAY["young_shade_light"] = (0.30, 3.0)
    t0, seed, check = time.time(), int(seed), what == "check"
    box, bog, more = (CHECK, "", more) if check else (BOX, more[0], more[1:])
    years, grown = int(more[0]) if more else 100, int(more[1]) if len(more) > 1 else 600
    out = HOME / what
    out.mkdir(parents=True, exist_ok=True)
    start = begun(box, seed, bog, grown if check else 0)
    print(f"{what} {seed} {bog}: start in {time.time() - t0:.0f} s; {start[2].sum()} open cells, {start[3].sum()} of wood; {start[-1]}", flush=True)
    name = "-".join([str(seed), *([bog] if bog else []), *([f"pace{PACE:g}"] if PACE != 6 else []), *(["hard"] if HARD else [])])
    for held in DEER:
        r = one(box, seed, bog, start, held, years)
        part_ = out / f".{name}-{held:g}.part.npz"
        np.savez_compressed(part_, **r)
        part_.rename(out / f"{name}-{held:g}.npz")
        o = r["open"]
        top = r["tall"][-1][o].mean(0)
        print(f"  held {held:g}: stood {r['deer'][-1]:.1f}; past 2 m {top.sum():.0f} a ha; wooded {(r['cover'][-1][o] >= 0.2).mean():.3f} (first {(r['cover'][0][o] >= 0.2).mean():.3f}); "
              + ", ".join(f"{r['taxa'][i]} {top[i]:.1f}" for i in np.argsort(-top)[:6]) + f"; {time.time() - t0:.0f} s", flush=True)


if __name__ == "__main__":
    main(*sys.argv[1:])
