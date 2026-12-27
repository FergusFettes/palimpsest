"""weald's ground plants as map layers, by kind and month."""

from __future__ import annotations

import numpy as np

from .layers import MISSING

LOOK = {  # field in the table: label, unit, ramp, digits, text
    "cover": ("Plant cover", "%", "green", 0, "Share of the ground under the leaves of these plants."),
    "height": ("Plant height", "cm", "height", 0, "Height of the standing plants, live and dead. In a cell with several habitats, the mean weighted by cover."),
    "live": ("Live plants", "t/ha", "green", 2, "Dry weight of live leaf and shoot."),
    "dead": ("Dead plants", "t/ha", "soil", 2, "Dry weight of dead standing plants and litter."),
}
SCALE = {"cover": 100.0, "height": 100.0, "live": 1e-3, "dead": 1e-3}


def plant_layers(table: dict, frac: np.ndarray, land: np.ndarray, status: str) -> list[tuple[dict, np.ndarray]]:
    """Layers of (kind, month, ny, nx), the first kind being all of them together. table: kinds and arrays
    (ny, nx, class, kind, 12) per hectare of stand (weald's Runner.ground_table); frac (ny, nx, class)."""
    w = frac[..., None, None]
    total = np.maximum(frac.sum(-1), 1e-9)[..., None, None]
    cover = np.asarray(table["cover"], float)
    out = []
    for key, (label, unit, ramp, digits, text) in LOOK.items():
        a = np.asarray(table[key], float)
        if key == "cover":
            each, every = (a * w).sum(2) / total, ((1 - np.prod(1 - a, 3)) * w[..., 0]).sum(2) / total[..., 0]
        elif key == "height":
            each = (a * cover * w).sum(2) / np.maximum((cover * w).sum(2), 1e-9)
            every = (each * (c := (cover * w).sum(2))).sum(2) / np.maximum(c.sum(2), 1e-9)
        else:
            each = (a * w).sum(2) / total
            every = each.sum(2)
        v = np.concatenate([every[:, :, None], each], 2) * SCALE[key]
        hi = max(float(v[land].max()) if land.any() else 0.0, 1e-9)
        q = np.where(land[..., None, None], np.round(v / hi * (MISSING - 1)), MISSING).astype("<u2")
        out.append((dict(key=f"plants_{key}", group="Ground plants", label=label, unit=unit, status=status, ramp=ramp, lo=0.0, step=hi / (MISSING - 1), months=True, agg="mean",
                         span=0.0, digits=digits, text=text, kinds=["all", *(k.replace("_", " ") for k in table["kinds"])]), np.ascontiguousarray(np.moveaxis(q, (2, 3), (0, 1)))))
    return out
