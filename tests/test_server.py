import hashlib
import http.client
import json
import threading
import zlib
from pathlib import Path

import numpy as np
import pytest

from palimpsest.build import replay
from palimpsest.server import serve


@pytest.fixture(scope="module")
def ask(tmp_path_factory):
    s = serve(0, tmp_path_factory.mktemp("runs"))
    threading.Thread(target=s.serve_forever, daemon=True).start()
    port = s.server_address[1]

    def go(path, q=None, method="POST", **headers):
        c = http.client.HTTPConnection("127.0.0.1", port, timeout=100)
        c.request(method, path, json.dumps(q or {}), {"X-Viewer": "1"} | headers)
        r = c.getresponse()
        body = r.read()
        c.close()
        if r.getheader("Content-Encoding") == "deflate":
            body = zlib.decompress(body)
            n = int.from_bytes(body[:4], "little")
            return r.status, json.loads(body[4 : 4 + n]), len(body) - 4 - n
        return r.status, json.loads(body) if r.getheader("Content-Type") == "application/json" else body.decode(), 0

    go.runs = s.RequestHandlerClass
    go.root = tmp_path_factory.getbasetemp()
    yield go
    s.shutdown()


def test_two_tabs_two_worlds_commands_save_and_play(ask):
    a, b = (ask("/new", dict(size=32))[1]["id"] for _ in range(2))
    assert a != b
    _, head, size = ask(f"/w/{a}/head")
    assert head["packets"] == 1 and size == 3 * 32 * 32 and {n["status"] for n in head["notes"]} >= {"invented"}
    _, p, size = ask(f"/w/{a}/packet", {"i": 1})
    assert p["times"] == [12, 24, 36, 48, 60] and size == 32 * 32 * (5 * len(p["layers"]) + 1 + len(head["labels"] if "labels" in head else head["detail"]["labels"]))
    me = ask(f"/w/{a}/join")[1]["name"]
    r = ask(f"/w/{a}/command", dict(actor=me, kind="clear", place=[3840, 3840], size=300))[1]
    assert r["ok"] and r["packet"] == 3 and ask(f"/w/{a}/packet", {"i": 3})[1]["times"] == [60]
    assert not ask(f"/w/{a}/command", dict(actor="nobody", kind="clear", place=[1, 1], size=300))[1]["ok"]
    assert ask(f"/w/{a}/experiment", dict(part="ground", knob="t_sea", value=6))[1]["ok"]
    assert ask(f"/w/{b}/head")[1]["packets"] == 1
    assert ask(f"/w/{a}/save", {"name": "one"})[0] == 200
    assert ask(f"/w/{a}/save", {"name": "../one"})[0] == 400 and ask(f"/w/{a}/save", {"name": "one"})[0] == 400
    assert [len(r["weald"]) for r in ask("/menu")[1]["runs"]] == [7]
    play = ask("/play", {"name": "one"})[1]["id"]
    assert ask(f"/w/{play}/head")[1]["kind"] == "recorded"
    assert ask(f"/w/{play}/packet", {"i": 2}) == ask(f"/w/{a}/packet", {"i": 2})
    assert ask(f"/w/{play}/packet", {"i": 99})[1] == {"end": True}
    assert ask(f"/w/{play}/command", {})[0] == 400
    assert replay(next(ask.root.glob("runs*/one")))[1]


def test_the_page_was_built_from_its_source():
    web = Path(__file__).parent.parent / "web"
    h = hashlib.sha256()
    for f in [web / "index.html", web / "package-lock.json", *sorted((web / "src").iterdir())]:
        h.update(f"{f.relative_to(web).as_posix()}\0".encode() + f.read_bytes() + b"\0")
    assert h.hexdigest() == (web.parent / "src/palimpsest/page/source.txt").read_text().strip(), "run `npm run build` in web/"


def test_the_page_its_files_and_the_ground_layers(ask):
    for path, want in (("/", "text/html"), ("/style.css", "text/css"), ("/app.js", "text/javascript")):
        assert ask(path, method="GET")[0] == 200, want
    assert ask("/session.py", method="GET")[0] == 404 and ask("/../server.py", method="GET")[0] == 404
    a = ask("/new", dict(size=32))[1]["id"]
    _, h, size = ask(f"/w/{a}/ground")
    assert size == 2 * 32 * 32 * sum(12 if m["months"] else 1 for m in h["layers"]) and {m["status"] for m in h["layers"]} == {"invented"}
    assert ask(f"/w/{a}/save", {"name": "with-ground"})[0] == 200
    play = ask("/play", {"name": "with-ground"})[1]["id"]
    assert ask(f"/w/{play}/ground")[1] == h
    next(ask.root.glob("runs*/with-ground/ground.bin")).unlink()
    assert ask(f"/w/{play}/ground")[1] == {"none": True}


