"""The rules of a deer as curves, for one deer the reader sets. The engine works a day out inside one long loop and offers none of this by itself,
so the sums are written again here; tests/test_curves.py holds them to what the engine does with such a deer."""

from __future__ import annotations

from types import SimpleNamespace

import numpy as np

YEAR = 365
# name: what it is, unit, least, most, step, where it starts
KNOBS = {
    "kg": ("Weight", "kg", 15, 160, 1, 70), "fat": ("Fat", "%", 0, 22, 0.5, 8), "day": ("Day", "", 0, 364, 1, 14),
    "crowd": ("Deer a km²", "", 0, 40, 1, 10), "air": ("Air", "°C", -20, 20, 1, 2), "stand": ("Grass standing", "kg/ha", 0, 1500, 25, 400), "wide": ("Water", "m wide", 10, 2000, 10, 200),
}  # fmt: skip
POINTS = 90


def sun(day):
    return np.cos(2 * np.pi * (day - 172) / YEAR)


def month(day):
    return np.searchsorted(np.cumsum([31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]), day, side="right")


def keep(s, fat, day):
    """Upkeep, MJ a day per kg^0.75."""
    return (0.5 * (s.keep_summer + s.keep_winter) + 0.5 * (s.keep_summer - s.keep_winter) * sun(day)) * (1 - s.thrift * (1 - np.minimum(1, fat / s.thrift_fat)))


def upkeep(s, kg, fat, day):
    return keep(s, fat, day) * kg**0.75


def cold(s, kg, fat, day, felt, shelter):
    """felt: the air, wind taken off."""
    lost = lambda w: s.heat * (s.warm - felt) * w**-0.25  # noqa: E731
    return kg**0.75 * np.maximum(0, lost(kg) - np.maximum(keep(s, fat, day), lost(s.hardy))) * (1 - shelter)


def room(s, kg, fat, day):
    """What the gut of a grown deer holds in a day, g of food with 0.45 digestible."""
    return (s.gut + s.gut_swing * sun(day)) * kg**0.75 * np.maximum(0, 1 - (fat / s.fat_max) ** 4)


def denser(s, digest, fits):
    """How much more of a food fits than of one with 0.45 digestible."""
    return fits * (digest / 0.45) ** s.gut_quality


def energy(s, digest):
    """MJ in a gram."""
    return digest * s.me * 1e-3


def bite(s, kg, stand):
    """g of grass bitten off in a day in one place."""
    return s.bite * kg**0.75 * np.clip((stand - s.leave) / (s.full - s.leave), 0, 1)


def hunger(s, fat):
    """Chance a day that a deer with no muscle lost dies of hunger."""
    return s.hunger / (1 + np.exp(np.minimum((fat - s.hunger_at) / s.hunger_w, 50)))


def conceive(s, kg, fat, crowd, calf):
    if s.breed <= 0:
        return 1 / (1 + np.exp(-((kg - s.conceive_kg) / s.conceive_kg_w + (fat - s.conceive_fat) / s.conceive_fat_w)))
    x = (kg - s.yeld_at - s.yeld_crowd * crowd) / s.yeld_w
    if calf:
        x = np.minimum(x, (kg - s.milk_at - s.milk_crowd * crowd) / s.milk_w)
    return (s.milk_top if calf else s.yeld_top) / (1 + np.exp(-x))


def carrying(s, kg, carried):
    """MJ a day, nothing before she conceives or after the birth."""
    grown = (kg / 70) ** s.womb_size if s.womb_size > 0 else 1.0
    return np.where((carried > 0) & (carried <= s.gestation), s.womb_end * grown * np.exp(s.womb_rate * (carried - s.gestation)), 0.0)


def milk(s, kg, fat, age):
    """MJ a day a hind can give a calf of this age, and it has not to want so much."""
    season = np.where(age < 25, 0.6 + 0.4 * age / 25, np.exp(-(age - 25) / s.milk_fall))
    return np.where((age >= 0) & (age < s.milk_days), s.milk_peak * s.milk_j * season * np.clip(fat / s.milk_fat, s.milk_least, 1) * min(1.2, kg / 70), 0.0)


