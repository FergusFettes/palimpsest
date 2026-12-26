"""What matters at Rannoch: every guess drawn at once, a run and a seed to each draw (tree-lib reports/rannoch-what-matters.md).
what.py one N                one draw by its number; to $RANNOCH/what/N.npz
SET='{"growth": 1}' puts a guess where it is wanted
what.py tell                 the ranking and the bands
what.py draw N               print a draw"""

import json
import os
import sys
import time

import numpy as np

SEED = 20261226
NAMES = ("deer", "seedling_years", "growth", "seed_reach", "peat_m", "bog_trees", "hard_shade", "hainich", "one_day")
N = len(NAMES)
KINDS = {"bog_trees": (0.0, 0.1, 0.3)}  # share of growth pine and birch keep on bog; 0: no tree lives there


def draw(i):
    """Draw i: a scrambled Sobol point, so any first few hundred fill the space evenly."""
    from scipy.stats import qmc

    u = qmc.Sobol(len(NAMES), scramble=True, rng=np.random.default_rng(SEED)).random(1 << 13)[i]
    v = dict(zip(NAMES, u.tolist(), strict=True))
    d = v["deer"]
    v["deer"] = d / 0.8 * 12 if d < 0.8 else 12 + (d - 0.8) / 0.2 * 6  # four in five from 0 to 12, one in five from 12 to 18: Rannoch's highest count is 17
    v["seedling_years"] = 6 + 12 * v["seedling_years"]
    v["growth"], v["seed_reach"] = 0.7 * 2 ** v["growth"], 0.5 * 4 ** v["seed_reach"]
    v["peat_m"] = 0.5 * 6 ** v["peat_m"]
    v["bog_trees"] = KINDS["bog_trees"][int(3 * v["bog_trees"])]
    return v | {k: int(v[k] >= 0.5) for k in ("hard_shade", "hainich", "one_day")}


def lay(v):
    """Set a draw's rules, in a process of its own."""
    import futures as F
    import jax.numpy as jnp

    from palimpsest.models import bog as peat
    from palimpsest.models import deer
    from palimpsest.models import trees as rules
    from weald.processes import registry
    from weald.taxa.library import Library
    from weald.taxa.library import load
    from wights import browse

    browse.SEEDLING_YEARS = v["seedling_years"]
    F.PACE, F.PICK, F.REACH = v["seedling_years"], ("scottish", "hainich")[v["hainich"]], v["seed_reach"]
    F.HARD, F.THIN = bool(v["hard_shade"]), bool(v["bog_trees"])
    if v["hard_shade"]:
        rules.TODAY["young_shade_light"] = (0.30, 3.0)
    if v["bog_trees"]:
        rules.TODAY |= {"wet_slope": "hard", "wet_slope_guess": v["bog_trees"]}
    F.tree_line()
    peat.DEPTH = v["peat_m"]
    deer.BODIES["working"] |= {"one_day": v["one_day"]}
    if v["seed_reach"] != 1:
        make = rules.make

        def further(recipe, ground, **more):
            lib = load(recipe.get("taxa", "british15"))
            return make(recipe, ground, lib=Library(lib.name, {n: t | {"disp_m": t["disp_m"] | {"value": t["disp_m"]["value"] * v["seed_reach"]}} for n, t in lib.taxa.items()}), **more)

        rules.make = further
    make_ = rules.make

    def handed(*a, **more):
        run = make_(*a, **more)
        pace = jnp.full(len(run.lib.names), v["growth"], jnp.asarray(run.params["h_max"]).dtype)
        run.model.params0["pace"] = run.params["pace"] = pace
        return run

    rules.make = handed
    if v["growth"] != 1:  # every tree's growth, height and girth, by one number; today's woods are set down as they are
        faster = {}
        rule = registry.get("growth", "optimum_times_reduction")
        fn = rule.fn

        def paced(*a, **k):
            g, r = fn(*a, **k)
            faster["used"] = True
            by = a[3].get("pace", v["growth"])  # handed in with the trees' own numbers, so that every draw runs the same compiled year
            return g * by, r * by

        object.__setattr__(rule, "fn", paced)
        return faster
    return {"used": True}


