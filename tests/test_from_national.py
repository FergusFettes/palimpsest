import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from from_national import write  # noqa: E402

from palimpsest.history import History  # noqa: E402


def frames(folder, unit):
    """Oak on every square of 4 km from 11,000 BP, at 0.4 cover; older runs wrote it as km2 a square."""
    folder.mkdir()
    kw = {"ca_unit": "cover"} if unit == "cover" else {}
    np.savez(folder / "meta.npz", taxa=["birch", "oak"], land=np.ones((6, 5), bool), west=0.0, north=24000.0, cell_m=4000.0, start=11100, **kw)
    for bp, cover in ((11100, 0.0), (11000, 0.4)):
        ca = np.zeros((6, 5, 2), "f2")
        ca[..., 1] = cover * (1 if unit == "cover" else 16)
        np.savez(folder / f"frame_{bp:05d}.npz", ca=ca, bp=bp)


def test_a_coarse_run_shows_the_same_cover_whichever_unit_it_was_written_in(tmp_path):
    for unit in ("cover", "km2"):
        frames(tmp_path / unit, unit)
        assert write(tmp_path / unit, tmp_path / f"{unit}.npz", "t", "f")[:2] == (30, 1)
        h = History(tmp_path / f"{unit}.npz")
        assert h.head["cell_m"] == 4000 and list(h.years) == [11100, 11000]
        assert (h.layer("cover")[1] == 40).all() and (h.layer("lead")[1] == 2).all() and not h.layer("cover")[0].any()
