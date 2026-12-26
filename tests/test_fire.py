"""Fire. What each test expects was written down before it was first run."""

import json
import math
import zlib

import numpy as np
import pytest
from have import needs_wights

from palimpsest.build import build, load, replay
from palimpsest.commands import Experiment, Light
from palimpsest.models import fire
from palimpsest.models.fire import Weather, ellipses, moisture, spread, through
from palimpsest.models.ground import STORE
from palimpsest.parts import YEAR

PINE, LEAF, HEATH = np.eye(3)
DRY = Weather(3, 8, 20, 2, 6, 250)
ISLAND = dict(world="island", size=32, disturbance="fire", starts=0.0)
SPRING = dict(month=4, dry_days=10, wind=5, source=225, hours=3)


def field(ny, nx, mix, slope=0.0, up=0.0, w=DRY):
    return ellipses(np.broadcast_to(mix, (ny, nx, 3)), np.full((ny, nx), slope), np.full((ny, nx), up), w)


@pytest.mark.parametrize("mix, slope, w", [
    (PINE, 0, Weather(3, 8, 20, 2, 0.01, 0)), (PINE, 0, DRY), (HEATH, 0, Weather(3, 5, 14, 3, 5, 225)), (LEAF, 0.2, DRY),
    (HEATH, 0.3, Weather(3, 5, 14, 3, 3, 90)), (0.5 * PINE + 0.5 * HEATH, 0.1, DRY)])
@pytest.mark.parametrize("cell", [100, 250])
def test_even_ground_burns_in_an_ellipse(mix, slope, w, cell):
    """Expect pi a b t² within 3%, centred c t from the start along the head, at either cell size."""
    n, minutes = int(12000 / cell), 200
    e = field(n, n, mix, slope, 1.0, w)
    start = 6007.0, 5989.0
    share, _ = spread(e, np.ones((n, n)), cell, start, minutes)
    a, b, c, way = (float(getattr(e, k)[0, 0]) for k in ("a", "b", "c", "way"))
    assert share.sum() * cell**2 == pytest.approx(math.pi * a * b * minutes**2, rel=0.03)
    y, x = (np.mgrid[0:n, 0:n] + 0.5) * cell
    middle = (share * x).sum() / share.sum() - start[0], (share * y).sum() / share.sum() - start[1]
    assert middle == pytest.approx((c * minutes * math.cos(way), c * minutes * math.sin(way)), abs=0.15 * cell)


def test_speeds_are_those_of_the_published_cases(monkeypatch):
    """Cases 3 and 8 of GLC-X-10, tables 4 and 5: the head's speed, m/min."""
    from types import SimpleNamespace

    def head(mix, ffmc, slope):
        w = SimpleNamespace(moisture=147.2 * (101 - ffmc) / (59.5 + ffmc), wind=50 / 3.6, source=270.0, month=3)
        e = fire.ellipses(np.array([mix], float), np.array([slope]), np.array([math.radians(90)]), w)
        return (e.a + e.c)[0]

    assert head([1, 0, 0], 95, 0.0) == pytest.approx(80.517, abs=0.01)
    monkeypatch.setattr(fire, "DEEP", (1.0, math.exp(50 * math.log(0.9) * (1 / 100 - 1 / 32))))  # a buildup index of 100
    assert head([0, 1, 0], 98, 0.35) == pytest.approx(31.212, abs=0.01)


def test_wind_and_uphill_pull_the_head():
    """Expect the head downwind on the flat, uphill in still air, and faster with both than with either."""
    flat, still = Weather(3, 8, 20, 2, 6, 270), Weather(3, 8, 20, 2, 0.01, 270)
    for mix in (PINE, HEATH):
        e, s, both = field(1, 1, mix, w=flat), field(1, 1, mix, 0.3, 0.7, still), field(1, 1, mix, 0.3, 0.0, flat)
        assert e.way[0, 0] == pytest.approx(0, abs=1e-6) and s.way[0, 0] == pytest.approx(0.7, abs=0.01)
        assert (both.a + both.c)[0, 0] > max((e.a + e.c)[0, 0], (s.a + s.c)[0, 0])


