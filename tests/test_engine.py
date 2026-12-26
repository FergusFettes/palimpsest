"""wold's water engine under the trees."""

import dataclasses
import json
import zlib

import numpy as np
import pytest

from palimpsest.build import OLD, build, load, replay, settle
from palimpsest.commands import Command, Experiment, Light
from palimpsest.models.cuts import RAW
from palimpsest.models.ground import FINE, STORE
from palimpsest.parts import YEAR
from palimpsest.session import Live

have = pytest.mark.skipif(not (STORE.exists() and (RAW[0] / "terraclimate").exists()), reason="no wold store or weather records on this machine")
SQUARE = dict(world="britain", square="SE82", size=10, precision="float32", water="engine", weather="recorded")


def trees(w):
    return {p.name: p for p in w.parts}["trees"]


def water_of(w):
    return {p.name: p for p in w.parts}["water"]


def test_the_engine_needs_real_ground_and_the_bucket_one_weather():
    with pytest.raises(ValueError, match="island"):
        build(dict(world="island", size=32, water="engine"))
    with pytest.raises(ValueError, match="average year"):
        build(dict(world="britain", size=10, water="bucket", weather="recorded"))
    assert settle(dict(world="britain", size=10))["water"] == "engine" and settle(dict(world="island"))["water"] == "bucket"


@have
def test_years_differ_water_is_kept_and_a_saved_world_goes_on(tmp_path):
    """Expect every year its own rain, no water lost or made, and the same bits after a save, with a felling in between, and in a replay."""
    w = build(SQUARE)
    w.join("ann")
    w.set_free("ann", True)
    w.advance(33 * YEAR)
    water = water_of(w)
    rain = [water.climate(y, trees(w).ground.now)["pr"][water.land].sum(-1).mean() for y in range(33)]
    assert np.std(rain) > 0.05 * np.mean(rain) and np.abs(water.engine.residual()).max() < 1e-6
    w.save(tmp_path / "s")
    again = load(tmp_path / "s")
    for x in (w, again):
        assert x.submit(Command("ann", x.t, "clear", (5000.0, 5000.0), 3000.0))["ok"]
        x.advance(47 * YEAR)
    assert again.digest() == w.digest()
    w.save(tmp_path / "t")
    assert replay(tmp_path / "t")[1]


@have
def test_the_page_is_told_the_weather_of_every_year():
    """Expect a value for each year of a packet, the weather the trees had, and none with a picture taken between years."""
    s = Live(SQUARE)
    heads = [json.loads(b[4 : 4 + int.from_bytes(b[:4], "little")]) for b in (zlib.decompress(s.packet(i)) for i in range(3))]
    assert "felt" not in heads[0] and all(len(v) == 5 for h in heads[1:] for v in h["felt"].values())
    water, now = water_of(s.world), trees(s.world).ground.now
    c = [water.climate(y, now) for y in range(10)]
    felt = {k: heads[1]["felt"][k] + heads[2]["felt"][k] for k in heads[1]["felt"]}
    assert np.allclose(felt["warm"], [v["tas"][water.land].mean() for v in c], atol=0.01)
    assert np.allclose(felt["rain"], [v["pr"][water.land][:, 5:8].sum(1).mean() for v in c], atol=0.01)
    assert all(0 < v <= 100 for v in felt["drink"]) and np.std(felt["drink"]) > 0


@have
def test_rain_swings_as_the_met_office_grid_has_it_and_old_runs_keep_theirs():
    """Expect drier dry summers from the grid, the same average, warmth and thirst of the air, and TerraClimate for a run saved before."""
    new, old = (water_of(build(SQUARE | {"rain": k})).record for k in ("", "terraclimate"))
    assert np.array_equal(new.years, old.years) and np.array_equal(new.tas, old.tas) and np.array_equal(new.pet, old.pet)
    summer = [v.pr[:, 0, 5:8].mean(1) for v in (new, old)]
    assert np.allclose(new.pr.mean(0), 1) and summer[0].std() > 1.1 * summer[1].std() and np.corrcoef(*summer)[0, 1] > 0.8
    assert settle(SQUARE)["rain"] == "haduk" and settle(OLD | SQUARE)["rain"] == "terraclimate"
    with pytest.raises(ValueError, match="rain"):
        settle(SQUARE | {"weather": "average", "rain": "haduk"})


