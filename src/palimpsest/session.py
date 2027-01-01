"""A run the page can watch: a list of packets, live or recorded. A packet is a JSON head and raw bytes, and
is kept compressed, exactly as it is sent. The same page plays both."""

from __future__ import annotations

import base64
import json
import re
import shutil
import tempfile
import threading
import time
import zlib
from pathlib import Path

import numpy as np

from . import history
from . import starts as grown
from .build import build, load, settle, title
from .commands import (
    RULES,
    WORK_MAX,
    Blow,
    Command,
    Drift,
    Experiment,
    Fence,
    Light,
    Paint,
)
from .compare import canopy, measure
from .parts import YEAR

GROUND, STARTS = "ground.bin", "starts"
WATCHED = 12  # packets
PATIENCE = 1.5  # s; with deer about, a packet ends with the first year past it, for a year of many deer takes seconds. With wolves too, each year is one


def pack(head: dict, arrays: list) -> bytes:
    h = json.dumps(head).encode()
    h += b" " * (-(len(h) + 4) % 4)
    return zlib.compress(len(h).to_bytes(4, "little") + h + b"".join(a.tobytes() for a in arrays), 1)


def _ends(packet: bytes) -> int:
    """The year a packet ends with, from its head alone."""
    z = zlib.decompressobj()
    n = int.from_bytes(z.decompress(packet, 4), "little")
    head = b""
    while len(head) < n:
        head += z.decompress(z.unconsumed_tail, n - len(head))
    return json.loads(head)["times"][-1] // YEAR


def _plain(v):
    """For JSON: numbers short, and None for what is not a number."""
    if isinstance(v, dict):
        return {k: _plain(x) for k, x in v.items()}
    if isinstance(v, list):
        return [_plain(x) for x in v]
    return (float(f"{v:.5g}") if v == v else None) if isinstance(v, float) else v


def _named(name: str):
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,60}", name):
        raise ValueError("a name is small letters, digits and dashes")


class Reel:
    """Packets one after another in a file that goes when its world does, so a long run does not fill the memory."""

    def __init__(self, packets=()):
        self.file, self.spans, self.ends = tempfile.TemporaryFile(prefix="palimpsest-"), [], []
        for p in packets:
            self.append(p)

    def __len__(self):
        return len(self.spans)

    def __getitem__(self, i: int) -> bytes:
        at, n = self.spans[i]
        self.file.seek(at)
        return self.file.read(n)

    def append(self, p: bytes):
        at = self.file.seek(0, 2)
        self.file.write(p)
        self.spans.append((at, len(p)))
        self.ends.append(_ends(p))