def test_water_stops_it():
    """Expect nothing past a river one cell wide, straight or running corner to corner, and a way round one with a gap."""
    n, e = 40, field(40, 40, HEATH)
    straight, stairs, gap = np.ones((n, n)), np.ones((n, n)), np.ones((n, n))
    straight[:, 22] = 0
    stairs[np.arange(n), np.arange(n)] = 0
    gap[17:, 22] = 0
    assert spread(e, np.ones((n, n)), 100, (1850, 2050), 600)[0][:, 23:].any()
    assert not spread(e, straight, 100, (1850, 2050), 600)[0][:, 22:].any()
    y, x = np.mgrid[0:n, 0:n]
    one_side = spread(e, stairs, 100, (1650, 2250), 600)[0]
    assert one_side.any() and not one_side[x >= y].any()
    assert spread(e, gap, 100, (1850, 2050), 1500)[0][:, 23:].any()


def test_the_order_of_cells_does_not_matter():
    """Expect the mirror image, bit for bit or nearly, from mirrored ground and wind."""
    rng = np.random.default_rng(1)
    n = 31
    mix, slope, up = rng.dirichlet([1, 1, 1], (n, n)), 0.3 * rng.random((n, n)), 2 * np.pi * rng.random((n, n))
    burnable = np.where(rng.random((n, n)) < 0.15, 0, 0.6 + 0.4 * rng.random((n, n)))
    burnable[15, 14] = 1
    w = Weather(3, 8, 20, 2, 5, 240)
    a, pa = spread(ellipses(mix, slope, up, w), burnable, 100, (1430, 1520), 150)
    b, pb = spread(ellipses(mix[:, ::-1], slope[:, ::-1], np.pi - up[:, ::-1], Weather(3, 8, 20, 2, 5, 120)), burnable[:, ::-1], 100, (3100 - 1430, 1520), 150)
    assert 5 < a.sum() < 0.8 * n * n and np.allclose(a, b[:, ::-1], atol=2 / 64)


def test_a_fire_burns_as_much_at_either_cell_size():
    """Hills and a patchwork of fuels. Expect areas within 15% on average and 35% for each."""
    out = []
    for cell in (100, 250):
        n = 10000 // cell
        y, x = (np.mgrid[0:n, 0:n] + 0.5) * cell
        z = 150 * np.sin(x / 900) * np.cos(y / 1300)
        dy, dx = np.gradient(z, cell)
        pine = 0.5 + 0.5 * np.sin(x / 1500 + y / 1100)
        mix = np.stack([pine, 0 * pine, 1 - pine], -1)
        e = [ellipses(mix, np.hypot(dx, dy), np.arctan2(dy, dx), Weather(3, 8, 18, 3, 5, s)) for s in (0, 80, 200, 310)]
        out.append([spread(k, np.ones((n, n)), cell, p, 190)[0].sum() * cell**2 / 1e4 for k in e for p in ((3130, 5210), (6420, 4870))])
    a, b = np.array(out)
    assert (a > 10).all() and b.mean() == pytest.approx(a.mean(), rel=0.15) and np.allclose(b, a, rtol=0.35)


@pytest.mark.parametrize("wind", [0.01, 3, 6, 10])
def test_a_fire_inside_one_cell_is_no_weaker_than_its_front_was(wind):
    """On heath. Expect a strength between the head's and the mean of the front as it passed over the ground burned."""
    e = field(3, 3, HEATH, w=Weather(3, 8, 20, 2, wind, 250))
    share, power = spread(e, np.ones((3, 3)), 1e5, (1.5e5, 1.5e5), 60)
    a, b, c, fuel = (float(getattr(e, k)[0, 0]) for k in ("a", "b", "c", "fuel"))
    t = np.linspace(0, 2 * np.pi, 20001)[:-1]
    out = np.stack([b * np.cos(t), a * np.sin(t)]) / np.hypot(b * np.cos(t), a * np.sin(t))
    speed = (c + a * np.cos(t)) * out[0] + b * np.sin(t) * out[1]
    swept = speed * np.hypot(a * np.sin(t), b * np.cos(t))
    mean = (speed * swept).sum() / swept.sum()
    assert 0 < share[1, 1] < 1 and 0.99 * mean <= power[1, 1] / (300 * fuel) <= a + c


