"""The curves of the deer page against wights' own engine: one deer set down, and its first day told."""

from types import SimpleNamespace

import numpy as np
import pytest
from wights import RED_DEER, Food, Herd, Land
from wights.herd import FIRST_DAY
from wights.reluctance import WATER

from palimpsest.models.deer import BODIES
from palimpsest.profiles import _values, world
from palimpsest.profiles import curves as c

SETTINGS = world({})
VALUES = _values(SETTINGS)
S = SimpleNamespace(**{k[8:]: v for k, v in VALUES.items() if k.startswith("species.")})
SPECIES = RED_DEER._replace(**BODIES[SETTINGS["body"]], twig_mix=SETTINGS["twig_mix"], trips_f=0, trips_m=0, vary=0)  # an average deer, at home
FELT, SHELTER, DIGEST = -9.0, 0.3, 0.62


def herd(month, kg, fat, n=1, side=1, stand=1500.0, sex=0, age=2500, cell=500.0):
    land = Land(cell, np.full((side, side), SHELTER), np.ones((side, side), bool))
    h = Herd(land, np.full((side, side, 1), stand), 3, month, SPECIES)
    at = np.arange(n) % side**2
    h.add(np.full(n, sex), np.full(n, age), kg, fat, (at % side + 0.5) * cell, (at // side + 0.5) * cell)
    food = Food(("grass",), np.zeros((side, side, 1)), np.zeros(1), np.array([-1]), np.array([DIGEST]), np.ones(1), FELT)
    return h, food


@pytest.mark.parametrize("month", [0, 5, 9])
@pytest.mark.parametrize("kg, fat", [(70.0, 0.08), (35.0, 0.02), (110.0, 0.15)])
def test_a_day_costs_and_gives_what_the_curves_say(month, kg, fat):
    for stand in (1500.0, 300.0):
        h, food = herd(month, kg, fat, stand=stand)
        day, d = int(FIRST_DAY[month]), h.step(food, tell=0).diary.on(0)
        assert d["upkeep"] == pytest.approx(c.upkeep(S, kg, fat, day), rel=1e-3)
        assert d["cold"] == pytest.approx(c.cold(S, kg, fat, day, FELT, SHELTER), abs=1e-3)
        fits = c.room(S, kg, fat, day) * c.denser(S, DIGEST, 1.0)
        assert d["eaten"] == pytest.approx(min(fits, c.bite(S, kg, stand)) * c.energy(S, DIGEST), rel=5e-3)


def test_carrying_and_milk_cost_what_the_curves_say():
    h, food = herd(16, 80.0, 0.1)
    today = 365 + int(FIRST_DAY[4])
    h.a["conceived"][:] = today - 200
    d = h.step(food, tell=0).diary.on(0)
    assert d["womb"] == pytest.approx(float(c.carrying(S, 80.0, 200)), rel=5e-3)
    h, food = herd(6, 80.0, 0.1, n=2)
    h.a["born"][1], h.a["sex"][1] = int(FIRST_DAY[6]) - 40, 1
    h.a["lean"][1] //= 5
    h.a["fat"][1] //= 5
    h.a["frame"][1] = h.a["lean"][1]
    h.a["calf"][0], h.a["mother"][1], h.a["dam"][1] = 1, 0, 0
    d = h.step(food, tell=0).diary.on(0)
    assert d["suckling"] == pytest.approx(float(c.milk(S, 80.0, 0.1, 40)) / S.milk_eff, rel=5e-3)


@pytest.mark.parametrize("fat", [0.0, 0.01])
def test_hunger_kills_as_the_curve_says(fat):
    h, food = herd(1, 70.0, fat, n=40000, side=20, stand=0.0)
    dead = h.step(food).deaths
    first = ((dead[:, 0] == dead[:, 0].min()) & (dead[:, 2] == 2)).sum() / 40000
    assert first == pytest.approx(float(c.hunger(S, fat)), rel=0.35)  # the day's own loss comes first


@pytest.mark.parametrize("kg", [55.0, 62.0, 80.0])
def test_hinds_conceive_as_the_curve_says(kg):
    side, n = 40, 4000  # 10 a km2
    h, food = herd(8, kg, 0.08, n=n, side=side, stand=1500.0)
    h.add([1], [2500], 100.0, 0.1, 10.0, 10.0)
    for _ in range(3):
        h.step(food)
        food.growth[:] = 3000.0
    hinds = h.a["sex"] == 0
    said = float(c.conceive(S, kg, 0.08, n / (side * 0.5) ** 2, False))
    grown = float(c.conceive(S, float(h.kg[hinds].mean()), 0.08, n / (side * 0.5) ** 2, False))
    got = (h.a["conceived"][hinds] >= 0).mean()
    assert min(said, grown) - 0.06 <= got <= max(said, grown) + 0.06


def test_the_page_gets_every_curve_and_no_deer_beyond_its_limits():
    out = c.curves(VALUES, {"kg": 90, "day": 180})
    assert [x["rule"] for x in out["charts"]] == ["Upkeep", "Cold", "How much fits", "How much it can bite", "Conceiving", "Carrying", "Hunger", "Water"]
    for x in out["charts"]:
        for line in x["lines"]:
            assert len(line["y"]) == len(x["x"]) and np.isfinite(line["y"]).all() and np.isfinite(line["now"])
    assert float(c.willing(WATER, False, np.array(200.0), 8)) == pytest.approx(WATER.at_200 * WATER.months[8])
    with pytest.raises(ValueError):
        c.curves(VALUES, {"kg": 1e9})