@have
@have
def test_a_dated_year_has_its_own_weather():
    w = build(SQUARE | {"begins": 2000})
    e = water_of(w)
    r = e.record.years
    assert [int(r[e._pick(y)]) for y in range(4)] == [2000, 2001, 2002, 2003] and e._pick(int(r[-1]) - 2000) == len(r) - 1
    after = [int(r[e._pick(y)]) for y in range(int(r[-1]) - 1999, 400)]
    assert min(after) == r[-30] and max(after) == r[-1] and len(set(after)) == 30
    met = np.bincount([e._pick(y) for y in range(100, 1600)])[-30:]
    assert met.max() - met.min() <= 2
    from wold.engine import draw

    plain = water_of(build(SQUARE))
    assert [plain._pick(y) for y in range(5)] == [int(k) for k in draw(plain.seed, len(r), 1000)[:5]]
    for bad in (999, 2101, True, 2000.5):
        with pytest.raises(ValueError, match="begins"):
            settle({"begins": bad})


@have
def test_a_dated_world_is_saved_and_replayed(tmp_path):
    w = build(SQUARE | {"begins": 1995})
    w.advance(6 * YEAR)
    w.save(tmp_path / "d")
    again, same = replay(tmp_path / "d")
    assert same and again.settings["begins"] == 1995
    assert water_of(w).felt[1]["summer"] != water_of(w).felt[2]["summer"]


def heard(w):
    """The crowns the water worked the coming year under, against those that stood as it began."""
    t, seen = trees(w), {}
    engine, year = water_of(w).engine, water_of(w).year

    def spy(y, mean):
        raw, area = t._look(t.trees)
        left = np.asarray(t.runner.export(raw, area)["crown_cover"], float)[water_of(w).land][None]
        seen[y] = np.allclose(engine.seen, left), float(engine.seen.sum())
        return year(y, mean)

    water_of(w).year = spy
    return seen


def test_the_water_hears_of_trees_felled_by_hand():
    w = build(SQUARE)
    w.join("ann")
    w.set_free("ann", True)
    w.advance(40 * YEAR)
    before, seen = water_of(w).engine.seen.sum(), heard(w)
    w.submit(Command("ann", w.t, "clear", (5000.0, 5000.0), 8000.0))
    w.advance(41 * YEAR)
    assert seen[40][0] and seen[40][1] < 0.1 * before


@have
def test_the_water_hears_of_trees_killed_by_fire():
    """By hand and by the world's own fires. Expect the water to work each year under the crowns left standing when it starts."""
    w = build(SQUARE | {"disturbance": "fire", "starts": 0.0})
    w.advance(10 * YEAR)
    seen = heard(w)
    did = w.light(Light(w.t, (5000.0, 5000.0), dict(month=4, dry_days=20, wind=8, source=225, hours=12)))
    assert did["ok"] and did["did"]["stems killed"] > 0
    assert w.experiment(Experiment(w.t, "fire", "starts", 100.0))["ok"]
    w.advance(20 * YEAR)
    assert trees(w).ledger["burned"].sum() > did["did"]["stems killed"]
    assert len(seen) == 10 and all(ok for ok, _ in seen.values())


@have
def test_trees_fire_and_deer_live_the_same_year():
    """In a dated world. Expect each to be handed the record's own 1975 and 1976, the deer without weather of their own making."""
    w = build(dict(world="lakes_fine", size=250, precision="float32", begins=1975, disturbance="fire", starts=50.0, deer=0)) if FINE.exists() else pytest.skip("no fine store")
    p = {x.name: x for x in w.parts}
    rec, land = p["water"].record, w.grid.land
    for n, year in enumerate((1975, 1976)):
        drawn, draw = [], p["fire"].draw
        p["fire"].draw = lambda rng, f, m, wetter, cell, kept=drawn, real=draw: kept.append((f, m, wetter)) or real(rng, f, m, wetter, cell)
        w.advance((n + 1) * YEAR)
        p["fire"].draw = draw
        k = int(np.flatnonzero(rec.years == year)[0])
        air = w.board.now("tas") + rec.tas[k, 0]
        rain = w.board.now("pr") * rec.pr[k, 0]
        assert np.allclose(p["trees"].ground.year["tas"][land], air[land]) and np.allclose(p["trees"].ground.year["pr"][land], rain[land])
        assert drawn and all(np.allclose(f["year_tas"][land], air[land]) and np.allclose(f["year_pr"][land], rain[land]) and wetter == 1 for f, _, wetter in drawn)
        assert np.allclose([p["deer"].food.air(12 * n + m) for m in range(12)], air[land].mean(0))
    assert w.board.now("year_pr")[land][:, 5:8].sum(1).mean() < 0.7 * w.board.now("pr")[land][:, 5:8].sum(1).mean()  # the summer of 1976


@have
def test_growth_shown_for_planting_does_not_move_the_water():
    w = build(SQUARE)
    w.advance(10 * YEAR)
    before = w.digest()
    trees(w).growth()
    assert w.digest() == before


