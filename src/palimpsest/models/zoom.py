"""Opening a box of a filed history at finer cells: what stands in each coarse cell is shared out inside it, and the cells around go on sending seed.

A history holds each species' crowns by coarse cell, no sizes and no habitats. So the box is first filled by rule (crowns where a species would grow fastest, ages as on
ground wiped at random once in INTERVAL years), then grows by itself for SETTLE years, and last each species is scaled in each coarse cell to what is filed."""

from __future__ import annotations

import numpy as np

from .drift import ring

INTERVAL = 300.0  # years; weald's own reset, which is all that wipes stands in the joined history
SETTLE = 150  # years an opened box grows its own sizes and places before it is scaled; tried at 0 and 150
MOST = 8.0  # times a species' stems may be scaled up at once
RIM = 3  # coarse cells around the box that send seed


def crowns(h, bp: int, box, taxa, rim: int = 0) -> np.ndarray:
    """m² of crown a hectare, (rows, columns, species), of the coarse cells of a box and of a rim around it. Beyond the map there is none."""
    at = np.flatnonzero(np.asarray(h.years) == bp)
    if not at.size:
        raise ValueError(f"this history has no map of {bp} years before 1950")
    c, (x0, y0, x1, y1) = h.head["cell_m"], box
    if any(v % c for v in (x0 - h.head["west"], h.head["north"] - y1, x1 - x0, y1 - y0)):
        raise ValueError(f"the box must follow the history's cells of {c} m")
    r0, r1, c0, c1 = (int(v // c) for v in (h.head["north"] - y1, h.head["north"] - y0, x0 - h.head["west"], x1 - h.head["west"]))
    layers, out = {x["key"]: x for x in h.head["layers"]}, np.zeros((r1 - r0 + 2 * rim, c1 - c0 + 2 * rim, len(taxa)))
    for i, t in enumerate(taxa):
        if x := layers.get(f"crown_{t}"):
            a = np.zeros(h.head["ny"] * h.head["nx"])
            a[h.cell] = x["lo"] + x["step"] * h.layer(x["key"])[at[0]].astype(float)
            out[..., i] = np.pad(a.reshape(h.head["ny"], -1), rim)[r0 : r1 + 2 * rim, c0 : c1 + 2 * rim]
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
    return ring(shape, cell_m, crowns(h, bp, box, taxa, RIM), h.head["cell_m"], disp_m, seed_m2)
