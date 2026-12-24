"""zoom_hold on other size classes: 20 or 10 shared by all species, or 10 that keep the mean size of their stems (weald's default for its joined runs).
Run: uv run python tools/size_classes.py [share20|share10|mean10] [place] [years before 1950] [cell_m] [seed]"""

import sys

import zoom_hold

from palimpsest.models.trees import MODELS

CLASSES = {"share20": dict(n_bins=20, bin_move="share"), "share10": dict(n_bins=10, bin_move="share"), "mean10": dict(n_bins=10, bin_move="mean")}

if __name__ == "__main__":
    arm, *rest = sys.argv[1:]
    MODELS["light"] = CLASSES[arm]
    print(arm, MODELS["light"])
    zoom_hold.main(*rest)
