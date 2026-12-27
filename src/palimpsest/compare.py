"""One world beside another: the figures a forester asks for, as means over the land."""

from __future__ import annotations

import numpy as np

FORM = 0.45  # a stand's volume over its basal area times its top height: a rough figure for conifers and broadleaves alike, assumed
WOODED = 0.2  # crown cover from which ground counts as wooded


def measure(w, where=None) -> dict:
    """Of the land, or of the part of it in `where`."""
    b, on = w.board, w.grid.land if where is None else w.grid.land & where
    if not on.any():
        return {}
    cover, height, stems, basal = (np.asarray(b.now(k), float)[on] for k in ("cover", "height", "stems", "basal_area"))
    wood = cover >= WOODED
    return {"ha": float(on.sum() * w.grid.cell_ha), "wooded": float(100 * wood.mean()), "cover": float(100 * cover.mean()), "stems": float(stems.mean()), "basal": float(basal.mean()),
            "top": float(height[wood].mean()) if wood.any() else 0.0, "volume": float((FORM * basal * height).mean())}


def canopy(w) -> bytes:
    """Crown cover by cell, 0 to 200, and 255 where there is no land."""
    return np.where(w.grid.land, np.round(200 * np.clip(np.asarray(w.board.now("cover"), float), 0, 1)), 255).astype(np.uint8).tobytes()
