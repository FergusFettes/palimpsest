"""The loop with toy parts: clocks, fields, commands, log. No weald."""

import json

import numpy as np
import pytest

from palimpsest import Command, Experiment, Grid, Process, World, whole_map, within
from palimpsest.parts import SEASON, YEAR

LAND = np.ones((6, 6), bool)
LAND[0] = False
GRID = Grid(6, 6, 100.0, LAND)


class Seasons(Process):
    """Grass: 0 1 2 1 through the year."""

    name, step, exchange, writes, visible = "grass", SEASON, SEASON, ("grass",), ("grass",)

    def start(self, grid, seed):
        self.t, self.calls = 0, []
        return self.publish()

    def run(self, t0, t1, fields):
        self.calls.append((t0, t1))
        self.t = t1

    def publish(self):
        return {"grass": np.full(GRID.shape, [0.0, 1.0, 2.0, 1.0][self.t // SEASON % 4])}

    def state(self):
        return {"t": np.array(self.t)}

    def load(self, s):
        self.t, self.calls = int(s["t"]), []


class Wood(Process):
    """Yearly. Grows by the grass it read."""

    name, step, writes, visible, handles = "wood", YEAR, ("cover",), ("cover",), ("clear",)

    def __init__(self, how="mean", exchange=YEAR):
        self.reads, self.exchange = {"grass": how, "rain": "last"}, exchange

    def start(self, grid, seed):
        self.x, self.calls = np.zeros(grid.shape), []
        return self.publish()

    def run(self, t0, t1, fields):
        self.calls.append((t0, t1, float(fields["grass"][1, 1]), float(fields["rain"][1, 1])))
        for _ in range((t1 - t0) // YEAR):
            self.x = self.x + fields["grass"] * fields["rain"]

    def publish(self):
        return {"cover": self.x}

    def effect(self, kind, share, what):
        gone = float((self.x * share).sum())
        self.x = self.x * (1 - share)
        return 1.0, {"gone": gone}

    def state(self):
        return {"x": self.x}

    def load(self, s):
        self.x, self.calls = s["x"], []


class Rain(Process):
    name, step, exchange, writes = "rain", 10 * YEAR, 10 * YEAR, ("rain",)
    knobs = (dict(key="mm", min=0, max=9),)
    mm = 1.0

    def start(self, grid, seed):
        return self.publish()

    def publish(self):
        return {"rain": np.full(GRID.shape, self.mm)}

    def turn(self, knob, value):
        self.mm = value

    def state(self):
        return {"mm": np.array(self.mm)}

    def load(self, s):
        self.mm = float(s["mm"])


class Year(Process):
    """Sets out each year from the wood standing as it begins; and strikes in every third."""

    name, leads, reads, writes = "year", True, {"cover": "last"}, ("sun",)

    def start(self, grid, seed):
        self.sun, self.calls = np.zeros(GRID.shape), []
        return self.publish()

    def run(self, t0, t1, fields):
        self.sun = 1.0 + t0 // YEAR + 100 * fields["cover"]
        self.calls.append((t0, t1))

    def publish(self):
        return {"sun": self.sun}


class Lived(Process):
    name, reads, writes, suffers = "lived", {"sun": "last"}, ("cover",), ("blaze",)
    handles = ("clear",)

    def start(self, grid, seed):
        self.x, self.felt, self.struck = np.zeros(GRID.shape), [], []
        return self.publish()

    def run(self, t0, t1, fields):
        self.x = self.x + 1
        self.felt.append(float(fields["sun"][0, 0]))

    def publish(self):
        return {"cover": self.x}

    def effect(self, kind, share, what):
        self.x = self.x * (1 - share)
        return 1.0, {}

    def suffer(self, fields, t):
        self.struck.append(t)
        self.x = self.x * (1 - fields["blaze"])


class Blaze(Process):
    name, reads, writes, events = "blaze", {"sun": "last"}, ("blaze",), ("blaze",)

    def start(self, grid, seed):
        self.on, self.felt = 0.0, []
        return self.publish()

    def run(self, t0, t1, fields):
        self.on = float((t0 // YEAR + 1) % 3 == 0)
        self.felt.append(float(fields["sun"][0, 0]))

    def publish(self):
        return {"blaze": np.full(GRID.shape, self.on)}


def test_one_part_sets_out_the_year_the_others_live():
    """Expect all to feel the same year, made from the wood as the year began; a blaze to strike as its year ends, once; and no order to matter."""
    ends = []
    for order in ((0, 1, 2), (2, 1, 0), (1, 2, 0)):
        parts = [Year(), Lived(), Blaze()]
        w = World(GRID, [parts[i] for i in order])
        w.advance(7 * YEAR)
        year, wood, fire = parts
        assert year.calls == [(t, t + YEAR) for t in range(0, 7 * YEAR, YEAR)]
        assert wood.felt == fire.felt == [1 + y + 100 * c for y, c in enumerate((0, 1, 2, 0, 1, 2, 0))]
        assert wood.struck == [3 * YEAR, 6 * YEAR] and w.board.now("cover")[0, 0] == 1
        ends.append(tuple(wood.felt))
    assert len(set(ends)) == 1


def world(how="mean", exchange=YEAR, order=(0, 1, 2), **kw):
    parts = [Rain(), Seasons(), Wood(how, exchange)]
    return World(GRID, [parts[i] for i in order], **kw)


def clear(t, x=250.0, y=250.0, size=100.0, who="ann"):
    return Command(who, t, "clear", (x, y), size)


def test_each_part_keeps_its_own_clock():
    w = world(exchange=5 * YEAR)
    w.advance(10 * YEAR)
    grass, wood = w.parts[1], w.parts[2]
    assert grass.calls == [(t, t + SEASON) for t in range(0, 10 * YEAR, SEASON)]
    assert [c[:2] for c in wood.calls] == [(t, t + YEAR) for t in range(0, 10 * YEAR, YEAR)]
    w = world(exchange=5 * YEAR)
    w.advance(9 * YEAR)
    assert w.board.date("cover") == 5 * YEAR and w.board.date("grass") == 9 * YEAR


def test_a_yearly_part_reads_a_seasonal_one_as_a_mean_or_as_the_year_began():
    for how, grown in (("mean", 1.0), ("last", 0.0)):
        w = world(how)
        w.advance(3 * YEAR)
        assert w.board.now("cover")[1, 1] == 3 * grown


def test_order_and_exchange_do_not_change_what_a_part_reads():
    ends = []
    for order in ((0, 1, 2), (2, 1, 0), (1, 2, 0)):
        for ex in (YEAR, 5 * YEAR, 10 * YEAR):
            w = world(exchange=ex, order=order)
            w.experiment(Experiment(0, "rain", "mm", 3.0))
            w.advance(5 * YEAR + 7)
            w.experiment(Experiment(0, "rain", "mm", 2.0))
            w.advance(20 * YEAR)
            ends.append(w.board.now("cover")[1, 1])
    assert set(ends) == {6 * 3.0 + 14 * 2.0}  # the change in year 6 is read from year 7


def test_a_command_inside_an_exchange_acts_on_the_last_whole_year():
    w = world(exchange=10 * YEAR)
    w.join("ann")
    w.advance(3 * YEAR + 5)
    r = w.submit(clear(w.t, size=200.0))
    assert r["ok"] and r["did"]["gone"] == pytest.approx(3.0 * r["area_ha"])  # one-hectare cells, three finished years
    w.advance(10 * YEAR)
    assert w.board.now("cover")[2, 2] == 7.0 and w.board.now("cover")[5, 5] == 10.0


def test_a_circle_covers_the_same_ground_at_any_cell_size():
    for n, cell in ((1, 1000.0), (8, 125.0), (50, 20.0)):
        g = Grid(n, n, cell, np.ones((n, n), bool))
        for r in (10.0, 150.0, 400.0):
            assert g.share((510.0, 490.0), r).sum() * g.cell_ha == pytest.approx(np.pi * r * r / 1e4, rel=0.01)
        assert g.share((0.0, 0.0), 150.0).sum() * g.cell_ha == pytest.approx(np.pi * 150**2 / 4e4, rel=0.01)


def test_a_waiting_command_is_judged_when_its_month_comes():
    w = world()
    w.join("ann")
    assert w.submit(clear(40))["waiting"]
    w.advance(100)
    assert [e["at"] for e in w.log if e["type"] == "command"] == [40]


@pytest.mark.parametrize("cmd, why", [
    (clear(0, who="bob"), "no actor"), (clear(0, x=900.0), "off the map"), (clear(0, y=10.0, size=10.0), "no land"),
    (clear(0, size=9e9), "size"), (Command("ann", 0, "burn", (1, 1)), "nothing"), (clear(-1), "passed"),
    (Command("ann", 0, "plant", (250, 250), 10, "oak"), "nothing"),
])
def test_refusals_are_logged_and_change_nothing(cmd, why):
    w = world()
    w.join("ann")
    before = w.digest()
    r = w.submit(cmd)
    assert not r["ok"] and why in r["reason"] and w.log[-1] == r and w.digest() == before


def test_bad_commands_cannot_be_made():
    for bad in (dict(time=1.5), dict(place=(1, float("nan"))), dict(size=None), dict(actor=3), dict(place=5)):
        with pytest.raises(ValueError):
            Command(**dict(actor="a", time=0, kind="clear", place=(1, 1), size=1.0) | bad)


def test_the_same_rules_and_price_for_a_player_and_a_policy():
    w = world()
    w.join("ann", (250, 250))
    w.join("bot", (250, 250), policy="clearer", radius=100.0, closed=0.5)
    w.advance(YEAR)
    bot = next(e for e in w.log if e.get("actor") == "bot" and e["kind"] == "clear")
    mine = w.submit(Command("ann", w.t, "clear", tuple(bot["place"]), bot["size"]))
    assert mine.keys() == bot.keys() and mine["cost"] == bot["cost"] > 0
    w.accounts["ann"].work, w.accounts["ann"].paid_to = 0.0, w.t
    assert "work" in w.submit(clear(w.t))["reason"]


def test_sight_limits_what_is_seen_not_what_is_allowed():
    w = world()
    a = w.join("ann", (150, 150), sight=120.0)
    w.advance(YEAR)
    v = within(120.0)(w, a)
    assert v.seen.sum() == 5 and np.isfinite(v.fields["cover"]).sum() == 5
    assert v.grid.land.sum() == 4  # one of the five seen is sea; land out of sight is not given away
    assert np.isfinite(whole_map(w, a).fields["cover"]).all()
    assert not v.seen[5, 5] and w.submit(clear(w.t, 550.0, 550.0))["ok"]


def test_a_view_cannot_change_the_world():
    w = world()
    a = w.join("ann")
    before = w.digest()
    v = whole_map(w, a)
    v.fields["cover"][:] = 99
    assert w.digest() == before
    with pytest.raises(ValueError):
        w.board.now("cover")[0, 0] = 1


def test_experiments_are_kept_apart_and_refused_in_a_scientific_run():
    e = Experiment(0, "rain", "mm", 2.0)
    w = world()
    assert w.experiment(e)["ok"] and len(w.experiments) == 1 and w.log == []
    assert "between" in w.experiment(Experiment(0, "rain", "mm", 99.0))["reason"]
    s = world(scientific=True)
    before = s.digest()
    assert "scientific" in s.experiment(e)["reason"] and s.digest() == before


def busy(w, stops):
    """A run with a policy, a player and an experimenter, advanced in the given steps."""
    w.join("bot", (150, 250), policy="clearer", sight=250.0, radius=100.0)
    w.join("ann")
    w.submit(clear(77))
    for t in stops:
        w.advance(t)
        if t == 55:
            w.submit(clear(55, 450.0, 450.0))
            w.experiment(Experiment(0, "rain", "mm", 2.0))
            w.submit(clear(55, -1.0))
    return w


def test_replay_from_the_log_alone():
    w = busy(world(exchange=5 * YEAR), [55, 60, 200])
    log, exps = json.loads(json.dumps([w.log, w.experiments]))
    r = world(exchange=5 * YEAR).replay(log, exps, 200)
    assert r.digest() == w.digest() and r.log == w.log and r.experiments == w.experiments
    assert busy(world(exchange=5 * YEAR), [*range(1, 201)]).digest() == w.digest()
    log[-1]["cost"] = -1.0
    with pytest.raises(ValueError, match="parted"):
        world(exchange=5 * YEAR).replay(log, exps, 200)


def test_save_and_load_mid_exchange(tmp_path):
    w = busy(world(exchange=5 * YEAR), [55, 70])
    w.save(tmp_path / "a")
    back = world(exchange=5 * YEAR).restore(tmp_path / "a")
    for x in (w, back):
        x.advance(300)
    assert back.digest() == w.digest() and back.log == w.log


def test_undeclared_or_missing_fields_are_refused():
    with pytest.raises(ValueError, match="nothing writes"):
        World(GRID, [Wood()])
    with pytest.raises(ValueError, match="written by"):
        a, b = Rain(), Rain()
        b.name = "other"
        World(GRID, [a, b])