def willing(w, stag, metres, m):
    return np.minimum(1, w.at_200 * (metres / 200) ** -w.fall * (w.stags if stag else 1) * np.array(w.months)[m])


def asked(q: dict) -> dict:
    out = {}
    for k, (_, _, least, most, _, usual) in KNOBS.items():
        v = float(q.get(k, usual))
        if not least <= v <= most:
            raise ValueError(f"{k} runs from {least} to {most}")
        out[k] = v
    return out


def curves(values: dict, q: dict) -> dict:
    """What each rule makes of the deer asked for: by rule, lines over the one thing that matters most to it, the rest held as set."""
    from wights import standin
    from wights.reluctance import WATER

    from ..models import deer

    a = asked(q)
    s, supply = (SimpleNamespace(**{k.partition(".")[2]: v for k, v in values.items() if k.startswith(p)}) for p in ("species.", "supply."))
    kg, fat, day, dig = a["kg"], a["fat"] / 100, a["day"], np.array(standin.DIGEST)
    runs = {k: np.unique(np.append(np.linspace(v[2], v[3], POINTS), a[k])) for k, v in KNOBS.items()} | {"day": np.arange(YEAR)}
    out = []

    def chart(key, over, unit, title, lines, digits=1):
        out.append({"rule": key, "over": over, "unit": unit, "title": title, "digits": digits, "x": [float(f"{v:.6g}") for v in runs[over]],
                    "lines": [{"name": n, "y": [float(f"{v:.5g}") for v in np.broadcast_to(f(runs[over]), runs[over].shape)], "now": float(f"{float(f(np.array(a[over]))):.5g}")} for n, f in lines]})  # fmt: skip

    chart("Upkeep", "kg", "MJ a day", "Staying alive, by weight", [("Upkeep", lambda x: upkeep(s, x, fat, day))])
    chart("Cold", "air", "MJ a day", "Cold, on top of upkeep", [(n, lambda x, c=c: cold(s, kg, fat, day, x - supply.wind, c)) for n, c in (("In the open", 0.0), ("In a wood", standin.SHELTER[3]))])
    holds = lambda k, fits: lambda x: room(s, kg, fat, x) * denser(s, dig[k][month(x)], fits) * energy(s, dig[k][month(x)])  # noqa: E731
    chart("How much fits", "day", "MJ a day", "The most a full gut gives, and what the deer needs", [("Green grass", holds(0, 1.0)), ("Heather", holds(2, 0.75)), ("Dead grass", holds(1, 1.0)), ("Upkeep", lambda x: upkeep(s, kg, fat, x))])
    green = denser(s, dig[0][month(day)], 1.0)
    chart("How much it can bite", "stand", "kg dry a day", "Green grass bitten off, against what fits", [("It can bite", lambda x: bite(s, kg, x) / 930), ("Its gut holds", lambda x: room(s, kg, fat, day) * green / 930 + 0 * x)])
    chart("Conceiving", "kg", "%", "Hinds that conceive", [(n, lambda x, c=c: 100 * conceive(s, x, fat, a["crowd"], c)) for n, c in (("Without a calf", False), ("With a calf", True))][: 2 if s.breed > 0 else 1], 0)
    calved = (s.rut_day + s.gestation) % YEAR
    chart("Carrying", "day", "MJ a day", "A hind that carries, then gives milk", [("Carrying", lambda x: carrying(s, kg, (x - s.rut_day) % YEAR)), ("Giving milk", lambda x: milk(s, kg, fat, (x - calved) % YEAR) / s.milk_eff), ("Upkeep", lambda x: upkeep(s, kg, fat, x))])
    chart("Hunger", "fat", "%", "Dead of hunger if a month went by like this", [("Dead in 30 days", lambda x: 100 * (1 - (1 - hunger(s, x / 100)) ** 30))], 0)
    w = WATER._replace(round_m=deer.ROUND_M)
    chart("Water", "wide", "%", "Takes up a place across water", [(n, lambda x, g=g: 100 * willing(w, g, x, month(day))) for n, g in (("Hinds", False), ("Stags", True))])
    return {"knobs": [dict(zip(("key", "name", "unit", "min", "max", "step", "value"), (k, *v[:5], a[k]), strict=True)) for k, v in KNOBS.items()], "charts": out}
