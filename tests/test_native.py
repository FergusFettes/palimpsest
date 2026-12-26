"""Seed only from species native to a place."""

import numpy as np
import pytest
from have import needs_maps

from palimpsest.build import build
from palimpsest.commands import Drift
from palimpsest.models.native import EVERYWHERE, LIMITS, REGIONS, regions, share
from palimpsest.parts import YEAR

PLACES = {  # km on the National Grid: region
    "Inverness": (266, 845, "Highlands and Inner Hebrides"), "Portree": (148, 843, "Highlands and Inner Hebrides"), "Stornoway": (143, 933, "Outer Hebrides, Orkney and Shetland"), "Lerwick": (447, 1141, "Outer Hebrides, Orkney and Shetland"), "Kirkwall": (345, 1011, "Outer Hebrides, Orkney and Shetland"), "Galashiels": (349, 636, "Southern Scotland"), "Ambleside": (337, 504, "Northern England"), "Derby": (435, 336, "Midlands and East Anglia"),
    "Guildford": (500, 149, "South-east England"), "Exeter": (292, 92, "South-west England"), "Merthyr": (305, 206, "South-east Wales"), "Dolgellau": (273, 318, "North and west Wales"),
    "Holyhead": (225, 382, "North and west Wales"), "Whithorn": (244, 540, "Southern Scotland"), "Lynmouth": (272, 149, "South-west England"), "Barry": (311, 168, "South-east Wales"), "Workington": (300, 528, "Northern England")}


def test_towns_lie_in_their_regions_and_the_land_is_covered_once():
    for name, (x, y, want) in PLACES.items():
        r = regions(np.array([x * 1e3]), np.array([y * 1e3]))
        assert max(r, key=lambda k: r[k][0]) == want, name
        assert sum(v[0] for v in r.values()) == pytest.approx(1)
    x, y = np.meshgrid(np.arange(160.37, 660, 7) * 1e3, np.arange(20.37, 1000, 7) * 1e3)
    from palimpsest.models.native import _inside

    n = sum((_inside(x, y, c) > 0).astype(int) for c in REGIONS.values())
    assert (n == 1).all(), "regions overlap or leave a hole"


def test_who_is_native_where_and_the_edge_is_soft():
    taxa = ["beech", "lime", "pine", "oak", "yew"]
    at = lambda x, y: share(np.array([x * 1e3]), np.array([y * 1e3]), taxa)[0].tolist()  # noqa: E731
    assert at(332, 512) == [0, 1, 0, 1, 1] and at(485, 421) == [0, 1, 0, 1, 1] and at(500, 149) == [1, 1, 0, 1, 1] and at(220, 823) == [0, 0, 1, 1, 0] and at(345, 1011) == at(447, 1141) == [0, 0, 0, 1, 0]
    assert at(100, 870)[2] < 0.3  # North Uist, across the Minch, still lies within the soft edge
    line = share(np.full(40, 500e3), np.linspace(200e3, 330e3, 40), ["beech"])[:, 0]
    assert line[0] == 1 and line[-1] == 0 and (np.diff(line) <= 0).all() and ((line > 0.05) & (line < 0.95)).sum() > 5


def test_every_range_names_its_source_and_every_species_has_one():
    assert all(set(r) <= set(REGIONS) and "https://" in src and words for r, src, words, _ in LIMITS.values())
    w = build(dict(world="island", size=32))
    assert set(w.parts[1].taxa) == set(LIMITS) | set(EVERYWHERE)


@needs_maps
def test_no_beech_comes_to_the_lakes_unless_asked_and_an_island_is_nowhere():
    w = build(dict(world="lakes_fine", size=250, precision="float32"))
    t, n = w.parts[1], lambda: np.asarray(w.parts[1].trees["n"]).sum((0, 1, 2, 4))
    w.advance(15 * YEAR)
    got = dict(zip(t.taxa, n(), strict=True))
    assert got["beech"] == got["pine"] == 0 and got["birch"] > 0 and got["ash"] > 0
    assert "not beech, pine" in str(t.notes())
    assert w.drift(Drift.from_dict({"time": w.t, "how": t.usual | {"native": ""}}))["ok"]
    w.advance(30 * YEAR)
    assert dict(zip(t.taxa, n(), strict=True))["pine"] > 0
    island = build(dict(world="island", size=32))
    assert not island.parts[1].usual["native"]
    assert not island.drift(Drift.from_dict({"time": 0, "how": island.parts[1].usual | {"native": "today"}}))["ok"]
