"""Finished runs of a whole country: one picture a century or so, played back and never worked on.

A run is one .npz file on its own grid, wherever that reaches. Only cells that are land in some frame are kept, as
flat row numbers in `cell`, north row first. Every layer is one array, frames by cells, so a layer can be read without the others.

    head            JSON: nx, ny, west, north, cell_m, title, credit, faults (what a viewer must be told), layers; and label, if wold's peat
                    came with one: what must be said wherever the run is shown. It opens faults, and goes with any world opened from the run
    years_bp        int32, one a frame, oldest first; years before 1950
    cell            int32, sorted
    land            uint8, frames by cells, 1 where the cell is land in that frame
    elevation       int16, one a cell, metres; for the shading alone, and may be left out
    layer/<key>     uint8, uint16 or int16, frames by cells
    events          JSON, may be left out: what happened in the run and where, a short row each, oldest first:
                    bp (year before 1950), east, north (metres), kind (a few words, the same for all of its kind), text (one
                    line), and if there is one, path ([[east, north], ...], such as a storm's track) and km2. Only what the run did.

A layer in the head: key, label, and either labels and colours (the stored number is a place in the list) or lo, step,
unit, max and ramp (value = lo + step * number). `none` is the stored number that means no value. `group` is its heading.
A layer named share_<species> is that species' share of basal area, or of the ground if its text says so; `lead` is the leading species.
crown_<species> is its crown area, m2 a ha; the page draws the mix through time from these where there are no shares.
"""

from __future__ import annotations

import io
import json
import zipfile
from pathlib import Path

import numpy as np

ROOT, FOLDER = Path("runs"), "histories"  # the server sets its own root
KINDS = {"u1", "u2", "i2"}
NEEDS = {"nx", "ny", "west", "north", "cell_m", "title", "credit", "faults", "layers"}
EVENT = {"bp": int, "east": (int, float), "north": (int, float), "kind": str, "text": str}
FIXED = {"head", "years_bp", "cell", "land"}


class Writer:
    """Write a run layer by layer, so no more than one layer need be in memory."""

    def __init__(self, path: Path, *, years_bp, land, west: float, north: float, cell_m: float, title: str, credit: str, faults: str, elevation=None, label: str | None = None):
        """land: frames by rows by columns. elevation: rows by columns, metres. label: MapGround.settings()["given"]["grown"]["label"]."""
        land = np.asarray(land, bool)
        t, self.ny, self.nx = land.shape
        years = np.asarray(years_bp, "<i4")
        if years.shape != (t,) or (np.diff(years) >= 0).any():
            raise ValueError("years_bp needs one year a frame, oldest first")
        self.cell = np.flatnonzero(land.any(0)).astype("<i4")
        self.frames, self.path, self.part = t, Path(path), Path(path).with_suffix(".part")
        self.head = dict(nx=self.nx, ny=self.ny, west=west, north=north, cell_m=cell_m, title=title, credit=credit, faults=faults, layers=[])
        if label is not None:
            if not (label := str(label).strip()):
                raise ValueError("the label of the peat is empty")
            self.head |= dict(label=label, faults=f"Bogs: {label}. {faults}".strip())
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.zip = zipfile.ZipFile(self.part, "w", zipfile.ZIP_DEFLATED, compresslevel=4)
        self._put("years_bp", years)
        self._put("cell", self.cell)
        self._put("land", land.reshape(t, -1)[:, self.cell].astype("u1"))
        if elevation is not None:
            self._put("elevation", np.nan_to_num(np.asarray(elevation, "f4")).reshape(-1)[self.cell].clip(-32000, 32000).round().astype("<i2"))

    def _put(self, name: str, a: np.ndarray):
        with self.zip.open(f"{name}.npy", "w", force_zip64=True) as f:
            np.lib.format.write_array(f, np.ascontiguousarray(a), allow_pickle=False)

    def layer(self, data, *, key: str, label: str, **about):
        """data: frames by rows by columns, or frames by cells."""
        a = np.asarray(data)
        if a.shape == (self.frames, self.ny, self.nx):
            a = a.reshape(self.frames, -1)[:, self.cell]
        if a.shape != (self.frames, len(self.cell)):
            raise ValueError(f"{key} has the shape {a.shape}")
        about = {"key": key, "label": label, "type": a.dtype.str[1:]} | about
        _check_layer(about)
        if key in [x["key"] for x in self.head["layers"]]:
            raise ValueError(f"{key} is there already")
        self._put(f"layer/{key}", a.astype(a.dtype.newbyteorder("<")))
        self.head["layers"].append(about)

    def events(self, rows: list[dict]):
        self._put("events", pack_events(rows))

    def close(self):
        self._put("head", np.frombuffer(json.dumps(self.head).encode(), "u1"))
        self.zip.close()
        self.part.replace(self.path)

    def __enter__(self):
        return self

    def __exit__(self, kind, *_):
        if kind is None:
            self.close()
        else:
            self.zip.close()
            self.part.unlink(missing_ok=True)


