"""What the map draws around the model: today's rivers and names, and the land beyond the square. The model
never reads any of it. Rivers and names are Ordnance Survey open data that wold has already downloaded."""

from __future__ import annotations

import csv
import hashlib
import io
import re
import shutil
import uuid
import zipfile
from functools import lru_cache
from pathlib import Path

import numpy as np

from .cuts import HOME, OUT, found

RIVERS, NAMES = "os_open_rivers/oprvrs_gpkg_gb.zip", "os_open_names/opname_csv_gb.zip"
LINES = OUT / "rivers/britain-recorded-3f8ee24f.npz"
LINES_SUM = "42889e6ad168cac71e5fd6d997230d15a91dff81ccc0ea6527801259f7a9571a"
LINE_M, NORTH, ACROSS = 50, 1_230_000, 13_200  # wold's river lines: their pixels, and their grid
KINDS = {"City": ("town", 5), "Town": ("town", 4), "Village": ("town", 2), "Hamlet": ("town", 1), "Hill Or Mountain": ("hill", 3), "Inland Water": ("water", 4),
         "Tidal Water": ("water", 4), "Bay": ("water", 3), "Valley": ("hill", 2), "Woodland Or Forest": ("wood", 1)}


def _upstream(length, start, end):
    """River length above and including each link, in km; where a river splits, its share."""
    node, idx = np.unique(np.concatenate([start, end]), return_inverse=True)
    a, b = idx[: len(start)], idx[len(start) :]
    out = np.bincount(a, minlength=len(node)).astype(float)
    wait = np.bincount(b, minlength=len(node))
    carried, total = np.zeros(len(node)), np.zeros(len(a))
    order = np.argsort(a, kind="stable")
    first = np.searchsorted(a[order], np.arange(len(node) + 1))
    ready = np.flatnonzero(wait == 0)
    while len(ready):
        links = order[np.concatenate([np.arange(first[n], first[n + 1]) for n in ready])].astype(int)
        total[links] = length[links] / 1000 + carried[a[links]] / out[a[links]]
        np.add.at(carried, b[links], total[links])
        np.subtract.at(wait, b[links], 1)
        ready = np.unique(b[links][wait[b[links]] == 0])
    return np.maximum(total, length / 1000)


@lru_cache(maxsize=1)
def _rivers(path: Path):
    import pyogrio
    import shapely
    from wold.sources.ground import DUG, STRAIGHT

    d = pyogrio.read_dataframe(f"/vsizip/{path}/Data/oprvrs_gb.gpkg", layer="watercourse_link",
                               columns=["length", "start_node", "end_node", "form", "watercourse_name"])
    km = _upstream(d["length"].to_numpy(float), d["start_node"].to_numpy(str), d["end_node"].to_numpy(str))
    line, name, form = shapely.force_2d(d.geometry.values), d["watercourse_name"].fillna("").astype(str), d["form"]
    ends = shapely.distance(shapely.get_point(line, 0), shapely.get_point(line, -1))
    straight = shapely.length(line) / np.maximum(ends, 1) < STRAIGHT
    # wold's own rule for what people dug
    dug = name.str.contains(DUG, case=False, flags=re.I) | (form == "canal") | ((name == "") & (form == "inlandRiver") & straight)
    keep = ~dug.to_numpy(bool)
    return shapely.STRtree(line[keep]), name.to_numpy(str)[keep], km[keep], (form == "lake").to_numpy(bool)[keep]


@lru_cache(maxsize=1)
def _is(path: Path, want: str) -> bool:
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest() == want


def checked(path: Path, want: str = LINES_SUM, home: Path = HOME) -> Path:
    """The national rivers this version was tested with, from a copy of our own. wold keeps them outside git, where they have been overwritten."""
    mine = home / "rivers" / f"{want[:12]}.npz"
    if mine.exists() and _is(mine, want):
        return mine
    if not path.exists():
        return published(want)
    mine.parent.mkdir(parents=True, exist_ok=True)
    part = mine.with_name(f".part-{uuid.uuid4().hex[:8]}")
    try:
        shutil.copyfile(path, part)
        if not _is(part, want):
            raise ValueError(f"{path} is not the river network this version was tested with")
        part.rename(mine)
    finally:
        part.unlink(missing_ok=True)
    return mine


def published(want: str) -> Path:
    """The same river lines from wold's published data, 160 MB, fetched once and kept by wold under their checksum."""
    from wold import hub

    try:
        d = hub.data()
        if want not in {f["sha256"] for f in d.about["files"]}:
            raise FileNotFoundError(f"{d.root} has other river lines than this version was tested with")
        return d.rivers
    except (OSError, ValueError) as e:  # no network, or no such data
        raise FileNotFoundError(f"no river lines on this machine, and none could be fetched: {e}") from e


@lru_cache(maxsize=1)
def _lines(path: Path):
    from wold.rivers import PARAMS

    with np.load(checked(path)) as z:
        cell, q = z["cell"], z["flow"].mean(1)
    order = np.argsort(cell)
    return cell[order], q[order], PARAMS["width_at_mean"][0], PARAMS["width_exp"][0]


LEAST_FLOW = 0.004  # m3/s for each km of river above: less, and the line has missed wold's river
MOST_FLOW = 0.2  # more, and it is a larger river beside it; the wettest hills give about 0.1


