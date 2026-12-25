"""Opening a box of a filed history at finer cells: what stands in each coarse cell is shared out inside it, and the cells around go on sending seed.

A history holds each species' crowns by coarse cell, no sizes and no habitats. So the box is first filled by rule (crowns where a species would grow fastest, ages as on
ground wiped at random once in INTERVAL years), then grows by itself for SETTLE years, and last each species is scaled in each coarse cell to what is filed."""

from __future__ import annotations

import numpy as np

from .. import history
from ..parts import YEAR
from .drift import ring


INTERVAL = 300.0  # years; weald's own reset, which is all that wipes stands in the joined history
SETTLE = 150  # years an opened box grows its own sizes and places before it is scaled; tried at 0 and 150
MOST = 8.0  # times a species' stems may be scaled up at once
LEAST = 0.1  # of full growth, under which a species is given no ground
RIM = 3  # coarse cells around the box that send seed
ANY = 1000  # m, the coarse cells of a box that does not follow the squares of its history


def step(h, box) -> float:
    """Metres of the coarse cells a box is read in: the history's own where the box follows them, else ANY, each cell taking the square its middle falls in."""
    c, (x0, y0, x1, y1) = h.head["cell_m"], box
    if not any(v % c for v in (x0 - h.head["west"], h.head["north"] - y1, x1 - x0, y1 - y0)):
        return c
    if (x1 - x0) % ANY or (y1 - y0) % ANY:
        raise ValueError(f"the box must be a whole number of {ANY} m cells across and up")
    return ANY


def crowns(h, bp: int, box, taxa, rim: int = 0) -> np.ndarray:
    """m² of crown a hectare, (rows, columns, species), of the coarse cells of a box and of a rim around it. Beyond the map there is none."""
    at = np.flatnonzero(np.asarray(h.years) == bp)
    if not at.size:
        raise ValueError(f"this history has no map of {bp} years before 1950")
    c, (x0, y0, x1, y1), m = step(h, box), box, h.head["cell_m"]
    up, across = h.head["north"] - y1 + c * (np.arange(-rim, (y1 - y0) // c + rim) + 0.5), x0 - h.head["west"] + c * (np.arange(-rim, (x1 - x0) // c + rim) + 0.5)
    r, k = (np.floor(v / m).astype(int) for v in (up, across))  # the square of the map each middle falls in
    on = ((r >= 0) & (r < h.head["ny"]))[:, None] & ((k >= 0) & (k < h.head["nx"]))
    layers, out = {x["key"]: x for x in h.head["layers"]}, np.zeros((*on.shape, len(taxa)))
    for i, t in enumerate(taxa):
        if x := layers.get(f"crown_{t}"):
            a = np.zeros(h.head["ny"] * h.head["nx"])
            a[h.cell] = x["lo"] + x["step"] * h.layer(x["key"])[at[0]].astype(float)
            out[..., i] = np.where(on, a.reshape(h.head["ny"], -1)[np.ix_(r.clip(0, h.head["ny"] - 1), k.clip(0, h.head["nx"] - 1))], 0.0)
    return out


def share_out(coarse_m2, area, pull) -> tuple[np.ndarray, np.ndarray]:
    """(m² of crown by fine cell, habitat and species; m² that found no ground, by coarse cell and species). coarse_m2: m² of crown by coarse cell and species.
    area: m² by fine cell and habitat. pull: how well each species does there, 0 where it cannot live."""
    k = area.shape[0] // coarse_m2.shape[0]
    w = area[..., None] * pull
    rows, cols = coarse_m2.shape[:2]
    total = w.sum(2).reshape(rows, k, cols, k, -1).sum((1, 3))
    each = np.divide(coarse_m2, total, out=np.zeros_like(total), where=total > 0)
    return w * each.repeat(k, 0).repeat(k, 1)[:, :, None], np.where(total > 0, 0.0, coarse_m2)


def back_to(coarse_m2, have_m2) -> np.ndarray:
    """What to multiply each species' stems by, by fine cell and species, so that every coarse cell holds what is filed. A species that died out in a cell stays out."""
    k = have_m2.shape[0] // coarse_m2.shape[0]
    rows, cols = coarse_m2.shape[:2]
    have = have_m2.reshape(rows, k, cols, k, -1).sum((1, 3))
    return np.divide(coarse_m2, have, out=np.zeros_like(have), where=have > 0).clip(0, MOST).repeat(k, 0).repeat(k, 1)


def seed_around(h, bp: int, box, taxa, shape, cell_m: float, disp_m, seed_m2) -> np.ndarray:
    """Seeds per m² a year, (ny, nx, species), from the coarse cells around the box."""
    return ring(shape, cell_m, crowns(h, bp, box, taxa, RIM), step(h, box), disp_m, seed_m2)


def void(h, want) -> np.ndarray:
    """Coarse cells whose trees the history itself calls void, by the rule in its head: more of one tree's crowns than `from`."""
    rule, taxa, m = h.head.get("void"), want[1], want[0]
    if not rule or rule["crown"] not in taxa:
        return np.zeros(m.shape[:2], bool)
    total = m.sum(-1)
    return (total > 0) & (m[..., taxa.index(rule["crown"])] >= rule["from"] * total)


def begin(world, trees, s: dict, build) -> None:
    """Open a box: give `trees` what stands in the history, grown for SETTLE years in a world apart and then scaled, and the seed of the cells around for good.
    build: makes the world apart; None leaves the trees as they are, for a saved state to replace."""
    name, bp = s["opened"]["history"], s["opened"]["bp"]
    if not (path := history.ROOT / history.FOLDER / f"{name}.npz").exists():
        raise ValueError(f"the history {name} is not on this disk")
    h, box, taxa, cell = history.History(path), s["box"], trees.taxa, s["size"]
    coarse, ha = step(h, box), (step(h, box) / 100) ** 2
    if not any(x["key"].startswith("crown_") for x in h.head["layers"]):
        raise ValueError(f"{h.head['title']} holds no crowns by species, so it cannot be opened")
    want = crowns(h, bp, box, taxa)
    if not want.any():
        raise ValueError("no trees stand there in that year of the history")
    lib = trees.runner.lib.arrays(("disp_m", "seed_m2"))
    around = seed_around(h, bp, box, taxa, trees.grid.shape, cell, lib["disp_m"], lib["seed_m2"])
    area = np.asarray(trees.trees["frac"], float) * cell**2 * np.array([not c.treeless for c in trees.classes])
    fit = trees.vigour()
    crown, lost = share_out(want * ha, area, np.where(fit >= LEAST, fit, 0))
    bad = void(h, (want, taxa))
    trees.opened = dict(label=s["opened"].get("label"), title=h.head["title"], bp=bp, coarse=coarse, grown=SETTLE, lost=float(lost.sum() / (want.sum() * ha)), void=int(bad.sum()), of=int(bad.size), why=h.head.get("void", {}).get("text", ""))
    trees.void = bad.repeat(int(coarse // cell), 0).repeat(int(coarse // cell), 1)
    trees.surround(around)
    if s["drift"]:
        trees.drift(s["drift"])
    if build is None:
        return
    apart = build(s | {"opened": {}, "drift": {}, "start": [], "deer": -1})
    t = next(p for p in apart.parts if p.name == "trees")
    t.open(crown, INTERVAL)
    t.surround(around)
    apart.advance(SETTLE * YEAR)
    for _ in range(3):  # whole stems and a limit on each step leave a little over
        t.scale(back_to(want * ha, t.crown_m2()))
    trees.take(t)
    world.show(trees)
