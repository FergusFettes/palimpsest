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
        assert post(f"/w/{w}/head").get("life", False) is made_up
        life = post(f"/w/{w}/life")
        if made_up:
            assert {m["status"] for m in life["layers"]} == {"invented"} and life["made_up"] and len(life["animals"]) == 12
        else:
            assert life == {"none": True}
    finally:
        s.shutdown()
