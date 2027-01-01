"""What the page tells of a tree: what is known of real ones beside what ours do. The words are in a yaml file beside this one; every number of the model's is read from weald
as our worlds run it, with weald's own word on where it came from."""

from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path

import numpy as np
import yaml

HERE = Path(__file__).parent
TREES = ("oak", "hazel", "birch", "pine", "elm", "lime", "beech", "alder")
MARKS = ("counted", "worked", "model", "judged", "guessed")
# weald's sources: what readers may call them, and what kind of knowledge they are. The first found in a note decides.
SOURCES = {
    "Rudow": ("A. Rudow, in Huber 2019", "judged"), "Tab. 3.11": ("Bugmann 1994", "judged"), "Table I, the 120 d": ("Frye 1992", "counted"),
    "niinemets2006tolerance": ("Niinemets and Valladares 2006", "judged"), "evans1988regeneration": ("Evans 1988", "judged"), "hill2004plantatt": ("Hill 2004", "judged"), "pyatt2001esc": ("Pyatt 2001", "judged"),
    "lpjguess2026europeins": ("LPJ-GUESS", "model"), "treemig2022template": ("TreeMig", "model"), "bugmann1994ecology": ("Bugmann 1994", "model"), "huber2019projections": ("Huber 2019", "model"),
    "fcbk034": ("Forestry Commission yield tables", "counted"), "frye1992growth": ("Frye 1992", "counted"), "dister1983": ("Dister 1983", "counted"), "pons2007jays": ("Pons 2007", "counted"),
    "dekker2009": ("Dekker 2009", "worked"), "marano2026": ("Marano 2026", "model"), "hulsmann2018": ("Hülsmann 2018", "counted"), "boczon2009": ("Boczoń 2009", "counted"), "bugmann1996forclim": ("Bugmann 1996", "model"),
    "liu2021birch": ("Liu 2021", "counted"), "zehetmayr1954peat": ("Zehetmayr 1954", "judged"), "thomas2018ulmus": ("Thomas 2018", "judged"), "dejaegere2016tilia": ("De Jaegere 2016", "judged"), "pigott1981tilia": ("Pigott 1981", "worked"),
    "iremonger1988": ("Iremonger 1988", "counted"), "nicoll2006anchorage": ("Nicoll 2006", "counted"),
}  # fmt: skip
NOTES = {"rates.STRESS_P_SAPLING": "on birch and Douglas fir, read past the end of the curve", "rates.STRESS_P_MEASURED": "ForClim's figure, brought down by counts of beech", "rates.WET_HAZARD": "on alder drowned by beavers"}


def _short(v) -> str:
    return f"{v:,.0f}" if abs(v) >= 1000 else f"{v:.3g}".replace("-", "−")


WAYS = {"": _short, "1": lambda v: f"{v:.1f}", "n": lambda v: f"{v:,.0f}", "%": lambda v: f"{100 * v:.2g} %", "0": lambda v: f"{100 * v:.0f} %", "mm": lambda v: _short(10 * v), "h": lambda v: f"{100 * (1 - np.exp(-v)):.0f} %"}


def told(name: str) -> dict:
    if name not in TREES:
        raise ValueError("no such profile")
    every, own = (yaml.safe_load((HERE / f"{n}.yaml").read_text()) for n in ("every", name))
    for p in every["parts"]:
        mine = own["parts"][p["key"]]
        p |= mine | {"numbers": p.get("numbers", {}) | mine.get("numbers", {})}
    page = every | {k: v for k, v in own.items() if k not in ("parts", "never", "skipped", "tests")}
    page |= {"never": own["never"] + every["never"], "skipped": every["skipped"] | own.get("skipped", {}), "tests": every["tests"] | own["tests"]}
    w = own["words"]
    words = w | {k.capitalize(): w[k][0].upper() + w[k][1:] for k in ("one", "a", "many", "seeds")} | {"thick": f"{own['thick']} cm thick" if own["thick"] < 100 else "1 m thick"}
    return _worded(page, words)


