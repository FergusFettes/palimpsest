import threading

import numpy as np
import pytest

from palimpsest.history import FOLDER, History, Writer, histories

LAND = np.array([[[0, 1, 1], [0, 1, 0]], [[1, 1, 0], [0, 1, 0]]], bool)
HEAD = dict(years_bp=[200, 100], land=LAND, west=1000, north=5000, cell_m=1000, title="Small", credit="made up", faults="made up")
DEPTH = dict(key="depth", label="Depth", lo=-1, step=0.5, unit="m", max=4, ramp="soil", none=-9)


def write(path, **more):
    with Writer(path, **HEAD | more) as w:
        w.layer(np.arange(12, dtype="i2").reshape(2, 2, 3), **DEPTH)
        w.layer(np.ones((2, 4), "u1"), key="lead", label="Leading", labels=["Oak", "Pine"], colours=["#112233", "#445566"])


def test_what_is_written_is_read(tmp_path):
    write(tmp_path / FOLDER / "small.npz")
    h = History(tmp_path / FOLDER / "small.npz")
    assert h.cell.tolist() == [0, 1, 2, 4]  # land in either frame
    assert h.layer("land").tolist() == [[0, 1, 1, 1], [1, 1, 0, 1]]
    assert h.layer("depth").tolist() == [[0, 1, 2, 4], [6, 7, 8, 10]] and h.layer("depth").dtype == "i2"
    assert h.means(["depth"]) == {"depth": [pytest.approx(-1 + 0.5 * 7 / 3), pytest.approx(-1 + 0.5 * 23 / 3)]}
    assert histories(tmp_path) == [dict(name="small", title="Small", frames=2)]


def test_missing_values_are_left_out_of_the_mean(tmp_path):
    a = np.array([[5, -9, 3, -9], [-9, -9, 7, -9]], "i2")  # the 5 and the 7 are at sea
    with Writer(tmp_path / "x.npz", **HEAD) as w:
        w.layer(a, **DEPTH)
    assert History(tmp_path / "x.npz").means(["depth"]) == {"depth": [0.5, None]}


def test_a_mean_over_some_cells_and_the_height_for_shading(tmp_path):
    with Writer(tmp_path / "x.npz", elevation=[[-30, 2.6, np.nan], [9, 100, 9]], **HEAD) as w:
        w.layer(np.array([[8, 2, 4, 6], [8, 2, 4, 6]], "i2"), **DEPTH)
    h = History(tmp_path / "x.npz")
    assert h.elevation.tolist() == [-30, 3, 0, 100]
    assert h.means(["depth"], np.array([1, 0, 1, 0], bool)) == {"depth": [1, 3]}  # each year only one of the two is land


def test_a_wrong_layer_is_refused_and_leaves_no_file(tmp_path):
    for bad in (dict(data=np.zeros((2, 4), "f4"), **DEPTH), dict(data=np.zeros((2, 5), "i2"), **DEPTH), dict(data=np.zeros((2, 4), "u1"), key="a", label="A"), dict(data=np.zeros((2, 4), "u1"), key="a", label="A", labels=["Oak"])):
        with pytest.raises(ValueError), Writer(tmp_path / "x.npz", **HEAD) as w:
            w.layer(bad.pop("data"), **bad)
    with pytest.raises(ValueError, match="oldest first"):
        Writer(tmp_path / "x.npz", **HEAD | {"years_bp": [100, 200]})
    assert not list(tmp_path.iterdir())


def test_the_server_hands_out_a_history_layer_by_layer(tmp_path):
    import http.client
    import json
    import zlib

    from palimpsest.server import serve

    write(tmp_path / FOLDER / "small.npz")
    s = serve(0, tmp_path)
    threading.Thread(target=s.serve_forever, daemon=True).start()

    def ask(path, **q):
        c = http.client.HTTPConnection("127.0.0.1", s.server_address[1], timeout=20)
        c.request("POST", path, json.dumps(q), {"X-Viewer": "1"})
        r = c.getresponse()
        b = r.read()
        c.close()
        return r.status, zlib.decompress(b) if r.getheader("Content-Encoding") == "deflate" else b

    try:
        code, b = ask("/history", name="small")
        n = int.from_bytes(b[:4], "little")
        head = json.loads(b[4:4 + n])
        assert code == 200 and head["years_bp"] == [200, 100] and head["cells"] == 4 and not head["elevation"] and len(b) == 4 + n + 4 * 4 + 8
        assert ask("/history-layer", name="small", key="depth")[1][-16:] == np.array([0, 1, 2, 4, 6, 7, 8, 10], "<i2").tobytes()
        assert json.loads(ask("/history-means", name="small", keys=["depth"])[1])["means"]["depth"][0] == pytest.approx(1 / 6)
        assert ask("/history", name="../small")[0] == 400 and ask("/history-layer", name="small", key="other")[0] == 400
        assert ask("/history-means", name="small", keys=["lead"])[0] == 400 and ask("/history-means", name="small", keys=["other"])[0] == 400
    finally:
        s.shutdown()
