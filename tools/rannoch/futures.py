"""Rannoch from today's cover under a held number of deer (tree-lib reports/rannoch-futures.md).
uv run --no-sync python tools/rannoch/futures.py check SEED [YEARS] [GROWN]     wights' 138 again on our trees: no bog, our own wild wood where the map has wood, its seed; deer 0, 2, 5, 10
uv run --no-sync python tools/rannoch/futures.py run SEED mapped [YEARS]        from the map's kinds of wood, on mapped peat (dry or wet: wold's two bounds, dropped 26 Dec)
BOGWOOD=thin: pine and birch live on bog at a tenth of their growth, A GUESS (weald's wet_slope hard, wet_slope_guess 0.1); unless given no tree lives on it. Weald's tree line stands always: tallest height by exposure, growth by warmth and wind with no floor.
STAGE=hill or lowland: weald's seedlings of every kind, year by year to 1.3 m, bitten by the deer, in place of one number of years. BRACKEN=stays: bracken keeps the ground it has when the deer come and has none on bog (wights 148). BRACKEN=mended: weald as it is from a95d6a7; BRACKEN=nobog: that, and none on bog, whose water our yearly weather may tell as less than full, where weald bars it by wetness alone.
HOLDS=0 takes off what is on by default (orch, 26 December): weald's ground plants hold seedlings back, by the share weald itself takes off establishment where trees and ground plants grow in one model (gl_est, its last whole year).
ENTRY=low or high: young trees come by the seed that lands (weald 1d28e7b), at that end of the field counts, in place of a flat 3.6 a hectare a year for any kind and seed. The counts hold their turf, deaths and waiting, so the ground plants' hold is taken over TURF.
SLOW=hold: young pines keep the pace by height of the wild pines marked at Mar Lodge (weald seedling_pace), 18 years to 1.3 m on the hill in place of 9.
DRAINED=1: plantation on mapped peat stands on drained ground, the hill soil it would have were no bog laid there; native wood and open ground on peat stay bog.
BOXES=1: every setting of the trees is weald's preset for boxes (weald.run.boxes, its hash told in the head), with ENTRY, STAGE and BOGWOOD as its named ends; it needs SINGLE and STORMS.
START=fair: today's woods set down by trunk area in weald's own sizes, native wood on 11 hectares in 16 and the rest left as gaps; else to 70 % cover. STORMS=1: wold's gusts and weald's gales, a stand's own luck in each (storm_spread 0.25), in place of clearing a stand at random once in 300 years.
SINGLE=1: every tree by itself, singles.py.
PACE=12: years from seed to 1.3 m where nothing bites, 6 unless given. HARD=1: birch, willow, aspen and juniper die in shade by weald's hard pair. DEER="0 2": these numbers alone.
To {check,run3}/SEED[-BOG][-thin][-paceN][-hard][-STAGE]-BRACKEN[-holds][-single][-seedENTRY][-storms][-fair][-slowSLOW][-drained][-boxes]-DEER.npz; run/ and run2/ hold earlier goes: no tree line, and in run/ seed from past the edge was assumed"""

import json
import os
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import jax.numpy as jnp
import numpy as np

from palimpsest.build import build
from palimpsest.models import drift, floor
from palimpsest.models import trees as rules
from weald.processes import rates
from wights import browse

HOME = Path(os.environ.get("RANNOCH", "rannoch")).expanduser()
MAP = Path("cover-today-100m-wider.npz").expanduser()
BOX, CHECK = (253000, 749000, 264000, 760000), (253300, 749300, 263200, 759200)  # the second is wights' square to the hectare
WOOD = {"broadleaf": [("birch", 5, (10, 80)), ("rowan", 2, (10, 60)), ("willow", 2, (10, 50)), ("aspen", 1, (10, 80))], "native_pine": [("pine", 1, (20, 200))],
        "native_planted": [("pine", 1, (10, 40)), ("birch", 1, (10, 40))], "plantation": [("pine", 1, (15, 50))]}  # which trees and ages, and how thick: ours, for the map tells none
