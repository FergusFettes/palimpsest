"""3.2 When trees come in: the first 500 years in which a tree is a twentieth of the tree pollen at a site."""

import numpy as np
from woods import STEP, TREES, by_block, counted, elsewhere, kept_back, shed

CHECK = dict(id="3.2", mark="within 750 years on average, and nearer than the mean of the other blocks", data=["checks/data/pollen_england.csv", "runs/histories/weald-on-wold.npz"],
             licence="Neotoma Paleoecology Database, CC BY 4.0", kind="open", expected="fails: about 1,200 years; the mean of the other blocks about 700, landsim about 900", levels=["full"], minutes=1)
CAME, SHARE = ("hazel", "oak", "elm", "alder", "lime", "ash"), 0.05


def first(rows, mix):
    """{(site, tree): start of the first span over the mark, or one span after the last}, where the record starts before it."""
    out = {}
    for site in {r["site"] for r in rows}:
        at = sorted((i for i, r in enumerate(rows) if r["site"] == site), key=lambda i: -rows[i]["bp"])
        for t in CAME:
            over = [rows[i]["bp"] for i in at if mix[i, TREES.index(t)] >= SHARE]
            out[site, t] = over[0] if over else rows[at[-1]]["bp"] - STEP
    return out


def run(level, data):
    file = data.file("pollen_england.csv")
    rows, seen = counted(file)
    start = {s: max(r["bp"] for r in rows if r["site"] == s) for s in {r["site"] for r in rows}}
    place = {r["site"]: r for r in rows}
    true = first(rows, seen)
    use = [k for k, v in true.items() if v < start[k[0]]]  # there at the start: its coming is not in the record
    parts, mean = {}, {}
    for name, mix in {"joined": shed("weald-on-wold", rows, data), "mean of the other blocks": elsewhere(rows, seen), "landsim": shed("landsim-forest", rows, data)}.items():
        got = first(rows, mix)
        late = np.array([true[k] - got[k] for k in use], float)
        mean[name] = parts[name] = float(np.mean(list(by_block([place[k[0]] for k in use], np.abs(late)).values())))
        if name == "joined":
            parts |= {f"{t} late by": float(late[[i for i, k in enumerate(use) if k[1] == t]].mean()) for t in CAME if any(k[1] == t for k in use)}
    return dict(value=mean["joined"], unit="years off", n=len(use), baseline=mean["mean of the other blocks"], passed=mean["joined"] < 750, parts=parts,
                note=f"{kept_back(file)}; {len(use)} comings at {len({k[0] for k in use})} sites; one never seen counts as just after the record; landsim {mean['landsim']:.0f}")