def _worded(x, words: dict, own: str = ""):
    """The kind's own words put into a page's texts, its numbers left to be filled."""
    if isinstance(x, dict):
        own = x.get("own", own)
        return {k: _worded(v, words, own) for k, v in x.items()}
    if isinstance(x, list):
        return [_worded(v, words, own) for v in x]
    if not isinstance(x, str):
        return x
    out = re.sub(r"\{(\w+)\}", lambda m: words.get(m[1], own if m[1] == "own" else m[0]), x)
    return re.sub(r"  +", " ", out).strip() if "\n" not in out else out


def world(settings: dict | None = None) -> dict:
    """The settings of a world that change its trees; those left out are as a new world on the made-up island has them."""
    from ..build import DEFAULTS, DISTURBANCE
    from ..models.trees import MODELS, RULES

    s = {k: (settings or {}).get(k, DEFAULTS[k]) for k in ("world", "model", "rules", "ground", "disturbance", "browsing", "storm_adapt")}
    single = s["model"] == "boxes"  # its pages tell the newest rules they know, and say that the world has others
    s |= {"model": "light"} if single else {}
    if s["model"] not in MODELS or s["rules"] not in RULES or s["disturbance"] not in DISTURBANCE or s["ground"] not in ("", "wet", "dry") or s["browsing"] not in ("", "scottish", "hainich"):
        raise ValueError("no such trees")
    return s | {"single": single, "storm_adapt": float(s["storm_adapt"])} | ({"rules": "before"} if s["model"] == "height" else {})


@lru_cache(4)
def _model(model: str, wet: bool, disturbance: str, adapt: float, rules: str = "today", pet_form: str = "thornthwaite"):
    from weald.core.model import Model
    from weald.ground.contract import DEFAULT_CLASSES
    from weald.processes import rates
    from weald.run import recipe
    from weald.taxa.library import load

    from ..models.trees import grown_by

    rec = recipe.load("forclim-like")
    cfg = recipe.to_config(rec, **grown_by(model, rules, pet_form) | {"wet_rule": "limits" if wet else "weald", "storm_adapt": adapt, "disturbance": disturbance, "dispersal": "two_dt", "support_m": 300.0})
    lib = load(rec.get("taxa", "british15"))
    return Model(cfg, lib.arrays(rates.BOUND_TRAITS) | lib.optional(rates.OPTIONAL_TRAITS), 100.0, lib.names, DEFAULT_CLASSES), lib


def _grown(m, i, years=151):
    """Trunk (cm) and height (m) by year of a tree in the open with nothing holding it back."""
    from weald.processes import rates

    from ..models.trees import in_the_open

    p = {k: np.asarray(v, float) for k, v in m.params0.items()}
    if not m.dbh_bins:
        h = rates.logistic_height(np.arange(years), p["h_max"][i], p["r"][i])
        return np.asarray(rates.dbh(h, p["h_max"][i]), float), h
    slope, scale = m._slope(p, 1.0)
    d, h = in_the_open(m, np.asarray(scale, float), np.asarray(slope, float), years - 1)
    return np.r_[rates.D_REC, d[:, i]], np.r_[rates.H0, h[:, i]]