@pytest.mark.skipif(not FINE.exists(), reason="no fine wold stores on this machine")
def test_a_cell_that_is_all_lake_is_left_out():
    """Glen Affric has lochs wider than a cell. Expect it to run, with fewer cells followed than are land."""
    w = build(dict(world="place", box=[215000, 818000, 225000, 828000], name="Glen Affric", size=250, precision="float32", water="engine", weather="recorded"))
    w.advance(5 * YEAR)
    assert 0 < water_of(w).land.sum() < w.grid.land.sum() and trees(w).seen["stems"].sum() > 0


@have
def test_streams_lend_no_more_than_they_carry():
    """Expect less lent than without limit, no water lost, and a run saved before to keep the endless kind."""
    w = {k: build(SQUARE | dict(streams=k)) for k in ("", "river")}
    for x in w.values():
        x.advance(40 * YEAR)  # small trees never draw the table below the stream
    a, b = (water_of(x) for x in w.values())
    assert (a.streams, w[""].settings["streams"], b.streams) == ("limited", "limited", "river") and OLD["streams"] == "river"
    assert np.abs(a.engine.residual()).max() < 1e-6 and (a.usual["index"] <= b.usual["index"] + 0.02).all()
    assert a.engine.books[..., 3].sum() > b.engine.books[..., 3].sum()  # more leaves by the river, so less was lent


@have
def test_wet_ground_is_the_usual_and_the_dry_kept_by_name():
    """SE82 is three quarters floodplain. Expect its water nearer the surface with the wet rules, for years on end, and the wet limits only then."""
    w = {k: build(SQUARE | dict(ground=k)) for k in ("", "dry")}
    for x in w.values():
        x.advance(10 * YEAR)
    a, b = (trees(x) for x in w.values())
    wa, wb = (water_of(x) for x in w.values())
    i = [c.name for c in a.classes].index("floodplain")
    L = wa.land
    assert (w[""].settings["ground"], OLD["ground"]) == ("wet", "dry") and (a.classes[i].flood_days, b.classes[i].flood_days) == (2.2, 10.0)
    assert wa.usual["wetness"][L][:, i].mean() > 1.3 * wb.usual["wetness"][L][:, i].mean() and "depth" not in wb.usual
    assert (a.runner.cfg.wet_rule, b.runner.cfg.wet_rule) == ("limits", "weald")
    with pytest.raises(ValueError, match="wet ground"):
        build(dict(world="britain", size=10, water="bucket", ground="wet"))


@have
def test_a_run_saved_before_the_engine_keeps_its_bucket(tmp_path):
    w = build(SQUARE | dict(water="bucket", weather="average"))
    w.advance(10 * YEAR)
    w.save(tmp_path / "s")
    f = tmp_path / "s/run.json"
    meta = json.loads(f.read_text())
    del meta["settings"]["water"], meta["settings"]["weather"], meta["settings"]["streams"], meta["settings"]["ground"]
    f.write_text(json.dumps(meta))
    assert not any(p.name == "water" for p in load(tmp_path / "s").parts) and replay(tmp_path / "s")[1]


@have
def test_the_water_runs_as_wold_runs_it_under_trees(tmp_path):
    """wold.exchange is wold's own meeting of trees and water. It knows 1 km cells and other streams, so it cannot stand in for ours; how it works the soil and what it tells the trees must agree."""
    from wold.exchange import MapGround, _mean_level

    w = build(SQUARE)
    ours, theirs = water_of(w), MapGround(STORE, w.parts[0].box)
    skip = {"places", "table", "net", "net_land"}
    own = lambda e: {f.name: repr(getattr(e, f.name)) for f in dataclasses.fields(e) if f.name not in skip}  # noqa: E731
    assert own(ours.engine) == own(theirs.engine)
    told, given = [], []
    keep = ours._depth
    ours._depth = lambda d: told.append(d.copy()) or given.append(keep(d)) or given[-1]
    w.advance(13 * YEAR)
    total, past = np.zeros(told[0].shape), []
    for depth, got in zip(told, given, strict=True):
        new, mean = np.empty(depth.shape, "f4"), np.empty(depth.shape, "f4")
        full = len(past) == ours.level_years
        _mean_level(depth, total, past.pop(0) if full else np.zeros((0, *depth.shape[1:]), "f4"), new, mean, len(past) + 1)
        past.append(new)
        assert np.allclose(got[ours.ground], np.minimum(mean, 10)[ours.ground], atol=1e-5)  # deeper than that is all one to a root
    assert np.array_equal(ours.usual["depth"], ours.now["water_depth"])
    del ours._depth
    w.save(tmp_path)
    again = load(tmp_path)
    again.advance(15 * YEAR), w.advance(15 * YEAR)
    assert again.digest() == w.digest()