DBH = (4.0, 13.5, 30.0, 50.0, 70.0)  # cm, the middles of weald's 1-7, 7-20, 20-40, 40-60 and over 60
SIZES = {"pine": (19, 66, 105, 50, 0), "birch": (33, 53, 54, 55, 0)}  # stems a hectare of weald's own stands grown from bare to 100 years (weald, 26 December: Breckland weather, one seed); other broadleaves take birch's
YOUNG = (300, 900, 60, 0, 0)  # and of planted wood of 10 to 50 years, ours, a guess
FAIRLY = {"broadleaf": (11.0, 11 / 16), "native_pine": (22.0, 11 / 16), "native_planted": (15.0, 1.0), "plantation": (25.0, 1.0)}  # m2 of trunk a hectare where wood stands, and the share of hectares it stands on; the planted two are guesses
HEIGHTS = np.array(rates.SEEDLING_EDGES[1:]) - 0.05  # m, the middle of each class of seedlings
COVER = 70  # % under crowns
DEER = tuple(float(v) for v in os.environ.get("DEER", "0 2 5 10").split())
THIN = os.environ.get("BOGWOOD", "") == "thin"
PACE, HARD = float(os.environ.get("PACE", 6)), bool(os.environ.get("HARD"))
STAGE, BRACKEN = os.environ.get("STAGE", ""), os.environ.get("BRACKEN", "")
STAYS = BRACKEN == "stays"
SINGLE = os.environ.get("SINGLE", "") == "1"
BOXES, PRESET = os.environ.get("BOXES", "") == "1", []
SLOW, DRAINED = os.environ.get("SLOW", ""), os.environ.get("DRAINED", "") == "1"
ENTRY, STORMS, FAIR = os.environ.get("ENTRY", ""), os.environ.get("STORMS", "") == "1", os.environ.get("START", "") == "fair"
HOLDS = os.environ.get("HOLDS", "1") == "1"
assert BRACKEN in ("stays", "mended", "nobog"), "from weald a95d6a7 on, say BRACKEN=mended, nobog or stays"
LINE = 0.0  # the tree line's strength, -1 to 1: two points of windiness either way, and the height and growth the wind leaves by a power of 0.7 to 1.3; a guess
STEP = 5  # years between the frames kept
REACH = 1.0  # times weald's distance of near seed
PICK = "scottish"  # what deer pick among trees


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


def outside(trees, crown):
    """Seeds a m2 a year from the wood mapped within 3 km past the box, thick as the box's own of its kind, plantation silent; what the map does not know (kept ground north of the box) sends none.
    crown: m2 a hectare by kind of wood and tree. The reach of each pair is worked out once and kept."""
    lib = trees.runner.lib.arrays(("disp_m", "seed_m2"))
    file = HOME / f"outside{'' if REACH == 1 else f'-{REACH:.3f}'}.npz"
    pairs = [(k, t) for k in WOOD if k != "plantation" for t, *_ in WOOD[k]]
    if not file.exists():
        with np.load(MAP) as z:
            wood = np.stack([z[k] for k in WOOD])
        first, on, got = np.nan_to_num(wood, nan=-1).argmax(0), wood.sum(0) >= 0.5, {}
        for k, t in pairs:
            i = [trees.taxa.index(t)]
            got[f"{k}/{t}"] = drift.ring((110, 110), 100, (on & (first == list(WOOD).index(k)))[..., None] * 1.0, 100, np.asarray(lib["disp_m"])[i], np.asarray(lib["seed_m2"])[i])[..., 0]
        np.savez(file, **got)
    out = np.zeros((110, 110, len(trees.taxa)))
    with np.load(file) as z:
        for k, t in pairs:
            out[..., trees.taxa.index(t)] += z[f"{k}/{t}"] * crown[k][trees.taxa.index(t)]
    return out


def tree_line():
    """Weald's tree line, and the exposure of each hectare it stands on, both as in its own Rannoch runs (weald 896f684; dams.py: windiness by Quine & White 1993, share of the zone's growth by Worrell 1987)."""
    rules.TODAY |= {"exposure_height": True, "esc_climate": True, "esc_floor": False}
    with np.load(HOME / "exposure.npz") as z:
        by_cell = {"dams": z["dams"] + 2 * LINE, "gyc_share": z["gyc_share"] ** (1 + 0.3 * LINE)}
    was = rules.BoardGround.forcing

    def forcing(self, years):
        out = was(self, years)
        return out | {k: np.broadcast_to(v, (len(years), *v.shape)) for k, v in by_cell.items()}

    rules.BoardGround.forcing = forcing


