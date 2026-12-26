"""Tables and pictures of futures.py's runs, and the check against wights' 138.
uv run --no-sync python tools/rannoch/tell.py check      writes check.md, and check.ok if it passes
uv run --no-sync --with matplotlib python tools/rannoch/tell.py all"""

import json
import sys

import numpy as np
from futures import HOME

SEEDS, BOGS, DEER = (1, 2, 3), ("dry", "wet"), (0, 2, 5, 10)
W138 = {2: 0.62, 5: 0.12, 10: 0.006}
MARKS = {2: (0.45, 0.75), 5: (0.05, 0.25), 10: (0.0, 0.03)}  # written before any run
WOODED = 0.2  # share of a cell under crowns
SEED_KM = 1.5  # as far as seed falls
FORECAST = {"dry": {0: (35, 55), 2: (25, 45), 5: (5, 20), 10: (0, 3)}, "wet": {0: (10, 20), 2: (6, 15), 5: (1, 6), 10: (0, 1)}}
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
    runs = {(b, s, d): load("run", f"{s}-{b}-{d}") for b in BOGS for s in SEEDS for d in DEER}
    if lost := [k for k, v in runs.items() if v is None]:
        raise SystemExit(f"not done: {lost}")
    some, over = runs["dry", 1, 0], lambda r, y: 100 * (r["cover"][at(r, y)][r["open"]] >= WOODED).mean()
    taxa, both = list(some["taxa"]), some["open"] & ~runs["wet", 1, 0]["bog"] & ~some["bog"]
    out = ["# Rannoch: 100 years from today's cover, by deer held and by bog", "",
           f"Open ground: {some['open'].sum()} of the box's hectares, neither wood nor felled today, bog among it. Bog lies on " + " and ".join(f"{100 * runs[b, 1, 0]['bog'][some['open']].mean():.0f} % of it by the {b} bound" for b in BOGS) + f"; {both.sum()} ha ({100 * both.sum() / some['open'].sum():.0f} %) are dry in both. Mean of three seeds and their range. 10 deer is a stand-in for today, not a count.", ""]
    ny, nx = some["open"].shape
    y, x = np.mgrid[:ny, :nx]
    edge = (np.minimum.reduce([y, x, ny - 1 - y, nx - 1 - x]) + 0.5) / 10  # km from the box's edge
    share = lambda b, d, where: np.mean([100 * (runs[b, s, d]["cover"][-1][where] >= WOODED).mean() for s in SEEDS])  # noqa: E731
    o, far, high = some["open"], some["open"] & (edge >= SEED_KM), some["open"] & (some["height"] >= 750)
    dies = {b: runs[b, 1, 0]["wood"] & runs[b, 1, 0]["bog"] for b in BOGS}
    out += ["## Read these three faults first", "",
            f"1. **The box's edge probably plants much of the hill.** Past its edge we assumed wood as thick as inside. {100 * (o & (edge < SEED_KM)).sum() / o.sum():.0f} % of the open ground lies within {SEED_KM} km of the edge, as far as seed falls here, and at 5 deer on the dry bound {share('dry', 5, o & (edge < SEED_KM)):.0f} % of that is wooded against {share('dry', 5, far):.0f} % of the rest. Use the column 'away from the edge'.",
            f"2. **Trees climb far too high.** Without deer {share('dry', 0, high):.0f} % of the open ground over 750 m is wooded on the dry bound: our trees meet no tree line there. That ground is {100 * high.sum() / o.sum():.0f} % of the open hill.",
            "3. **No tree of ours lives on bog.** Wood that stands today on what the bound calls bog (" + ", ".join(f"{b}: {100 * dies[b].sum() / some['wood'].sum():.0f} % of today's wood" for b in BOGS) + f") is gone within some 20 years even without deer: {share('dry', 0, dies['dry']):.0f} % of it still wooded at the end on the dry bound. So either the bog is laid in wrong places or the rule is too hard, and what is said of bog below leans on it.", ""]
    span = lambda b, d: np.mean([over(runs[b, s, d], 100) for s in SEEDS])  # noqa: E731
    wet, deer = max(abs(span("dry", d) - span("wet", d)) for d in DEER), max(abs(span(b, 2) - span(b, 5)) for b in BOGS)
    out += [f"**{'How wet the hill is matters more than this choice of deer' if wet > deer else 'The number of deer matters more than how wet the hill is'}:** the two bounds differ by up to {wet:.0f} points of hill wooded at the same deer; 2 deer and 5 differ by up to {deer:.0f} on the same bog.", "",
            "## Share of the open ground wooded, % (a fifth or more under crowns)", "", "| bog | deer | after 25 years | 50 | 100 | forecast for 100 | | 100, away from the edge |", "|" + "---|" * 8]
    for b in BOGS:
        for d in DEER:
            v = [[over(runs[b, s, d], y) for s in SEEDS] for y in (25, 50, 100)]
            lo, hi = FORECAST[b][d]
            out.append(f"| {b} | {d} | {say(v[0], 1)} | {say(v[1], 1)} | {say(v[2], 1)} | {lo} to {hi} | {'held' if lo <= np.mean(v[2]) <= hi else 'MISSED'} | {say([100 * (runs[b, s, d]['cover'][-1][far] >= WOODED).mean() for s in SEEDS], 1)} |")
    out += ["", "## Stems past 2 m a ha of open ground after 100 years", "", "| bog | deer | all | of no deer's on the same bog | on ground dry in both | of no deer's there | first kinds | holly | beech |", "|" + "---|" * 9]
    for b in BOGS:
        for d in DEER:
            n, z = (np.array([tall(runs[b, s, k]).sum() for s in SEEDS]) for k in (d, 0))
            m, y = (np.array([tall(runs[b, s, k], both).sum() for s in SEEDS]) for k in (d, 0))
            k = np.mean([tall(runs[b, s, d]) for s in SEEDS], 0)
            out.append(f"| {b} | {d} | {say(n)} | {say(n / z, 3)} | {say(m)} | {say(m / y, 3)} | " + ", ".join(f"{taxa[i]} {k[i]:.0f}" for i in np.argsort(-k)[:5] if k[i] >= 0.5) + f" | {k[taxa.index('holly')]:.2f} | {k[taxa.index('beech')]:.2f} |")
    out += ["", "## Today's wood: % of it still wooded after 100 years", "", "| bog | " + " | ".join(f"{d} deer" for d in DEER) + " |", "|" + "---|" * 5]
    for b in BOGS:
        for name, on in (("all of it", some["wood"]), ("not on bog", some["wood"] & ~runs[b, 1, 0]["bog"]), ("on bog", dies[b])):
            out.append(f"| {b}, {name} ({on.sum()} ha) | " + " | ".join(say([100 * (runs[b, s, d]["cover"][-1][on] >= WOODED).mean() for s in SEEDS]) for d in DEER) + " |")
    out += ["", "## When a tenth of the open ground is wooded (TOO EARLY: the 6 to 18 years from seed to 1.3 m are left out)", "", "| bog | " + " | ".join(f"{d} deer" for d in DEER) + " |", "|" + "---|" * 5]
    for b in BOGS:
        cells = []
        for d in DEER:
            first = [next((int(y) for y in runs[b, s, d]["years"] if over(runs[b, s, d], y) >= 10), None) for s in SEEDS]
            cells.append("not in 100 years" if all(f is None for f in first) else " / ".join("never" if f is None else str(f) for f in first))
        out.append(f"| {b} | " + " | ".join(cells) + " |")
    out += ["", "## Where: % wooded after 100 years, by height and by slope", "", "| bog | deer | under 300 m | 300 to 450 | 450 to 600 | over 600 | under 5° | 5 to 15° | over 15° |", "|" + "---|" * 9]
    for b in BOGS:
        for d in DEER:
            r = [runs[b, s, d] for s in SEEDS]
            o, h, sl = r[0]["open"], r[0]["height"], r[0]["slope"]
            parts = [o & (h >= lo) & (h < hi) for lo, hi in ((0, 300), (300, 450), (450, 600), (600, 9999))] + [o & (sl >= lo) & (sl < hi) for lo, hi in ((0, 5), (5, 15), (15, 90))]
            out.append(f"| {b} | {d} | " + " | ".join(f"{100 * np.mean([(x['cover'][-1][p] >= WOODED).mean() for x in r]):.0f}" if p.any() else "-" for p in parts) + " |")
    side = [("seedlings 12 years to 1.3 m, not 6", "pace12", (2, 5, 10)), ("birch, willow, aspen, juniper by the hard shade rule", "hard", DEER)]
    out += ["", "## Side runs, dry bound", ""]
    for title, tag, levels in side:
        got = {(s, d): load("run", f"{s}-dry-{tag}-{d}") for s in SEEDS for d in levels}
        if any(v is None for v in got.values()):
            out.append(f"{title}: not run")
            continue
        out += [f"**{title}**", "", "| deer | wooded %, as the main runs | wooded %, so | stems past 2 m, as the main runs | so | birch, main | so |", "|" + "---|" * 7]
        for d in levels:
            a, c = [runs["dry", s, d] for s in SEEDS], [got[s, d] for s in SEEDS]
            i = taxa.index("birch")
            out.append(f"| {d} | " + " | ".join((say([over(x, 100) for x in a], 1), say([over(x, 100) for x in c], 1), say([tall(x).sum() for x in a]), say([tall(x).sum() for x in c]), say([tall(x)[i] for x in a]), say([tall(x)[i] for x in c]))) + " |")
        out.append("")
    head = json.loads(str(some["head"]))
    out += ["", "**With every number:** checked against no real hill; a trial of our rules, not a forecast for a wood. Deer bite two days' worth; no snow, sheep, hares, fire or bramble. The map tells wood, not trees: broadleaf was set as birch, rowan, willow and aspen, native pine as pine, planted native wood as half pine and half birch, all with ages of ours. "
            "Plantation: kind unknown, stands as pine, seed left out. Seed comes from wood in the box, and past its edge at the same share and mix. Bog does not change in the run.",
            "Bog, " + "; ".join(f"{b}: {json.loads(str(runs[b, 1, 0]['head']))['label']}" for b in BOGS) + ".",
            "Cover: Maps and data created by Space Intelligence with input and support from NatureScot, (c) SNH. Open Government Licence v3.0.", f"Made by {head['versions']}"]
    (HOME / "futures.md").write_text("\n".join(out) + "\n")
    print("\n".join(out))
    return runs