@have
def test_a_run_saved_before_wolds_steps_keeps_its_one():
    old = {k: v for k, v in settle(SQUARE).items() if k not in ("water_steps", "level_years")}
    assert (settle(OLD | old)["water_steps"], settle(OLD | old)["level_years"]) == (1, 1)
    e = water_of(build(OLD | old)).engine
    assert (e.steps["simple"], e.level) == (1, "start")
    dry = settle(SQUARE | {"ground": "dry"})
    assert (dry["water_steps"], dry["level_years"]) == (1, 1)


@have
def test_a_save_from_before_wolds_steps_goes_on_under_one(tmp_path):
    w = build(SQUARE | {"water_steps": 1, "level_years": 1})
    w.advance(5 * YEAR)
    meta = json.loads((w.save(tmp_path) / "run.json").read_text())
    for k in ("water_steps", "level_years"):
        del meta["settings"][k]
    (tmp_path / "run.json").write_text(json.dumps(meta))
    again = load(tmp_path)
    assert water_of(again).engine.steps["simple"] == 1 and replay(tmp_path)[1]
    again.advance(8 * YEAR), w.advance(8 * YEAR)
    assert again.digest() == w.digest()


@have
def test_small_cells_say_their_valley_floors_are_too_dry():
    told = lambda size: "too dry" in str(water_of(build(dict(world="place", box=[480_000, 418_000, 490_000, 428_000], size=size, precision="float32", deer=-1))).notes())  # noqa: E731
    assert told(250) and not told(1000)


@have
def test_small_cells_may_share_the_water_of_their_square(tmp_path):
    """Expect one kind of ground to stand alike wet over a square kilometre, the low ground nearer to what cells of 1 km give than cells by themselves come, and a saved one to go on alike."""
    s = dict(world="place", box=[480_000, 418_000, 490_000, 428_000], precision="float32", deer=-1, weather="average")
    whole, alone, shared = (build(s | how) for how in (dict(size=1000), dict(size=250), dict(size=250, by_square=True)))
    assert water_of(build(s | dict(size=1000, by_square=True))).squares is None
    for w in (whole, alone, shared):
        w.advance(3 * YEAR)
    names = [c.name for c in whole.parts[0].classes]
    low = names.index("valley_floor")

    def depth(w):
        d, a = water_of(w).now["water_depth"].mean(-1)[..., low], np.zeros(water_of(w).shape)
        a[water_of(w).land] = water_of(w).area
        k = d.shape[0] // 10
        by = lambda v: v.reshape(10, k, 10, k).transpose(0, 2, 1, 3).reshape(10, 10, -1)  # noqa: E731
        return by(d), by(a[..., low])

    d, a = depth(shared)
    has = a > 0
    top, least = np.where(has, d, -np.inf).max(-1), np.where(has, d, np.inf).min(-1)
    assert np.allclose(top[has.any(-1)], least[has.any(-1)])
    mean = lambda w: (lambda d, a: (d * a).sum() / a.sum())(*depth(w))  # noqa: E731
    assert abs(mean(shared) - mean(whole)) < abs(mean(alone) - mean(whole)), (mean(whole), mean(alone), mean(shared))
    shared.save(tmp_path)
    again = load(tmp_path)
    again.advance(5 * YEAR), shared.advance(5 * YEAR)
    assert again.digest() == shared.digest()


@have
def test_water_by_the_square_keeps_bog_apart():
    """Rannoch is part bog. Expect the bog's cells still the wetter, though many squares hold both."""
    w = build(dict(world="place", box=[253_000, 749_000, 263_000, 759_000], size=250, precision="float32", deer=-1, weather="average", by_square=True))
    w.advance(2 * YEAR)
    m = water_of(w)
    from wold.engine.site import read_cells

    bog = np.asarray(read_cells(w.parts[0].root, w.parts[0].box, *np.nonzero(m.land))[0].bog)
    bog = bog if bog.ndim == 1 else bog.any(1)
    assert 0 < bog.mean() < 1
    slope = [c.name for c in w.parts[0].classes].index("lower_slope")
    d, has = m.now["water_depth"].mean(-1)[m.land][:, slope], m.area[:, slope] > 0
    assert np.median(d[bog & has]) < np.median(d[~bog & has])


@have
def test_a_world_saved_on_an_older_map_opens_unless_its_ground_has_moved(tmp_path):
    w = build(SQUARE | dict(deer=-1))
    w.advance(YEAR)
    w.settings["versions"]["ground_store"] = "an older map"
    w.save(tmp_path / "same")
    assert load(tmp_path / "same").digest() == w.digest()
    t = trees(w).trees
    was = np.array(t["frac"])
    cell = tuple(np.argwhere(was.max(-1) > 0.2)[0])
    was[cell] = np.roll(was[cell], 1)
    t["frac"] = was
    w.save(tmp_path / "moved")
    with pytest.raises(ValueError, match="older map of the ground, and 1 of its 100 cells"):
        load(tmp_path / "moved")