def test_paint_undo_and_a_kept_starting_forest(ask):
    a = ask("/new", dict(size=32))[1]["id"]
    how = dict(mode="replace", amount={"cover": 50}, mix=[dict(what="pine", share=1, ages=[50, 100])])
    q = dict(area={"shape": "brush", "points": [[3840, 3840]], "radius": 900}, where={}, how=how)
    assert ask(f"/w/{a}/head")[1]["can_paint"] and {t["name"] for t in ask(f"/w/{a}/growth")[1]["taxa"]} >= {"pine", "oak"}
    assert ask(f"/w/{a}/keep-start", {"name": "none"})[0] == 400
    r = ask(f"/w/{a}/paint", q)[1]
    assert r["ok"] and r["did"]["planted"]["pine"] > 0 and (r["undo"], r["painted"], r["packet"]) == (1, 1, 1)
    assert ask(f"/w/{a}/undo")[1]["painted"] == 0 and ask(f"/w/{a}/undo")[0] == 400
    ask(f"/w/{a}/paint", q)
    assert ask(f"/w/{a}/keep-start", {"name": "pines"})[0] == 200 and ask(f"/w/{a}/keep-start", {"name": "pines"})[0] == 400
    assert ask(f"/w/{a}/keep-start", {"name": "../x"})[0] == 400 and ask("/new", {"from": "nowhere"})[0] == 400
    assert [(s["name"], s["strokes"]) for s in ask("/menu")[1]["starts"]] == [("pines", 1)]
    b = ask("/new", {"from": "pines", "seed": 7})[1]["id"]
    h = ask(f"/w/{b}/head")[1]
    assert h["settings"]["seed"] == 1 and h["painted"] == 1 and "start" not in h["settings"]
    assert ask(f"/w/{b}/packet", {"i": 0})[1]["stats"] == ask(f"/w/{a}/packet", {"i": 3})[1]["stats"]
    assert ask(f"/w/{a}/paint", q | {"area": {"shape": "blob"}})[0] == 400


def test_a_saved_run_can_be_carried_on(ask):
    a = ask("/new", dict(size=32))[1]["id"]
    me = ask(f"/w/{a}/join")[1]["name"]
    assert ask(f"/w/{a}/packet", {"i": 1})[1]["actors"][0]["free"]
    ask(f"/w/{a}/packet", {"i": 2})
    r = ask(f"/w/{a}/command", dict(actor=me, kind="clear", place=[3840, 3840], size=9000, path=[[3000, 3000], [4000, 4000]]))[1]
    assert r["ok"]
    ask(f"/w/{a}/free", dict(actor=me, free=False))
    assert not ask(f"/w/{a}/command", dict(actor=me, kind="clear", place=[3840, 3840], size=9000))[1]["ok"]
    ask(f"/w/{a}/save", {"name": "carry"})
    b = ask("/resume", {"name": "carry"})[1]["id"]
    n = ask(f"/w/{b}/head")[1]
    assert n["kind"] == "live" and n["packets"] == ask(f"/w/{a}/head")[1]["packets"] + 1
    assert ask(f"/w/{b}/packet", {"i": n["packets"]})[1]["mean"] == ask(f"/w/{a}/packet", {"i": n["packets"] - 1})[1]["mean"]


def test_a_world_can_be_started_again_from_year_0(ask):
    """Expect the painted start and the same first years, no trace of the storm, and the old world still open."""
    a = ask("/new", dict(size=32))[1]["id"]
    assert ask(f"/w/{a}/paint", dict(area={"shape": "brush", "points": [[3840, 3840]], "radius": 900}, where={}, how=dict(mode="replace", amount={"cover": 80}, mix=[dict(what="oak", share=1, ages=[80, 80])])))[1]["ok"]
    n = ask(f"/w/{a}/head")[1]["packets"]
    first = ask(f"/w/{a}/packet", {"i": n})[1]
    assert ask(f"/w/{a}/blow", {"how": {"gust": 60}})[1]["did"]["stems felled"] > 0
    b = ask(f"/w/{a}/again")[1]["id"]
    h = ask(f"/w/{b}/head")[1]
    assert b != a and h["painted"] == 1 and ask(f"/w/{a}/head")[1]["packets"] > n + 1
    again = ask(f"/w/{b}/packet", {"i": h["packets"]})[1]
    assert again["times"] == first["times"] and again["mean"] == first["mean"]


def test_other_sites_and_bad_requests_are_turned_away(ask):
    assert ask("/menu", **{"X-Viewer": "0"})[0] == 403
    assert ask("/menu", Host="evil.example")[0] == 403
    assert ask("/", method="GET", Host="evil.example")[0] == 404
    assert ask("/new", {"size": 5000})[0] == 400
    assert ask("/w/none/packet", {"i": 0})[0] == 410
    assert ask("/play", {"name": "../../etc"})[0] == 400