def by_seed():
    """Young trees by the seed that lands, each kind by its own field counts."""
    if ENTRY not in ("low", "high"):
        raise SystemExit(f"ENTRY is low or high, not {ENTRY}")
    rules.TODAY |= {"establishment": "counted_young", "entry_cap": "none", "young_end": ENTRY, "count_once": True}


def preset():
    """weald's settings for boxes, in place of ours."""
    import singles
    from weald.run import boxes

    if not (SINGLE and STORMS and HOLDS) or HARD or SLOW:
        raise SystemExit("BOXES is single trees under storms with the ground plants' hold, and no setting of our own")
    cfg, name = boxes.boxes(young_end=ENTRY, seedling_end=STAGE, bog="thin" if THIN else "none", drought_slopes="runs")
    ours = {k: cfg.pop(k) for k in ("dispersal", "support_m", "disturbance", "drought_slopes", *singles.EACH)}  # told to weald by our own trees
    if ours != {"dispersal": "two_dt", "support_m": rules.REACH, "disturbance": "storm", "drought_slopes": "runs"} | singles.EACH:
        raise SystemExit(f"our trees tell weald otherwise than its boxes: {ours}")
    was = {k: rules.TODAY[k] for k in rules.TODAY.keys() - cfg.keys()}
    if was:
        raise SystemExit(f"settings of ours the preset does not hold: {was}")
    changed = {k: (rules.TODAY.get(k), v) for k, v in cfg.items() if rules.TODAY.get(k) != v}
    print(name, "| other than ours:", changed, flush=True)
    rules.TODAY |= cfg
    PRESET.append(name)


def drained():
    """No bog is laid under today's plantations."""
    from palimpsest.models import bog

    was = bog.Bog.__init__

    def init(self, which, box, shape):
        was(self, which, box, shape)
        c = cover(box)
        wood = np.stack([c[k] for k in WOOD])
        self.peat = np.where((wood.sum(0) >= 0.5) & (wood.argmax(0) == list(WOOD).index("plantation")), 0.0, self.peat)

    bog.Bog.__init__ = init


def seedlings_stand():
    """weald grows its seedlings by the year (weald 425a46a). What the deer take of every kind they take of its seedlings too, which are then not thinned again as they come through, as wights' own runs have it (wights a8d6b34, arena.py)."""
    if STAGE not in ("hill", "lowland"):
        raise SystemExit(f"STAGE is hill or lowland, not {STAGE}")
    rules.TODAY |= {"seedling_stage": True, "seedling_end": STAGE} | ({"seedling_pace": SLOW} if SLOW else {})
    was = rules.BoardGround.forcing

    def forcing(self, years):
        out = was(self, years)
        if "browse_lost" not in out:
            return out
        each = (*out["browse_lost"].shape, len(HEIGHTS))
        return out | {"est_scale": np.ones_like(out["est_scale"])} | {to: np.broadcast_to(out[of][..., None], each) for to, of in (("seedling_bitten", "browse_lost"), ("seedling_killed", "browsed"))}

    rules.BoardGround.forcing = forcing


def eaten_too(trees, deer):
    """The deer find weald's own seedlings, by kind and height, where they were reckoned from those that came through."""
    was, tell = deer._greet, trees.publish
    count = trees.seedlings_ha if SINGLE else lambda: np.asarray(trees.trees["sdl"], float).sum(2) / trees.grid.cell_ha
    last = [count()]

    def publish():
        last[0] = count()
        return tell()

    def greet(fields):
        was(fields | {"recruits": np.zeros_like(fields["recruits"])})
        deer.came[:] = 0
        deer.offer = deer.offer + browse.BITE * browse.SEEDLING_LEAF * (last[0] * (HEIGHTS / 0.5) ** 1.5).sum(-1)  # wights' browse.seedlings_offer
        deer.food.browse = deer.offer.sum(-1)
        deer.food.lay(deer.crowns, deer.air)

    trees.publish, deer._greet = publish, greet


