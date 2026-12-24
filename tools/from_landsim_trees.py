"""landsim's forest run as a history: what covers the ground, the leading tree, and each tree's cover.
uv run --with zstandard python tools/from_landsim_trees.py <member_0.zarr> <store.zarr> <its water run as a history.npz> <out.npz>

The landscape classes and their colours are those of landsim's viewer (overview.py, web/static/viewer.js), but without its rule for
summers too cold for plants, whose warmth is not in the run."""
import itertools
import json
import sys
from pathlib import Path

import numpy as np
import zstandard
from from_landsim import KM, NORTH, WEST, height

from palimpsest.history import History, Writer, add_events, arrivals
from palimpsest.models.trees import COLOURS

NY, NX = 1300, 1100
CLASSES = {"Ice": "#f4f7fb", "Sparse ground": "#b9ad9a", "Heath": "#a06c94", "Grass": "#d8c96a", "Sedge and fen": "#6fae8c", "Bog": "#8a7a3e", "Scrub": "#9bb05a",
           "Birch and aspen wood": "#7fbf4d", "Pine wood": "#2f6b3a", "Broadleaved wood": "#3f8f3a", "Wet wood": "#4c8c7c"}
NAMES = list(CLASSES)
OF = {"dwarf_shrub_heath": 2, "c3_grass": 3, "sedge_reed": 4, "moss_sphagnum": 5, "shrub": 6, "temperate_broadleaf_pioneer": 7, "boreal_needleleaf": 8,
      "temperate_broadleaf_shade_tolerant": 9, "broadleaf_evergreen": 9, "wet_woodland": 10}
WET = [None, 4, 5, 5, 10, 4, None]  # none, fen, raised bog, blanket bog, carr, marsh, saltmarsh


def array(run: Path, name: str, at: tuple = ()) -> np.ndarray:
    """All frames of one array, or of one of its bands."""
    m = json.loads((run / name / "zarr.json").read_text())
    if [c["name"] for c in m["codecs"]] != ["bytes", "zstd"] or m["shape"][-2:] != [NY, NX] or m["data_type"] != "uint8":
        raise ValueError(f"{name} is stored in a new way")
    out, unzip = np.full((m["shape"][0], NY, NX), m["fill_value"], "u1"), zstandard.ZstdDecompressor()
    for t, y, x in itertools.product(range(len(out)), range(-(-NY // 256)), range(-(-NX // 256))):
        p = run.joinpath(name, "c", str(t), *map(str, at), str(y), str(x))
        if p.exists():
            c = np.frombuffer(unzip.decompress(p.read_bytes(), max_output_size=65536), "u1").reshape(256, 256)
            to = out[t, y * 256:(y + 1) * 256, x * 256:(x + 1) * 256]
            to[:] = c[:to.shape[0], :to.shape[1]]
    return out


if __name__ == "__main__":
    run, store, out = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[4])
    about, water = json.loads((run / "zarr.json").read_text())["attributes"], History(Path(sys.argv[3]))
    if about["years_bp"] != water.years.tolist() or about["water"]["params_hash"] not in water.head["credit"]:
        raise ValueError("these are not the forest and the water of one run")
    land, ice, q = array(run, "land") > 0, array(run, "ice") > 0, about["quant"]
    credit = f"landsim, trees s1-det, seed {about['seed']}, store {about['store'][:8]}, with water {about['water']['run']}"
    faults = "landsim's old model, kept to compare with. The year each tree reaches the south and east edges is given to it, not found by it."
    with Writer(out, years_bp=about["years_bp"], land=land | ice, west=WEST, north=NORTH, cell_m=KM, elevation=height(store), title="landsim, forest", credit=credit, faults=faults) as w:
        cell = w.cell
        best, kind, total = np.zeros((len(land), len(cell)), "u1"), np.full((len(land), len(cell)), 1, "u1"), np.zeros((len(land), len(cell)), "u2")
        for k, name in enumerate(about["pfts"]):
            c = array(run, "pft_cover", (k,)).reshape(len(land), -1)[:, cell]
            total += c
            kind[c > best] = OF[name]
            np.maximum(best, c, out=best)
        kind[total < 0.3 * q] = 1
        at = np.searchsorted(cell, water.cell)
        same = (at < len(cell)) & (cell[np.minimum(at, len(cell) - 1)] == water.cell)
        wet = np.full(kind.shape, 255, "u1")
        wet[:, at[same]] = water.layer("wetland")[:, same]
        for k, to in enumerate(WET):
            if to is not None:
                kind[wet == k] = to
        kind[ice.reshape(len(land), -1)[:, cell]] = 0
        w.layer(kind, key="landscape", label="What covers the ground", group="Forest", labels=NAMES, colours=list(CLASSES.values()))
        best, lead, total = np.zeros_like(best), np.zeros_like(kind), np.zeros_like(total)
        trees = {}
        for k, name in enumerate(about["taxa"]):
            c = trees[name] = array(run, "taxon_cover", (k,)).reshape(len(land), -1)[:, cell]
            total += c
            lead[c > best] = k + 1
            np.maximum(best, c, out=best)
        lead[total < 0.1 * q] = 0
        w.layer(lead, key="lead", label="Leading tree", group="Forest", labels=["Few trees", *(t.capitalize() for t in about["taxa"])], colours=["#e8e5dd", *(COLOURS[t] for t in about["taxa"])],
                text="The tree with most cover, where trees cover a tenth of the ground or more.")
        w.layer(np.minimum(total, 255).astype("u1"), key="cover", label="Tree cover", group="Forest", lo=0, step=100 / q, unit="%", max=100, ramp="green")
        for name, c in trees.items():
            w.layer(c, key=f"share_{name}", label=name.capitalize(), group="Trees", lo=0, step=100 / q, unit="%", max=60, ramp="green", text="Share of the ground under it.")
    rows = arrivals(History(out))
    add_events(out, rows)
    print(len(cell), "cells,", len(rows), "events")