def pack_events(rows: list[dict]) -> np.ndarray:
    for r in rows:
        for k, t in EVENT.items():
            if not isinstance(r.get(k), t) or isinstance(r[k], bool):
                raise ValueError(f"an event needs {k}: {r}")
        if len(r["text"]) > 120 or r.keys() - EVENT.keys() - {"path", "km2"}:
            raise ValueError(f"an event is a short row of {', '.join(EVENT)}, path and km2: {r}")
    return np.frombuffer(json.dumps(sorted(rows, key=lambda r: -r["bp"])).encode(), "u1")


def add_events(path: Path, rows: list[dict]):
    """Give a finished file its events, once."""
    a = pack_events(rows)
    with zipfile.ZipFile(path, "a", zipfile.ZIP_DEFLATED) as z:
        if "events.npy" in z.namelist():
            raise ValueError(f"{Path(path).name} has events already")
        with z.open("events.npy", "w") as f:
            np.lib.format.write_array(f, a, allow_pickle=False)


def drowned(h: "History", peat: str = "peat_depth", least_m: float = 0.3, least_km2: float = 25) -> list[dict]:
    """Peatland that was land in one frame and not in the next, a row for each patch that touches."""
    from scipy.ndimage import label

    x = next(x for x in h.head["layers"] if x["key"] == peat)
    land, depth, km2 = h.layer("land").astype(bool), h.layer(peat), (h.head["cell_m"] / 1000) ** 2
    nx, ny, rows = h.head["nx"], h.head["ny"], []
    for t in range(1, len(h.years)):
        deep = x["lo"] + x["step"] * depth[t - 1].astype("f4") >= least_m
        if "none" in x:
            deep &= depth[t - 1] != x["none"]
        g = np.zeros(nx * ny, bool)
        g[h.cell[land[t - 1] & ~land[t] & deep]] = True
        patch, _ = label(g.reshape(ny, nx), np.ones((3, 3)))
        for k in np.flatnonzero(np.bincount(patch.ravel())[1:] * km2 >= least_km2) + 1:
            y, c = np.nonzero(patch == k)
            i = np.argmin((y - y.mean()) ** 2 + (c - c.mean()) ** 2)
            size = round(len(y) * km2)
            rows.append(dict(bp=int(h.years[t]), east=h.head["west"] + (int(c[i]) + 0.5) * h.head["cell_m"], north=h.head["north"] - (int(y[i]) + 0.5) * h.head["cell_m"],
                             kind="Peatland drowned", text=f"{size:,} km² of peatland lost to the sea", km2=size))
    return rows


