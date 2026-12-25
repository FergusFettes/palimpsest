"""What the page tells of an animal: every rule that moves it, in words, with the numbers it runs on here. The words are in a yaml file beside this one; the numbers are read
from the running code and their sources from the package's own records, so neither can fall behind."""

from __future__ import annotations

import datetime
import inspect
import re
from pathlib import Path

import yaml

HERE = Path(__file__).parent
NAMES = ("deer",)
OWN = {"WADE": "half under water", "PER_KM2": "what stays quick", "LARGEST_CELL": "wights' own limit", "LARGEST_KM2": "what stays quick"}  # numbers of models/deer.py, all assumed


def _day(d) -> str:
    x = datetime.date(2001, 1, 1) + datetime.timedelta(int(d) % 365)
    return f"{x.day} {x:%B}"


def _short(v) -> str:
    return f"{v:,.0f}" if abs(v) >= 1000 else f"{v:.3g}"


WAYS = {
    "": _short,
    "%": lambda v: f"{_short(100 * v)} %",
    "more": lambda v: f"{_short(100 * (v - 1))} %",
    "km": lambda v: _short(v / 1000),
    "day": _day,
    "before": lambda v: _day(v - 1),
    "half": lambda v: f"{_short(50 * v)} %",
    "months": lambda v: _short(v / 30.4),
    "month": lambda v: f"{100 * (1 - (1 - v) ** 30):.0f} %",  # of a chance a day, over 30 days
    "winter": lambda v: f"{100 * (1 - (1 - v) ** 151):.0f} %",  # December to April
    "year": lambda v: f"{100 * (1 - (1 - v) ** 365):.1f} %",
    "walk5": lambda v: f"{v * 70 * 5000:.1f}",  # a deer of 70 kg over 5 km
}


def world(settings: dict | None = None) -> dict:
    """The settings of a world that change its deer; those left out are as a new world has them."""
    from ..build import DEFAULTS
    from ..models.deer import BODIES, CHOICES

    s = {k: (settings or {}).get(k, DEFAULTS[k]) for k in ("body", "browsing", "held", "floor", "twig_mix")}
    if s["body"] not in BODIES or s["browsing"] not in ("", *CHOICES) or s["floor"] not in ("", "weald"):
        raise ValueError("no such deer")
    return s | {"held": None if s["held"] is None else float(s["held"]), "twig_mix": float(s["twig_mix"])}


def _values(s: dict) -> dict:
    """Every number by name, as the deer of such a world have it."""
    from wights import RED_DEER, browse, engine, standin
    from wights.reluctance import WATER
    from wights.start import founders

    from ..models import deer

    species = RED_DEER._replace(**deer.BODIES[s["body"]] | {"twig_mix": s["twig_mix"]})
    supply = standin.Supply(chill=0.0)
    return (
        {f"species.{k}": v for k, v in species._asdict().items()}
        | {f"water.{k}": v for k, v in WATER._replace(round_m=deer.ROUND_M)._asdict().items()}
        | {f"supply.{k}": getattr(supply, k) for k in supply.__dataclass_fields__}
        | {f"browse.{k}": v for k, v in vars(browse).items() if k.isupper()}
        | {f"standin.{k}": v.tolist() for k, v in vars(standin).items() if k.isupper() and hasattr(v, "tolist")}
        | {"engine.TRIP_MAX": engine.TRIP_MAX, "start.females": inspect.signature(founders).parameters["females"].default}
        | {f"deer.{k}": getattr(deer, k) for k in OWN}
    )


def _full(name: str) -> str:
    return name if "." in name else f"species.{name}"


def _fill(text: str, values: dict, s: dict) -> str:
    def one(m):
        name, _, way = m[1].partition("|")
        if name == "held":
            return _short(s["held"])
        if way == "middle":  # of the trips' lengths, km
            return f"{values['species.trip_m'] * 0.5 ** (-1 / values['species.trip_fall']) / 1000:.1f}"
        v = 0
        for part in name.split("+"):
            k, _, at = part.partition("[")
            w = values[_full(k)]
            v += w[int(at[:-1])] if at else w
        return WAYS[way](v)

    return re.sub(r"\{([^}]+)\}", one, text)


def _note(how, on: bool = True) -> str:
    """A record's note without its pointers into wights' own documents, and without word of a switch being off where it is on."""
    text = re.sub(r"\s*\([^)]*docs/[^)]*\)", "", how if isinstance(how, str) else "")
    return (re.sub(r"\b(an?|the)?\s*switch, off\b[;,.]?|\bOff by default\b\.?|\bthe default is fitted by eye, the other is measured; ", "", text) if on else text).strip(" ;,")


def _kind(r: dict) -> dict:
    return {"kind": {"prior": "assumed"}.get(r["status"], r["status"]), "read": r["read"] if r["cite"] else "", "cite": r["cite"]}


def told(name: str) -> dict:
    if name not in NAMES:
        raise ValueError("no such profile")
    return yaml.safe_load((HERE / f"{name}.yaml").read_text())


