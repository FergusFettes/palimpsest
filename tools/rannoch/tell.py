"""Tables, pictures and the viewer's file of futures.py's second go, and the check against wights' 138. The first go's tables: this file at 0539753.
uv run --no-sync python tools/rannoch/tell.py check      writes $RANNOCH/check.md, and check.ok if it passes
uv run --no-sync --with matplotlib python tools/rannoch/tell.py all"""

import json
import sys

import numpy as np
from futures import HOME

SEEDS, BOGS, DEER = (1, 2, 3), ("dry", "wet"), (0, 2, 5, 10)
W138 = {2: 0.62, 5: 0.12, 10: 0.006}
MARKS = {2: (0.45, 0.75), 5: (0.05, 0.25), 10: (0.0, 0.03)}  # written before any run
WOODED = 0.2  # share of a cell under crowns
TREES = {"none": "", "thin": "-thin"}  # trees on bog
HIGH, SEED_KM = 600, 1.5  # m, above which nothing is told; km, as far as seed falls
FORECAST = {("dry", "none"): {0: (50, 62), 2: (33, 47), 5: (8, 18), 10: (1, 3)}, ("dry", "thin"): {0: (65, 80), 2: (45, 60), 5: (12, 25), 10: (1, 4)},
            ("wet", "none"): {0: (17, 25), 2: (6, 14), 5: (0.5, 3), 10: (0, 0.5)}, ("wet", "thin"): {0: (28, 38), 2: (12, 22), 5: (2, 7), 10: (0, 1)}}  # % of open ground wooded at 100 years, written before any run
WIND = {0: (47, 60), 2: (28, 43), 5: (6, 16)}
GAP = 12  # points at most between under and over 1.5 km from the edge, 5 deer, dry, none on bog
CREDIT = "Cover: Maps and data created by Space Intelligence with input and support from NatureScot, (c) SNH. Open Government Licence v3.0."
say = lambda v, n=0: f"{np.mean(v):.{n}f} ({np.min(v):.{n}f} to {np.max(v):.{n}f})"  # noqa: E731


def load(folder, name):
    p = HOME / folder / f"{name}.npz"
    if not p.exists():
        return None
    with np.load(p) as z:
        return {k: z[k] for k in z.files}


def tall(r, where=None, year=-1):
    return r["tall"][year][r["open"] if where is None else where].mean(0)


def at(r, year):
    return int(np.flatnonzero(r["years"] == year)[0])


def check():
    runs = {(s, d): load("check", f"{s}-{d}") for s in SEEDS for d in DEER}
    if lost := [k for k, v in runs.items() if v is None]:
        raise SystemExit(f"not done: {lost}")
    n = np.array([[tall(runs[s, d]).sum() for d in DEER] for s in SEEDS])
    left, ok = n / n[:, :1], True
    out = ["# Our trees against wights' 138, no bog, 100 m, three seeds", "", "| deer held | stood | stems past 2 m a ha | of no deer's | 138 | mark | |", "|" + "---|" * 7]
    for i, d in enumerate(DEER):
        lo, hi = MARKS.get(d, (1, 1))
        good = d == 0 or lo <= left[:, i].mean() <= hi
        ok &= bool(good)
        out.append(f"| {d} | {say([runs[s, d]['deer'][-1] for s in SEEDS], 1)} | {say(n[:, i])} | {say(left[:, i], 3)} | {W138.get(d, 1)} | {f'{lo} to {hi}' if d else ''} | {'' if not d else 'met' if good else 'MISSED'} |")
    taxa = runs[1, 0]["taxa"]
    for d in DEER:
        k = np.mean([tall(runs[s, d]) for s in SEEDS], 0)
        out.append(f"\n{d} deer: " + ", ".join(f"{taxa[i]} {k[i]:.1f}" for i in np.argsort(-k)[:7]))
    (HOME / "check.md").write_text("\n".join(out) + "\n")
    print("\n".join(out))
    if ok:
        (HOME / "check.ok").write_text("met\n")
    print("\nTHE CHECK IS", "MET" if ok else "MISSED")