def plants_hold(trees, deer):
    """What the ground plants leave of the trees' establishment, by kind of ground, told with the deer's own fields."""
    if trees.stands != deer.floor.ground.stands:
        raise SystemExit("the trees' stands are not the ground plants'")
    was, step = trees.ground.forcing, trees.run
    kept = [None]

    def run(t0, t1, fields):
        kept[0] = np.array(deer.floor.state["gl_est"], float)
        return step(t0, t1, fields)

    def forcing(years):
        out = was(years)
        return out if kept[0] is None else out | {"est_scale": out["est_scale"] * kept[0][None, ..., None] / (rules.rates.entry_ground_ref(trees.taxa) if ENTRY else 1.0)}  # none yet: the trees are only being set down

    trees.ground.forcing, trees.run = forcing, run
    trees.held_back = kept


def bracken_held(stays):
    """Bracken never on bog; stays: elsewhere only where it stood when the deer came."""
    was = floor.Floor._month

    def month(self, y, m, much):
        k = list(self.runner.model.gl_names).index("bracken")
        here = np.array(self.state["gl_here"][..., k])
        if stays and y >= 0:
            self.stood = getattr(self, "stood", here)
            here = self.stood
        on = here * np.array([c.name != "bog" for c in self.ground.classes])
        s, gone = self.state, jnp.asarray(on == 0)
        self.state = s | {"gl_here": s["gl_here"].at[..., k].set(jnp.asarray(on, s["gl_here"].dtype))} | {q: s[q].at[..., k].set(jnp.where(gone, 0.0, s[q][..., k])) for q in ("gl_live", "gl_dead", "gl_ref")}
        return was(self, y, m, much)

    floor.Floor._month = month


def seed_from(trees, amount):
    trees.arriving = trees.ground.seed_in = amount.astype("f4")


def silent(trees, where):
    """No seed leaves these cells, (rows, columns, trees). Before the first year is worked."""
    m, keep = trees.runner.model, jnp.asarray(~where, "f4")[:, :, None, :]
    was = m.seed_density
    m.seed_density = lambda seeds, area, tiled=None: was(seeds * keep, area, tiled)


def set_down(trees, on, kind, mix):
    """This kind of wood by trunk area, the same trees on the same hectares in every run."""
    area, there = FAIRLY[kind]
    rng = np.random.default_rng([20261226, list(WOOD).index(kind)])
    on = on & (rng.random(on.shape) < there)
    frac = np.asarray(trees.trees["frac"], float) * [not c.treeless for c in trees.classes]
    put, total = {}, sum(n for _, n, _ in mix)
    for what, part, _ in mix:
        size = np.array(YOUNG if kind in ("native_planted", "plantation") else SIZES.get(what, SIZES["birch"]), float)
        size *= area * part / total / (size * np.pi * (np.array(DBH) / 200) ** 2).sum()
        t = trees.taxa.index(what)
        line, tall, _ = trees._classes(t)
        for d, n in zip(DBH, size, strict=True):
            if n:
                stems = np.floor(n * frac * on[..., None] + rng.random(frac.shape) * (frac * on[..., None] > 0))
                trees.trees, moved = trees.runner.plant(trees.trees, what, stems, float(np.interp(d, line, tall)), dbh=d)
                put[what] = put.get(what, 0) + int(np.asarray(moved).sum(dtype=float))
    trees.seen = trees._see()
    return {"ha": int(on.sum()), "planted": put}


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
            if FAIR:
                did[kind] = set_down(trees, on, kind, mix)
                continue
            did[kind] = trees.paint(on.astype(float), {}, dict(mode="replace", amount=dict(cover=COVER), mix=[dict(what=t, share=n, ages=list(a)) for t, n, a in mix]))
        state = trees.trees
        none = np.zeros((*dry.shape, len(trees.taxa)), bool)
        none[kept & (first == list(WOOD).index("plantation")), trees.taxa.index("pine")] = True
        now = trees.crown_m2()
        crown = {k: now[kept & (first == i)].mean(0) for i, k in enumerate(WOOD)}
        coming = outside(trees, crown)
        told = json.dumps(dict(set_down=did, seeds_a_m2_from_outside={t: round(float(v), 4) for t, v in zip(trees.taxa, coming[dry].mean(0), strict=True) if v > 0}))
    return {k: np.asarray(v) for k, v in state.items()}, part(w, "water").state(), dry & ~kept & ~(c["felled"] >= 0.5), kept, coming, none, told


