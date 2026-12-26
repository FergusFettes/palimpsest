"""wights' red deer on the trees' ground."""

import hashlib
import json

import numpy as np
import pytest
from have import needs_records

from palimpsest.build import build, load, replay
from palimpsest.commands import Experiment
from palimpsest.models.ground import STORE
from palimpsest.models.scenery import LINES, checked, rivers
from palimpsest.parts import YEAR
from palimpsest.session import Live

ISLAND = dict(world="island", size=32, precision="float32")


def deer(w):
    return next(p for p in w.parts if p.name == "deer")


def go(w, knob, n):
    return w.experiment(Experiment(w.t, "deer", knob, n))


def test_deer_live_and_a_saved_herd_goes_on(tmp_path):
    """Expect births and deaths, no food or energy lost (wights checks both), the same bits after a save, and in a replay."""
    w = build(ISLAND)
    w.advance(20 * YEAR)
    assert go(w, "release", 100)["ok"] and deer(w).herd.n == 100
    w.advance(23 * YEAR)
    c = deer(w).counts()
    assert c["births"] > 0 and c["deaths"] > 0 and c["all"] == 100 + c["births"] - c["deaths"] == c["hinds"] + c["stags"] + c["calves"]
    w.save(tmp_path / "s")
    again = load(tmp_path / "s")
    for x in (w, again):
        x.advance(27 * YEAR)
    assert again.digest() == w.digest()
    go(w, "take", 1)
    assert deer(w).herd.n == 0
    w.advance(28 * YEAR)
    w.save(tmp_path / "t")
    assert replay(tmp_path / "t")[1]


def test_trees_do_not_feel_the_deer():
    a, b = build(ISLAND), build(ISLAND | dict(deer=100))
    for w in (a, b):
        w.advance(20 * YEAR)
    A, B = ({k: v for k, v in w.parts[1].state().items()} for w in (a, b))
    assert deer(b).herd.n and all(np.array_equal(A[k], B[k]) for k in A)


def test_woods_leave_deer_less_to_eat():
    w = build(ISLAND)
    f, air = deer(w).food, deer(w).air
    f.lay(np.zeros(w.grid.shape), air)
    bare = f.standing(8).sum()
    f.lay(np.ones(w.grid.shape), air)
    assert f.standing(8).sum() < 0.7 * bare


def test_no_deer_stand_in_the_sea_and_cells_must_be_small():
    w = build(ISLAND | dict(deer=100))
    w.advance(2 * YEAR)
    assert w.grid.land.ravel()[deer(w).herd.a["cell"]].all()
    if STORE.exists():
        assert not any(p.name == "deer" for p in build(dict(world="britain", size=10)).parts)
        with pytest.raises(ValueError, match="500 m"):
            build(dict(world="britain", size=10, deer=10))


def test_a_run_saved_before_deer_has_none(tmp_path):
    w = build(ISLAND | dict(deer=-1))
    w.advance(5 * YEAR)
    w.save(tmp_path / "s")
    f = tmp_path / "s/run.json"
    meta = json.loads(f.read_text())
    del meta["settings"]["deer"]
    f.write_text(json.dumps(meta))
    assert len(load(tmp_path / "s").parts) == 2


def test_a_herd_saved_before_swims_were_counted_still_opens(tmp_path):
    """Those saves lack `owed`. Expect it to be left out while nothing is owed, and kept once something is."""
    w = build(ISLAND | {"deer": 20})
    d = deer(w)
    assert "herd/owed" not in d.state()
    w.save(tmp_path / "old")
    assert load(tmp_path / "old").digest() == w.digest()
    d.herd.a["owed"][0] = 60.0
    w.save(tmp_path / "new")
    assert deer(load(tmp_path / "new")).herd.a["owed"][0] == 60.0


def test_the_page_is_sent_every_season():
    """Expect one picture at once, then four a year for five years, each naming living deer on land."""
    import zlib

    s = Live(ISLAND)
    s.act("experiment", dict(part="deer", knob="release", value=60))
    for i, seasons in ((len(s.packets) - 1, [1]), (len(s.packets), [4] * 5)):
        raw = zlib.decompress(s.packet(i))
        n = int.from_bytes(raw[:4], "little")
        head = json.loads(raw[4 : 4 + n])
        shots = head["deer"]["shots"]
        assert [len(v) for v in shots] == seasons
        last = np.frombuffer(raw[-6 * shots[-1][-1] :], "<u2").reshape(3, -1)
        assert shots[-1][-1] == head["deer"]["all"] and s.world.grid.land.ravel()[last[2]].all()
        assert (np.bincount(last[0] & 3, minlength=3) == [head["deer"][k] for k in ("hinds", "stags", "calves")]).all()


def test_the_rivers_are_kept_and_outlive_a_broken_original(tmp_path):
    """Expect a wrong file refused and not kept, a right one copied, and the copy used once the original is a link to itself."""
    a, home = tmp_path / "a.npz", tmp_path / "home"
    a.write_bytes(b"wrong")
    want = hashlib.sha256(b"right").hexdigest()
    with pytest.raises(ValueError, match="not the river network"):
        checked(a, want, home)
    assert not any((home / "rivers").iterdir())
    a.write_bytes(b"right")
    assert checked(a, want, home).read_bytes() == b"right"
    a.unlink()
    a.symlink_to(a)
    assert checked(a, want, home).read_bytes() == b"right"
    with pytest.raises(FileNotFoundError):
        checked(a, want, tmp_path / "none")