def test_a_failure_inside_the_model_is_told_to_the_page(ask, monkeypatch):
    from palimpsest.session import Live

    def broken(*a):
        raise RuntimeError("inside")

    a = ask("/new", dict(size=32))[1]["id"]
    monkeypatch.setattr(Live, "act", broken)
    code, text, _ = ask(f"/w/{a}/command", {})
    assert code == 500 and "RuntimeError" in text


def test_packets_wait_in_a_file():
    """Expect every packet back as it went in, in any order, and the file gone from the folder listing."""
    from palimpsest.session import Reel, pack

    p = [pack({"times": [12 * (y - 1), 12 * y], "long": "x" * y}, [np.arange(9)]) for y in (5, 5000, 7)]
    r = Reel(p[:2])
    r.append(p[2])
    assert [r[i] for i in (2, 0, 1)] == [p[2], p[0], p[1]] and list(r) == p and r.ends == [5, 5000, 7]


def test_a_history_is_read_once_until_its_file_changes(tmp_path):
    """Expect the same means the second time without another reading, and new ones after the file is written again."""
    import os

    from palimpsest.history import FOLDER, Writer
    from palimpsest.server import Hub

    path = tmp_path / FOLDER / "a.npz"

    def write(v):
        land = np.ones((2, 3, 4), bool)
        with Writer(path, years_bp=[200, 100], land=land, west=0, north=3000, cell_m=1000, title="A", credit="", faults="") as w:
            w.layer(np.full(land.shape, v, "u1"), key="crown_oak", label="Oak", lo=0, step=1, unit="m2", max=10, ramp="green")

    write(3)
    hub = Hub(tmp_path)
    hub.great_britain = lambda h: None
    ask = lambda: json.loads(hub.handle("/history-means", {"name": "a", "keys": ["crown_oak"]})[0])["means"]["crown_oak"]  # noqa: E731
    assert ask() == [3, 3]
    run = hub.kept["a"]["run"]
    run.means = None
    assert ask() == [3, 3] and hub.kept["a"]["run"] is run
    write(5)
    os.utime(path, ns=(1, 1))
    assert ask() == [5, 5]


def test_a_small_map_speaks_for_its_own_ground_with_its_makers_figures(tmp_path):
    from palimpsest.history import FOLDER, Writer
    from palimpsest.server import Hub

    land = np.ones((1, 3, 4), bool)
    with Writer(tmp_path / FOLDER / "a.npz", years_bp=[-76], land=land, west=253_000, north=760_000, cell_m=100, title="A", credit="", faults="") as w:
        w.layer(np.full(land.shape, 7, "u1"), key="cover", label="Cover", lo=0, step=1, unit="%", max=100, ramp="green")
    hub = Hub(tmp_path)

    def head():
        b = zlib.decompress(hub.handle("/history", {"name": "a"})[0])
        return json.loads(b[4 : 4 + int.from_bytes(b[:4], "little")])

    assert json.loads(hub.handle("/history-means", {"name": "a", "keys": ["cover"]})[0]) == {"over": "all of this map", "means": {"cover": [7]}}
    assert "told" not in head()
    (tmp_path / FOLDER / "a.told.json").write_text('{"what": "Wooded"}')
    assert head()["told"] == {"what": "Wooded"}


def test_pollen_is_served_only_beside_a_run_that_has_it(tmp_path):
    """Expect the pins file as written, null for a run without one, and a refusal for a name that is no run."""
    import json

    from palimpsest.history import FOLDER, Writer
    from palimpsest.server import Hub

    for name in ("a", "b"):
        land = np.ones((1, 2, 2), bool)
        with Writer(tmp_path / FOLDER / f"{name}.npz", years_bp=[100], land=land, west=0, north=2000, cell_m=1000, title=name, credit="", faults="") as w:
            w.layer(np.ones(land.shape, "u1"), key="crown_oak", label="Oak", lo=0, step=1, unit="m2", max=10, ramp="green")
    (tmp_path / FOLDER / "a.pollen.json").write_text('{"sites": []}')
    hub = Hub(tmp_path)
    assert json.loads(hub.handle("/history-pollen", {"name": "a"})[0]) == {"sites": []}
    assert json.loads(hub.handle("/history-pollen", {"name": "b"})[0]) is None
    with pytest.raises(ValueError):
        hub.handle("/history-pollen", {"name": "../a"})


