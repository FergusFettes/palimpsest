"""Pollen counts of landsim's build side, England and the North Sea shelf, 11,500 to 5,500 years ago, by site and 500 years: writes checks/data/pollen_england.csv.
No site is picked or left out by hand. Scotland, Wales, Ireland and Man are shut and are never opened here. Neotoma Paleoecology Database, CC BY 4.0.
Run: uv run --with pyproj python tools/pollen_sites.py"""

import os
import csv
import json
from pathlib import Path

from pyproj import Transformer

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
    for s in sites:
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
        out += [dict(site=s["sitename"], east=round(e), north=round(n), from_bp=t, **w) for t, w in sorted(sums.items(), reverse=True)]
    p = Path(__file__).parents[1] / "checks/data/pollen_england.csv"
    with open(p, "w", newline="") as f:
        w = csv.DictWriter(f, out[0].keys(), lineterminator="\n")
        w.writeheader()
        w.writerows(out)
    print(len(out), "rows of", len({r["site"] for r in out}), "sites")


if __name__ == "__main__":
    main()