def arrivals(h: "History", least: float = 5, least_km2: float = 25, layers: str = "share_") -> list[dict]:
    """The first frame in which a tree has `least` or more, in the unit of its layer, on `least_km2` of a 100 km square, for those not there at the start.
    layers: how the keys of the layers to read begin."""
    cell, m, years = h.cell.astype("i8"), h.head["cell_m"], h.years
    east, north = h.head["west"] + (cell % h.head["nx"] + 0.5) * m, h.head["north"] - (cell // h.head["nx"] + 0.5) * m
    names, square = np.unique(np.floor(east / 1e5) * 1000 + np.floor(north / 1e5), return_inverse=True)
    need, land, rows = least_km2 / (m / 1000) ** 2, h.layer("land").astype(bool), []
    for x in h.head["layers"]:
        if not x["key"].startswith(layers):
            continue
        a = h.layer(x["key"])
        there = land & (x["lo"] + x["step"] * a.astype("f4") >= least)
        if "none" in x:
            there &= a != x["none"]
        enough = np.stack([np.bincount(square[f], minlength=len(names)) for f in there]) >= need
        for s in np.flatnonzero(enough.any(0) & ~enough[0]):
            t = int(enough[:, s].argmax())
            on = np.flatnonzero(there[t] & (square == s))
            i = on[np.argmin((east[on] - east[on].mean()) ** 2 + (north[on] - north[on].mean()) ** 2)]
            rows.append(dict(bp=int(years[t]), east=float(east[i]), north=float(north[i]), kind=f"First {x['label'].lower()}", text=f"{x['label']} takes hold here, the first in this 100 km square"))
    return rows


def _check_layer(x: dict):
    if x["type"] not in KINDS:
        raise ValueError(f"{x['key']} is {x['type']}; a layer is uint8, uint16 or int16")
    if "labels" in x:
        if len(x["labels"]) != len(x.get("colours", ())):
            raise ValueError(f"{x['key']} needs a colour for each label")
    elif missing := {"lo", "step", "unit", "max", "ramp"} - x.keys():
        raise ValueError(f"{x['key']} lacks {', '.join(sorted(missing))}")


class History:
    def __init__(self, path: Path):
        self.path = Path(path)
        with zipfile.ZipFile(self.path) as z:
            self.head = json.loads(self._read(z, "head").tobytes())
            self.years, self.cell = self._read(z, "years_bp"), self._read(z, "cell")
            self.elevation = self._read(z, "elevation") if "elevation.npy" in z.namelist() else None
            self.events = json.loads(self._read(z, "events").tobytes()) if "events.npy" in z.namelist() else []
        if missing := NEEDS - self.head.keys():
            raise ValueError(f"{self.path.name} lacks {', '.join(sorted(missing))}")
        for x in self.head["layers"]:
            _check_layer(x)

    @staticmethod
    def _read(z: zipfile.ZipFile, name: str) -> np.ndarray:
        return np.lib.format.read_array(io.BytesIO(z.read(f"{name}.npy")), allow_pickle=False)

    def layer(self, key: str) -> np.ndarray:
        if key != "land" and key not in [x["key"] for x in self.head["layers"]]:
            raise ValueError(f"no layer called {key}")
        with zipfile.ZipFile(self.path) as z:
            a = self._read(z, "land" if key == "land" else f"layer/{key}")
        if a.shape != (len(self.years), len(self.cell)):
            raise ValueError(f"{key} has the shape {a.shape}")
        return a

    def means(self, keys: list[str], where: np.ndarray | None = None) -> dict:
        """The mean of each layer over the land of each frame, or over the cells of `where` alone, in the layer's own unit; null where nothing has a value."""
        land, by, out = self.layer("land").astype(bool), {x["key"]: x for x in self.head["layers"]}, {}
        if unknown := [k for k in keys if k not in by]:
            raise ValueError(f"no layer called {unknown[0]}")
        if where is not None:
            land &= where
        for k in keys:
            a, x = self.layer(k), by[k]
            if "labels" in x:
                raise ValueError(f"{k} is a list of kinds and has no mean")
            ok = land & (a != x["none"]) if "none" in x else land
            n = ok.sum(1)
            s = np.where(ok, a, 0).sum(1, dtype="f8")
            out[k] = [x["lo"] + x["step"] * float(v / m) if m else None for v, m in zip(s, n)]
        return out

    def about(self) -> dict:
        return self.head | {"years_bp": self.years.tolist(), "cells": len(self.cell), "elevation": self.elevation is not None, "events": self.events}


def histories(root: Path) -> list[dict]:
    out = []
    for p in sorted((root / FOLDER).glob("[a-z0-9]*.npz")):
        h = History(p)
        out.append(dict(name=p.stem, title=h.head["title"], frames=len(h.years)))
    return out