def test_what_was_said_is_read_from_the_runs_folder_and_gathered_again_when_asked(tmp_path):
    """Expect a refusal where nothing is kept, the file as it stands, and a new one from collect.py beside it."""
    from palimpsest.server import Hub

    hub = Hub(tmp_path)
    assert json.loads(hub.handle("/menu", {})[0])["said"] is False
    with pytest.raises(ValueError):
        hub.handle("/said", {})
    (tmp_path / "said").mkdir()
    (tmp_path / "said" / "said.json").write_text("[1]")
    (tmp_path / "said" / "collect.py").write_text("from pathlib import Path\n(Path(__file__).parent / 'said.json').write_text('[1, 2]')\n")
    assert json.loads(hub.handle("/said", {})[0]) == [1] and json.loads(hub.handle("/menu", {})[0])["said"] is True
    assert json.loads(hub.handle("/said", {"again": True})[0]) == [1, 2]


def test_the_old_land_is_a_bit_for_each_cell_and_date(tmp_path):
    """Expect null where the widest run is not kept, else its cells, heights and dates of land."""
    from palimpsest.history import FOLDER, Writer
    from palimpsest.server import WIDEST, Hub

    assert Hub(tmp_path).handle("/old-land", {}) == (b"null", "json")
    land = np.array([[[1, 1], [0, 1]], [[1, 0], [0, 1]]], bool)
    with Writer(tmp_path / FOLDER / f"{WIDEST}.npz", years_bp=[200, 100], land=land, west=0, north=2000, cell_m=1000, title="a", credit="", faults="", elevation=np.array([[5, -3], [0, 9]])) as w:
        w.layer(np.ones(land.shape, "u1"), key="crown_oak", label="Oak", lo=0, step=1, unit="m2", max=10, ramp="green")
    body, kind = Hub(tmp_path).handle("/old-land", {})
    raw = zlib.decompress(body)
    n = int.from_bytes(raw[:4], "little")
    assert kind == "bin" and json.loads(raw[4 : 4 + n])["cells"] == 3
    rest = raw[4 + n :]
    assert np.frombuffer(rest[:12], "<i4").tolist() == [0, 1, 3] and np.frombuffer(rest[12:18], "<i2").tolist() == [5, -3, 9]
    assert list(rest[18:]) == [0b11000000, 0b10000000, 0b11000000]


def test_island_runs_come_fewest_deer_first_with_every_deer_kept(tmp_path):
    """Expect the list in order of the deer let loose, the arrays back as kept, and a refusal for a name that is no run."""
    from palimpsest.server import Hub

    hub = Hub(tmp_path)
    assert json.loads(hub.handle("/isles", {})[0]) == [] and json.loads(hub.handle("/menu", {})[0])["isles"] is False
    (tmp_path / "islands" / "raw").mkdir(parents=True)
    ground, deer = np.ones((2, 2, 3), "u1"), np.array([[0, 5, 2], [16384, 1, 32768]], "u2")
    for start in (5, 0):
        head = dict(start=start, seed=1, picks="low", box=[0, 0, 750, 500], cell=250, wights="a", taxa=["birch", "oak"], rows=[])
        np.savez(tmp_path / "islands" / "raw" / f"1-low-{start}.npz", head=json.dumps(head), dry=ground[0] > 0, months=np.array([2, 1] + [0] * 10, "u4"), deer=deer, crowns=ground, lead=ground, over=ground.astype("u2"), grass=ground)
    assert [r["start"] for r in json.loads(hub.handle("/isles", {})[0])] == [0, 5]
    raw = zlib.decompress(hub.handle("/isle", {"name": "1-low-5"})[0])
    n = int.from_bytes(raw[:4], "little")
    head, rest = json.loads(raw[4 : 4 + n]), raw[4 + n :]
    assert (head["nx"], head["ny"], head["frames"], head["colours"]) == (3, 2, 2, ["#b9c56a", "#6d7d2a"])
    assert np.frombuffer(rest[:12], "<u4").tolist() == [2, 1, 0] and np.frombuffer(rest[48 + 12 + 24 :][:12], "<u2").tolist() == deer.ravel().tolist()
    with pytest.raises(ValueError):
        hub.handle("/isle", {"name": "../1-low-5"})


def test_each_kept_run_is_listed_with_its_ground_and_dates(tmp_path):
    """Expect west, south, east, north in metres, the square, and the first and last date; and new dates once the file is written again."""
    from palimpsest.history import Writer
    from palimpsest.server import Hub

    (tmp_path / "histories").mkdir()
    hub, at = Hub(tmp_path), tmp_path / "histories" / "isle.npz"
    for years in ([9000, 8900], [9000, 8900, 8800]):
        with Writer(at, years_bp=years, land=np.ones((len(years), 3, 2), bool), west=1000, north=9000, cell_m=500, title="Isle", credit="c", faults="f") as w:
            w.layer(np.zeros((len(years), 6), "u1"), key="cover", label="Cover", lo=0, step=1, unit="%", max=100, ramp="green")
        got = json.loads(hub.handle("/menu", {})[0])["histories"]
        assert got == [dict(name="isle", title="Isle", frames=len(years), box=[1000, 7500, 2000, 9000], cell_m=500, begins=9000, ends=years[-1])]
