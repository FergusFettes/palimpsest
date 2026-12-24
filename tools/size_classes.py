"""zoom_hold on other size classes and other handling of the water. Classes: 20 or 10 shared by all species, or 10 that keep the mean size of their stems (the usual).
Water: old, one step a month and each year's own depth to water; steps, wold's steps a month with each year's own depth; wold, its steps and its mean depth of ten years (the usual).
Run: uv run python tools/size_classes.py [share20|share10|mean10] [old|steps|wold] [place] [years before 1950] [cell_m] [seed]"""

import sys

import zoom_hold

from palimpsest.models.trees import MODELS

CLASSES = {"share20": dict(n_bins=20, bin_move="share"), "share10": dict(n_bins=10, bin_move="share"), "mean10": dict(n_bins=10, bin_move="mean")}
WATER = {"old": dict(water_steps=1, level_years=1), "steps": dict(level_years=1), "wold": {}}

if __name__ == "__main__":
    arm, water, *rest = sys.argv[1:]
    MODELS["light"] = CLASSES[arm]
    print(arm, water)
    zoom_hold.main(*rest, **WATER[water])
