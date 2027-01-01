"""Set the pollen counted in England beside what a finished run would shed there, for the page to pin on its map: uv run python tools/pins.py NAME ...

Writes runs/histories/NAME.pollen.json. England alone (checks/data/pollen_england.csv); the counts of the rest of Britain are shut.
"""

import json
import sys
from pathlib import Path
from types import SimpleNamespace

HERE = Path(__file__).parents[1]
sys.path.insert(0, str(HERE))
from checks import woods  # noqa: E402


def main(names):
    file = HERE / "checks/data/pollen_england.csv"
    rows, seen = woods.counted(file)
    print(woods.kept_back(file))
    for name in names:
        made, sites = woods.shed(name, rows, SimpleNamespace(files={})), {}
        for r, a, b, miss in zip(rows, seen, made, woods.apart(seen, made), strict=True):
            s = sites.setdefault(r["site"], dict(site=r["site"], east=r["at"][0], north=r["at"][1], times=[]))
            s["times"].append(dict(bp=r["bp"], seen=[round(float(v), 3) for v in a], made=[round(float(v), 3) for v in b], miss=round(float(miss), 2)))
        out = dict(trees=list(woods.TREES), step=woods.STEP, credit="Counts: Neotoma Paleoecology Database, CC BY 4.0", sites=list(sites.values()))
        (woods.RUNS / f"{name}.pollen.json").write_text(json.dumps(out))
        print(name, len(sites), "sites", len(rows), "rows, mean miss", round(float(woods.apart(seen, made).mean()), 3))


main(sys.argv[1:])
