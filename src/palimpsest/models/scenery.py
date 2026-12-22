"""What the map draws around the model: today's rivers and names, and the land beyond the square. The model
never reads any of it. Rivers and names are Ordnance Survey open data that wold has already downloaded."""

from __future__ import annotations

import csv
import io
import re
import zipfile
from functools import lru_cache
from pathlib import Path

import numpy as np

RAW = Path("raw").expanduser()
RIVERS, NAMES = "os_open_rivers/oprvrs_gpkg_gb.zip", "os_open_names/opname_csv_gb.zip"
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
def _rivers(raw: Path):
    import pyogrio
    import shapely
    from wold.sources.ground import DUG, STRAIGHT

    d = pyogrio.read_dataframe(f"/vsizip/{raw / RIVERS}/Data/oprvrs_gb.gpkg", layer="watercourse_link",
                               columns=["length", "start_node", "end_node", "form", "watercourse_name"])
    km = _upstream(d["length"].to_numpy(float), d["start_node"].to_numpy(str), d["end_node"].to_numpy(str))
    line, name, form = shapely.force_2d(d.geometry.values), d["watercourse_name"].fillna("").astype(str), d["form"]
    ends = shapely.distance(shapely.get_point(line, 0), shapely.get_point(line, -1))
    straight = shapely.length(line) / np.maximum(ends, 1) < STRAIGHT
    # wold's own rule for what people dug
    dug = name.str.contains(DUG, case=False, flags=re.I) | (form == "canal") | ((name == "") & (form == "inlandRiver") & straight)
    keep = ~dug.to_numpy(bool)
    return shapely.STRtree(line[keep]), name.to_numpy(str)[keep], km[keep], (form == "lake").to_numpy(bool)[keep]


def rivers(box, raw=RAW) -> list[dict]:
    """Natural rivers in a box: points in metres from its top left corner, with the river length upstream."""
    import shapely

    if not (raw / RIVERS).exists():
        return []
    tree, name, km, lake = _rivers(raw)
    x0, y0, x1, y1 = box
    tol = (x1 - x0) / 4000
    out = []
    for i in np.sort(tree.query(shapely.box(*box))):
        p = shapely.get_coordinates(shapely.simplify(tree.geometries[i], tol))
        out.append(dict(n=name[i], km=round(float(km[i]), 1), lake=bool(lake[i]),
                        p=np.round(np.stack([p[:, 0] - x0, y1 - p[:, 1]], -1)).astype(int).ravel().tolist()))
    return sorted(out, key=lambda r: r["km"])


def names(box, raw=RAW) -> list[dict]:
    """Today's names in a box."""
    from wold.sources.ground import _tile20

    x0, y0, x1, y1 = box
    if not (raw / NAMES).exists():
        return []
    want = {_tile20(x, y) for x in np.arange(x0 // 20000 * 20000, x1, 20000) for y in np.arange(y0 // 20000 * 20000, y1, 20000)}
    out = {}
    with zipfile.ZipFile(raw / NAMES) as z:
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