def test_wet_broadleaf_does_not_carry_fire():
    """Expect: soon after rain nothing takes. In summer leaf a broadleaf wood is too weak to burn even after a week's dry weather;
    the same wood in March and a pinewood in July both burn."""
    assert fire.takes(moisture(18, 65, 15, 1)) == 0 < fire.takes(moisture(18, 65, 15, 6))
    ha = {}
    for name, mix, month in (("leaf in July", LEAF, 6), ("leaf in March", LEAF, 2), ("pine in July", PINE, 6)):
        ha[name] = spread(field(40, 40, mix, w=Weather(month, 7, 20, 9, 4.5, 225)), np.ones((40, 40)), 100, (2050, 2050), 180)[0].sum()
    assert ha["leaf in July"] == 0 and ha["leaf in March"] > 0 and ha["pine in July"] > 0


def test_broadleaves_in_leaf_may_carry_none_at_all():
    """A gale after a month without rain. Expect a July fire in broadleaves at a fifth of the bare speed and none at 0; in April, before leaf, and in pine the setting is nothing."""
    rate = lambda mix, month, leafy: float((e := ellipses(np.array(mix), np.zeros(()), np.zeros(()), Weather(month, 30, 28, 5, 12, 225), leafy)).a + e.c)  # noqa: E731
    assert rate(LEAF, 6, 0.2) == pytest.approx(0.2 * rate(LEAF, 3, 0.2)) and rate(LEAF, 6, 0.0) == 0
    assert rate(LEAF, 3, 0.0) == rate(LEAF, 3, 0.2) > 0 and rate(PINE, 6, 0.0) == rate(PINE, 6, 0.2) > 0
    half = field(20, 20, 0.5 * PINE + 0.5 * LEAF, w=Weather(6, 30, 28, 5, 12, 225))
    assert np.isfinite(half.a).all()
    still = ellipses(np.broadcast_to(LEAF, (20, 20, 3)), np.zeros((20, 20)), np.zeros((20, 20)), Weather(6, 30, 28, 5, 12, 225), 0.0)
    assert spread(still, np.ones((20, 20)), 100, (1050, 1050), 180)[0].sum() == 0
    with pytest.raises(ValueError, match="leafy"):
        build(ISLAND | dict(leafy=2))


def spring_fire(w, **how):
    c = w.grid.nx * w.grid.cell_m / 2
    return w.light(Light.from_dict(dict(time=0, place=[c, c], how=SPRING | how)))


def test_a_fire_lit_by_hand_kills_once():
    """Lit on a January 1st, when a year's own fires are also handed over. Expect the ledger to show its dead once, no more after,
    and the ground to be unable to burn again next year."""
    w = build(ISLAND)
    w.advance(30 * YEAR)
    trees = w.parts[1]
    e = spring_fire(w)
    assert e["ok"] and e["did"]["ha"] > 0 and trees.ledger["burned"].sum() == e["did"]["stems killed"] > 0
    w.advance(35 * YEAR)
    assert trees.ledger["burned"].sum() == e["did"]["stems killed"]
    left = trees.ledger["recruited"] + trees.ledger["planted"] - trees.ledger["died"] - trees.ledger["felled"] - trees.ledger["burned"]
    assert np.array_equal(left, np.asarray(trees.trees["n"]).sum((0, 1, 2, 4)))
    w = build(ISLAND)
    w.advance(30 * YEAR)
    spring_fire(w, hours=12)
    c = w.grid.nx * w.grid.cell_m / 2
    behind = dict(time=0, place=[c + w.grid.cell_m / 2, c - w.grid.cell_m / 2], how=SPRING)  # burned from side to side
    assert "carry" in w.light(Light.from_dict(behind))["reason"] and "wet" in spring_fire(w, dry_days=0)["reason"]
    assert spring_fire(w)["did"]["ha"] < 0.5  # the start lay at the edge of the first, where some was left


