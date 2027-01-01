"""The pollen sites in landsim's holdout reach no check."""

import csv
import math
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1]
FILE = ROOT / "checks/data/pollen_england.csv"
sys.path.insert(0, str(ROOT / "checks"))
import woods  # noqa: E402


def test_no_kept_site_comes_through():
    rows, _ = woods.counted(FILE)
    with open(FILE, newline="") as f:
        place = {r["site"]: (math.floor(float(r["lon"])), math.floor(float(r["lat"]))) for r in csv.DictReader(f)}
    used = {r["site"] for r in rows}
    assert used and not used & woods.KEPT_SITES
    assert not [s for s in used if place[s] in woods.KEPT_SQUARES]
    assert woods.kept_back(FILE).startswith("9 sites")


@pytest.mark.parametrize("change", [{"site": "Cookley"}, {"lon": "0.5", "lat": "51.5"}, {"kept": "1"}])
def test_name_place_or_mark_alone_keeps_a_row_out(tmp_path, change):
    row = dict(site="Somewhere", east="1", north="1", from_bp="6000", samples="1", herbs="0", other_trees="0") | dict.fromkeys(woods.TREES, "50") | dict(lon="-1.5", lat="50.5", kept="0")
    for r, n in ((row, 1), (row | change, 0)):
        p = tmp_path / "pollen.csv"
        with open(p, "w", newline="") as f:
            w = csv.DictWriter(f, r.keys())
            w.writeheader()
            w.writerow(row | {"site": "Elsewhere"})
            w.writerow(r)
        assert sum(x["site"] == r["site"] for x in woods.counted(p)[0]) == n


def test_every_reader_goes_through_the_gate():
    readers = {p.relative_to(ROOT).as_posix() for d in ("checks", "tools", "src") for p in (ROOT / d).rglob("*.py") if "pollen_england.csv" in p.read_text()}
    assert readers == {"checks/c3_1_mix.py", "checks/c3_2_arrival.py", "tools/pins.py", "tools/pollen_picture.py", "tools/pollen_sites.py"}
