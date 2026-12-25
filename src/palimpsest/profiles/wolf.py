"""What the page tells of wolves: real ones beside wights' packs, which no world here has yet. The numbers are a copy (wolf.yaml), as the wights we run is older than its wolves."""

from __future__ import annotations

import re
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import yaml

from .trees import WAYS

KINDS = ("published", "adapted", "assumed")
MONTHS = 12
MAY, NOVEMBER, APRIL = 4, 10, 3
NAMES = ["May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec", "Jan", "Feb", "Mar", "Apr"]


def told() -> dict:
    return yaml.safe_load((Path(__file__).parent / "wolf.yaml").read_text())


def year(w, eats) -> dict:
    """An average pack that is always fed and has settled down, May to April: its wolves, and the kg of deer it wants a day."""
    grown, young = 2.0, 1.0
    for _ in range(60):  # until one year is as the last
        pups, all_, old, want = 0.0, [], [], []
        for k in range(MONTHS):
            m = (MAY + k) % MONTHS
            if m == APRIL:
                stay = min(young, max(2 - grown, 0))
                grown, young, pups = grown + stay, pups * (1 - w.leaves), 0.0
            if m == MAY:
                pups = w.litter
            all_.append(grown + young + pups)
            old.append(grown + young)
            want.append(w.eats * (grown + young + eats[m] * pups))
            live = w.lives ** (1 / MONTHS)
            grown, young = grown * live, young * live
            pups *= w.pups_live ** (1 / (NOVEMBER - MAY)) if MAY < m <= NOVEMBER else live
    return {"all": np.array(all_), "old": np.array(old), "want": np.array(want)}


def _charts(w, few, most, worst, fat, y) -> dict:
    deer, lean, fed = np.linspace(0, 6, 61), np.linspace(0, 15, 61), np.linspace(10, 100, 46)

    def line(name, v):
        return {"name": name, "y": np.asarray(v, float).round(3).tolist()}

    thin = w.thin ** np.clip(1 - lean / 100 / fat, 0, 1)
    short = 1 / np.maximum(fed / 100, worst)
    return {
        "year": dict(title="An average pack that is always fed", x=np.arange(12), xs="", ticks=NAMES, ys="wolves", lines=[line("the whole pack", y["all"]), line("without this year's pups", y["old"])]),
        "find": dict(title="What it finds, of what it wants", x=deer, xs="red deer a km²", ys="%", lines=[line(n, 100 * deer / (deer + h)) for n, h in (("ours", w.half), ("the end that takes most", most["half"]), ("the end that takes fewest", few["half"]))]),
        "pick": dict(title="How likely it is to be taken", x=lean, xs="% fat", ys="times", lines=[line("a calf, or ten years and more", w.calf * thin), line("a deer in its prime", thin)]),
        "die": dict(title="Dead within a year, by how well the pack is fed", x=np.r_[0, fed], xs="% of its wants", ys="%", lines=[line("grown wolves", 100 * (1 - w.lives ** np.r_[1 / worst, short]))]),
        "want": dict(title="Meat an average pack asks for", x=np.arange(12), xs="", ticks=NAMES, ys="kg a day", lines=[line("ours", y["want"])]),
    }  # fmt: skip


def wolf() -> dict:
    page = told()
    rule, eats = page["rule"], page["pup_eats"]
    v = {k: r["value"] for k, r in rule.items()}
    w = SimpleNamespace(**v)
    y = year(w, eats)
    days = np.array([31, 30, 31, 31, 30, 31, 30, 31, 31, 28, 31, 30])  # from May
    v |= {"spring": y["all"][-1], "may": y["all"][0], "december": y["all"][8], "deer_year": round(float((y["want"] * days).sum()) / w.edible / 70, -1), "half_fed": w.lives**2}
    charts = _charts(w, page["few"], page["most"], w.WORST, w.FAT, y)

    def fill(t):
        return re.sub(r"\{([^}|]+)\|?([^}]*)\}", lambda x: WAYS[x[2]](v[x[1]]), t or "")

    def number(k):
        what, _, unit = (x.strip() for x in rule[k]["what"].partition(" | "))
        near = f"likely {rule[k]['range']}" if rule[k]["range"] else ""
        return {"name": k, "value": v[k], "what": what, "unit": unit, "kind": rule[k]["kind"], "who": rule[k]["who"], "note": "; ".join(x for x in (rule[k]["note"], near) if x)}

    parts = [
        {k: fill(p.get(k)) for k in ("key", "title", "spot", "real", "ours", "fault", "life", "text", "faults")} | {"note": "", "math": fill(p.get("math")).rstrip(), "numbers": [number(k) for k in p["numbers"]],
         "charts": [charts[c] | {"x": np.asarray(charts[c]["x"], float).round(3).tolist(), "points": []} for c in p.get("charts", ())]}
        for p in page["parts"]
    ]  # fmt: skip
    return {k: page[k] for k in ("name", "latin", "many", "icon", "where", "flag", "label", "scale", "note", "never", "tests")} | {
        "line": page["lead"], "old": False, "parts": parts, "off": [], "kinds": {k: sum(r["kind"] == k for r in rule.values()) for k in KINDS},
    }  # fmt: skip
