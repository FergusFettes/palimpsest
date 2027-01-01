"""3.1 The mix of trees in the pollen of England, 11,500 to 5,500 years ago, against what the joined history would leave there."""

import numpy as np
from woods import TREES, apart, by_block, counted, elsewhere, kept_back, shed

CHECK = dict(id="3.1", mark="less than 0.35 of the mix in the wrong tree, and nearer than the mean of the other blocks", data=["checks/data/pollen_england.csv", "runs/histories/weald-on-wold.npz"],
             licence="Neotoma Paleoecology Database, CC BY 4.0", kind="open", expected="fails: about 0.50; the mean of the other blocks 0.35 to 0.40, landsim 0.40 to 0.50, all trees alike 0.60", levels=["full"], minutes=1)


def run(level, data):
    file = data.file("pollen_england.csv")
    rows, seen = counted(file)
    ours = shed("weald-on-wold", rows, data)
    rules = {"joined": ours, "mean of the other blocks": elsewhere(rows, seen), "all trees alike": np.full_like(seen, 1 / len(TREES)), "landsim": shed("landsim-forest", rows, data)}
    got = {k: by_block(rows, apart(v, seen)) for k, v in rules.items()}
    mean = {k: float(np.mean(list(v.values()))) for k, v in got.items()}
    parts = dict(mean)
    for bp in sorted({r["bp"] for r in rows}, reverse=True):
        at = [i for i, r in enumerate(rows) if r["bp"] == bp]
        parts[f"joined, {bp} to {bp - 500}"] = float(np.mean(list(by_block([rows[i] for i in at], apart(ours, seen)[at]).values())))
    excess = np.array([list(by_block(rows, (ours - seen)[:, k]).values()) for k in range(len(TREES))]).mean(1)
    parts |= {f"too much {t}": float(e) for t, e in zip(TREES, excess, strict=True)}
    parts |= {f"block {e * 50} {n * 50} km": v for (e, n), v in got["joined"].items()}
    return dict(value=mean["joined"], unit="share of the mix in the wrong tree", n=len(got["joined"]), baseline=mean["mean of the other blocks"], passed=mean["joined"] < 0.35, parts=parts,
                note=f"{kept_back(file)}; {len(rows)} counts of {len({r['site'] for r in rows})} sites in {len(got['joined'])} blocks of 50 km; landsim {mean['landsim']:.2f} (England is on the side it was tuned to); all trees alike {mean['all trees alike']:.2f}")
