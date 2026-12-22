"""Ground plants and deer as the viewer draws them. `plant_layers` takes the table weald's ground layer will give and
`pack_animals` the months wights films. Until those run here, `made_up_*` fill the same shapes with invented numbers."""

from __future__ import annotations

import numpy as np

from .layers import MISSING

KINDS = ("grass", "dwarf_shrub", "bracken", "wet_grass")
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


def made_up_plants(classes, frac, tas, seed: int = 0) -> dict:
    """Invented numbers in the shape of weald's table. They follow warmth, wet ground and slow noise, by no measured rule."""
    ny, nx, C = frac.shape
    rng, y, x = np.random.default_rng(seed), *np.mgrid[0:ny, 0:nx]
    size = max(ny, nx)
    noise = [0.5 + 0.5 * np.sin(2 * np.pi * (a * x + b * y) / size + p) for a, b, p in rng.uniform([-3, -3, 0], [3, 3, 6.3], (4, 3))]
    warm = np.clip(np.asarray(tas, float) / 15, 0, 1)
    wet = np.array([min(1.0, 2 * c.wetness) for c in classes])
    bare = np.array([float(c.treeless) for c in classes])
    live, dead = np.zeros((ny, nx, C, 4, 12)), np.zeros((ny, nx, C, 4, 12))
    for k, (most, floor, likes_wet) in enumerate(((2500, 0.25, 0.3), (6000, 0.8, 0.5), (4000, 0.0, 0.0), (3000, 0.2, 1.0))):
        room = most * noise[k][..., None] ** 2 * (1 - np.abs(wet - likes_wet)) * (1 - bare)
        season = floor + (1 - floor) * np.where(np.arange(12) < 9, warm, 0.6 * warm)
        live[..., k, :] = room[..., None] * season[:, :, None]
        dead[..., k, :] = 0.5 * room[..., None] * (1.3 - season[:, :, None])
    cover = 1 - np.exp(-live / 2000)
    return dict(kinds=KINDS, live=live, dead=dead, cover=cover, height=(live + dead) / 1e4 / (2.0 * np.maximum(cover, 0.05)))


def made_up_deer(land, elev, cell_m, seed: int = 0) -> list[dict]:
    """Invented herds that stand lower in winter: twelve months, each with x and y in metres from the north-west corner,
    sex (0 hind, 1 stag) and age in years."""
    rng = np.random.default_rng(seed)
    at = np.argwhere(land)
    if not len(at):
        return [dict(x=np.zeros(0), y=np.zeros(0), sex=np.zeros(0, int), years=np.zeros(0)) for _ in range(12)]
    herds = max(1, min(60, int(len(at) * cell_m**2 / 4e6)))
    size = rng.integers(4, 30, herds)
    herd, n = np.repeat(np.arange(herds), size), int(size.sum())
    home = at[rng.integers(0, len(at), herds)]
    sex, years, own = (rng.random(herds) < 0.3).astype(int)[herd], rng.uniform(0, 12, n), rng.normal(0, 120, (n, 2))
    reach, out = max(1, round(1500 / cell_m)), []
    for m in range(12):
        want = np.cos(2 * np.pi * (m - 0.5) / 12)  # 1 in winter
        spot = []
        for h in home:
            near = h + rng.integers(-reach, reach + 1, (12, 2))
            near = np.array([p for p in near if (p >= 0).all() and p[0] < land.shape[0] and p[1] < land.shape[1] and land[tuple(p)]] or [h])
            spot.append(near[np.argmin(want * elev[near[:, 0], near[:, 1]])])
        p = (np.array(spot)[herd] + 0.5) * cell_m + own + rng.normal(0, 60, (n, 2))
        out.append(dict(x=np.clip(p[:, 1], 0, land.shape[1] * cell_m - 1), y=np.clip(p[:, 0], 0, land.shape[0] * cell_m - 1), sex=sex, years=years))
    return out


def pack_animals(months: list[dict], width: float, height: float) -> list[np.ndarray]:
    """wights' film: five bytes an animal, x and y as 16-bit shares of the map's sides, then 0 hind, 1 stag, 2 under one year."""
    out = []
    for f in months:
        b = np.zeros(len(f["x"]), dtype=[("x", "<u2"), ("y", "<u2"), ("kind", "u1")])
        b["x"], b["y"] = np.asarray(f["x"]) / width * 65535, np.asarray(f["y"]) / height * 65535
        b["kind"] = np.where(np.asarray(f["years"]) < 1, 2, f["sex"])
        out.append(b)
    return out
