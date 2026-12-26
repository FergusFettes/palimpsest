"""Bog as a kind of ground of its own, on cells of 100 m: two bounds wold has grown, never one alone, or for runs that start today the peat Scotland has mapped."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np

OUT = Path("out").expanduser()
SQUARES = OUT / "gb-a1ade48-coast/natural"  # the national squares and what their peat was grown on
INPUTS = OUT / "peat-nation-a1ade48-coast/in-sea-open.npz"
BOUNDS = {"dry": "bogs-in-parts-by-cell-a1ade48-coast", "wet": "peat-usual-by-cell-a1ade48-coast"}
MAPS = "*/peat-map-100m.npz"  # Carbon and Peatland 2016 by the hectare: where peat is, not how deep
DEPTH = 1.0  # m of peat on a mapped bog, a guess; Scotland calls a soil peat from half a metre
KM = 1000


def file(which: str, box) -> Path:
    """wold's bog of today that covers a box."""
    if any(v % KM for v in box):
        raise ValueError("bog is laid on whole square kilometres: the box's sides must be so")
    for path in sorted((OUT / BOUNDS[which]).glob("*-today.npz")):
        with np.load(path) as z:
            if all(z[k].min() - lo < KM and hi - z[k].max() < KM for k, lo, hi in (("cell_x", box[0], box[2]), ("cell_y", box[1], box[3]))):
                return path
    raise ValueError("wold has grown no bog on cells there")


def mapped(box, shape):
    """The share of each hectare that is mapped peat, and whose map it is."""
    for path in sorted(OUT.glob(MAPS)):
        with np.load(path) as z:
            head = json.loads(str(z["head"]))
            x0, y0, x1, y1 = head["box"]
            if x0 <= box[0] and y0 <= box[1] and box[2] <= x1 and box[3] <= y1 and (box[2] - box[0]) // shape[1] == head["cell_m"]:
                m = head["cell_m"]
                return z["peat"][(y1 - box[3]) // m :, (box[0] - x0) // m :][: shape[0], : shape[1]].astype(float), head["credit"]
    raise ValueError("wold has cut no map of peat there")


class Bog:
    """Which cells are bog, whole, and the water of open bog from its square kilometre."""

    def __init__(self, which: str, box, shape):
        from wold.exchange import BOG_M, FLOODED, PEAT_BASE, MapGround
        from wold.history.grown import Grown

        self.which, path, (ny, nx) = which, file("dry" if which == "mapped" else which, box), shape  # mapped bog takes its water from the dry set's squares
        self.res, self.base, self.flooded = (box[2] - box[0]) / nx, PEAT_BASE, ("water", *FLOODED)
        bare = MapGround(SQUARES, box)
        self.squares = MapGround(SQUARES, box, grown=Grown.read(INPUTS, path, *bare.squares, 0, bare=True))
        self.squares._turn(0)
        with np.load(path) as z:
            self.label, peat = str(z["label"]), np.zeros(shape)
            j, i = ((box[3] - z["cell_y"]) // self.res).astype(int), ((z["cell_x"] - box[0]) // self.res).astype(int)
            here = (j >= 0) & (j < ny) & (i >= 0) & (i < nx)
            peat[j[here], i[here]] = z["cell_bog"][-1][here]
        self.peat = np.where(peat >= BOG_M, peat, 0.0)
        if which == "mapped":
            share, credit = mapped(box, shape)
            self.peat, self.label = np.where(share >= 0.5, DEPTH, 0.0), f"mapped peat, {DEPTH:g} m deep by our guess; {credit}"  # a hectare the map leaves blank is laid without peat

    def ground(self, fields: dict, names: list) -> None:
        """Lay it: a bog cell's slopes are bog, its water, banks and floodplain are not. Every field by class gets one class more, the last."""
        hill = np.array([n not in self.flooded for n in names])
        share = np.nan_to_num(fields["site_fraction[class]"]).astype(float)
        slopes = share * hill
        self.on = (self.peat > 0) & (slopes.sum(-1) > 0)
        of = slopes / np.maximum(slopes.sum(-1, keepdims=True), 1e-9)
        mean = lambda v: (np.nan_to_num(v) * of).sum(-1)  # noqa: E731
        own = {"soil_depth[class]": np.maximum(self.peat, mean(fields["soil_depth[class]"])), "base_status[class]": np.full(share.shape[:2], self.base), "wetness[class]": np.ones(share.shape[:2])}
        for k in [k for k in fields if k.endswith("[class]") and k != "site_fraction[class]"]:
            v = fields[k]
            fields[k] = np.concatenate([v, own.get(k, mean(v) if v.ndim == 3 else None)[..., None].astype(v.dtype)], -1)
        left = np.where(self.on[..., None] & hill, 0.0, share)
        fields["site_fraction[class]"] = np.concatenate([left, np.where(self.on, slopes.sum(-1), 0.0)[..., None]], -1).astype("f4")
        self.hill = hill

    def area(self, area, land):
        """The engine's share of each kind of ground, (cells, kinds), with bog's."""
        on = self.on[land]
        self.at = np.nonzero(land)
        s = self.squares
        row, column = (self.at[0] * self.res // KM).astype(int), (self.at[1] * self.res // KM).astype(int)
        far = (s.at[0][s.bogs] - row[:, None]) ** 2 + (s.at[1][s.bogs] - column[:, None]) ** 2 + np.where(s.wet[s.bogs], 0, 1e6)
        self.of = far.argmin(1)  # its own square's bog, or the nearest where the square by its parts has none
        self.square = row * s.grid.shape[1] + column
        self.want = s.at[0][s.bogs] * s.grid.shape[1] + s.at[1][s.bogs]
        return np.c_[np.where(on[:, None] & self.hill, 0.0, area), np.where(on, (area * self.hill).sum(1), 0.0)]

    def year(self, out: dict, months: dict) -> dict:
        """The engine's year, (1, cells, kinds, ...), with open bog's water as the last kind; months: the year's climate by cell."""
        n = np.bincount(self.square, minlength=self.squares.grid.shape[0] * self.squares.grid.shape[1])
        mean = lambda v: np.stack([np.bincount(self.square, v[:, m], len(n)) for m in range(12)], -1) / np.maximum(n, 1)[:, None]  # noqa: E731
        mire = self.squares.mire.year({k: mean(v)[self.want][None] for k, v in months.items()})
        return {k: np.concatenate([v, mire[k][:, self.of]], 2) if k in ("index", "wetness", "water_depth") else v for k, v in out.items()}

    def state(self) -> dict:
        return {f"bog/{k}": np.array(v) for k, v in self.squares.mire.state.items()}

    def load(self, state: dict):
        m = self.squares.mire
        m.state = {k: np.ascontiguousarray(state[f"bog/{k}"]).copy() for k in m.state}
