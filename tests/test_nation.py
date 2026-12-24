import json
import zlib

import numpy as np
import pytest

from palimpsest.history import FOLDER, Writer
from palimpsest.models.ground import STORE
from palimpsest.server import Hub


def bits(raw):
    raw = zlib.decompress(raw)
    n = int.from_bytes(raw[:4], "little")
    return json.loads(raw[4 : 4 + n]), raw[4 + n :]


def test_a_line_gives_each_layer_at_its_cells_through_all_time(tmp_path):
    """Expect land and then the layers asked for, frame by frame, at the cells in order, and a refusal for cells the run lacks."""
    land = np.ones((3, 2, 4), bool)
    land[0, 0, 1] = False
    data = np.arange(24).reshape(3, 2, 4).astype("u2")
    with Writer(tmp_path / FOLDER / "a.npz", years_bp=[300, 200, 100], land=land, west=0, north=2000, cell_m=1000, title="A", credit="", faults="") as w:
        w.layer(data, key="crown_oak", label="Oak", lo=0, step=1, unit="m2", max=10, ramp="green")
    hub = Hub(tmp_path)
    head, raw = bits(hub.handle("/history-line", {"name": "a", "keys": ["crown_oak"], "cells": [5, 1, 5]})[0])
    assert head == {"cells": [1, 5]}
    assert np.frombuffer(raw[:6], "u1").reshape(3, 2).tolist() == [[0, 1], [1, 1], [1, 1]]
    assert np.array_equal(np.frombuffer(raw[6:], "<u2").reshape(3, 2), data.reshape(3, 8)[:, [1, 5]])
    for cells in ([], [-1], [8]):
        with pytest.raises(ValueError):
            hub.handle("/history-line", {"name": "a", "keys": [], "cells": cells})


@pytest.mark.skipif(not (STORE / "open/manifest.json").exists(), reason="no national ground on this machine")
def test_today_lies_where_it_should(tmp_path):
    """Expect high, wet and cold hills in the north-west, chalk under Salisbury Plain, no values at sea, and rivers inside the map."""
    hub = Hub(tmp_path)
    head = json.loads(hub.handle("/nation", {})[0])
    by = {x["key"]: x for x in head["layers"]}

    def at(key, east, north):
        d = np.frombuffer(bits(hub.handle("/nation-layer", {"key": key})[0])[1], "<u2").reshape(head["ny"], head["nx"])
        v = d[int((head["north"] - north) // head["cell_m"]), int((east - head["west"]) // head["cell_m"])]
        x = by[key]
        return None if v == x["none"] else x["labels"][v] if "labels" in x else x["lo"] + x["step"] * v

    nevis, plain = (216_500, 771_500), (408_500, 148_500)
    assert at("now_elevation", *nevis) > 900 and 80 < at("now_elevation", *plain) < 220
    assert at("now_pr", *nevis) > 2.5 * at("now_pr", *plain) and at("now_tas", *nevis) < at("now_tas", *plain) - 4
    assert at("now_bedrock", *plain) == "Chalk"
    assert at("now_elevation", 600_500, 700_500) is None
    assert all(x["still"] and (x.get("labels") or x["max"] > x["least"]) for x in head["layers"])
    p = np.concatenate([np.reshape(r["p"], (-1, 2)) for r in head["rivers"]])
    assert len(head["rivers"]) > 1000 and (p >= -100).all() and (p[:, 0] <= head["nx"] * head["cell_m"] + 100).all()
    with pytest.raises(ValueError):
        hub.handle("/nation-layer", {"key": "now_gold"})