@pytest.mark.skipif(not LINES.exists(), reason="no wold rivers on this machine")
def test_rivers_have_width_and_a_stream_does_not_take_its_rivers():
    """The Affric is a river of 5 to 20 m3/s. Expect small streams beside it to stay small, and widths by wold's rule."""
    r = [v for v in rivers((209000, 812000, 231000, 834000)) if "q" in v]
    affric = max(v["q"] for v in r if v["n"] == "River Affric")
    small = [v["q"] for v in r if v["km"] < 2 and not v["n"].startswith("River")]
    assert 5 < affric < 20 and np.mean(np.array(small) > 0.5) < 0.02
    assert all(abs(v["w"] - 8.04 * v["q"] ** 0.458) < 0.2 + 0.01 * v["w"] for v in r)


def test_someone_who_waits_to_act_ends_the_packet_at_the_year(tmp_path, monkeypatch):
    """Expect the years run so far, whole, and the same world as in a replay that never heard of the hurry."""
    monkeypatch.setattr("palimpsest.session.PATIENCE", 1e9)
    s = Live(ISLAND)
    assert s.act("experiment", dict(part="deer", knob="release", value=60))["deer"] == 60
    d, step = deer(s.world), deer(s.world).run

    def run(t0, t1, fields):
        step(t0, t1, fields)
        s.hurry = t1 >= 2 * YEAR
    d.run = run
    s.packet(len(s.packets))
    del d.run
    assert s.world.t == 2 * YEAR and s.world.covered["trees"] == 2 * YEAR and [t for t, _ in s.trees._film] == []
    assert s.act("blow", dict(how=dict(gust=50)))["year"] == 2
    s.packet(len(s.packets))
    assert s.world.t == 5 * YEAR
    s.world.save(tmp_path / "s")
    assert replay(tmp_path / "s")[1]


def test_slow_years_with_deer_come_one_by_one(tmp_path, monkeypatch):
    """Expect whole years until the deer are let go, then one a packet, and the same world as in a replay that waited for nothing."""
    monkeypatch.setattr("palimpsest.session.PATIENCE", 0)
    s = Live(ISLAND | dict(browsing="hainich"))
    pace = s.trees.pace
    s.packet(len(s.packets))
    assert s.world.t == pace
    s.act("experiment", dict(part="deer", knob="release", value=60))
    for k in (1, 2, 3):
        s.packet(len(s.packets))
        assert s.world.t == pace + k * YEAR
    s.world.save(tmp_path / "s")
    assert replay(tmp_path / "s")[1]


@needs_records
def test_each_year_tells_how_the_herd_did(monkeypatch):
    """Expect a row a year beside the weather, whose births and deaths account for the count."""
    import zlib

    monkeypatch.setattr("palimpsest.session.PATIENCE", 1e9)

    s = Live(dict(world="place", box=[480_000, 418_000, 490_000, 428_000], size=250, precision="float32", deer=200))
    b = zlib.decompress(s.packet(len(s.packets)))
    felt = json.loads(b[4 : 4 + int.from_bytes(b[:4], "little")])["felt"]
    assert len(felt["deer"]) == len(felt["warm"]) == 5 and all(0 < f < 25 for f in felt["fat"])
    before = [200, *felt["deer"][:-1]]
    assert [a + n - d for a, n, d in zip(before, felt["born"], felt["died"], strict=True)] == felt["deer"]


@pytest.mark.skipif(not STORE.exists(), reason="needs wold's national cut")
def test_wet_ground_is_the_waters_own_for_deer_as_for_trees():
    w = build(dict(world="place", box=[480_000, 418_000, 490_000, 428_000], size=250, precision="float32", deer=50))
    d = deer(w)
    fixed = d.food.open[..., 2][w.grid.land].mean()
    w.advance(3 * YEAR)
    told = w.board.now("usual_wetness")[..., d.dry]
    assert np.allclose(d.food.open[..., 2], (d.share * np.clip(told, 0, 1)).sum(-1))
    assert d.food.open[..., 2][w.grid.land].mean() < fixed / 2  # the Humber: a third of the ground by the habitat's name, far less by the water


def test_a_deer_tells_why_it_went_where_it_did():
    """Expect a filmed herd to live as an unfilmed one, and the last day told to end where the deer stands."""
    s, plain = Live(ISLAND | dict(deer=100)), build(ISLAND | dict(deer=100))
    s.world.advance(2 * YEAR)
    plain.advance(2 * YEAR)
    d = s.deer
    assert s.world.digest() == plain.digest() and not deer(plain).kept
    a, before = d.herd.a, d.herd.digest()
    for i in range(0, d.herd.n, 9):
        r = s.why(int(a["ident"][i]), 2 * YEAR - 1)
        json.dumps(r, allow_nan=False)
        assert len(r["days"]) == 31 and r["days"][-1]["first"] == a["cell"][i]
        weighed = [p for p in r["days"][-1]["first_choice"] if p["why"] == "weighed"]
        if r["days"][-1]["how"] in ("stayed at the first", "topped up at a second"):
            assert max(weighed, key=lambda p: p["score"])["cell"] == a["cell"][i]
    assert d.herd.digest() == before
    assert s.why(0, 2 * YEAR)["none"] == "not kept"
    assert all(s.why(who, 2 * YEAR - 1)["ended"]["cause"] for who in list(d.ended)[:3])