def futures():
    arms = [(b, k) for b in BOGS for k in TREES]
    runs = {(b, k, s, d): load("run2", f"{s}-{b}{TREES[k]}-{d}") for b, k in arms for s in SEEDS for d in DEER}
    wind = {(s, d): load("run2", f"{s}-dry-wind-{d}") for s in SEEDS for d in WIND}
    if lost := [k for k, v in (runs | wind).items() if v is None]:
        raise SystemExit(f"not done: {lost}")
    some = runs["dry", "none", 1, 0]
    taxa, low = list(some["taxa"]), some["height"] < HIGH
    o, w = some["open"] & low, some["wood"] & low
    bog = {b: runs[b, "none", 1, 0]["bog"] for b in BOGS}
    ny, nx = o.shape
    y, x = np.mgrid[:ny, :nx]
    edge = (np.minimum.reduce([y, x, ny - 1 - y, nx - 1 - x]) + 0.5) / 10
    near, far = o & (edge < SEED_KM), o & (edge >= SEED_KM)
    over = lambda r, where=o, year=100: 100 * (r["cover"][at(r, year)][where] >= WOODED).mean()  # noqa: E731
    three = lambda b, k, d, where=o, year=100: [over(runs[b, k, s, d], where, year) for s in SEEDS]  # noqa: E731
    mean = lambda *a, **k: np.mean(three(*a, **k))  # noqa: E731
    ends = lambda d: (min(mean(b, k, d) for b, k in arms), max(mean(b, k, d) for b, k in arms))  # noqa: E731
    lo, hi = {d: ends(d)[0] for d in DEER}, {d: ends(d)[1] for d in DEER}
    out = ["# Rannoch: 100 years from today's cover, second go", "",
           "**Deer:** after 100 years, open ground below 600 m is wooded " + ", ".join(f"{lo[d]:.0f} to {hi[d]:.0f} % " + ("with no deer" if d == 0 else f"at {d} a km²") for d in DEER) + ". The ends are the four ways bog is taken. 10 deer is a stand-in for today, not a count.", "",
           f"**Bog:** taking the wet bound for the dry one moves the wooded share by {abs(mean('dry', 'none', 0) - mean('wet', 'none', 0)):.0f} points without deer and {abs(mean('dry', 'none', 5) - mean('wet', 'none', 5)):.0f} at 5; letting thin trees live on bog moves it by {mean('dry', 'thin', 0) - mean('dry', 'none', 0):.0f} (dry) and {mean('wet', 'thin', 0) - mean('wet', 'none', 0):.0f} (wet) without deer.", "",
           "**Guessed:** trees on bog, both ways: 'none' is a rule that kills every tree there, 'thin' lets pine and birch grow at a tenth, a number with no source. Which trees stand in today's woods, and their ages. **No tree line in the model:** only ground below 600 m is told.", "",
           f"Counted: {o.sum()} ha of open ground below 600 m ({o.sum() / some['open'].sum():.0%} of the box's open ground), neither wood nor felled today, bog among it: {bog['dry'][o].mean():.0%} by the dry bound, {bog['wet'][o].mean():.0%} by the wet. Wooded: a fifth or more under crowns. Mean of three seeds and their range.", "",
           "## Open ground wooded, %", "", "| bog | trees on bog | deer | 25 years | 50 | 100 | forecast | | share of no deer's, same bog |", "|" + "---|" * 9]
    held = n = 0
    for b, k in arms:
        for d in DEER:
            v, (a, z) = three(b, k, d), FORECAST[b, k][d]
            good = a <= np.mean(v) <= z
            held, n = held + good, n + 1
            out.append(f"| {b} | {k} | {d} | {say(three(b, k, d, year=25), 1)} | {say(three(b, k, d, year=50), 1)} | {say(v, 1)} | {a:g} to {z:g} | {'held' if good else 'MISSED'} | {np.mean(v) / mean(b, k, 0):.2f} |")
    out += ["", f"{held} of {n} forecasts held.", "", "## Stems past 2 m a ha of open ground after 100 years", "", "| bog | trees on bog | deer | all | pine | birch | willow | aspen | rowan | juniper | holly | beech |", "|" + "---|" * 12]
    for b, k in arms:
        for d in DEER:
            v = [tall(runs[b, k, s, d], o) for s in SEEDS]
            m = np.mean(v, 0)
            out.append(f"| {b} | {k} | {d} | {say([q.sum() for q in v])} | " + " | ".join(f"{m[taxa.index(q)]:.1f}" for q in ("pine", "birch", "willow", "aspen", "rowan", "juniper", "holly", "beech")) + " |")
    out += ["", "## Today's wood below 600 m: % still wooded after 100 years", "", "| bog | trees on bog | part | " + " | ".join(f"{d} deer" for d in DEER) + " |", "|" + "---|" * 7]
    for b, k in arms:
        for name, on in (("all", w), ("on bog", w & bog[b]), ("off bog", w & ~bog[b])):
            out.append(f"| {b} | {k} | {name}, {on.sum()} ha | " + " | ".join(say(three(b, k, d, on)) for d in DEER) + " |")
    out += ["", f"## The box's edge: % wooded under and over {SEED_KM} km from it", "", f"{near.sum()} ha near, {far.sum()} ha far. Last time wood was assumed past the edge: at 5 deer on the dry bound 30 against 7. Now it is the mapped wood within 3 km; kept ground north of the box is not known and sends no seed.", "",
            "| bog | trees on bog | deer | near | far | near, off bog | far, off bog | near, within 500 m of today's wood in the box | far, the same |", "|" + "---|" * 9]
    from scipy.ndimage import distance_transform_edt

    by = distance_transform_edt(~some["wood"]) * 0.1 <= 0.5
    for b, k in arms:
        for d in DEER:
            out.append(f"| {b} | {k} | {d} | " + " | ".join(f"{mean(b, k, d, q):.1f}" for q in (near, far, near & ~bog[b], far & ~bog[b], near & by & ~bog[b], far & by & ~bog[b])) + " |")
    gap = mean("dry", "none", 5, near) - mean("dry", "none", 5, far)
    out += ["", f"At 5 deer, dry, none on bog: a gap of {gap:.0f} points; forecast {GAP} at most: {'held' if abs(gap) <= GAP else 'MISSED'}. Of the ground near the edge {(by & near).sum() / near.sum():.0%} lies within 500 m of today's wood, of the rest {(by & far).sum() / far.sum():.0%}.",
            "Why it stays (edge.py): the ground near the edge is lower (median 432 m against 516), less of it bog (19 % against 45) and nearer to wood that seeds (0.5 km against 0.8). Matched for height and that distance, off bog, 21 % is wooded near and 12 % far, 9 points; with the assumed wood of the first go 29 and 14. What makes the last 9 is not found.", "",
            "## By height, % wooded, for whether the hill needs a tree line", "", "| bog | trees on bog | deer | under 300 m | 300 to 450 | 450 to 600 |", "|" + "---|" * 6]
    h = some["height"]
    for b, k in arms:
        for d in DEER:
            out.append(f"| {b} | {k} | {d} | " + " | ".join(f"{mean(b, k, d, o & (h >= q) & (h < z)):.0f}" for q, z in ((0, 300), (300, 450), (450, 600))) + " |")
    out += ["", "## Side: growth cut by warmth and wind (weald's, narrowly failed its own marks, off by default); dry bound, none on bog", "", "| deer | wooded %, main | so | forecast | | stems past 2 m, main | so | 450 to 600 m, main | so |", "|" + "---|" * 9]
    top = o & (h >= 450)
    for d, (a, z) in WIND.items():
        m, q = [runs["dry", "none", s, d] for s in SEEDS], [wind[s, d] for s in SEEDS]
        v = [over(r) for r in q]
        out.append(f"| {d} | {say([over(r) for r in m], 1)} | {say(v, 1)} | {a} to {z} | {'held' if a <= np.mean(v) <= z else 'MISSED'} | {say([tall(r, o).sum() for r in m])} | {say([tall(r, o).sum() for r in q])} | {say([over(r, top) for r in m])} | {say([over(r, top) for r in q])} |")
    head = json.loads(str(some["head"]))
    out += ["", "**With every number:** checked against no real hill; a trial of our rules, not a forecast for a wood. Every date is too early by the 6 to 18 years a seedling takes to 1.3 m; seedlings here take 6 years of growth. In the first go, taking 12 cut the wooded share from 50 to 42 % at 2 deer and from 18 to 11 % at 5 (dry bound, all heights). "
            "Deer bite two days' worth; no snow, sheep, hares, fire or bramble. The map tells wood, not trees: broadleaf was set as birch, rowan, willow and aspen, native pine as pine, planted native wood as half pine and half birch, all with ages of ours. Plantation: kind unknown, stands as pine, seed left out. Wood past the edge stays as it is for the 100 years. Bog does not change in the run.",
            "Bog, " + "; ".join(f"{b}: {json.loads(str(runs[b, 'none', 1, 0]['head']))['label']}" for b in BOGS) + ".", CREDIT, f"Made by {head['versions']}"]
    (HOME / "futures-2.md").write_text("\n".join(out) + "\n")
    print("\n".join(out))
    return runs


