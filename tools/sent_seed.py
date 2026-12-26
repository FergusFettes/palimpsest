"""The seed a finished outer run sends into the window of a finer one, as weald's driver reads it (arm key seed_file).

    uv run python tools/sent_seed.py OUTER W S E N CELL OUT.npz [--level low|middle|high]

OUTER: the folder of a run whose arm had `sent`: true, so each frame holds the seeds a year leaving each square. W S E N: the finer run's
window (m), CELL its cell (m). Seed falls by the two rules the run itself uses: the near kernel within its support, and past it the far
kernel times the counted share (weald's far_q_set, in seeds, not young trees). Ground inside the window sends nothing: the finer run seeds
itself. A sending square is cut in parts where its size is not small beside the distance. Every frame of OUTER gives one record; the driver
holds each until the next."""

import argparse
from pathlib import Path

import numpy as np
from weald.core.spatial import DENSITIES
from weald.run.national import FAR_GROUPS, FAR_MODE, FAR_SEEDS_YOUNG, far_q_set, logsech
from weald.taxa.library import load

CUT = 8  # a square is cut in parts no wider than an eighth of the distance to the window's nearest cell


def near(scale, support):
    """The near kernel's density, all of it within the support, as the run has it."""
    f = DENSITIES["two_dt"](scale)
    r = np.geomspace(scale * 1e-3, support, 4000)
    whole = np.trapezoid(f(r) * 2 * np.pi * r, r)
    return lambda d: np.where(d <= support, f(np.minimum(d, support)) / whole, 0.0)


def far(mode, support, reach):
    ab = FAR_GROUPS["logsech"][mode]
    return lambda d: np.where((d > support) & (d <= reach), logsech(d, *ab), 0.0)


def parts(x, y, sent, cell, box):
    """The squares' centres, near ones cut in parts; those inside the window left out. sent (records, squares, kinds)."""
    w, s, e, n = box
    gap = np.hypot(np.maximum(np.maximum(w - x, x - e), 0), np.maximum(np.maximum(s - y, y - n), 0))
    out = []
    for i in range(len(x)):
        k = int(np.clip(np.ceil(CUT * cell / max(gap[i], CUT * cell / 16)), 1, 16))
        o = ((np.arange(k) + 0.5) / k - 0.5) * cell
        px, py = (v.ravel() for v in np.meshgrid(x[i] + o, y[i] + o))
        keep = ~((px > w) & (px < e) & (py > s) & (py < n))
        out.append((px[keep], py[keep], np.full(keep.sum(), i), np.full(keep.sum(), 1 / k**2)))
    return (np.concatenate(v) for v in zip(*out))


def landed(sent, x, y, cell, taxa, disp, share, box, inner, support=12_000.0, reach=300_000.0):
    """Seeds a m2 a year on each cell of the window, (records, ny, nx, kinds), north row first."""
    w, s, e, n = box
    nx, ny = round((e - w) / inner), round((n - s) / inner)
    px, py, of, part = parts(x, y, sent, cell, box)
    cx, cy = w + (np.arange(nx) + 0.5) * inner, n - (np.arange(ny) + 0.5) * inner
    out = np.zeros((len(sent), ny, nx, len(taxa)), "f4")
    modes = {m: far(m, support, reach) for m in {FAR_MODE.get(t, "wind") for t in taxa}}
    scales = {u: near(u, support) for u in set(disp)}
    squares = len(x)
    for j in range(ny):
        for i0 in range(0, nx, 64):
            d = np.hypot(cx[i0 : i0 + 64, None] - px, cy[j] - py)
            fold = lambda f: np.stack([np.bincount(of, row, squares) for row in f(d) * part])  # noqa: E731
            by_mode, by_scale = {m: fold(f) for m, f in modes.items()}, {u: fold(f) for u, f in scales.items()}
            for t, name in enumerate(taxa):
                out[:, j, i0 : i0 + 64, t] = sent[..., t] @ (by_scale[disp[t]] + share[t] * by_mode[FAR_MODE.get(name, "wind")]).T
    return out


def main():
    a = argparse.ArgumentParser()
    a.add_argument("outer", type=Path)
    a.add_argument("box", type=float, nargs=4)
    a.add_argument("cell", type=float)
    a.add_argument("out", type=Path)
    a.add_argument("--level", default="middle", choices=("low", "middle", "high"))
    a = a.parse_args()
    meta = np.load(a.outer / "meta.npz")
    taxa, cell = [str(t) for t in meta["taxa"]], float(meta["cell_m"])
    frames = sorted(a.outer.glob("frame_*.npz"), key=lambda p: -int(p.stem.split("_")[1]))
    if "sent" not in np.load(frames[0]).files:
        raise SystemExit(f"{a.outer} did not keep the seed it sends: its arm needs sent: true")
    sent = np.stack([np.load(p)["sent"] for p in frames])
    on = sent.any((0, 3))
    r, c = np.nonzero(on)
    lib, q = load("british15").subset(taxa), far_q_set(a.level)
    share = [q.get(t, 0.0) * FAR_SEEDS_YOUNG.get(t, 0.0) for t in taxa]
    seed = landed(sent[:, on].astype("f8"), float(meta["west"]) + (c + 0.5) * cell, float(meta["north"]) - (r + 0.5) * cell, cell, taxa,
                  [float(v) for v in np.asarray(lib.value("disp_m"))], share, a.box, a.cell)
    np.savez_compressed(a.out, bp=np.array([int(p.stem.split("_")[1]) for p in frames]), taxa=np.array(taxa), cell_m=a.cell, seed=seed,
                        bounds=np.array(a.box), level=a.level, outer=str(a.outer))
    top = seed.max((1, 2))
    print(f"{len(frames)} records from {on.sum()} squares; the most any cell gets, seeds a km2 a year:")
    for t, name in enumerate(taxa):
        first = np.flatnonzero(top[:, t] * 1e6 >= 1)
        print(f"  {name:8} {top[:, t].max() * 1e6:12.4g}   first over 1: {int(frames[first[0]].stem.split('_')[1]) if len(first) else 'never'}")


if __name__ == "__main__":
    main()