def test_patchy_ground_lets_fire_through_by_degrees():
    """Expect full pace where all can burn, none lost inside one patch, and no step over 0.05 for one more point of ground that can."""
    share = np.arange(0.05, 1.0001, 0.01)
    for reach in (5, 10, 20, 40):
        pace = through(share, np.full(share.shape, float(reach)))
        assert pace[-1] == pytest.approx(1) and np.abs(np.diff(pace)).max() < 0.05
    assert through(0.25, 0.1) == pytest.approx(2)


def test_replay_and_going_on(tmp_path):
    """Fires of the world's own, one by hand mid-year, and a turned knob. Expect every bit back."""
    w = build(ISLAND | {"starts": 100.0, "seed": 3})
    w.advance(22 * YEAR)
    w.advance(22 * YEAR + 5)
    assert spring_fire(w)["ok"]
    assert w.experiment(Experiment(w.t, "fire", "starts", 60.0))["ok"]
    w.advance(40 * YEAR)
    assert w.parts[2].book[1] > 0
    w.save(tmp_path / "f")
    again = load(tmp_path / "f")
    assert replay(tmp_path / "f")[1] and again.digest() == w.digest()
    w.advance(50 * YEAR)
    again.advance(50 * YEAR)
    assert again.digest() == w.digest()


def test_the_reset_and_fire_cannot_both_be_on():
    with pytest.raises(ValueError, match="cannot run beside"):
        build(ISLAND | {"disturbance": "reset+fire"})
    used = {d: build(dict(world="island", size=32, disturbance=d)).parts[1].runner.cfg.disturbance for d in ("reset", "none", "fire")}
    assert used == {"reset": "reset", "none": "none", "fire": "none"}  # our fires burn between weald's years, so weald itself is told of none


@needs_wights
def test_off_means_off():
    w = build(dict(world="island", size=32))
    assert [p.name for p in w.parts] == ["ground", "trees", "deer"] and not {"burned", "dtr", "cover_needle"} & set(w.board.past)
    assert "burned" not in w.parts[1].ledger and "no fire" in spring_fire(w)["reason"]


def test_the_page_gets_fire_and_can_light_one(tmp_path):
    from palimpsest.session import Live, Recorded, runs

    def head(b):
        b = zlib.decompress(b)
        n = int.from_bytes(b[:4], "little")
        return json.loads(b[4 : 4 + n]), b[4 + n :]

    s = Live(ISLAND | {"starts": 100.0})
    h, _ = s.head()
    assert h["can_light"] and [m["key"] for m in h["layers"]][-2:] == ["burned", "since"]
    for i in range(1, 9):
        p, data = head(s.packet(i))
    n, T = 32 * 32, len(h["detail"]["labels"])
    assert p["layers"][-2:] == ["burned", "since"] and len(data) == n * (5 * len(p["layers"]) + 1 + T)
    r = s.act("light", {"place": [32 * s.world.grid.cell_m / 2] * 2, "how": SPRING})
    p, data = head(s.packet(r["packet"]))
    k = p["layers"].index("burned")
    assert r["ok"] and p["why"] == "light" and any(data[k * n : (k + 1) * n])
    s.save(tmp_path, "burnt")
    assert runs(tmp_path) and head(Recorded(tmp_path / "burnt").packet(r["packet"]))[0]["why"] == "light"
    with pytest.raises(ValueError, match="wind"):
        s.act("light", {"place": [100, 100], "how": SPRING | {"wind": 99}})
    assert not Live(dict(world="island", size=32)).head()[0]["can_light"]


