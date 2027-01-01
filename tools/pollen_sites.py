"""Pollen counts of landsim's build side, England and the North Sea shelf, 11,500 to 5,500 years ago, by site and 500 years: writes checks/data/pollen_england.csv.
The sites of landsim's holdout are never opened: their old rows stay in the file, marked, and no check reads them. No other site is picked or left out by hand. Scotland, Wales, Ireland and Man are shut and are never opened here. Neotoma Paleoecology Database, CC BY 4.0.
Run: uv run --with pyproj python tools/pollen_sites.py"""

import os
import csv
import json
import sys
from pathlib import Path

from pyproj import Transformer

sys.path.insert(0, str(Path(__file__).parents[1] / "checks"))
from woods import is_kept  # noqa: E402

SIM = Path(os.environ["SIM_AT"])
OPEN = ("england", "shelf")
CAL = "Calibrated radiocarbon years BP"
TAXA = {"Betula": "birch", "Pinus": "pine", "Corylus": "hazel", "Quercus": "oak", "Ulmus": "elm", "Alnus": "alder", "Tilia": "lime", "Fraxinus": "ash", "Fagus": "beech", "Salix": "willow", "Juniperus": "juniper"}
FIRST, LAST, STEP = 11500, 5500, 500


def main():
    to = Transformer.from_crs(4326, 27700, always_xy=True)
    out = []
    with open(SIM / "inputs/evidence/britain_pollen_sites.csv", newline="") as f:
        sites = [r for r in csv.DictReader(f) if r["region"] in OPEN]
    p = Path(__file__).parents[1] / "checks/data/pollen_england.csv"
    with open(p, newline="") as f:
        marked = [r for r in csv.DictReader(f) if r["kept"] != "0"]
    kept = [s for s in sites if is_kept(s["sitename"], s["lon"], s["lat"])]
    for s in sites:
        if s in kept:
            out += [r for r in marked if r["site"] == s["sitename"]]
            continue
        e, n = to.transform(float(s["lon"]), float(s["lat"]))
        sums: dict[int, dict] = {}
        for ds in s["datasets"].replace(";", " ").replace("|", " ").split():
            got = json.loads((SIM / f"data/raw/neotoma/downloads/{ds}.json").read_text())[0]
            for x in got["site"]["collectionunit"]["dataset"]["samples"]:
                age = [a["age"] for a in x.get("ages") or [] if a.get("agetype") == CAL and a["age"] is not None]
                if not age or not LAST < age[0] <= FIRST:
                    continue
                w = sums.setdefault(int(FIRST - (FIRST - age[0]) // STEP * STEP), dict(samples=0, herbs=0.0, other_trees=0.0) | dict.fromkeys(TAXA.values(), 0.0))
                w["samples"] += 1
                for d in x["datum"]:
                    group, name = d.get("ecologicalgroup"), d["variablename"]
                    if d.get("units") != "NISP" or group not in ("TRSH", "UPHE"):
                        continue
                    k = next((v for p, v in TAXA.items() if name.startswith(p) and not name.startswith("Betula nana")), "other_trees")
                    w["herbs" if group == "UPHE" else k] += float(d["value"] or 0)
        out += [dict(site=s["sitename"], east=round(e), north=round(n), from_bp=t, **w, lon=round(float(s["lon"]), 4), lat=round(float(s["lat"]), 4), kept=0) for t, w in sorted(sums.items(), reverse=True)]
    with open(p, "w", newline="") as f:
        w = csv.DictWriter(f, out[0].keys(), lineterminator="\n")
        w.writeheader()
        w.writerows(out)
    print(len(out), "rows of", len({r["site"] for r in out}), "sites;", len(kept), "of landsim's holdout left unopened")


if __name__ == "__main__":
    main()
