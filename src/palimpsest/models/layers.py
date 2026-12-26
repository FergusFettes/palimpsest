"""Map layers of the ground: what each field is, its unit, and how far to trust it."""

from __future__ import annotations

import numpy as np

MISSING = 65535
MONTH_DAYS = np.array([31, 28.25, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31])

HABITAT = {"water": "#5b9fc4", "riverbank": "#3f8f86", "floodplain": "#8fc3a8", "valley_floor": "#b9cf8d", "lower_slope": "#dcd08a",
           "mid_slope": "#d3a96a", "upper_slope": "#a97f62", "steep": "#6f6470", "bog": "#6b5a7a"}
BEDROCK = {"unknown": "#bdbdbd", "chalk": "#e9efc4", "limestone": "#8fb8d6", "sandstone": "#e2a45c", "mudstone_shale": "#a8a29a",
           "siltstone_heterolithic": "#c9bd8f", "conglomerate_breccia": "#b9784f", "coal_bearing": "#5c5f66", "evaporite_bearing": "#e7b7c4",
           "felsic_igneous": "#e0605e", "mafic_igneous": "#6a4a8c", "volcaniclastic": "#4f9a7c", "metamorphic_psammite_quartzite": "#d6c7e6",
           "metamorphic_pelite_schist": "#8f86c2", "gneiss_migmatite": "#c56a9c", "unconsolidated_tertiary": "#efdca0"}
SUPERFICIAL = {"none_mapped": "#d9d6cc", "till": "#8fb3c9", "glaciofluvial_sand_gravel": "#e39ab0", "glaciolacustrine": "#a58fc4", "alluvium": "#efdf8a",
               "river_terrace": "#e8b06a", "peat": "#6b4f3f", "marine_estuarine": "#7fb89a", "blown_sand": "#f3cf72", "head_colluvium": "#c08a62",
               "raised_beach_marine_terrace": "#d9793f", "lacustrine": "#6f86b8", "other_diamicton": "#6d9a8c"}


def layer(key, group, label, unit, status, ramp, a, *, text, land=None, agg=None, span=0.0, digits=0) -> tuple[dict, np.ndarray]:
    """One layer as 16-bit numbers. `a` is (ny, nx) or (ny, nx, 12); no value, or no land, is MISSING.
    `span` is the least range the colours may cover, so a flat map looks flat."""
    a = np.asarray(a, float)
    ok = np.isfinite(a)
    if land is not None:
        ok &= land if a.ndim == 2 else land[..., None]
    lo, hi = (float(a[ok].min()), float(a[ok].max())) if ok.any() else (0.0, 1.0)
    step = max(hi - lo, 1e-9) / (MISSING - 1)
    q = np.where(ok, np.round((np.where(ok, a, lo) - lo) / step), MISSING).astype("<u2")
    if q.ndim == 3:
        q = np.ascontiguousarray(np.moveaxis(q, -1, 0))
    return dict(key=key, group=group, label=label, unit=unit, status=status, ramp=ramp, lo=lo, step=step, months=a.ndim == 3, agg=agg,
                span=span, digits=digits, text=text), q


def classes(key, group, label, status, table, index, *, text, land=None) -> tuple[dict, np.ndarray]:
    """A layer of named classes. `index` counts along `table`, a dict of name to colour."""
    a = np.asarray(index, float)
    ok = np.isfinite(a) if land is None else np.isfinite(a) & land
    return dict(key=key, group=group, label=label, unit="", status=status, ramp=None, months=False, lo=0.0, step=1.0, text=text,
                labels=[k.replace("_", " ") for k in table], colours=list(table.values())), np.where(ok, np.nan_to_num(a), MISSING).astype("<u2")


def slope_deg(z, cell_m):
    gy, gx = np.gradient(z, cell_m)
    return np.degrees(np.arctan(np.hypot(gx, gy)))


def soil_water(f, treeless):
    """Water held in the soil at the start of each month, mm, averaged over the ground that is not water."""
    w = np.asarray(f["site_fraction"]) * ~np.asarray(treeless, bool)
    tot = w.sum(-1)
    held = ((f["swc_top"] + f["swc_sub"]) * w[..., None]).sum(-2)
    return np.where(tot[..., None] > 0, held / np.maximum(tot, 1e-9)[..., None], np.nan)


def shared(f, land, climate, ground):
    """Layers every ground can show, from the fields the trees are given. `climate` and `ground` are statuses."""
    made = "derived" if climate == "measured" else climate
    return [
        layer("tas", "Climate", "Temperature", "°C", climate, "heat", f["tas"], agg="mean", span=4, digits=1, text="Mean air temperature."),
        layer("pr", "Climate", "Rain", "mm", climate, "rain", f["pr"], agg="sum", span=60, text="Rain and melted snow."),
        layer("pet", "Climate", "Evaporation", "mm", made, "dry", f["pet"], agg="sum", span=40, text="What a wet surface could lose, worked out from temperature and day length (Thornthwaite and Mather 1957)."),
        layer("gdd5", "Climate", "Growing warmth", "°C days", made, "heat", f["gdd5"], span=300, text="Warmth above 5 °C, added up over the year. Most trees need a minimum."),
        layer("t_cold", "Climate", "Coldest month", "°C", made, "heat", f["t_cold"], span=3, digits=1, text="Mean temperature of the coldest month."),
        layer("balance", "Water", "Water balance", "mm", made, "balance", f["pr"] - f["pet"], land=land, agg="sum", span=60, text="Rain less evaporation demand. Below zero, plants draw down the soil."),
        layer("soilwater", "Water", "Water held in soil", "mm", "assumed" if ground != "invented" else ground, "wet", soil_water(f, f["treeless"]), land=land, agg="mean", span=30,
              text="weald's two-layer soil store at the start of the month, in the average year. The trees do not drink from it where wold's engine runs. It rests on the assumed soil depth."),
        layer("depth", "Ground", "Soil depth", "m", ground, "soil", f["cell_soil_depth"], land=land, span=0.5, digits=2, text="A rule from slope: thinner on steep ground."),
    ]