@needs_wights
@pytest.mark.parametrize("floor", ("", "weald"))
def test_burnt_heather_and_grass_are_no_food_for_deer(monkeypatch, floor):
    """Expect less standing where it burned, by near the share that did, none lost where it did not, and the food back in some years."""
    w = build(ISLAND | dict(precision="float32", deer=20, floor=floor))
    w.advance(3 * YEAR)
    d = next(p for p in w.parts if p.name == "deer")
    was, seen, burn = d.herd.standing.copy(), [], d.burn
    monkeypatch.setattr(d, "burn", lambda event: seen.append(event["burned"].copy()) or burn(event))
    assert spring_fire(w, hours=12)["ok"]
    now, burned = d.herd.standing, seen[0][..., d.dry]
    share = (d.share * burned).sum(-1) / np.maximum(d.share.sum(-1), 1e-9)
    hit = share > 0.5 * share.max()
    assert share.max() > 0.1 and np.allclose(now[share == 0], was[share == 0], atol=0.01)
    live = lambda s: s[hit][:, [0, 2]].sum(-1)  # noqa: E731
    assert (live(now) < (1 - 0.5 * share[hit]) * live(was)).all()
    w.advance(12 * YEAR)
    assert live(d.herd.standing).sum() > live(now).sum()


@pytest.mark.skipif(not STORE.exists(), reason="needs wold's national cut")
def test_a_hill_is_as_steep_to_a_fire_whatever_the_size_of_its_cells():
    """Ten km of the Lakes at 1 km and at 250 m. Between cells the slope more than doubles; expect what a fire is told to agree within a tenth."""
    told, between = [], []
    for size in (1000, 250):
        w = build(dict(world="place", box=[320_000, 505_000, 330_000, 515_000], size=size, precision="float32", disturbance="fire", starts=0.0, deer=-1))
        f = {k: w.board.now(k) for k in ("elevation", "steep")}
        part = next(p for p in w.parts if p.name == "fire")
        told.append(part._slope(f)[0][w.grid.land].mean())
        between.append(np.hypot(*np.gradient(np.nan_to_num(f["elevation"]), size))[w.grid.land].mean())
    assert between[1] > 1.5 * between[0]
    assert told[0] == pytest.approx(told[1], rel=0.1) and told[0] > 0.2


def test_ground_burned_in_parts_gets_its_fuel_back_at_each_parts_own_age():
    """Against patches of ground followed one by one: a tenth back a year since each last burned, through fires that overlap by chance."""
    w = build(ISLAND)
    f = w.parts[2]
    j, i, k = np.argwhere(f._burnable(np.asarray(f.fields["site_fraction"])) > 0)[0]
    rng, last = np.random.default_rng(1), np.full(400_000, -99)
    f._ground = f._slope(f.fields)
    real, fire.spread = fire.spread, lambda *a: (np.full(f.grid.shape, share), np.ones(f.grid.shape))
    try:
        for y in range(1, 30):
            f._older()
            if share := {2: 0.3, 5: 0.5, 6: 0.2, 14: 0.9}.get(y, 0.0):
                f.burn(f.fields, DRY, (0.0, 0.0), 1.0)
                last[rng.random(last.size) < share] = y
            assert f._fuel()[j, i, k] == pytest.approx(np.minimum((y - last) / fire.REGROWTH, 1).mean(), abs=4e-3)
    finally:
        fire.spread = real
    since = np.where(last > 0, 29 - last, 100).mean()
    assert 100 * (1 - f.ever[j, i, k]) + f.years[j, i, k] == pytest.approx(since, abs=0.3)


def test_a_fire_goes_through_every_stand_of_a_kind_of_ground():
    """Two stands to a kind burn by the same share as one, and lose trees."""
    w = build(ISLAND | {"stands": 2})
    w.advance(15 * YEAR)
    trees = w.parts[1]
    was = float(trees.seen["ba"].sum())
    assert spring_fire(w)["ok"]
    assert trees.ledger["burned"].sum() > 0 and float(trees.seen["ba"].sum()) < was