def _values(name: str, m, lib, s: dict, page: dict) -> dict:
    from weald.processes import rates

    i, traits = lib.names.index(name), lib.taxa[name]
    v = {k: t["value"] for k, t in traits.items()}
    p = {k: np.asarray(x, float)[i] for k, x in m.params0.items() if np.shape(x) == (len(lib.names),)}
    d, h = _grown(m, i)
    light = np.linspace(0, 1, 2001)
    grow = np.sqrt(_lit(m, i, light) / _lit(m, i, 1.0))
    a, k = rates.SIZE_MORT
    bar = float(rates.est_threshold({"kly94": p["kly94"]}))
    if m.cfg.young_hazel_seed is not None and name == "hazel":
        bar = m.cfg.young_hazel_seed
    if "yl0" in p:
        v |= {"young_dark": p["yl0"], "young_dies": m.cfg.young_p0, "young_free": min(1.0, m.cfg.young_m * p["yl0"])}
    if "dl_b" in p:
        v |= {"dry10": max(0.0, 1 - 0.1 * p["dl_b"]), "dry_end": min(1.0, 1 / p["dl_b"])}
    v["crown30"] = float(rates.crown_area(p["h_max"] / 2, p | {"d0": 30 - float(rates.dbh(p["h_max"] / 2, p["h_max"]))}))
    v |= {f"rates.{n}": getattr(rates, n) for n in dir(rates) if n.isupper() and isinstance(getattr(rates, n), int | float)}
    v["rates.CREG_A"] = rates.CREG_A.get(name)
    v |= {
        "config.disturbance_interval": m.cfg.disturbance_interval, "bar": bar, "dark": light[np.argmax(grow > 0)], "half": light[np.argmax(grow >= 0.5)],
        "h_mat": p["h_mat"], "first": int(np.argmax(h >= p["h_mat"])), "carry": round(np.pi / 2 * p["disp_m"]), "support": m.cfg.support_m, "crop_over": round(p["seed_m2"] / page.get("crop", p["seed_m2"])), "peak": rates.KG_PEAK[1 if p["h_max"] >= rates.KG_TALL else 0],
        "enter": 1e4 * float(rates.forclim94_recruits(1.0, 1.0, {"kly94": p["kly94"]})), "d20": round(d[20]), "h20": h[20], "h22": h[22], "h50": h[50], "half25": 100 * h[25] / p["h_max"], "d40": round(d[40]), "h40": round(h[40]), "h41": h[41], "dieold": a * (page["thick"] / p["d_max"]) ** k, "dieoldpc": 100 * a * (page["thick"] / p["d_max"]) ** k,
        "wet_days": round(float(rates.wet_limit_sat(p["wl_tol"]))) if not p["sat_lim_repeated"] == 1 else p["sat_lim"], "flooded": 1 - np.exp(-rates.FLOOD_HAZARD * (1 - p["wl_tol"])),
    }  # fmt: skip
    if s["browsing"]:
        from wights import browse

        v |= {"reach": browse.REACH, "taste": (browse.HAINICH if s["browsing"] == "hainich" else browse.SCOTTISH)[name]}
    return v


def _lit(m, i, light):
    """weald's light factor of growth at a share of full light."""
    from weald.processes import rates

    p = m.params0
    out = rates.light_response(light, float(p["lc"][i])) if m.cfg.light_curve == "weald" else rates.light_response_94(light, float(p["kla94"][i]))
    return np.asarray(out, float)


def _charts(name: str, m, lib) -> dict:
    from weald.processes import rates

    names = lib.names
    of = lambda k, t: float(np.asarray(m.params0[k])[names.index(t)])  # noqa: E731
    beside = lambda *ts: [name, *(t for t in ts if t != name)]  # noqa: E731
    lines = lambda ts, f: [{"name": t, "y": [round(float(y), 3) for y in f(t)]} for t in ts]  # noqa: E731
    years, light, dd, dry, far, thick = np.arange(0, 101, 2), np.linspace(0, 1, 51), np.linspace(0, 2500, 51), np.linspace(0, 0.5, 51), np.linspace(0, m.cfg.support_m, 61), np.linspace(0, 150, 51)
    d, h = _grown(m, names.index(name), 101)
    a, k = rates.SIZE_MORT
    full = lambda t: _lit(m, names.index(t), 1.0)  # noqa: E731
    past = lambda t, r: 1 / (1 + (r / of("disp_m", t)) ** 2)  # noqa: E731
    line = m.cfg.drought_form == "line"
    parched = lambda t: np.clip(1 - of("dl_b", t) * dry, 0, 1) if line and t not in m.cfg.drought_keep else np.sqrt(np.clip(1 - dry / of("kdrtol", t), 0, 1))  # noqa: E731
    return {
        "trunk": dict(title="Trunk in the open", x=years, xs="years", ys="cm", lines=[{"name": "ours", "y": d[years].round(1).tolist()}]),
        "height": dict(title="Its height", x=years, xs="years", ys="m", lines=[{"name": "ours", "y": h[years].round(1).tolist()}]),
        "light": dict(title="Growth in shade, of that in full light", x=100 * light, xs="% light", ys="%", lines=lines(beside("birch", "beech"), lambda t: 100 * np.sqrt(_lit(m, names.index(t), light) / full(t)))),
        "warmth": dict(title="Growth by summer warmth, of the most it can be", x=dd, xs="degree-days", ys="%", lines=lines(beside("birch", "lime"), lambda t: 100 * np.sqrt(np.clip(1 - np.exp((of("kddmin94", t) - dd) * rates.GDD_K), 0, 1)))),
        "drought": dict(title="Growth as water runs short", x=100 * dry, xs="% of its water missing", ys="%", lines=lines(beside("pine", "alder"), lambda t: 100 * parched(t))),
        "carry": dict(title="Seed still flying past a distance", x=far, xs="m", ys="%", lines=lines(beside("birch", "elm"), lambda t: 100 * (past(t, far) - past(t, far[-1])) / (1 - past(t, far[-1])))),
        "death": dict(title="Deaths a year by thickness of trunk", x=thick, xs="cm", ys="%", lines=[{"name": "ours, of age", "y": (100 * a * (thick / of("d_max", name)) ** k).round(3).tolist()}]),
    }  # fmt: skip