def draw(runs):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.colors import LinearSegmentedColormap
    from matplotlib.patches import Patch

    ink, soft, line, grey = "#191919", "#666666", "#e7e7e7", "#b5b5b5"
    plt.rcParams.update({"font.size": 10, "text.color": ink, "axes.labelcolor": soft, "xtick.color": soft, "ytick.color": soft, "axes.edgecolor": line})
    green = LinearSegmentedColormap.from_list("g", ["#f4f3ee", "#a9cf9d", "#2f7d4f", "#12402a"])
    arms = [(b, k) for b in BOGS for k in TREES]
    some = runs["dry", "none", 1, 0]
    o = some["open"] & (some["height"] < HIGH)
    base = np.ones((*o.shape, 3))
    base[some["height"] >= HIGH] = [int(grey[i : i + 2], 16) / 255 for i in (1, 3, 5)]
    f, ax = plt.subplots(4, 5, figsize=(15.5, 13.2), facecolor="#ffffff", gridspec_kw=dict(width_ratios=[1, 1, 1, 1, 1.15]))
    top = 5 + max(100 * (r["cover"][-1][o] >= WOODED).mean() for r in runs.values())
    for i, (b, k) in enumerate(arms):
        for j, d in enumerate(DEER[::-1]):
            r, a = runs[b, k, 1, d], ax[i, j]
            a.imshow(base, interpolation="nearest")
            pic = a.imshow(np.where(some["height"] < HIGH, 100 * r["cover"][-1], np.nan), cmap=green, vmin=0, vmax=100, interpolation="nearest")
            a.contour(r["wood"], levels=[0.5], colors="#444444", linewidths=0.5)
            a.set_xticks([]), a.set_yticks([])
            if i == 0:
                a.set_title(f"{d} deer per km²" + (" (stand-in for today)" if d == 10 else " (fenced)" if d == 0 else ""), loc="left", fontsize=10)
        ax[i, 0].set_ylabel(f"Bog: {b} bound\n" + ("no trees on bog" if k == "none" else "thin trees on bog (a guess)"), color=ink)
        a = ax[i, 4]
        for d, c in zip(DEER, ("#0e3d7e", "#257de0", "#519ced", "#a9cbf5"), strict=True):
            v = np.array([[100 * (q[o] >= WOODED).mean() for q in runs[b, k, s, d]["cover"]] for s in SEEDS])
            y = some["years"]
            a.fill_between(y, v.min(0), v.max(0), color=c, alpha=0.2, lw=0)
            a.plot(y, v.mean(0), color=c, lw=2, label=f"{d} deer")
        a.set(ylim=(0, top))
        if i == 0:
            a.set_title("Open ground below 600 m wooded, %", loc="left", fontsize=10)
            a.legend(frameon=False, loc="upper left", fontsize=9)
        if i == 3:
            a.set_xlabel("years from today (too early)")
        a.grid(axis="y", color=line), a.set_axisbelow(True), a.spines[["top", "right", "left"]].set_visible(False)
    f.suptitle("Rannoch, 11 × 11 km: ground under crowns after 100 years, one seed; curves, three seeds. Outlined: wood today", x=0.01, ha="left")
    f.tight_layout(rect=(0, 0.045, 1, 0.98))
    f.colorbar(pic, cax=f.add_axes([0.02, 0.03, 0.18, 0.009]), orientation="horizontal")
    f.legend(handles=[Patch(color=grey, label="over 600 m, not told: no tree line in the model")], loc="lower left", bbox_to_anchor=(0.21, 0.018), frameon=False, fontsize=9)
    f.text(0.47, 0.012, "% under crowns. A trial of our rules, checked against no real hill. Plantation: kind unknown, seed left out.\nCover: Maps and data created by Space Intelligence with input and support from NatureScot,\n(c) SNH. Open Government Licence v3.0.", color=soft, fontsize=8)
    f.savefig(HOME / "futures-2.png", dpi=120)