def profile(name: str = "deer", settings: dict | None = None) -> dict:
    from wights import provenance

    page, rec, sources = told(name), provenance.BOOK.records(), provenance.sources()
    s = world(settings)
    values = _values(s)
    now = {"browsing": bool(s["browsing"]), "held": s["held"] is not None, "floor": bool(s["floor"]), "stand-in": not s["floor"], "albon": values["species.breed"] > 0, "by-eye": values["species.breed"] <= 0}
    cited = set()

    def number(k: str, said: str) -> dict:
        k = _full(k)
        what, _, unit = (x.strip() for x in said.partition(" | "))
        r = {"status": "prior", "read": "none", "cite": [], "how": OWN[k[5:]]} if k.startswith("deer.") else rec["constants"].get(k) or rec["tables"][k]
        cited.update(r["cite"])
        note = _note(r.get("how") or r.get("what", ""), bool(values[k]))
        if k == "species.womb_end" and values["species.womb_size"]:  # a fault that womb_size mends
            note = note.partition("; charged alike")[0]
        rows = {"standin.LOSS": KINDS, "standin.DIGEST": KINDS}.get(k)
        return {"name": k.partition(".")[2], "value": values[k], "what": what, "unit": unit, "rows": rows, "range": str(r.get("range") or ""), "note": note} | _kind(r)

    def rule(x: dict) -> dict:
        inner, kinds = [], []
        for k in x.get("rules", ()):
            r = rec["rules"][k]
            cited.update(r["cite"])
            kinds.append({"name": k, "note": _note(r["how"])} | _kind(r))
            if k not in CHANCE:
                inner += [{"value": v, "what": w} for v, w in (r.get("numbers") or {}).items()]
        return {"title": x["title"], "text": _fill(x["text"], values, s), "math": x.get("math", "").rstrip(), "note": _fill(x.get("note", ""), values, s), "fault": x.get("fault", ""),
                "numbers": [number(k, v) for k, v in x.get("numbers", {}).items()], "inner": inner, "from": kinds}  # fmt: skip

    parts = []
    for p in page["parts"]:
        on = now[p["when"]] if "when" in p else True
        parts.append({"key": p["key"], "title": p["title"], "off": "" if on else p["quiet"], "said": p.get("said", ""), "rules": [rule(x) for x in p["rules"] if "when" not in x or now[x["when"]]]})
    boxes = [{"key": b["key"], "title": b["title"], "spot": b["spot"], "side": b["side"], "to": b["to"], "real": b["real"], "set": b.get("set", False)} | ({"ours": b["quiet"], "fault": ""} if "when" in b and not now[b["when"]] else {"ours": _fill(b["ours"], values, s), "fault": b.get("fault", "")}) for b in page["boxes"]]
    used = {n["name"]: n["kind"] for p in parts if not p["off"] for x in p["rules"] for n in x["numbers"]}
    return {
        "name": page["name"], "latin": page["latin"], "line": page["line"], "switches": page["switches"] if s["body"] == "working" else "", "boxes": boxes, "parts": parts, "never": page["never"], "off": [{"title": k[0].upper() + k[1:], "text": v} for k, v in page["skipped"].items()] + [{"title": x, "text": "Switched off."} for x in page["plain"]], "tests": page["tests"],
        "kinds": {k: sum(v == k for v in used.values()) for k in ("measured", "published", "adapted", "fitted", "assumed")}, "settings": s,
        "sources": {k: {f: str(sources[k].get(f, "")) for f in ("authors", "year", "title", "link")} for k in sorted(cited)},
    }  # fmt: skip


KINDS = ("Green", "Dead", "Heather", "Browse")
CHANCE = ("chance keyed by animal and day", "uses of chance in a month")  # their numbers are labels and shifts, which shape nothing


def gaps(name: str = "deer") -> list[str]:
    """What wights' code has and the page does not tell, or tells and the code has not."""
    from wights import provenance

    page, rec = told(name), provenance.BOOK.records()
    rules = [x for p in page["parts"] for x in p["rules"]]
    said, there = {k for x in rules for k in x.get("rules", ())} | set(page["skipped"]) | set(page["elsewhere"]), set(rec["rules"])
    numbers = {_full(k) for x in rules for k in x.get("numbers", ())} | {_full(k) for k in page["unused"]}
    fields = {k for k in rec["constants"] if k.startswith(("species.", "water."))}
    out = [f"rule not told: {k}" for k in there - said] + [f"no such rule: {k}" for k in said - there]
    return sorted(out + [f"number not told: {k}" for k in fields - numbers] + [f"no such number: {k}" for k in numbers - fields if k.startswith(("species.", "water."))])


def idle(settings: dict | None = None) -> list[str]:
    """Numbers the page calls switched off that are not at nothing."""
    v = _values(world(settings))
    switches = ("keep_least", "gut_size", "sward", "sward_june", "heath_days", "heath_mix", "early", "open", "frail_at", "party", "far")
    return [k for k in switches if v[f"species.{k}"]] + [k for k in ("bare", "berry", "stand", "patch", "thick", "worth", "diet", "pick", "dead", "heather", "chill") if v[f"supply.{k}"]]