class Live:
    kind = "live"
    hurry = False  # someone waits to act: end the packet with the year in hand

    def __init__(self, settings: dict, world=None, packets=()):
        self.settings = settle(settings)
        self.world = world or build(self.settings)
        self.trees = next(p for p in self.world.parts if hasattr(p, "pixels"))
        self.marks = [p for p in self.world.parts if p is not self.trees and hasattr(p, "pixels")]
        for p in (self.trees, *self.marks):
            p.filming = True
        self.deer = next((p for p in self.world.parts if p.name == "deer"), None)
        if self.deer:
            self.deer.filming = True
        self.lock = threading.Lock()
        self.packets, self.used = Reel(packets), time.monotonic()
        self.grown, self.watched = {}, 0  # the ground plants at the last few packets, and the packet up to which someone looks
        self._still("start")

    @classmethod
    def resume(cls, path: Path) -> Live:
        """Carry on from a saved run. The saved one stays as it is."""
        w, old = load(path), Recorded(path)
        return cls({k: v for k, v in w.settings.items() if k != "versions"}, w, (old.packet(i) for i in range(len(old.spans) - 1)))

    def head(self) -> tuple[dict, list]:
        w, g = self.world, self.world.grid
        elev = w.board.now("elevation")
        kinds = {k for p in w.parts for k in p.handles}
        knobs = [k | {"part": p.name, "value": p.values[k["key"]]} for p in w.parts for k in p.knobs]
        return dict(kind=self.kind, preset=self.trees.preset, plants=self.trees.plants, settings={k: v for k, v in w.settings.items() if k != "start"}, ny=g.ny, nx=g.nx, cell_m=g.cell_m, elev_max=float(elev.max()),
                    size=title(self.settings), painted=len(self.start()), notes=[n for p in w.parts for n in p.notes()],
                    can_paint=not w.scientific and any(p.paints for p in w.parts), knobs=[] if w.scientific else knobs, work_max=WORK_MAX, can_drift=not w.scientific and any(p.drifts for p in w.parts), gust_years=self.odds(), drift=self.trees.outside, usual_drift=self.trees.usual, native=self.trees.natives(),
                    tools=[dict(kind=k, min=r.min_size, max=r.max_size, per_ha=r.per_ha) for k, r in RULES.items() if k in kinds],
                    can_light=not w.scientific and any(p.lights for p in w.parts), can_blow=not w.scientific and any(p.blows for p in w.parts), can_deer=self.deer is not None and not w.scientific, **self._look()), [g.land.astype("u1"), elev.clip(0, 65535).astype("<u2")]

    def _look(self) -> dict:
        look = self.trees.look()
        return look | {"layers": look["layers"] + [m for p in self.marks for m in p.look()]}

    def _film(self) -> list:
        """The frames kept since last asked, every part's pictures together."""
        frames, others = self.trees.film(), [p.film() for p in self.marks]
        for t, f in frames:
            for o in others:
                f |= o[t]
        return frames

    def odds(self) -> dict | None:
        """Once in how many years each gust the storm tool offers comes here; None on the island, which is nowhere."""
        g = next((p for p in self.world.parts if hasattr(p, "gust_years")), None)
        return g and {str(v): float(f"{y:.3g}") for v, y in zip(range(20, 81), g.gust_years(range(20, 81)), strict=True)}

    def ground(self) -> bytes:
        """The ground's map layers as they stand now, and the scenery around them."""
        with self.lock:
            g = next(p for p in self.world.parts if hasattr(p, "layers"))
            made = g.layers()
            head, arrays = g.scenery()
            if self.trees.opened:
                head = head | {"opened": self.trees.opened, "void": [[int(x), int(y)] for y, x in np.argwhere(self.trees.void)]}
        return pack(dict(layers=[m for m, _ in made], year=self.world.t // YEAR, **head), [a for _, a in made] + arrays)

    def plants(self, i: int) -> bytes | None:
        """The ground plants by month at the end of packet i, or at the nearest packet still kept. While someone looks, the last few packets are kept."""
        if not self.trees.plants:
            return None
        with self.lock:
            self.watched = len(self.packets) + WATCHED
            if not self.grown:
                self._keep_plants()
            return self.grown[min(self.grown, key=lambda k: abs(k - i))]

    def _keep_plants(self):
        from .models.plants import plant_layers

        i = len(self.packets) - 1
        made = plant_layers(self.trees.plant_table(), self.trees.plant_ground(), self.world.grid.land, "prior")
        self.grown[i] = pack(dict(layers=[m for m, _ in made], year=self.packets.ends[i]), [a for _, a in made])
        for old in sorted(self.grown)[:-WATCHED]:
            del self.grown[old]

    def _packet(self, frames: list, ms: float, why: str = ""):
        w, d = self.world, self.trees.detail()
        layers = list(frames[0][1])
        head = dict(times=[t for t, _ in frames], layers=layers, why=why, fate=d["fate"], mean=d["mean"], stats=d["stats"], ms=round(ms),
                    actors=[dict(name=a.name, place=a.place, work=round(a.balance(w.t)), policy=a.policy, free=a.free) for a in w.accounts.values()])
        if felt := next((p.felt for p in self.marks if hasattr(p, "felt")), None):
            years = [felt.get(t // YEAR - 1) for t, _ in frames] if ms else []
            if years and all(years):
                head["felt"] = {k: [round(float(v[k]), 2) for v in years] for k in years[0]}
        herd = []
        if self.deer:
            told = [self.deer.years.pop(t // YEAR - 1, {}) for t, _ in frames] if ms else []
            if any(y.get("deer") or y.get("died") for y in told):
                head["felt"] = head.get("felt", {}) | {k: [None if (v := y.get(k)) is None else round(float(v), 1) for y in told] for k in ("deer", "born", "died", "fat")}
            seen, ends = self.deer.film() or [(w.t, self.deer.places())], [-1, *(t for t, _ in frames)]
            shots = [[p for t, p in seen if a < t <= b] for a, b in zip(ends, ends[1:], strict=False)]
            herd = [p for s in shots for p in s]
            now, w = self.deer.counts(), self.deer.wolves
            if w:
                now |= {"grounds": [[float(p.x), float(p.y), p.old + p.young, p.pups] for p in w.packs]}
                if "felt" in head and len(frames) == 1 and ms:
                    head["felt"] |= {"wolves": [now["wolves"]], "killed": [now["killed"]]}
            fell = self.deer.felled()
            if w:  # by the picture they come before: the season of the year, and the cell
                now["kills"] = [[[t % YEAR // 3, c] for t, c in fell if a <= t < b] for a, b in zip([-1, *(t for t, _ in frames)], [t for t, _ in frames], strict=False)]
            head |= {"deer": now | {"shots": [[p.shape[1] for p in s] for s in shots]}}
        self.packets.append(pack(head, [f[k] for k in layers for _, f in frames] + [d["total"], d["share"], *herd]))
        if self.trees.plants and len(self.packets) <= self.watched:
            self._keep_plants()

    def _still(self, why: str):
        """One picture of the world as it stands, so a command shows at once."""
        self._film()
        if self.deer:
            self.deer.film()
        now = {}
        for p in (self.trees, *self.marks):
            now |= p.pixels()
        self._packet([(self.world.t, now)], 0, why)

    def ends(self) -> list[int]:
        """The year each packet ends with."""
        return self.packets.ends

    def packet(self, i: int) -> bytes | None:
        """Packet i, running the world on if it does not exist yet."""
        with self.lock:
            self.used = time.monotonic()
            if i > len(self.packets):
                raise ValueError("that is further ahead than the next packet")
            if i == len(self.packets):
                t = time.perf_counter()
                self.hurry = False
                x = self.trees.pace
                self.world.advance((self.world.t // x + 1) * x, lambda: self.hurry or (self.deer and self.deer.herd.n and (time.perf_counter() - t > PATIENCE or (self.deer.wolves and self.deer.wolves.packs))))
                self._packet(self._film(), 1000 * (time.perf_counter() - t))
            return self.packets[i]

    def why(self, who: int, month: int) -> dict:
        """Why a deer went where it did in one month. Without the lock: it reads only what was kept, and a packet may take long."""
        self.used = time.monotonic()
        return _plain(self.deer.why(who, month)) if self.deer else {"none": "not kept"}

    def act(self, what: str, q: dict) -> dict:
        with self.lock:
            self.used = time.monotonic()
            w = self.world
            if what == "join":
                name = next(n for i in range(1, 10**6) if (n := f"player {i}") not in w.accounts)
                w.join(name)
                w.set_free(name, True)
                self._still(what)
                return {"name": name, "packet": len(self.packets) - 1}
            if what == "policy":
                name = next(n for i in range(1, 10**6) if (n := f"clearer {i}") not in w.accounts)
                w.join(name, policy="clearer", sight=1500.0 if w.grid.cell_m < 500 else 3000.0)
                r = {"ok": True, "name": name}
            elif what == "command":
                r = w.submit(Command(q["actor"], w.t, q["kind"], q["place"], q.get("size", 0.0), q.get("what", ""), q.get("path", ())))
            elif what == "free":
                r = w.set_free(q["actor"], bool(q["free"])) | {"ok": True}
            elif what == "experiment":
                herd = self.deer.herd.n if self.deer else 0
                pack = self.deer.wolves.n if self.deer and self.deer.wolves else 0
                r = w.experiment(Experiment(w.t, q["part"], q["knob"], float(q["value"])))
                r = r | {"deer": self.deer.herd.n - herd if self.deer else 0, "wolves": self.deer.wolves.n - pack if self.deer and self.deer.wolves else 0}
                r = r | {"notes": [n for p in w.parts for n in p.notes()]}
            elif what == "paint":
                r = w.paint(Paint.from_dict(q | {"time": w.t}))
                r = {k: r.get(k) for k in ("ok", "did", "reason")} | {"undo": w.can_undo(), "painted": len(self.start())}
            elif what == "light":
                r = w.light(Light.from_dict(q | {"time": w.t}))
            elif what == "blow":
                r = w.blow(Blow.from_dict(q | {"time": w.t}))
            elif what == "fence":
                r = w.fence(Fence.from_dict(q | {"time": w.t}))
            elif what == "without":
                return self.without()
            elif what == "drift":
                r = w.drift(Drift.from_dict(q | {"time": w.t}))
                r = r | {"notes": [n for p in w.parts for n in p.notes()]}
            elif what == "undo":
                r = w.undo()
                r = {"ok": True, "undo": r["left"], "painted": len(self.start())}
            elif what == "inside":
                return self.trees.inside(q.get("cells")) | {"year": w.t // YEAR}
            elif what == "stops":
                return {"cells": base64.b64encode(self.trees.stops(str(q["species"])).tobytes()).decode(), "year": w.t // YEAR}
            elif what == "growth":
                return self.trees.growth()
            else:
                raise KeyError(what)
            if r["ok"]:
                self._still(what)
            return r | {"packet": len(self.packets) - 1, "year": w.t // YEAR}

    def start(self) -> list[dict]:
        """The forest this world began with, and what was painted before time began."""
        return self.settings["start"] + [{k: e[k] for k in ("area", "where", "how")} for e in self.world.experiments if e["type"] == "paint" and e["ok"] and e["at"] == 0]

    def _first_drift(self) -> dict:
        """The seed from outside as it was set before time began."""
        return next((e["how"] for e in reversed(self.world.experiments) if e["type"] == "drift" and e["ok"] and e["at"] == 0), self.settings["drift"])

    def without(self) -> dict:
        """This world beside the same one had no deer ever been let go: its seed, its weather, and all else that was done to it."""
        w = self.world
        if not self.deer:
            raise ValueError("this world has no deer")
        other = build(self.settings | {"start": self.start(), "drift": self._first_drift(), "deer": 0})
        for e in sorted(w.log + w.experiments, key=lambda e: e["seq"]):
            if not e.get("ok", True) or e["type"] == "fence" or e.get("part") == "deer" or (e["at"] == 0 and e["type"] in ("paint", "drift")):
                continue
            other.advance(e["at"])
            other.repeat(e)
        other.advance(w.t)
        fenced = self.deer.fenced
        return {"year": w.t // YEAR, "deer": self.deer.herd.n, "held": self.deer.held or 0, "nx": w.grid.nx, "ny": w.grid.ny, "land_km2": float(w.grid.land.sum() * w.grid.cell_ha / 100),
                "fenced_ha": 0 if fenced is None else float(fenced.sum() * w.grid.cell_ha),
                "rows": [measure(w, None), measure(other, None)] + ([] if fenced is None else [measure(w, fenced), measure(other, fenced)]),
                "maps": [base64.b64encode(canopy(x)).decode() for x in (w, other)]}

    def again(self) -> dict:
        """Settings for this world from year 0: its place, seed and starting forest, and nothing done to it since."""
        with self.lock:
            return self.settings | {"start": self.start(), "drift": self._first_drift()}

    def save_start(self, root: Path, name: str) -> dict:
        """Keep the starting forest: this place, and everything painted on it at year 0."""
        _named(name)
        with self.lock:
            made, path = self.start(), root / STARTS / f"{name}.json"
            if not made:
                raise ValueError("nothing was painted at year 0")
            if path.exists():
                raise ValueError(f"there is already a starting forest called {name}")
            path.parent.mkdir(exist_ok=True)
            path.write_text(json.dumps(self.settings | {"start": made, "drift": self._first_drift()}))
        return {"name": name}

    def save(self, root: Path, name: str) -> dict:
        _named(name)
        if (root / name).exists():
            raise ValueError(f"there is already a run called {name}")
        ground = self.ground()
        with self.lock:
            part = root / f".{name}.part"
            shutil.rmtree(part, ignore_errors=True)
            self.world.save(part)
            (part / GROUND).write_bytes(ground)
            head, arrays = self.head()
            with open(part / "frames.bin", "wb") as f:
                for b in (pack(head | {"kind": "recorded", "tools": [], "knobs": [], "can_paint": False, "can_drift": False, "can_blow": False, "can_deer": False, "packets": len(self.packets)}, arrays), *self.packets):
                    f.write(len(b).to_bytes(4, "little") + b)
            part.rename(root / name)
        return {"name": name}


class Recorded:
    kind = "recorded"

    def __init__(self, path: Path):
        self.used, self.path, self.spans = time.monotonic(), path / "frames.bin", []
        size = self.path.stat().st_size
        with open(self.path, "rb") as f:
            while f.tell() < size:
                n = int.from_bytes(f.read(4), "little")
                if f.tell() + n > size:
                    raise ValueError(f"{self.path} is cut short")
                self.spans.append((f.tell(), n))
                f.seek(n, 1)

    def _read(self, i: int) -> bytes:
        with open(self.path, "rb") as f:
            f.seek(self.spans[i][0])
            return f.read(self.spans[i][1])

    def ends(self) -> list[int]:
        return [_ends(self._read(i)) for i in range(1, len(self.spans))]

    def head_bytes(self) -> bytes:
        return self._read(0)

    def ground(self) -> bytes | None:
        """The ground at the end of the run, or None for a run saved before layers were kept."""
        p = self.path.with_name(GROUND)
        return p.read_bytes() if p.exists() else None

    def packet(self, i: int) -> bytes | None:
        self.used = time.monotonic()
        return self._read(i + 1) if 0 <= i < len(self.spans) - 1 else None

    def act(self, what, q):
        raise ValueError("a recorded run cannot be changed")

    save = save_start = act

    def why(self, who, month):
        return {"none": "recorded"}

    def again(self):
        raise ValueError("a recorded run cannot be started again")


def runs(root: Path) -> list[dict]:
    out = []
    for p in sorted(root.glob("[a-z0-9]*/frames.bin")):
        m = json.loads((p.parent / "run.json").read_text())
        out.append(dict(name=p.parent.name, years=m["t"] // YEAR, world=m["settings"]["world"], square=m["settings"].get("square", ""), place=m["settings"].get("name", ""), model=m["settings"]["model"], precision=m["settings"].get("precision", "float64"),
                        weald=m["settings"]["versions"]["weald"][:7]))
    return out


def starts(root: Path) -> list[dict]:
    out = []
    for p in sorted((root / STARTS).glob("*.json")):
        s = json.loads(p.read_text())
        out.append(dict(name=p.stem, title=title(s), strokes=len(s["start"])))
    return out


def woods() -> list[dict]:
    """The grown starts, one row a place and cell size, with the names of its copies."""
    out = {}
    for p in sorted((history.ROOT / grown.FOLDER).glob("*.npz")):
        if p.name.endswith(".part.npz"):
            continue
        h = grown.head(p.stem)
        r = h["rules"]
        row = out.setdefault((*r["box"], r["world"], r["square"], r["size"], h["years"]), dict(place=p.stem.split("-")[0].capitalize(), size=r["size"], years=h["years"], names=[]))
        row["names"].append(p.stem)
    return list(out.values())


def start_settings(root: Path, name: str) -> dict:
    if name not in [s["name"] for s in starts(root)]:
        raise ValueError("no such starting forest")
    return json.loads((root / STARTS / f"{name}.json").read_text())
