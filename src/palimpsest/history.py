"""Finished runs of a whole country: one picture a century or so, played back and never worked on.

A run is one .npz file on its own grid, wherever that reaches. Only cells that are land in some frame are kept, as
flat row numbers in `cell`, north row first. Every layer is one array, frames by cells, so a layer can be read without the others.

    head            JSON: nx, ny, west, north, cell_m, title, credit, faults (what a viewer must be told), layers
    years_bp        int32, one a frame, oldest first; years before 1950
    cell            int32, sorted
    land            uint8, frames by cells, 1 where the cell is land in that frame
    elevation       int16, one a cell, metres; for the shading alone, and may be left out
    layer/<key>     uint8, uint16 or int16, frames by cells

A layer in the head: key, label, and either labels and colours (the stored number is a place in the list) or lo, step,
unit, max and ramp (value = lo + step * number). `none` is the stored number that means no value. `group` is its heading.
A layer named share_<species> is that species' share of basal area; `lead` is the leading species.
"""

from __future__ import annotations

import io
import json
import zipfile
from pathlib import Path

import numpy as np

FOLDER = "histories"
KINDS = {"u1", "u2", "i2"}
NEEDS = {"nx", "ny", "west", "north", "cell_m", "title", "credit", "faults", "layers"}
FIXED = {"head", "years_bp", "cell", "land"}


class Writer:
    """Write a run layer by layer, so no more than one layer need be in memory."""

    def __init__(self, path: Path, *, years_bp, land, west: float, north: float, cell_m: float, title: str, credit: str, faults: str, elevation=None):
        """land: frames by rows by columns. elevation: rows by columns, metres."""
        land = np.asarray(land, bool)
        t, self.ny, self.nx = land.shape
        years = np.asarray(years_bp, "<i4")
        if years.shape != (t,) or (np.diff(years) >= 0).any():
            raise ValueError("years_bp needs one year a frame, oldest first")
        self.cell = np.flatnonzero(land.any(0)).astype("<i4")
        self.frames, self.path, self.part = t, Path(path), Path(path).with_suffix(".part")
        self.head = dict(nx=self.nx, ny=self.ny, west=west, north=north, cell_m=cell_m, title=title, credit=credit, faults=faults, layers=[])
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
        return self.head | {"years_bp": self.years.tolist(), "cells": len(self.cell), "elevation": self.elevation is not None}


def histories(root: Path) -> list[dict]:
    out = []
    for p in sorted((root / FOLDER).glob("[a-z0-9]*.npz")):
        h = History(p)
        out.append(dict(name=p.stem, title=h.head["title"], frames=len(h.years)))
    return out