POINTS = {  # what was measured of real ones, laid over a chart
    "pine": {"height": {"Sweden, never thinned, leading trees": [(22, 8)]}},
    "oak": {
        "trunk": {"good open site, White 1998": [(20, 16), (40, 32), (80, 64)], "freed at 21, Kerr 1996": [(21, 9), (34, 20), (41, 26.5), (44, 30), (58, 41)]},
        "height": {"freed at 21, Kerr 1996": [(21, 6.4), (34, 11.6), (41, 14.3), (58, 18.9)]},
        "light": {"another oak (downy), Kunstler 2005": [(5, 35), (10, 53), (20, 72), (50, 91)]},
        "death": {"closed Russian wood": [(15, 6.4), (30, 1.9), (70, 2.3), (90, 2.2), (110, 1.4)]},
    }
}


def _basis(text: str) -> tuple[str, str]:
    for k, v in SOURCES.items():
        if k in text:
            return v
    raise KeyError(f"no word on what kind of source this is: {text[:120]}")


def _number(name: str, k: str, said: str, values: dict, lib, rec: dict, notes: dict) -> dict:
    what, _, unit = (x.strip() for x in said.partition(" | "))
    if "." in k:
        r = rec["constants"][k]
        src, guess = r["cite"], r["status"] == "assumed"
    else:
        t = lib.taxa[name][k]
        src, guess = t["src"], t["method"] == "prior"
    who, kind = ("", "guessed") if guess else _basis(src)
    return {"name": k.partition(".")[2] or k, "value": values[k], "what": what, "unit": unit, "kind": kind, "who": who, "note": notes.get(k, "")}


def _holds(rule: str, values: dict) -> bool:
    ops = {"<": lambda a, b: a < b, ">": lambda a, b: a > b}
    for part in rule.split(" and "):
        x = part.split()
        if not (values[x[0]] if len(x) == 1 else ops[x[1]](values[x[0]], float(x[2]))):
            return False
    return True


