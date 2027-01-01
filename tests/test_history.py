import threading

import numpy as np
import pytest

from palimpsest.history import (
    FOLDER,
    History,
    Writer,
    add_events,
    arrivals,
    drowned,
    histories,
    pack_events,
)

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


def test_a_fine_run_without_heights_is_given_them(tmp_path, monkeypatch):
    from palimpsest.models import cuts
    from palimpsest.server import raised

    boxes = []
    monkeypatch.setattr(cuts, "heights", lambda box, cell_m: boxes.append((box, cell_m)) or np.array([[10.4, 20, np.nan], [40, 50, 60]]))
    write(tmp_path / "fine.npz", cell_m=100)
    write(tmp_path / "coarse.npz")
    write(tmp_path / "own.npz", cell_m=100, elevation=np.ones((2, 3)))
    assert raised(History(tmp_path / "fine.npz")).elevation.tolist() == [10, 20, 0, 50]
    assert raised(History(tmp_path / "coarse.npz")).elevation is None
    assert raised(History(tmp_path / "own.npz")).elevation.tolist() == [1, 1, 1, 1]
    assert boxes == [((1000, 4800, 1300, 5000), 100)]


def test_events_are_kept_oldest_first_and_checked(tmp_path):
    p, row = tmp_path / "x.npz", dict(bp=100, east=2500, north=4500, kind="Herd founded", text="Twelve red deer")
    write(p)
    assert History(p).events == [] and History(p).about()["events"] == []
    add_events(p, [row, row | {"bp": 200, "path": [[1000, 5000], [3000, 4000]]}])
    assert [e["bp"] for e in History(p).events] == [200, 100] and History(p).layer("lead").sum() == 8
    with pytest.raises(ValueError, match="already"):
        add_events(p, [row])
    for bad in ({"bp": "100"}, {"text": "x" * 121}, {"colour": "red"}, {"east": None}):
        with pytest.raises(ValueError, match="an event"):
            pack_events([row | bad])


def test_drowned_peatland_is_found_where_the_sea_took_it(tmp_path):
    land = np.ones((2, 6, 6), bool)
    land[1, :3, :3] = land[1, 5, 5] = False  # nine cells and one
    with Writer(tmp_path / "x.npz", **HEAD | {"land": land}) as w:
        w.layer(np.full((2, 6, 6), 4, "i2"), **DEPTH)
    h = History(tmp_path / "x.npz")
    assert drowned(h, "depth", 0.3, 5) == [dict(bp=100, east=2500, north=3500, kind="Peatland drowned", text="9 km² of peatland lost to the sea", km2=9)]
    assert drowned(h, "depth", 1.5, 1) == [] and len(drowned(h, "depth", 0.3, 1)) == 2


def test_a_tree_arrives_once_in_each_square_and_not_where_it_began(tmp_path):
    a = np.zeros((3, 2, 4), "u1")
    a[:, :, 0] = 30  # in the west from the start
    a[1, 0, 2] = 30  # one cell is too few
    a[2, :, 2:] = 30
    with Writer(tmp_path / "x.npz", **HEAD | dict(years_bp=[300, 200, 100], land=np.ones((3, 2, 4), bool), west=0, north=100_000, cell_m=50_000)) as w:
        w.layer(a, key="share_oak", label="Oak", lo=0, step=1, unit="%", max=60, ramp="green")
    rows = arrivals(History(tmp_path / "x.npz"), 5, 5000)
    assert [(r["bp"], r["east"] // 1e5, r["kind"]) for r in rows] == [(100, 1, "First oak")]
    assert arrivals(History(tmp_path / "x.npz"), 5, 5000, "crown_") == []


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


def test_the_label_of_wolds_working_bogs_reaches_the_page(tmp_path):
    """From wold's own file, by the settings of the ground it is grown on, to what the page is sent."""
    from wold.exchange import MapGround
    from wold.history.grown import Grown

    from palimpsest.models.ground import STORE

    out = STORE.parents[1]
    peat, bogs = out / "peat-nation/in-sea-open.npz", out / "bog-set/boxes.npz"
    if not (STORE.exists() and peat.exists() and bogs.exists()):
        pytest.skip("no wold store or grown bogs on this machine")
    box = (327_000, 507_000, 337_000, 517_000)
    bare = MapGround(STORE, box)
    grown = Grown.read(peat, bogs, bare.at[0] + bare.grid.y0, bare.at[1] + bare.grid.x0, 6000)
    ground = MapGround(STORE, box, grown=grown).settings()
    label = ground["given"]["grown"]["label"]
    assert "too late" in label
    write(tmp_path / FOLDER / "small.npz", ground=ground)
    sent = History(tmp_path / FOLDER / "small.npz").about()
    assert sent["label"] == label and sent["faults"] == f"Bogs: {label}. made up"