def viewer(runs):
    """One file for the viewer's Past: crowns every five years, seed 1, a layer an arm; ground over 600 m has no value."""
    from palimpsest.history import Writer

    some = runs["dry", "none", 1, 0]
    low, years = some["height"] < HIGH, some["years"]
    text = (HOME / "futures-2.md").read_text()
    said = " ".join(p.replace("**", "") for p in text.split("\n\n")[1:4])
    with Writer(HOME / "rannoch-futures-2.npz", years_bp=1950 - 2026 - years, land=np.ones((len(years), *low.shape), bool), west=253000, north=760000, cell_m=100, elevation=some["height"], title="Rannoch, 100 years from today, by deer and bog",
                credit=CREDIT, faults=said + " Dates are too early. One seed of three is shown. Checked against no real hill; a trial of our rules, not a forecast for a wood. Plantation: kind unknown, seed left out.") as w:
        for b in BOGS:
            for k in TREES:
                for d in DEER[::-1]:
                    c = np.where(low, np.round(100 * runs[b, k, 1, d]["cover"]).clip(0, 100), 255).astype("u1")
                    w.layer(c, key=f"{b}_{k}_{d}", label=f"{d} deer, {b} bog, " + ("no" if k == "none" else "thin") + " trees on it", group=f"Bog {b} bound, " + ("no trees on it" if k == "none" else "thin trees on it (a guess)"), lo=0, step=1, unit="% under crowns", max=100, ramp="green", none=255)


if __name__ == "__main__":
    if sys.argv[1] == "check":
        check()
    else:
        got = futures()
        draw(got)
        viewer(got)