def tree(name: str, settings: dict | None = None) -> dict:
    from weald import provenance
    from weald.processes import rates

    page, s = told(name), world(settings)
    wet = s["ground"] == "wet"
    m, lib = _model(s["model"], wet, s["disturbance"], s["storm_adapt"], s["rules"], "thornthwaite" if s["world"] == "island" else "runs")
    rec, values = provenance.BOOK.records(), _values(name, m, lib, s, page)
    now = values | {"counted": "young_dark" in values and values["bar"] > 0, "counted_open": "young_dark" in values, "line": s["rules"] == "today" and name not in m.cfg.drought_keep, "today": s["rules"] == "today", "barred": values["bar"] > 0, "soaks": wet and values["wet_days"] >= 183, "wet": wet, "browsing": bool(s["browsing"]), "storm": "storm" in s["disturbance"], "fire": "fire" in s["disturbance"], "reset": s["disturbance"] == "reset"}
    fill = lambda t: re.sub(r"\{([^}|]+)\|?([^}]*)\}", lambda x: WAYS[x[2]](values[x[1]]), t)  # noqa: E731
    charts = _charts(name, m, lib)

    def say(x) -> str:
        if isinstance(x, list):
            x = next((o["say"] for o in x if "when" not in o or now[o["when"]]), "")
        return fill(x or "")

    parts = []
    for p in page["parts"]:
        wrong = "fault" in p and ("while" not in p or _holds(p["while"], now))
        numbers = dict(p.get("numbers", {}))
        if p["key"] == "life":
            if now["fire"]:
                numbers |= page["fires"]
            if not now["reset"]:
                numbers.pop("config.disturbance_interval")
            if now["storm"]:
                numbers["rates.CREG_A" if name in rates.CREG_A else "rates.CREG_BROADLEAF"] = "how hard its roots hold, for its weight | N m a kg"
        if p["key"] == "wet" and not wet:
            numbers = {k: v for k, v in numbers.items() if k == "wl_tol"} | page["floods"]
        told_of = [_number(name, k, v, values, lib, rec, NOTES | page.get("notes", {})) for k, v in numbers.items()]
        for x in p.get("extra", ()):
            what, _, unit = x["what"].partition(" | ")
            who, kind = SOURCES[x["src"]]
            told_of.append({"name": x["name"], "value": values[x["value"]], "what": what, "unit": unit, "kind": kind, "who": who, "note": ""})
        drawn = p.get("chart", [])
        drawn = [drawn] if isinstance(drawn, str) else drawn
        parts.append({
            "key": p["key"], "title": p["title"], "spot": p["spot"], "real": say(p["real"]), "ours": say(p["ours"]), "fault": say(p["fault"]) if wrong else "", "life": say(p["life"]), "text": say(p["text"]), "note": say(p.get("note")),
            "math": (next((o["say"] for o in p["math"] if "when" not in o or now[o["when"]]), "") if isinstance(p.get("math"), list) else p.get("math", "")).rstrip(), "faults": say(p.get("faults")) if wrong else "", "numbers": told_of,
            "charts": [charts[c] | {"x": np.asarray(charts[c]["x"], float).round(3).tolist(), "points": [{"name": n, "at": at} for n, at in POINTS.get(name, {}).get(c, {}).items()]} for c in drawn],
        })  # fmt: skip
    kinds = {n["name"]: n["kind"] for p in parts for n in p["numbers"]}
    rows = []
    for what, k, real, unit, who, *said in page["tests"]["rows"]:
        off = max(values[k] / real, real / max(values[k], 1e-9))
        rows.append([what, _short(round(values[k], 1)), said[0] if said else _short(real), unit, who, "hit" if off <= 1.25 else "near" if off <= 2 else "miss"])
    return {
        "name": page["name"], "latin": page["latin"], "many": page["words"]["many"], "line": page["line"], "tree": name, "old": "single" if s["single"] else s["model"] == "height", "parts": parts, "never": page["never"], "off": [{"title": k, "text": v} for k, v in page["skipped"].items()],
        "tests": page["tests"] | {"rows": rows}, "kinds": {k: sum(v == k for v in kinds.values()) for k in MARKS}, "settings": s,
    }  # fmt: skip


def gaps(name: str, reads: dict) -> list[str]:
    """Traits a run reads that the page does not tell, and those it calls unused that are read. reads: weald's own trace, trait to read, built or unread."""
    page = told(name)
    said = {k for p in page["parts"] for k in p.get("numbers", {})} | set(page["fires"])
    used = {k for k, v in reads.items() if v != "unread"}
    has = set(_model("light", True, "reset", 0.0)[1].taxa[name])
    return sorted([f"not told: {k}" for k in (used & has) - said] + [f"called unused, but read: {k}" for k in used & has & set(page["unused"])] + [f"never spoken of: {k}" for k in set(reads) & has - said - set(page["unused"])])
