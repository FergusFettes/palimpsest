"""A run the page can watch: a list of packets, live or recorded. A packet is a JSON head and raw bytes, and
is kept compressed, exactly as it is sent. The same page plays both."""

from __future__ import annotations

import json
import re
import shutil
import threading
import time
import zlib
from pathlib import Path

from .build import SIZES, build, settle
from .commands import RULES, WORK_MAX, Command, Experiment
from .parts import YEAR


GROUND = "ground.bin"


def pack(head: dict, arrays: list) -> bytes:
    h = json.dumps(head).encode()
    h += b" " * (-(len(h) + 4) % 4)
    return zlib.compress(len(h).to_bytes(4, "little") + h + b"".join(a.tobytes() for a in arrays), 1)


class Live:
    kind = "live"

    def __init__(self, settings: dict):
        self.settings = settle(settings)
        self.world = build(self.settings)
        self.trees = next(p for p in self.world.parts if hasattr(p, "pixels"))
        self.trees.filming = True
        self.lock = threading.Lock()
        self.packets, self.used = [], time.monotonic()
        self._still("start")

    def head(self) -> tuple[dict, list]:
        w, g = self.world, self.world.grid
        elev = w.board.now("elevation")
        kinds = {k for p in w.parts for k in p.handles}
        knobs = [k | {"part": p.name, "value": p.values[k["key"]]} for p in w.parts for k in p.knobs]
        return dict(kind=self.kind, settings=w.settings, ny=g.ny, nx=g.nx, cell_m=g.cell_m, elev_max=float(elev.max()),
                    size=f'{self.settings["square"]} {SIZES[self.settings["world"]][self.settings["size"]]}'.strip(), notes=[n for p in w.parts for n in p.notes()],
                    knobs=[] if w.scientific else knobs, work_max=WORK_MAX,
                    tools=[dict(kind=k, min=r.min_size, max=r.max_size, per_ha=r.per_ha) for k, r in RULES.items() if k in kinds],
                    **self.trees.look()), [g.land.astype("u1"), elev.clip(0, 65535).astype("<u2")]

    def ground(self) -> bytes:
        """The ground's map layers as they stand now, and the scenery around them."""
        with self.lock:
            g = next(p for p in self.world.parts if hasattr(p, "layers"))
            made = g.layers()
            head, arrays = g.scenery()
        return pack(dict(layers=[m for m, _ in made], year=self.world.t // YEAR, **head), [a for _, a in made] + arrays)

    def _packet(self, frames: list, ms: float, why: str = ""):
        w, d = self.world, self.trees.detail()
        layers = list(frames[0][1])
        head = dict(times=[t for t, _ in frames], layers=layers, why=why, mean=d["mean"], stats=d["stats"], ms=round(ms),
                    actors=[dict(name=a.name, place=a.place, work=round(a.balance(w.t)), policy=a.policy) for a in w.accounts.values()])
        self.packets.append(pack(head, [f[k] for k in layers for _, f in frames] + [d["total"], d["share"]]))

    def _still(self, why: str):
        """One picture of the world as it stands, so a command shows at once."""
        self.trees.film()
        self._packet([(self.world.t, self.trees.pixels())], 0, why)

    def packet(self, i: int) -> bytes | None:
        """Packet i, running the world on if it does not exist yet."""
        with self.lock:
            self.used = time.monotonic()
            if i > len(self.packets):
                raise ValueError("that is further ahead than the next packet")
            if i == len(self.packets):
                t = time.perf_counter()
                self.world.advance(self.world.t + self.trees.exchange)
                self._packet(self.trees.film(), 1000 * (time.perf_counter() - t))
            return self.packets[i]

    def act(self, what: str, q: dict) -> dict:
        with self.lock:
            self.used = time.monotonic()
            w = self.world
            if what == "join":
                name = next(n for i in range(1, 10**6) if (n := f"player {i}") not in w.accounts)
                w.join(name)
                self._still(what)
                return {"name": name, "packet": len(self.packets) - 1}
            if what == "policy":
                name = next(n for i in range(1, 10**6) if (n := f"clearer {i}") not in w.accounts)
                w.join(name, policy="clearer", sight=1500.0 if w.grid.cell_m < 500 else 3000.0)
                r = {"ok": True, "name": name}
            elif what == "command":
                r = w.submit(Command(q["actor"], w.t, q["kind"], q["place"], q.get("size", 0.0), q.get("what", "")))
            elif what == "experiment":
                r = w.experiment(Experiment(w.t, q["part"], q["knob"], float(q["value"])))
                r = r | {"notes": [n for p in w.parts for n in p.notes()]}
            else:
                raise KeyError(what)
            if r["ok"]:
                self._still(what)
            return r | {"packet": len(self.packets) - 1, "year": w.t // YEAR}

    def save(self, root: Path, name: str) -> dict:
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,60}", name):
            raise ValueError("a run's name is small letters, digits and dashes")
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
                for b in (pack(head | {"kind": "recorded", "tools": [], "knobs": [], "packets": len(self.packets)}, arrays), *self.packets):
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

    save = act


def runs(root: Path) -> list[dict]:
    out = []
    for p in sorted(root.glob("[a-z0-9]*/frames.bin")):
        m = json.loads((p.parent / "run.json").read_text())
        out.append(dict(name=p.parent.name, years=m["t"] // YEAR, world=m["settings"]["world"], square=m["settings"].get("square", ""), model=m["settings"]["model"], precision=m["settings"].get("precision", "float64"),
                        weald=m["settings"]["versions"]["weald"][:7]))
    return out
