"""All of Britain as it is today, at 1 km: ground, water and climate to lay under a finished national run. Nothing here changes with the date."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

import numpy as np

from .models import scenery
from .models.ground import store
from .models.layers import BEDROCK, HABITAT, MISSING, SUPERFICIAL, classes, layer

HEADINGS = {"Climate": "Today's climate", "Water": "Today's water", "Ground": "Today's ground"}
LEAST_KM = 25  # of river above a stretch for it to be drawn on the whole country


def _nice(v: float) -> float:
    t = 10 ** np.floor(np.log10(max(v, 1e-9)))
    return float(next(k for k in (1, 1.5, 2, 3, 4, 5, 6, 8, 10) if k * t >= v * 0.999) * t)


GIVEN_BACK = " The 24 natural lakes that a dam has changed have their size surveyed about 1904, good to a quarter."


def _layers(f, m):
    """Each layer as the ground of a live world has it, but by the year, one at a time so that little is held at once."""
    from wold import habitat

    land = np.nan_to_num(f["land_fraction"]) >= 0.5
    kinds = m["fields"]
    yield layer("elevation", "Ground", "Height", "m", "measured", "height", f["elevation"], land=land, text="Mean height above the sea. Under reservoirs it is the old water surface, not the valley floor.")
    yield layer("slope", "Ground", "Slope", "°", "derived", "steep", f["slope"], land=land, digits=1, text="Mean slope of the 50 m terrain inside the cell.")
    for key, name, table, text in (("bedrock", "Bedrock", BEDROCK, "Most common rock in the cell"), ("superficial", "Loose cover", SUPERFICIAL, "What lies on the rock: till, peat, river mud")):
        yield classes(key, "Ground", name, "measured", {k: table.get(k, "#999999") for k in kinds[f"{key}_class"]["enum"]}, f[f"{key}_class"], land=land, text=text + ", from the 1:625,000 geology map.")
    share = np.nan_to_num(f["site_fraction[class]"])
    names = [c["name"] for c in m["classes"]]
    yield classes("habitat", "Ground", "Habitat", "assumed", {k: HABITAT.get(k, "#999999") for k in names}, share.argmax(-1), land=land & (share.sum(-1) > 0), text="What covers most of the cell. wold's rules, from height above the nearest stream.")
    yield layer("base", "Ground", "Lime in soil", "0 to 1", "assumed", "lime", f["base_status"], land=land, digits=2, text="0 is acid, 1 is chalky. A lookup from rock and cover.")
    yield layer("water", "Water", "Lakes and rivers", "%", "measured", "wet", 100 * f["open_water_fraction"], land=land, text="Share of the cell under mapped inland water, without what people dug." + GIVEN_BACK)
    yield layer("runoff", "Water", "Runoff", "mm a year", "derived", "wet", habitat.runoff(f["pr"], f["pet"]), land=land, text="Rain that is not evaporated and leaves by rivers, by wold's yearly rule (Turc 1954, Pike 1964).")
    average = "The 1981 to 2010 average."
    yield layer("tas", "Climate", "Temperature", "°C", "measured", "heat", f["tas"].mean(-1), land=land, digits=1, text=f"Mean over the year. {average}")
    yield layer("t_cold", "Climate", "Coldest month", "°C", "derived", "heat", f["tas"].min(-1), land=land, digits=1, text=f"Mean temperature of the coldest month. {average}")
    yield layer("pr", "Climate", "Rain", "mm a year", "measured", "rain", f["pr"].sum(-1), land=land, text=f"Rain and melted snow. {average}")
    yield layer("pet", "Climate", "Evaporation", "mm a year", "derived", "dry", f["pet"].sum(-1), land=land, text=f"What a wet surface could lose. {average}")
    yield layer("rsds", "Climate", "Sunshine", "MJ/m² a day", "measured", "sun", f["rsds"].mean(-1), land=land, digits=1, text=f"Sun reaching level ground, mean over the year. {average}")


@lru_cache(maxsize=1)
def britain(root=None) -> tuple[dict, dict]:
    """(head, arrays by key): layers as a national run has them, but of one frame, north row first. Some seconds, once."""
    import wold

    root = root or store()
    m = json.loads((Path(root) / "open/manifest.json").read_text())
    box, layers, arrays = m["bounds"], [], {}
    f = wold.fetch(box, "open", root, groups=("static", "climate", "habitat")).fields
    for a, d in _layers(f, m):
        out = {k: a[k] for k in ("label", "lo", "step", "unit", "digits", "labels", "colours") if k in a}
        out |= dict(key=f"now_{a['key']}", group=HEADINGS[a["group"]], type="u2", none=MISSING, still=True, text=a["text"] + (" Assumed." if a["status"] == "assumed" else ""), ramp=a["ramp"] or "", max=0)
        if "labels" not in out:
            low, high = (a["lo"] + a["step"] * np.percentile(d[d != MISSING], (0.5, 99.5)))
            out |= dict(least=float(np.floor(low)) if a["lo"] > 1 else min(0.0, float(np.floor(low))) if a["key"] == "t_cold" else 0.0, max=_nice(high))
        if "labels" in out:
            out["labels"] = [v.capitalize() for v in out["labels"]]
        layers.append(out)
        arrays[out["key"]] = d
    ny, nx = d.shape
    rivers = [dict(km=r["km"], lake=r["lake"], p=r["p"]) for r in scenery.rivers(box) if r["km"] >= LEAST_KM]
    return dict(nx=nx, ny=ny, west=box[0], north=box[3], cell_m=(box[2] - box[0]) / nx, layers=layers, rivers=rivers), arrays