def one(i, v=None, years=100, to="what"):
    import futures as F

    v, t0 = v or draw(i), time.time()
    used = lay(v)
    bog = "mapped"
    start = F.begun(F.BOX, 1000 + i, bog, 0)
    t1 = time.time()
    r = F.one(F.BOX, 1000 + i, bog, start, v["deer"], years)
    if not used:
        raise SystemExit("the growth pace was not laid")
    out = F.HOME / to
    out.mkdir(parents=True, exist_ok=True)
    keep = [int(np.flatnonzero(r["years"] == y)[0]) for y in (0, 25, 50, 75, 100) if y <= years]
    head = json.loads(str(r["head"])) | {"draw": v, "n": i, "start_s": round(t1 - t0), "run_s": round(time.time() - t1)}
    small = {k: r[k] for k in ("taxa", "open", "wood", "bog", "height")} | {"years": r["years"][keep], "deer": r["deer"], "cover": r["cover"][keep].astype("f2"), "tall": r["tall"][keep].astype("f4"), "head": json.dumps(head)}
    np.savez_compressed(out / f".{i}.part.npz", **small)
    (out / f".{i}.part.npz").rename(out / f"{i}.npz")
    o = r["open"]
    print(f"{i}: {json.dumps(v)} wooded {100 * (r['cover'][-1][o] >= 0.2).mean():.1f} stood {r['deer'][-10:].mean():.1f}; {t1 - t0:.0f} + {time.time() - t1:.0f} s", flush=True)