def flows(line, km) -> np.ndarray:
    """Mean flow (m3/s) of each river line, `km` of river above it, from wold's national rivers. 0 where wold has none."""
    import shapely

    if not len(line):
        return np.zeros(0)
    try:
        cell, q, *_ = _lines(LINES)
    except FileNotFoundError:
        return np.zeros(len(line))
    at = shapely.get_coordinates(shapely.line_interpolate_point(np.asarray(line)[:, None], [0.1, 0.3, 0.5, 0.7, 0.9], normalized=True))
    r, c = ((NORTH - at[:, 1]) // LINE_M).astype(int), (at[:, 0] // LINE_M).astype(int)
    big, own, most, least = np.repeat(km > 200, 5), np.zeros(len(at)), np.zeros(len(at)), np.full(len(at), np.inf)
    for a in range(-4, 5):  # a wide river's line may lie 200 m from the mapped one
        for b in range(-4, 5):
            k = (r + a) * ACROSS + c + b
            i = np.minimum(np.searchsorted(cell, k), len(cell) - 1)
            v = np.where(cell[i] == k, q[i], 0)
            most = np.maximum(most, v)
            if max(abs(a), abs(b)) < 2:
                least = np.where(v > 0, np.minimum(least, v), least)
            if a == b == 0:
                own = v
    own = np.where(own > 0, own, np.where(np.isfinite(least), least, 0))
    pick = np.where(big & (own < LEAST_FLOW * np.repeat(km, 5)), most, own).reshape(-1, 5)
    fits = (pick > 0) & (pick >= LEAST_FLOW * km[:, None]) & (pick <= MOST_FLOW * (km[:, None] + 0.5))
    low = np.where(fits.any(1), np.where(fits, pick, np.inf).min(1), 0)
    out = np.where(km > 200, np.median(pick, 1), low)  # of a stream the least, for its last steps lie in the pixels of the river it joins
    out = np.where(shapely.length(line) < 150, np.minimum(out, MOST_FLOW * (km + 0.5)), out)
    return np.where(out < LEAST_FLOW * km, 0, out)


def rivers(box) -> list[dict]:
    """Natural rivers in a box: points in metres from its top left corner, going downstream, with the river length upstream (km), and where wold
    has them the mean flow (m3/s) and the width at that flow (m)."""
    import shapely

    if not (path := found(RIVERS)):
        return []
    tree, name, km, lake = _rivers(path)
    x0, y0, x1, y1 = box
    tol = (x1 - x0) / 4000
    out, inside = [], np.sort(tree.query(shapely.box(*box)))
    flow = flows(tree.geometries[inside], km[inside])
    _, _, one, power = _lines(LINES) if flow.any() else (0, 0, 0, 0)
    for i, q in zip(inside, flow, strict=True):
        p = shapely.get_coordinates(shapely.simplify(tree.geometries[i], tol))
        out.append(dict(n=str(name[i]), km=round(float(km[i]), 1), lake=bool(lake[i]),
                        p=np.round(np.stack([p[:, 0] - x0, y1 - p[:, 1]], -1)).astype(int).ravel().tolist()) | (dict(q=float(f"{q:.3g}"), w=round(float(one * q**power), 1)) if q > 0 else {}))
    return sorted(out, key=lambda r: r["km"])


def names(box) -> list[dict]:
    """Today's names in a box."""
    from wold.sources.ground import _tile20

    x0, y0, x1, y1 = box
    if not (path := found(NAMES)):
        return []
    want = {_tile20(x, y) for x in np.arange(x0 // 20000 * 20000, x1, 20000) for y in np.arange(y0 // 20000 * 20000, y1, 20000)}
    out = {}
    with zipfile.ZipFile(path) as z:
        for f in z.namelist():
            if Path(f).suffix != ".csv" or Path(f).stem.upper() not in want:
                continue
            for r in csv.reader(io.TextIOWrapper(z.open(f), "utf-8-sig")):
                kind, x, y = KINDS.get(r[7]), float(r[8]), float(r[9])
                if kind and x0 <= x < x1 and y0 <= y < y1:
                    size = max(float(r[14]) - float(r[12]), float(r[15]) - float(r[13])) if r[12] and r[14] else 0
                    out[r[2], int(x) // 3000, int(y) // 3000] = dict(n=r[2], k=kind[0], r=kind[1], s=round(size), x=round(x - x0), y=round(y1 - y))
    return sorted(out.values(), key=lambda r: (-r["r"], -r["s"]))[:900]


def around(box, root) -> tuple[dict, list]:
    """1 km land around a box, for the backdrop: wide enough to fill a screen."""
    import json

    import wold

    bx0, by0, bx1, by1 = json.loads((Path(root) / "open/manifest.json").read_text())["bounds"]
    x0, y0, x1, y1 = box
    w, h = 1.6 * (x1 - x0), 0.9 * (y1 - y0)
    wide = (max(bx0, (x0 - w) // 1000 * 1000), max(by0, (y0 - h) // 1000 * 1000),
            min(bx1, -(-(x1 + w) // 1000) * 1000), min(by1, -(-(y1 + h) // 1000) * 1000))
    f = wold.fetch(wide, "open", root, groups=("static",)).fields
    z = np.nan_to_num(f["elevation"])
    return dict(box=wide, ny=z.shape[0], nx=z.shape[1], x=x0 - wide[0], y=wide[3] - y1), [
        np.round((z + 100) * 10).clip(0, 65535).astype("<u2"),
        np.round(255 * np.nan_to_num(f["land_fraction"]) * (1 - np.nan_to_num(f["open_water_fraction"]))).astype("u1")]