def draw(runs):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.colors import LinearSegmentedColormap

    ink, soft, line = "#191919", "#666666", "#e7e7e7"
    plt.rcParams.update({"font.size": 10, "text.color": ink, "axes.labelcolor": soft, "xtick.color": soft, "ytick.color": soft, "axes.edgecolor": line})
    green = LinearSegmentedColormap.from_list("g", ["#f4f3ee", "#a9cf9d", "#2f7d4f", "#12402a"])
    f, ax = plt.subplots(2, 5, figsize=(16, 7.4), facecolor="#ffffff", gridspec_kw=dict(width_ratios=[1, 1, 1, 1, 1.15]))
    for i, b in enumerate(BOGS):
        for j, d in enumerate(DEER[::-1]):
            r, a = runs[b, 1, d], ax[i, j]
            pic = a.imshow(np.where(r["height"] > 0, 100 * r["cover"][-1], np.nan), cmap=green, vmin=0, vmax=100, interpolation="nearest")
            a.contour(r["wood"], levels=[0.5], colors="#444444", linewidths=0.5)
            a.set_xticks([]), a.set_yticks([])
            a.set_title(f"{d} deer per km²" + (" (stand-in for today)" if d == 10 else " (fenced)" if d == 0 else ""), loc="left", fontsize=10)
        ax[i, 0].set_ylabel(f"Bog, {b} bound", color=ink)
        a = ax[i, 4]
        for d, c in zip(DEER, ("#0e3d7e", "#257de0", "#519ced", "#a9cbf5"), strict=True):
            v = np.array([[100 * (c_[runs[b, s, d]["open"]] >= WOODED).mean() for c_ in runs[b, s, d]["cover"]] for s in SEEDS])
            y = runs[b, 1, d]["years"]
            a.fill_between(y, v.min(0), v.max(0), color=c, alpha=0.2, lw=0)
            a.plot(y, v.mean(0), color=c, lw=2, label=f"{d} deer")
        a.set(ylim=(0, max(5, 1.1 * max(100 * (r["cover"][-1][r["open"]] >= WOODED).mean() for r in runs.values()))), xlabel="years from today (too early)")
        a.set_title("Open hill wooded, %, three seeds", loc="left", fontsize=10)
        a.grid(axis="y", color=line), a.set_axisbelow(True), a.spines[["top", "right", "left"]].set_visible(False)
        a.legend(frameon=False, loc="upper left", fontsize=9)
    f.suptitle("Rannoch, 11 × 11 km: ground under crowns after 100 years, one seed. Outlined: wood today", x=0.01, ha="left")
    f.tight_layout(rect=(0, 0.05, 1, 0.97))
    f.colorbar(pic, cax=f.add_axes([0.02, 0.035, 0.2, 0.015]), orientation="horizontal")
    f.text(0.24, 0.02, "% under crowns.  A trial of our rules, checked against no real hill. Plantation: kind unknown, seed left out.\nCover: Maps and data created by Space Intelligence with input and support from NatureScot, (c) SNH. Open Government Licence v3.0.", color=soft, fontsize=8)
    f.savefig(HOME / "futures.png", dpi=130)


if __name__ == "__main__":
    check() if sys.argv[1] == "check" else draw(futures())
