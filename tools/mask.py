"""Great Britain at 1 km from wold's store. uv run python tools/mask.py <out.npz>"""
import sys

import numpy as np

from palimpsest.models.ground import overview

h, (_, land) = overview()
np.savez_compressed(sys.argv[1], land=land.reshape(h["ny"], h["nx"]) > 12, west=h["x0"], north=h["y1"])
