import json
import zlib

import numpy as np
import pytest

from palimpsest.build import settle
from palimpsest.models.plants import plant_layers
from palimpsest.session import Live

KINDS = ("grass", "dwarf_shrub", "bracken", "wet_grass")


def test_a_cell_is_its_habitats_put_together():
    """Two habitats: 3/4 of the cell with 1000 kg of grass a hectare, 1/4 with 2000 of bracken."""
    z = np.zeros((1, 1, 2, 4, 12))
    live, cover, height = z.copy(), z.copy(), z.copy()
    live[0, 0, 0, 0], live[0, 0, 1, 2] = 1000, 2000
    cover[0, 0, 0, 0], cover[0, 0, 1, 2] = 0.4, 0.8
    height[0, 0, 0, 0], height[0, 0, 1, 2] = 0.1, 1.0
    made = {m["key"]: (m, a[:, 5, 0, 0] * m["step"]) for m, a in plant_layers(dict(kinds=KINDS, live=live, dead=z, cover=cover, height=height), np.array([[[0.75, 0.25]]]), np.ones((1, 1), bool), "modelled")}
    m, a = made["plants_live"]
    assert m["kinds"] == ["all", "grass", "dwarf shrub", "bracken", "wet grass"]
    assert a == pytest.approx([1.25, 0.75, 0, 0.5, 0], abs=1e-3)
    assert made["plants_cover"][1] == pytest.approx([50, 30, 0, 20, 0], abs=0.01)
    assert made["plants_height"][1] == pytest.approx([(10 * 0.3 + 100 * 0.2) / 0.5, 10, 0, 100, 0], abs=0.01)


def test_wealds_own_plants_reach_the_page():
    s = Live(dict(world="island", size=32, precision="float32", plants=True))
    read = lambda b: json.loads((d := zlib.decompress(b))[4 : 4 + int.from_bytes(d[:4], "little")])  # noqa: E731
    assert s.head()[0]["plants"] and read(s.plants(0))["layers"][0]["status"] == "prior"
    s.packet(1)
    s.packet(2)
    assert set(s.grown) == {0, 1, 2}, "kept for each packet while the page looks"
    assert [x["key"] for x in read(s.plants(1))["layers"]] == ["plants_cover", "plants_height", "plants_live", "plants_dead"]
    t, land = s.trees.plant_table(), s.world.grid.land
    summer, winter = (t["live"][..., 0, k][land].mean() for k in (6, 1))
    assert summer > winter > 0


def test_a_world_without_them_has_none_and_two_kinds_of_plants_are_refused():
    assert Live(dict(world="island", size=32, precision="float32")).plants(0) is None
    with pytest.raises(ValueError, match="plants of their own"):
        settle(dict(world="britain", square="NN55", size=10, plants=True, browsing="scottish", floor="weald"))
