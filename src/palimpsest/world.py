"""The loop. It keeps the time, passes fields, takes commands and writes the log. It knows no biology.

At each moment, in this order:
  1. every process whose exchange is due covers its steps up to now, reading only what was published before
     now; then all of them publish, and what struck (a fire) strikes those who suffer it. The order they are listed in
     cannot change the result. A process that leads (the year's weather and water) runs before the rest, from the
     fields as its step begins, and dates its own to then.
  2. actors whose turn it is get a view and return commands.
  3. commands sent for this moment are carried out.

A command acts at once. Before it does, every process covers the whole steps already behind it, so trees
felled in June are the trees of the last completed year, and the year in progress runs without them.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict
from pathlib import Path

import numpy as np

from .actors import POLICIES, view_of
from .commands import (
    Account,
    Blow,
    Command,
    Drift,
    Experiment,
    Fence,
    Light,
    Paint,
    Refused,
    judge,
)
from .parts import YEAR, Board, Fields, Grid, Process, painted

FORMAT = 3  # of a saved run. 1 kept the water inside the trees; under 2, both until 24 December 2026, the light trees were what is now called shared


class World:
    def __init__(self, grid: Grid, parts: list[Process], seed: int = 0, scientific: bool = False,
                 settings: dict | None = None):
        self.grid, self.parts, self.seed, self.scientific = grid, list(parts), seed, scientific
        self.settings = settings or {}
        self.t, self.seq = 0, 0
        self.board = Board()
        self.accounts: dict[str, Account] = {}
        self.policies: dict[str, object] = {}
        self.waiting: list[Command] = []
        self.log: list[dict] = []
        self.experiments: list[dict] = []
        self._undo: list[tuple] = []
        self._check()
        self.covered = {p.name: 0 for p in self.parts}
        for p in self.parts:
            self._post(p, p.start(grid, seed))
        for p in self.parts:
            p.begin({k: self.board.now(k) for k in p.reads})

    def _check(self):
        names = [p.name for p in self.parts]
        if len(set(names)) < len(names):
            raise ValueError(f"two parts share a name: {names}")
        owner: dict[str, str] = {}
        for p in self.parts:
            if p.step < 1 or p.exchange < p.step or p.exchange % p.step:
                raise ValueError(f"{p.name}: exchange must be a multiple of step")
            for k in p.writes:
                if k in owner:
                    raise ValueError(f"field {k!r} is written by {owner[k]} and {p.name}")
                owner[k] = p.name
        for p in self.parts:
            if lost := set(p.reads) - set(owner):
                raise ValueError(f"{p.name} reads {sorted(lost)}, which nothing writes")
            if bad := set(p.reads.values()) - {"last", "mean"}:
                raise ValueError(f"{p.name}: unknown way to read {sorted(bad)}")

    def _post(self, p: Process, fields: Fields, t: int | None = None):
        if set(fields) != set(p.writes):
            raise ValueError(f"{p.name} published {sorted(fields)}, declared {sorted(p.writes)}")
        self.board.post(self.t if t is None else t, fields, p.events)

    # ---- time ------------------------------------------------------------------------------------

    def _cover(self, targets: dict[str, int]):
        ran, far = [], max((targets.get(p.name, 0) for p in self.parts if not p.leads), default=0)
        for p in self.parts:
            while p.leads and (t0 := self.covered[p.name]) < far:
                for a, b, fields in self.board.segments(p.reads, t0, t0 + p.step, p.step):
                    p.run(a, b, fields)
                self.covered[p.name] = t0 + p.step
                self._post(p, p.publish(), t0)
        for p in self.parts:
            if p.leads:
                continue
            t0, t1 = self.covered[p.name], targets.get(p.name, 0)
            if t1 > t0:
                for a, b, fields in self.board.segments(p.reads, t0, t1, p.step):
                    p.run(a, b, fields)
                self.covered[p.name] = t1
                ran.append(p)
        for p in ran:
            self._post(p, p.publish())
        self._strike({k for p in ran for k in p.events})
        needed: dict[str, int] = {}
        for p in self.parts:
            for k in p.reads:
                needed[k] = min(needed.get(k, self.covered[p.name]), self.covered[p.name])
        self.board.trim(needed)

    def _strike(self, events: set[str]):
        for p in self.parts:
            if any(k in events and self.board.date(k) == self.t and self.board.now(k).any() for k in p.suffers):
                p.suffer({k: self.board.now(k) for k in p.suffers}, self.t)
                self._post(p, p.publish())

    def _catch_up(self):
        self._cover({p.name: self.t - self.t % p.step for p in self.parts})
        self._show()

    def _show(self):
        for p in self.parts:
            p.see({k: self.board.now(k) for k in p.reads})

    def _next(self) -> int:
        times = [self.t - self.t % p.exchange + p.exchange for p in self.parts]
        times += [self.t - self.t % a.every + a.every for a in self.policies.values()]
        times += [c.time for c in self.waiting]
        return min(times, default=self.t + 1)

    def advance(self, until: int, stop=None) -> None:
        """stop: asked at the end of each year; when it says so the world stands still there, every part up to date."""
        if until < self.t:
            raise ValueError(f"the world is already at month {self.t}")
        while (t := self._next()) <= until:
            self.t = t
            self._cover({p.name: t for p in self.parts if t % p.exchange == 0})
            for name, a in self.policies.items():
                if t % a.every == 0:
                    for c in a.act(view_of(self, self.accounts[name])):
                        if c.actor != name:
                            raise ValueError(f"{name} sent a command as {c.actor}")
                        self._carry_out(c)
            due = [c for c in self.waiting if c.time == t]
            self.waiting = [c for c in self.waiting if c.time > t]
            for c in due:
                self._carry_out(c)
            if stop and t < until and t % YEAR == 0 and stop():
                return self._catch_up()
        self.t = until

    # ---- actors, commands, experiments -----------------------------------------------------------

    def _record(self, book: list, entry: dict) -> dict:
        entry = {"seq": self.seq, "at": self.t} | entry
        self.seq += 1
        book.append(entry)
        return entry

    def join(self, name: str, place=None, policy: str | None = None, sight: float | None = None, **settings) -> Account:
        """Add an actor. Without a policy it is a player: it acts only through `submit`."""
        if not name or name in self.accounts:
            raise ValueError(f"the name {name!r} is empty or taken")
        if place is None:
            place = (self.grid.nx * self.grid.cell_m / 2, self.grid.ny * self.grid.cell_m / 2)
        acc = Account(name, (float(place[0]), float(place[1])), paid_to=self.t, policy=policy, settings=settings, sight=sight)
        if policy is not None:
            self.policies[name] = POLICIES[policy](**settings)
        self.accounts[name] = acc
        self._record(self.log, {"type": "join", "name": name, "place": list(acc.place), "policy": policy, "sight": sight, "settings": settings})
        return acc

    def set_free(self, name: str, free: bool) -> dict:
        """Lift or bring back the limit on an actor's work."""
        acc = self.accounts[name]
        if not free:
            acc.paid_to = self.t if acc.free else acc.paid_to
        elif not acc.free:
            acc.work, acc.paid_to = acc.balance(self.t), self.t
        acc.free = bool(free)
        return self._record(self.log, {"type": "free", "name": name, "free": acc.free})

    def submit(self, cmd: Command) -> dict:
        """Send a command. One for a later month waits, and is judged when that month comes."""
        if cmd.time > self.t:
            self.waiting.append(cmd)
            return {"type": "command", "waiting": True} | cmd.as_dict()
        return self._carry_out(cmd)

    def _carry_out(self, cmd: Command) -> dict:
        acc = self.accounts.get(cmd.actor)
        out = {"type": "command"} | cmd.as_dict()
        try:
            share, ha, cost = judge(cmd, acc, self.grid, self.t, {k for p in self.parts for k in p.handles})
            did, done = {}, []
            if cmd.kind != "move":
                self._catch_up()
                for p in self.parts:
                    if cmd.kind in p.handles:
                        part, what = p.effect(cmd.kind, share, cmd.what)
                        did |= what
                        done.append(part)
                        self._post(p, p.publish())
                cost *= max(done)
        except Refused as e:
            return self._record(self.log, out | {"ok": False, "reason": str(e)})
        acc.pay(self.t, cost)
        if cmd.kind == "move":
            acc.place = cmd.place
        return self._record(self.log, out | {"ok": True, "area_ha": ha, "cost": cost, "did": did})

    def experiment(self, e: Experiment) -> dict:
        """Change a knob now. Processes read it from their next whole step."""
        out = {"type": "experiment"} | e.as_dict() | {"time": self.t}
        part = next((p for p in self.parts if p.name == e.part), None)
        knob = next((k for k in part.knobs if k["key"] == e.knob), None) if part else None
        reason = ("this run is marked scientific" if self.scientific else
                  f"no knob {e.part}.{e.knob}" if knob is None else
                  f"{e.knob} must be between {knob['min']} and {knob['max']}" if not knob["min"] <= e.value <= knob["max"] else
                  part.shut.get(e.knob) if e.value else None)
        if reason:
            return self._record(self.experiments, out | {"ok": False, "reason": reason})
        self._catch_up()
        part.turn(e.knob, float(e.value))
        self._post(part, part.publish())
        return self._record(self.experiments, out | {"ok": True})

    def light(self, f: Light) -> dict:
        """Start a fire by hand, now. It runs to its end at once."""
        out = {"type": "light"} | f.as_dict() | {"time": self.t}
        part = next((p for p in self.parts if p.lights), None)
        x, y = f.place
        inside = 0 <= x < self.grid.nx * self.grid.cell_m and 0 <= y < self.grid.ny * self.grid.cell_m
        try:
            if self.scientific:
                raise Refused("this run is marked scientific")
            if part is None:
                raise Refused("this world has no fire")
            if not inside or not self.grid.land[int(y // self.grid.cell_m), int(x // self.grid.cell_m)]:
                raise Refused("there is no land there")
            self._catch_up()
            event, did = part.light(f.place, f.how)
        except Refused as e:
            return self._record(self.experiments, out | {"ok": False, "reason": str(e)})
        for p in self.parts:
            if p.burns:
                did |= p.burn(event)
            if p.burns or p is part:
                self._post(p, p.publish())
        return self._record(self.experiments, out | {"ok": True, "did": did})

    def blow(self, b: Blow) -> dict:
        """Send one storm over the whole map, now."""
        out = {"type": "blow"} | b.as_dict() | {"time": self.t}
        part = next((p for p in self.parts if p.blows), None)
        try:
            if self.scientific:
                raise Refused("this run is marked scientific")
            if part is None:
                raise Refused("this world has no storms")
            self._catch_up()
            did = part.blow(b.how)
        except Refused as e:
            return self._record(self.experiments, out | {"ok": False, "reason": str(e)})
        self._post(part, part.publish())
        return self._record(self.experiments, out | {"ok": True, "did": did})

    def fence(self, f: Fence) -> dict:
        """Put a deer fence round an area, or take fences down inside it, now. A cell is fenced if half of it is inside."""
        out = {"type": "fence"} | f.as_dict() | {"time": self.t}
        part = next((p for p in self.parts if p.fences), None)
        try:
            if self.scientific:
                raise Refused("this run is marked scientific")
            if part is None:
                raise Refused("there are no deer here to fence out")
            cells = (painted(self.grid, f.area) >= 0.5) & self.grid.land
            if not cells.any():
                raise Refused("that is less than half a cell of land; draw a larger outline or use smaller cells")
            self._catch_up()
            did = part.fence(cells, f.up)
        except Refused as e:
            return self._record(self.experiments, out | {"ok": False, "reason": str(e)})
        self._post(part, part.publish())
        return self._record(self.experiments, out | {"ok": True, "did": did})

    def drift(self, d: Drift) -> dict:
        """Change the seed that comes from outside the map. It counts from the next whole step."""
        out = {"type": "drift"} | d.as_dict() | {"time": self.t}
        part = next((p for p in self.parts if p.drifts), None)
        try:
            if self.scientific:
                raise Refused("this run is marked scientific")
            if part is None:
                raise Refused("nothing here takes seed")
            self._catch_up()
            part.drift(d.how)
        except Refused as e:
            return self._record(self.experiments, out | {"ok": False, "reason": str(e)})
        return self._record(self.experiments, out | {"ok": True})

    def show(self, part):
        """Post a part's fields anew, after it was given another beginning."""
        self._post(part, part.publish())

    MOST_UNDO = 10

    def paint(self, p: Paint, record: bool = True) -> dict:
        """Set down or take away trees by hand, now. Not a command: it is free and belongs to nobody.
        `record` is False only for a starting forest, which the settings already hold."""
        out = {"type": "paint"} | p.as_dict() | {"time": self.t}
        try:
            if self.scientific and record:
                raise Refused("this run is marked scientific")
            parts = [q for q in self.parts if q.paints]
            if not parts:
                raise Refused("nothing here can be painted")
            share = painted(self.grid, p.area) * self.grid.land
            for q in self.parts:
                if (mask := q.within(p.where)) is not None:
                    share = share * mask
            if not share.any():
                raise Refused("no ground fits that area and those limits")
            covered = dict(self.covered)
            self._catch_up()
            before = [(q, _squeeze(q.state())) for q in parts] if record and covered == self.covered else None
            did = {}
            for q in parts:
                did |= q.paint(share, p.where, p.how)
                self._post(q, q.publish())
        except Refused as e:
            return self._record(self.experiments, out | {"ok": False, "reason": str(e)}) if record else _fail(e)
        if not record:
            return out | {"ok": True}
        e = self._record(self.experiments, out | {"ok": True, "did": did})
        self._undo = [*(u for u in self._undo if u[0] == self.t), (self.t, e["seq"], before)][-self.MOST_UNDO:] if before else []
        return e

    def can_undo(self) -> int:
        """How many of the last things done were paintings that can still be taken back."""
        n = 0
        for t, seq, _ in reversed(self._undo):
            if t != self.t or seq != self.seq - 1 - n:
                break
            n += 1
        return n

    def undo(self) -> dict:
        """Take back the last painting, if nothing has happened since. It leaves no trace in the log."""
        if not self.can_undo():
            raise ValueError("there is nothing to undo: time has passed or something else was done since")
        _, seq, before = self._undo.pop()
        for q, state in before:
            q.load(_unsqueeze(state))
            self._post(q, q.publish())
        self.experiments.pop()
        self.seq = seq
        return {"ok": True, "left": self.can_undo()}

    # ---- keeping ---------------------------------------------------------------------------------

    def digest(self) -> str:
        """One hash over everything that decides the future."""
        h = hashlib.sha256()
        h.update(json.dumps([self.t, self.covered, [{k: v for k, v in asdict(a).items() if k != "free" or v} for a in self.accounts.values()],
                             [c.as_dict() for c in self.waiting]], sort_keys=True).encode())
        for p in self.parts:
            for k, v in sorted(p.state().items()):
                _feed(h, f"{p.name}/{k}", v)
        for k, past in sorted(self.board.past.items()):
            for t, v in past:
                _feed(h, f"{k}@{t}", v)
        return h.hexdigest()

    def save(self, path) -> Path:
        path = Path(path)
        path.mkdir(parents=True, exist_ok=True)
        meta = {"format": FORMAT, "settings": self.settings, "t": self.t, "seq": self.seq, "covered": self.covered, "digest": self.digest(),
                "accounts": [asdict(a) for a in self.accounts.values()], "waiting": [c.as_dict() for c in self.waiting],
                "board": {k: [t for t, _ in past] for k, past in self.board.past.items()}}
        (path / "run.json").write_text(json.dumps(meta, indent=1))
        for name, book in (("log", self.log), ("experiments", self.experiments)):
            (path / f"{name}.jsonl").write_text("".join(json.dumps(e) + "\n" for e in book))
        arrays = {f"board/{i}/{k}": v for k, past in self.board.past.items() for i, (_, v) in enumerate(past)}
        arrays |= {f"part/{p.name}/{k}": np.asarray(v) for p in self.parts for k, v in p.state().items()}
        np.savez_compressed(path / "state.npz", **arrays)
        return path

    def restore(self, path) -> World:
        """Put a freshly built world, with the same settings, into a saved state."""
        path = Path(path)
        meta, books = read_run(path)
        if meta.get("format", 1) not in (2, FORMAT):
            raise ValueError("this run was saved before weather and water were a part of their own, and cannot go on; it can still be watched")
        with np.load(path / "state.npz") as z:
            saved = {k: z[k] for k in z.files}
        states: dict[str, Fields] = {name: {} for name in meta["covered"]}
        for k, v in saved.items():
            if k.startswith("part/"):
                name, key = k[5:].split("/", 1)
                states[name][key] = v
        past = {k: [(t, saved[f"board/{i}/{k}"]) for i, t in enumerate(times)] for k, times in meta["board"].items()}
        for p in self.parts:
            p.load(states[p.name])
        self.board = Board()
        for k, kept in past.items():
            for t, v in kept:
                self.board.post(t, {k: v})
        self.t, self.seq, self.covered = meta["t"], meta["seq"], meta["covered"]
        self.log, self.experiments = books
        for a in meta["accounts"]:
            acc = Account(**a | {"place": tuple(a["place"])})
            self.accounts[acc.name] = acc
            if acc.policy:
                self.policies[acc.name] = POLICIES[acc.policy](**acc.settings)
        self.waiting = [Command(**c) for c in meta["waiting"]]
        if self.digest() != meta["digest"]:
            raise ValueError(f"{path} did not load to the state it was saved from")
        for p in self.parts:  # what a part has come to publish since this was saved
            if new := {k: v for k, v in p.publish().items() if k not in past}:
                self.board.post(self.covered[p.name], new, p.events)
        self._show()
        return self

    def repeat(self, e: dict) -> dict:
        """Do again what one entry of a log says was done, now."""
        if e["type"] == "join":
            self.join(e["name"], e["place"], None, e["sight"], **e["settings"])
            self.accounts[e["name"]].policy = e["policy"]
            self.log[-1]["policy"] = e["policy"]
            return e
        if e["type"] == "free":
            return self.set_free(e["name"], e["free"])
        if e["type"] == "paint":
            return self.paint(Paint.from_dict(e))
        if e["type"] == "light":
            return self.light(Light.from_dict(e))
        if e["type"] == "blow":
            return self.blow(Blow.from_dict(e))
        if e["type"] == "fence":
            return self.fence(Fence.from_dict(e))
        if e["type"] == "drift":
            return self.drift(Drift.from_dict(e))
        if e["type"] == "experiment":
            return self.experiment(Experiment(e["time"], e["part"], e["knob"], e["value"]))
        return self._carry_out(Command(*(e[k] for k in ("actor", "time", "kind", "place", "size", "what")), e.get("path", ())))

    def replay(self, log: list[dict], experiments: list[dict], until: int) -> World:
        """Run a fresh world through a recorded log. Actors with a policy do not think again: what they
        sent is in the log. Any answer that differs from the recorded one is an error."""
        for e in sorted(log + experiments, key=lambda e: e["seq"]):
            self.advance(e["at"])
            new = self.repeat(e)
            if new != e:
                raise ValueError(f"replay parted from the record at entry {e['seq']}: {new} against {e}")
        self.advance(until)
        return self


def _fail(e):
    raise ValueError(f"the starting forest does not fit this world: {e}") from e


def _squeeze(state: Fields) -> dict:
    """A copy that is small when most numbers are 0, as stems by height class are."""
    out = {}
    for k, v in state.items():
        v = np.asarray(v)
        at = np.flatnonzero(v) if v.size > 1000 else None
        out[k] = (v.dtype, v.shape, at, v.ravel()[at]) if at is not None and at.size < v.size / 3 else v.copy()
    return out


def _unsqueeze(small: dict) -> Fields:
    out = {}
    for k, v in small.items():
        if isinstance(v, tuple):
            full = np.zeros(int(np.prod(v[1])), v[0])
            full[v[2]] = v[3]
            v = full.reshape(v[1])
        out[k] = v
    return out


def _feed(h, name, v):
    v = np.asarray(v)
    h.update(f"{name}{v.dtype}{v.shape}".encode())
    h.update(np.ascontiguousarray(v).tobytes())


def read_run(path) -> tuple[dict, tuple[list, list]]:
    path = Path(path)
    books = tuple([json.loads(x) for x in (path / f"{n}.jsonl").read_text().splitlines()] for n in ("log", "experiments"))
    return json.loads((path / "run.json").read_text()), books
