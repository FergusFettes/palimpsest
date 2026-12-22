import json
import threading
import urllib.request
import zlib

import numpy as np
import pytest

from palimpsest.models.plants import KINDS, made_up_deer, pack_animals, plant_layers
from palimpsest.server import serve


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


def test_animals_survive_packing():
    land = np.ones((20, 30), bool)
    months = made_up_deer(land, np.random.default_rng(1).random((20, 30)), 100.0, seed=1)
    b = pack_animals(months, 3000.0, 2000.0)
    assert len(b) == 12 and b[0].itemsize == 5
    assert np.abs(b[3]["x"] / 65535 * 3000 - months[3]["x"]).max() < 0.1
    assert ((b[3]["kind"] == 2) == (months[3]["years"] < 1)).all()


@pytest.mark.parametrize("made_up", [False, True])
def test_made_up_life_only_when_asked_for(tmp_path, made_up):
    s = serve(0, tmp_path, made_up=made_up)
    threading.Thread(target=s.serve_forever, daemon=True).start()

    def post(path, **q):
        r = urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{s.server_address[1]}{path}", json.dumps(q).encode(), {"X-Viewer": "1"}))
        b = r.read()
        if "json" in r.headers["Content-Type"]:
            return json.loads(b)
        b = zlib.decompress(b)
        return json.loads(b[4 : 4 + int.from_bytes(b[:4], "little")])

    try:
        w = post("/new", world="island", size=32)["id"]
        assert post(f"/w/{w}/head")["life"] == ("made up" if made_up else "")
        life = post(f"/w/{w}/life")
        if made_up:
            assert {m["status"] for m in life["layers"]} == {"invented"} and life["made_up"] and len(life["animals"]) == 12
        else:
            assert life == {"none": True}
    finally:
        s.shutdown()


def test_wealds_own_plants_reach_the_page():
    from palimpsest.session import Live

    s = Live(dict(world="island", size=32, precision="float32", plants=True))
    read = lambda b: json.loads((d := zlib.decompress(b))[4 : 4 + int.from_bytes(d[:4], "little")])  # noqa: E731
    assert read(s.life(0))["layers"][0]["status"] == "prior"
    s.packet(1)
    s.packet(2)
    assert set(s.lives) == {0, 1, 2}, "a picture is kept for each packet while the page looks"
    m = read(s.life(1, made_up=True))
    assert not m["made_up"] and [x["key"] for x in m["layers"]] == ["plants_cover", "plants_height", "plants_live", "plants_dead"]
    t, land = s.trees.plant_table(), s.world.grid.land
    summer, winter = (t["live"][..., 0, k][land].mean() for k in (6, 1))
    assert summer > winter > 0