class Curve:
    """A Gaussian process on the draws, a length to each guess, fitted by likelihood; y is asin(sqrt(share))."""

    def __init__(self, x, y):
        from scipy.optimize import minimize

        self.x, self.mid = x, y.mean()
        self.y = y - self.mid
        first = np.r_[np.zeros(x.shape[1]), np.log(y.var()), np.log(0.05 * y.var())]
        best = min((minimize(self._loss, first + d, method="L-BFGS-B", jac=True, bounds=[(-2.5, 4)] * x.shape[1] + [(-12, 3)] * 2) for d in (0.0, 0.7)), key=lambda r: r.fun)
        self.t = best.x
        self._loss(self.t)

    def _k(self, a, b, t):
        w = np.exp(-t[:-2])
        a, b = a * w, b * w
        return np.exp(t[-2] - 0.5 * np.maximum((a**2).sum(1)[:, None] + (b**2).sum(1)[None] - 2 * a @ b.T, 0))

    def _loss(self, t):
        from scipy.linalg import cho_factor, cho_solve

        n, k = len(self.y), self._k(self.x, self.x, t)
        c = cho_factor(k + (np.exp(t[-1]) + 1e-8) * np.eye(n), lower=True)
        inv = cho_solve(c, np.eye(n))
        a = inv @ self.y
        self.inv, self.a = inv, a
        g = np.outer(a, a) - inv
        d = [-0.5 * (g * k * (self.x[:, i][:, None] - self.x[:, i][None]) ** 2 * np.exp(-2 * t[i])).sum() for i in range(self.x.shape[1])]
        return 0.5 * self.y @ a + np.log(np.diag(c[0])).sum(), np.r_[d, -0.5 * (g * k).sum(), -0.5 * np.exp(t[-1]) * np.trace(g)]

    def __call__(self, x):
        return np.concatenate([self._k(q, self.x, self.t) @ self.a for q in np.array_split(x, max(1, len(x) // 4000))]) + self.mid

    def unseen(self):
        """Each run foretold from all the others."""
        return self.y - self.a / np.diag(self.inv) + self.mid


def unit(v):
    """A draw's guesses, each on 0 to 1."""
    return [v["deer"] / 18, (v["seedling_years"] - 6) / 12, np.log2(v["growth"] / 0.7), np.log(v["seed_reach"] / 0.5) / np.log(4), np.log(v["peat_m"] / 0.5) / np.log(6), {0.0: 0.0, 0.1: 0.5, 0.3: 1.0}[v["bog_trees"]], v["hard_shade"], v["hainich"], v["one_day"]]


def owed(curve, low, high, noise, n=8192):
    """Share of the spread each guess owes with all it does together with others, and alone, among draws whose deer lie from low to high."""
    from scipy.stats import qmc

    u = qmc.Sobol(2 * N, scramble=True, rng=np.random.default_rng(5)).random(n)

    def real(u):
        u = u.copy()
        u[:, 0] = (low + (high - low) * u[:, 0]) / 18
        u[:, 5:] = np.where(np.arange(5, N) == 5, np.floor(3 * u[:, 5:]) / 2, u[:, 5:] >= 0.5)
        return u

    a, b = real(u[:, :N]), real(u[:, N:])
    share = lambda x: 100 * np.sin(np.clip(curve(x), 0, np.pi / 2)) ** 2  # noqa: E731
    fa, fb = share(a), share(b)
    whole = np.var(np.r_[fa, fb]) + noise
    out = {}
    for i, k in enumerate(NAMES):
        c = a.copy()
        c[:, i] = b[:, i]
        fc = share(c)
        out[k] = 0.5 * np.mean((fa - fc) ** 2) / whole, np.mean(fb * (fc - fa)) / whole
    return out


def read(folder):
    out = []
    for p in sorted(folder.glob("[0-9]*.npz"), key=lambda p: int(p.stem)):
        with np.load(p) as z:
            head = json.loads(str(z["head"]))
            o, w = z["open"], z["wood"]
            out.append(head["draw"] | dict(n=head["n"], wooded=100 * (z["cover"][-1][o] >= 0.2).mean(), at50=100 * (z["cover"][2][o] >= 0.2).mean(), stems=float(z["tall"][-1][o].sum(-1).mean()),
                                           kept=100 * (z["cover"][-1][w] >= 0.2).mean(), stood=float(z["deer"][-10:].mean())))
    return out


def settled(was, now):
    """Whether the order of what matters stands since the last telling; the rule was set before the first."""
    why = [] if min(was["r2"], now["r2"]) >= 0.85 else ["the curve foretells under 0.85 of the spread"]
    for title in ("over 0 to 12 deer", "at 1 to 5 deer"):
        a, b = was["order"][title], now["order"][title]
        big = [k for k in NAMES if max(a[k], b[k]) >= 5]
        why += [f"{k} moved {a[k]:.0f} to {b[k]:.0f} % {title}" for k in big if abs(a[k] - b[k]) > 5]
        why += [f"{j} and {k} changed places {title}" for i, j in enumerate(big) for k in big[i + 1 :] if (a[j] - a[k]) * (b[j] - b[k]) < 0 and max(abs(a[j] - a[k]), abs(b[j] - b[k])) > 3]
    why += [f"the band at {d} deer moved" for d in ("0", "2", "5", "10") if max(abs(x - y) for x, y in zip(was["bands"][d], now["bands"][d], strict=True)) > 4]
    return f"**{'SETTLED' if not why else 'NOT SETTLED'}** since {was['runs']} runs{': ' + '; '.join(why) if why else ''}."


def tell():
    from pathlib import Path

    import futures as F

    runs = read(F.HOME / "what")
    x, y = np.array([unit(r) for r in runs]), np.array([r["wooded"] for r in runs])
    curve = Curve(x, np.arcsin(np.sqrt(y / 100)))
    back = lambda v: 100 * np.sin(np.clip(v, 0, np.pi / 2)) ** 2  # noqa: E731
    miss = y - back(curve.unseen())
    r2 = 1 - (miss**2).mean() / y.var()
    out = ["# What matters at Rannoch", "", f"{len(runs)} runs, a seed each. The fitted curve foretells a run it has not seen to {np.sqrt((miss**2).mean()):.1f} points, {r2:.3f} of the spread (mark 0.85: {'met' if r2 >= 0.85 else 'MISSED'}).", "",
           "## Wooded share of open ground, by deer, over all our guesses", "", "| deer | middle | nine runs in ten | runs within 10 % of it | under 5 % wooded |", "|" + "---|" * 5]
    rng, m, now = np.random.default_rng(6), 20000, {"runs": len(runs), "r2": r2, "bands": {}, "order": {}}
    for d in (0, 1, 2, 3, 4, 5, 7, 10, 12, 17):
        u = rng.random((m, N))
        u[:, 0] = d / 18
        u[:, 5:] = np.where(np.arange(5, N) == 5, np.floor(3 * u[:, 5:]) / 2, u[:, 5:] >= 0.5)
        mean = curve(u)
        v = back(mean + rng.choice(np.arcsin(np.sqrt(y / 100)) - curve.unseen(), m))
        lo, mid, hi = np.percentile(v, [5, 50, 95])
        now["bands"][str(d)] = [lo, hi]
        near = [r["wooded"] for r in runs if abs(r["deer"] - d) <= max(0.5, 0.1 * d)]
        out.append(f"| {d} | {mid:.1f} | {lo:.1f} to {hi:.1f} | {len(near)}: {np.percentile(near, 5):.1f} to {np.percentile(near, 95):.1f} | {100 * (v < 5).mean():.0f} % |")
    for title, lo, hi in (("over 0 to 12 deer", 0, 12), ("at 1 to 5 deer", 1, 5), ("without deer", 0, 0.01), ("at 9 to 11 deer", 9, 11)):
        s = owed(curve, lo, hi, float((miss[(x[:, 0] * 18 >= lo - 1) & (x[:, 0] * 18 <= hi + 1)] ** 2).mean()))
        now["order"][title] = {k: 100 * a for k, (a, _) in s.items()}
        out += ["", f"## What moves it, {title}", "", "| guess | share of the spread it owes, others with it | alone |", "|" + "---|" * 3]
        out += [f"| {k} | {100 * a:.0f} % | {100 * b:.0f} % |" for k, (a, b) in sorted(s.items(), key=lambda q: -q[1][0])]
    out += ["", "## One guess moved from end to end, points of wooded share, the others over all their range", "", "| guess | no deer | 2 deer | 5 | 10 |", "|" + "---|" * 5]
    for i, k in enumerate(NAMES[1:], 1):
        row = []
        for d in (0, 2, 5, 10):
            u = np.random.default_rng(7).random((6000, N))
            u[:, 0] = d / 18
            u[:, 5:] = np.where(np.arange(5, N) == 5, np.floor(3 * u[:, 5:]) / 2, u[:, 5:] >= 0.5)
            a, b = u.copy(), u.copy()
            a[:, i], b[:, i] = 0, 1
            row.append(f"{back(curve(b)).mean() - back(curve(a)).mean():+.0f}")
        out.append(f"| {k} | " + " | ".join(row) + " |")
    left = np.array([r["n"] >= 480 for r in runs])  # the laptop's draws; the rest are the rented box's, its trees on the card
    if left.any() and not left.all():
        deer = np.array([r["deer"] for r in runs])
        for title, on in (("at every number of deer", deer >= 0), ("at 3 to 7 deer", (deer >= 3) & (deer <= 7))):
            a, b = miss[left & on], miss[~left & on]
            if min(len(a), len(b)) > 4:
                out += ["", f"The laptop's {len(a)} runs less the box's {len(b)} {title}, after the curve: {a.mean() - b.mean():+.2f} points, give or take {2 * np.sqrt(a.var() / len(a) + b.var() / len(b)):.2f}."]
    short = [r for r in runs if r["deer"] >= 1 and r["stood"] < 0.9 * r["deer"]]
    out += ["", f"Herds under nine tenths of their number: {len(short)} of {sum(r['deer'] >= 1 for r in runs)}; with one day's bite {sum(r['one_day'] for r in short)}. " + "; ".join(f"{a} to {b} deer: {sum(a <= r['deer'] < b for r in short)} of {sum(a <= r['deer'] < b for r in runs)}" for a, b in ((1, 5), (5, 9), (9, 12), (12, 18))) + "."]
    past = Path(F.HOME) / "what-told.json"
    told = [q for q in (json.loads(past.read_text()) if past.exists() else []) if q["runs"] < len(runs)]
    out[4:4] = [settled(told[-1], now) if told else "The first telling: nothing yet to hold it against.", ""]
    past.write_text(json.dumps([*told, now]))
    (Path(F.HOME) / "what.md").write_text("\n".join(out) + "\n")
    print("\n".join(out))


if __name__ == "__main__":
    if sys.argv[1] == "one":
        one(int(sys.argv[2]), draw(int(sys.argv[2])) | json.loads(os.environ.get("SET", "{}")), years=int(sys.argv[3]) if len(sys.argv) > 3 else 100)
    elif sys.argv[1] == "tell":
        tell()
    elif sys.argv[1] == "draw":
        print(json.dumps(draw(int(sys.argv[2]))))