def one(box, seed, bog, start, held, years):
    state, water, open_, kept, coming, none, told = start
    make = lambda: world(box, seed, bog=bog, deer=0, held=held, browsing=PICK, floor="weald", disturbance="storm" if STORMS else "reset")  # noqa: E731
    if SINGLE:
        import singles

        w = singles.world(make)
    else:
        w = make()
    trees, deer = part(w, "trees"), part(w, "deer")
    seed_from(trees, coming)
    if STAGE:
        eaten_too(trees, deer)
    if HOLDS:
        plants_hold(trees, deer)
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
        rows.append(dict(cover=out["cover"], crown=trees.crown_m2() / 1e4, tall=np.where(out["young_height"] >= 2, out["young_stems"], 0).sum(-1), deer=deer.herd.n / walk, basal=trees.seen["ba"].sum(-1), stems=trees.seen["stems"]))
        if SINGLE:
            by, first = trees.trunks()
            rows[-1] |= dict(kinds=by, first=first, lost=trees.lost.copy())
        if not np.isfinite(rows[-1]["cover"]).all():
            raise SystemExit(f"not a number at year {y}")
    g = part(w, "ground")
    f = g.publish()
    c = cover(box)
    was = np.where(kept, np.stack([c[k] for k in WOOD]).argmax(0), -1)
    return dict(was=was, was_names=np.array(list(WOOD)), causes=np.array(singles.CAUSES if SINGLE else ()), years=np.arange(0, years + 1, STEP), taxa=np.array(trees.taxa), open=open_, wood=kept, bog=g.bog.on if g.bog else np.zeros_like(open_), height=f["elevation"], slope=g.steepness(),
                head=json.dumps(dict(seed=seed, bog=bog, held=held, pace=PACE, hard=HARD, thin=THIN, tree_line=True, stage=STAGE, bracken=BRACKEN, holds=HOLDS, single=SINGLE, entry=ENTRY, turf=dict(rules.rates.ENTRY_GROUND_REF) if ENTRY and HOLDS else None, preset=(PRESET or [None])[0], storms=STORMS, fair_start=FAIR, slow_pine=SLOW or None, plantation_drained=DRAINED, start=told, label=g.bog.label if g.bog else "", versions={k: str(v)[:12] for k, v in w.settings["versions"].items()}))) \
        | ({"full": np.array(trees.full)} if SINGLE else {}) | {k: np.stack([r[k] for r in rows]).astype("f4") for k in rows[0]}


def main(what, seed, *more):
    t0, seed, check = time.time(), int(seed), what == "check"
    browse.SEEDLING_YEARS = PACE  # read anew at every use
    if HARD:
        rules.TODAY["young_shade_light"] = (0.30, 3.0)
    if THIN:
        rules.TODAY |= {"wet_slope": "hard", "wet_slope_guess": 0.1}
    if not check:
        tree_line()
    if STAGE:
        seedlings_stand()
    if ENTRY:
        by_seed()
    if DRAINED:
        drained()
    if STORMS:
        rules.TODAY |= {"storm_spread": 0.25}
    if BOXES:
        preset()
    if BRACKEN != "mended":
        bracken_held(STAYS)
    box, bog, more = (CHECK, "", more) if check else (BOX, more[0], more[1:])
    years, grown = int(more[0]) if more else 100, int(more[1]) if len(more) > 1 else 600
    out = HOME / ("run3" if what == "run" else what)
    out.mkdir(parents=True, exist_ok=True)
    start = begun(box, seed, bog, grown if check else 0)
    print(f"{what} {seed} {bog}: start in {time.time() - t0:.0f} s; {start[2].sum()} open cells, {start[3].sum()} of wood; {start[-1]}", flush=True)
    name = "-".join([str(seed), *([bog] if bog else []), *(["thin"] if THIN else []), *([f"pace{PACE:g}"] if PACE != 6 else []), *(["hard"] if HARD else []), *([STAGE] if STAGE else []), BRACKEN, *(["holds"] if HOLDS else []), *(["single"] if SINGLE else []), *([f"seed{ENTRY}"] if ENTRY else []), *(["storms"] if STORMS else []), *(["fair"] if FAIR else []), *([f"slow{SLOW}"] if SLOW else []), *(["drained"] if DRAINED else []), *(["boxes"] if BOXES else [])])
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
