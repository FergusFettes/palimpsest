"""Fine runs of one island with every deer in them: runs/islands/raw/NAME.npz, each kept by record.py there, and heights to shade them by."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np

FOLDER = Path("islands")


def isles(root: Path) -> list[dict]:
    """What each kept run is, without its pictures, fewest deer at first in front."""
    out = []
    for p in sorted((root / FOLDER / "raw").glob("*.npz")):
        with np.load(p, allow_pickle=False) as z:
            out.append({"name": p.stem} | {k: v for k, v in json.loads(str(z["head"])).items() if k in ("start", "seed", "picks", "box", "cell", "wights")} | {"years": len(z["months"]) // 12})
    return sorted(out, key=lambda r: (r["start"], r["picks"], r["seed"]))


def isle(root: Path, name: str) -> tuple[dict, list]:
    """A run: its head, then dry land, heights, the wood and grass of each December with the start before them, deer a month, and each deer's cell and what it is."""
    from .models.trees import COLOURS

    if name not in [r["name"] for r in isles(root)]:
        raise ValueError("no such island run")
    with np.load(root / FOLDER / "raw" / f"{name}.npz", allow_pickle=False) as z:
        head, got = json.loads(str(z["head"])), {k: z[k] for k in ("dry", "crowns", "lead", "over", "grass", "months", "deer")}
    ny, nx = got["dry"].shape
    tall = root / FOLDER / "arran-height.npy"
    high = np.load(tall) if tall.exists() else np.zeros((ny, nx), "<i2")
    head |= dict(name=name, nx=nx, ny=ny, frames=len(got["crowns"]), colours=[COLOURS.get(t, "#999999") for t in head["taxa"]])
    return head, [got["months"].astype("<u4"), high.astype("<i2"), got["over"].astype("<u2"), got["deer"].astype("<u2"), got["dry"].astype("u1"), got["crowns"], got["lead"], got["grass"]]
