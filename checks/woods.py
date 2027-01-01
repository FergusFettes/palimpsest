"""Pollen as a history of woods would shed it, beside the pollen counted in England. The rules were written before any count was read."""

import csv
import hashlib
import math
from pathlib import Path

import numpy as np

from palimpsest.history import History

# pollen shed for each unit of crown against grass, and how fast it falls, m/s: Githumbi et al. 2022, as landsim's priors/pollen.yaml gives them
SHED = {"birch": (5.1, 0.024), "pine": (6.1, 0.031), "hazel": (1.7, 0.025), "oak": (4.5, 0.035), "elm": (1.27, 0.032), "alder": (9.1, 0.021), "lime": (1.2, 0.032), "ash": (1.0, 0.022),
        "beech": (3.4, 0.057), "willow": (1.2, 0.022), "juniper": (2.1, 0.016)}
TREES = tuple(SHED)
WIND, SPREAD, POWER, BASIN, FAR = 3.0, 75.2, 0.125, 0.1, 100  # m/s; Prentice's two numbers; lake's radius and the farthest cell counted, km
RUNS = Path(__file__).parents[1] / "runs/histories"
STEP, LEAST, BLOCK = 500, 100, 50_000  # years; tree grains for a mix to count; m

# landsim's holdout of tree pollen: 1-degree squares by their south-west corner (longitude, latitude), and its sites in our file. Never to choose, start, seed or score by.
KEPT_SQUARES = {(-10, 53), (-9, 52), (-7, 53), (-7, 54), (-7, 58), (-6, 56), (-6, 58), (-5, 57), (-4, 52), (-4, 56), (-3, 52), (-1, 51), (-1, 53), (0, 51)}
KEPT_SITES = {"Horton Quarry", "William King Flour Mill", "Cookley", "Beckton", "Hornchurch marshes", "Aveley marshes", "Tilbury Fort", "King's Pool", "The Dowels Walland marsh"}


def is_kept(site, lon, lat):
    return site in KEPT_SITES or (math.floor(float(lon)), math.floor(float(lat))) in KEPT_SQUARES


def _split(path):
    """(open rows, names of the sites kept back). A row is open only if its name, its place and its own mark all say so."""
    with open(path, newline="") as f:
        rows = list(csv.DictReader(f))
    kept = {r["site"] for r in rows if r["kept"] != "0" or is_kept(r["site"], r["lon"], r["lat"])}
    return [r for r in rows if r["site"] not in kept], sorted(kept)


def kept_back(path):
    """What `counted` leaves out, in words."""
    return f"{len(_split(path)[1])} sites of landsim's holdout left out"


def counted(path):
    """(rows, share of each tree) of every open site and 500 years with enough grains."""
    rows = [r for r in _split(path)[0] if sum(float(r[t]) for t in TREES) >= LEAST]
    n = np.array([[float(r[t]) for t in TREES] for r in rows])
    return [dict(site=r["site"], at=(float(r["east"]), float(r["north"])), bp=int(r["from_bp"]), block=(int(float(r["east"]) // BLOCK), int(float(r["north"]) // BLOCK))) for r in rows], n / n.sum(1, keepdims=True)


def _weights():
    """Share of a tree's pollen that comes from each cell around: Prentice's curve, ring by ring, 1 km cells."""
    y, x = np.mgrid[-FAR : FAR + 1, -FAR : FAR + 1]
    d = np.hypot(y, x)
    half = 0.5 / np.sqrt(np.pi) * 2
    out = []
    for _, fall in SHED.values():
        b = SPREAD * fall / WIND
        left = lambda r: np.exp(-b * (np.maximum(r, BASIN) * 1000) ** POWER)  # noqa: B023, E731
        ring = (left(np.maximum(d - 0.5, 0)) - left(d + 0.5)) / np.maximum(2 * np.pi * d, 1)
        ring[FAR, FAR] = left(BASIN) - left(half)
        out.append(np.where(d <= FAR, ring, 0))
    return np.array(out)


def shed(name, rows, data):
    """What the history `name` would leave at the same places and times. Shares of trees, as counted."""
    p = RUNS / f"{name}.npz"
    if not p.exists():
        raise FileNotFoundError(f"runs/histories/{name}.npz")
    with open(p, "rb") as f:
        data.files[f"runs/histories/{name}.npz"] = hashlib.file_digest(f, "sha256").hexdigest()[:12]
    h = History(p)
    layers, w, years, land = {x["key"]: x for x in h.head["layers"]}, _weights(), np.array(h.years), h.layer("land") > 0
    maps = []
    for t in TREES:
        x = layers.get(f"crown_{t}") or layers[f"share_{t}"]  # both are ground under its crowns; the unit falls away in the shares
        a = h.layer(x["key"])
        maps.append(np.where(land & (a != x.get("none", -1)), a * x["step"], 0.0).astype("f4"))
    out = np.zeros((len(rows), len(TREES)))
    for i, r in enumerate(rows):
        frames = np.flatnonzero((years <= r["bp"]) & (years > r["bp"] - STEP))
        row, col = int((h.head["north"] - r["at"][1]) // 1000), int((r["at"][0] - h.head["west"]) // 1000)
        for k, m in enumerate(maps):
            out[i, k] = SHED[TREES[k]][0] * (_window(h, m, frames, row, col) * w[k]).sum()
    total = out.sum(1, keepdims=True)
    return np.divide(out, total, out=np.full_like(out, 1 / len(TREES)), where=total > 0)


def _window(h, m, frames, row, col):
    """The cells around a place, mean of some frames; nothing beyond the map."""
    ny, nx = h.head["ny"], h.head["nx"]
    a = np.zeros(ny * nx)
    a[h.cell] = m[frames].mean(0)
    a = np.pad(a.reshape(ny, nx), 2 * FAR)
    row, col = row + FAR, col + FAR
    return a[row : row + 2 * FAR + 1, col : col + 2 * FAR + 1]


def elsewhere(rows, seen):
    """The simple rule: a place has what the other blocks have in those years, each block once."""
    out = np.full_like(seen, 1 / len(TREES))
    for i, r in enumerate(rows):
        by = {}
        for q, s in zip(rows, seen, strict=True):
            if q["bp"] == r["bp"] and q["block"] != r["block"]:
                by.setdefault(q["block"], []).append(s)
        if by:
            out[i] = np.mean([np.mean(v, 0) for v in by.values()], 0)
    return out


def by_block(rows, miss):
    """Mean over blocks: each site's years, then each block's sites."""
    b = {}
    for r, m in zip(rows, miss, strict=True):
        b.setdefault(r["block"], {}).setdefault(r["site"], []).append(m)
    return {k: float(np.mean([np.mean(v) for v in s.values()])) for k, s in b.items()}


def apart(a, b):
    """Half the summed difference of two mixes: 0 the same, 1 nothing shared."""
    return np.abs(a - b).sum(1) / 2
