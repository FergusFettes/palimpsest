"""The local server. Each world has its own id; a tab makes one, or joins one by its link."""

from __future__ import annotations

import json
import secrets
import subprocess
import sys
import threading
import traceback
from functools import lru_cache
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib import resources
from pathlib import Path

import numpy as np

from . import history
from . import starts as grown
from .history import FOLDER, History, histories
from .session import Live, Recorded, runs, start_settings, starts, woods

MAX_WORLDS = 8
TYPES = {"bin": "application/octet-stream", "json": "application/json", "html": "text/html; charset=utf-8", "css": "text/css; charset=utf-8", "js": "text/javascript; charset=utf-8", "txt": "text/plain; charset=utf-8"}


WIDEST = "landsim-forest"  # the run whose land takes in Ireland, Doggerland and the near continent


def small(head: dict) -> bool:
    """A run of one piece of ground, narrower and shorter than 300 km: its means are its own, not the country's."""
    return max(head["nx"], head["ny"]) * head["cell_m"] < 300e3


def laid(root: Path) -> list[dict]:
    """The kept histories, with the ground, squares and dates of each. A file is opened again only once it has changed."""
    out = []
    for x in histories(root):
        p = root / FOLDER / f"{x['name']}.npz"
        out.append(x | _reach(p, p.stat().st_mtime_ns))
    return out


@lru_cache(256)
def _reach(path: Path, _: int) -> dict:
    h = History(path)
    k = h.head
    return dict(box=[k["west"], k["north"] - k["ny"] * k["cell_m"], k["west"] + k["nx"] * k["cell_m"], k["north"]], cell_m=k["cell_m"], begins=int(h.years[0]), ends=int(h.years[-1]))


class Hub:
    def __init__(self, root: Path):
        self.root, self.open, self.lock, self.britain, self.kept = root, {}, threading.Lock(), None, {}
        self.once = threading.Lock()
        self.gathering = threading.Lock()
        self.aging = threading.Lock()
        self.older = None
        root.mkdir(parents=True, exist_ok=True)
        history.ROOT = root

    def warm(self) -> None:
        """Do what is slow only the first time before somebody waits for it: read today's ground and the names, and make one opened place, which is thrown away."""
        try:
            from .models.places import find
            from .nation import britain

            with self.once:
                britain()
            find("Rannoch")
            name = "weald-on-wold"
            if name in [x["name"] for x in histories(self.root)]:
                Live(dict(world="place", box=[350000, 320000, 360000, 330000], size=250, name="SJ52", precision="float32", deer=-1, seed=1, opened=dict(history=name, bp=6600)))
        except Exception as e:  # a machine without the stores still serves its worlds
            print(f"not warmed: {type(e).__name__}: {e}", flush=True)

    def add(self, s) -> str:
        with self.lock:
            while len(self.open) >= MAX_WORLDS:
                del self.open[min(self.open, key=lambda k: self.open[k].used)]
            key = secrets.token_hex(4)
            self.open[key] = s
            return key

    def history(self, name) -> dict:
        """A finished run and what was worked out from it, kept until its file changes."""
        path = self.root / FOLDER / f"{name}.npz"
        when = path.stat().st_mtime_ns
        if self.kept.get(name, {}).get("when") != when:
            self.kept[name] = {"when": when, "run": History(path), "means": {}}
        return self.kept[name]

    def means(self, name, keys: list[str]) -> dict:
        k = self.history(name)
        if "where" not in k:
            k["where"] = None if small(k["run"].head) else self.great_britain(k["run"])
        if new := [x for x in keys if x not in k["means"]]:
            k["means"] |= k["run"].means(new, k["where"])
        return {"over": "all of this map" if small(k["run"].head) else "the land" if k["where"] is None else "Great Britain", "means": {x: k["means"][x] for x in keys}}

    def great_britain(self, h: History):
        """The cells of a run that are Great Britain today, so runs of unlike extent have like means. None where there are none."""
        from .models.ground import overview

        try:
            g, (_, land) = overview()
        except (OSError, ImportError):
            return None
        a, y, x = h.head, h.cell // h.head["nx"], h.cell % h.head["nx"]
        c = ((a["west"] + (x + 0.5) * a["cell_m"] - g["x0"]) // 1000).astype(int)
        r = ((g["y1"] - a["north"] + (y + 0.5) * a["cell_m"]) // 1000).astype(int)
        ok = (c >= 0) & (r >= 0) & (c < g["nx"]) & (r < g["ny"])
        ok[ok] = land[r[ok], c[ok]] > 12
        return ok if ok.any() else None

    def old_land(self) -> bytes:
        """What was dry at each date all round Britain, from the one run that covers it, to lay faintly under runs that hold only Britain. A bit a date for each cell."""
        from .session import pack

        if not any(x["name"] == WIDEST for x in histories(self.root)):
            return b"null"
        with self.aging:
            if self.older is None:
                h = self.history(WIDEST)["run"]
                head = {k: v for k, v in h.about().items() if k in ("nx", "ny", "west", "north", "cell_m", "years_bp", "cells")}
                self.older = pack(head, [h.cell, h.elevation, np.packbits(h.layer("land").T > 0, axis=1)])
        return self.older

    def said(self, again: bool) -> bytes:
        """What Fergus wrote to the sessions that build this, kept out of the repository. again: gather it afresh first."""
        folder = self.root / "said"
        if again and (folder / "collect.py").exists():
            with self.gathering:
                subprocess.run([sys.executable, "-I", str(folder / "collect.py")], check=True, capture_output=True, timeout=120, close_fds=False)  # spawned, not forked: macOS crashes a fork of a process that holds the model
        if not (folder / "said.json").exists():
            raise ValueError("nothing is kept here")
        return (folder / "said.json").read_bytes()

    def handle(self, path: str, q: dict) -> tuple[bytes, str]:
        def js(x):
            return json.dumps(x).encode(), "json"

        if path == "/menu":
            from .models.cuts import found, weathered

            with self.lock:
                live = [dict(id=k, years=s.world.t // 12, players=len(s.world.accounts), **{a: v for a, v in s.settings.items() if a != "start"}) for k, s in self.open.items() if s.kind == "live"]
            return js({"worlds": live, "runs": runs(self.root), "starts": starts(self.root), "woods": woods(), "histories": laid(self.root), "maps": found("os_terrain50") is not None, "records": weathered(), "said": (self.root / "said" / "said.json").exists(), "isles": any((self.root / "islands" / "raw").glob("*.npz"))})
        if path == "/isles":
            from .isles import isles

            return js(isles(self.root))
        if path == "/isle":
            from .isles import isle
            from .session import pack

            return pack(*isle(self.root, str(q.get("name")))), "bin"
        if path == "/said":
            return self.said(bool(q.get("again"))), "json"
        if path == "/britain":
            from .models.ground import overview
            from .session import pack

            if self.britain is None:
                self.britain = pack(*overview())
            return self.britain, "bin"
        if path == "/run-told":
            from .making import beside, told

            if q.get("name") not in [x["name"] for x in histories(self.root)]:
                raise ValueError("no such history")
            return js(told(self.history(q["name"])["run"], beside(self.root, q["name"])))
        if path == "/old-land":
            land = self.old_land()
            return land, "json" if land == b"null" else "bin"
        if path in ("/nation", "/nation-layer"):
            from .nation import britain
            from .session import pack

            with self.once:  # two pages may ask at the same time
                head, arrays = britain()
            if path == "/nation":
                return js(head)
            if q.get("key") not in arrays:
                raise ValueError("no such layer of today")
            return pack({}, [arrays[q["key"]]]), "bin"
        if path in ("/history", "/history-layer", "/history-means", "/history-pollen", "/history-line"):
            from .session import pack

            if q.get("name") not in [x["name"] for x in histories(self.root)]:
                raise ValueError("no such history")
            if path == "/history-pollen":  # from tools/pins.py, for the runs it was asked for
                p = self.root / FOLDER / f"{q['name']}.pollen.json"
                return (p.read_bytes() if p.exists() else b"null"), "json"
            h = self.history(q["name"])["run"]
            if path == "/history-line":  # some layers through all time at a few cells, by their place in the run's own list
                at = np.unique(np.asarray(q["cells"], int))
                if not 0 < at.size <= 2000 or at[0] < 0 or at[-1] >= len(h.cell):
                    raise ValueError("no such cells")
                return pack({"cells": at.tolist()}, [h.layer(str(k))[:, at] for k in ["land", *q["keys"]]]), "bin"
            if path == "/history":
                p = self.root / FOLDER / f"{q['name']}.told.json"  # figures counted by the run's own maker, shown in place of means over the map
                return pack(h.about() | ({"told": json.loads(p.read_text())} if p.exists() else {}), [h.cell, h.layer("land"), *([] if h.elevation is None else [h.elevation])]), "bin"
            if path == "/history-means":
                return js(self.means(q["name"], [str(k) for k in q["keys"]]))
            return pack({}, [h.layer(str(q["key"]))]), "bin"
        if path == "/profile":
            from .profiles import profile
            from .profiles.trees import TREES, tree
            from .profiles.wolf import wolf

            name = str(q.get("name", "deer"))
            if name == "wolf":
                return js(wolf())
            return js((tree if name in TREES else profile)(name, q.get("settings")))
        if path == "/curves":
            from .profiles import _values, world
            from .profiles.curves import curves

            return js(curves(_values(world(q.get("settings"))), q.get("deer") or {}))
        if path == "/find":
            from .models.places import find

            return js({"places": find(str(q.get("text", ""))[:80])})
        if path == "/new" and "wood" in q:
            name = str(q["wood"])
            q = grown.settings(name) | {"name": name.split("-")[0].capitalize(), "seed": q.get("seed", 1)}
        elif path == "/new" and "from" in q:
            kept = start_settings(self.root, q["from"])
            may = ("model", "precision", "disturbance", "starts") + (() if kept["world"] == "island" else ("seed",))  # an island's seed is its shape
            q = kept | {k: v for k, v in q.items() if k in may}
        if path == "/new":
            return js({"id": self.add(Live(q))})
        if path in ("/play", "/resume"):
            if q.get("name") not in [r["name"] for r in runs(self.root)]:
                raise ValueError("no such run")
            return js({"id": self.add((Recorded if path == "/play" else Live.resume)(self.root / q["name"]))})
        _, w, key, what = path.split("/")
        if w != "w" or key not in self.open:
            raise LookupError("this world is closed; start a new one")
        s = self.open[key]
        if what == "again":
            return js({"id": self.add(Live(s.again()))})
        if what == "head":
            if s.kind == "recorded":
                return s.head_bytes(), "bin"
            from .session import pack

            with s.lock:
                return pack(*_with_place(s)), "bin"
        if what == "years":
            return js({"ends": s.ends()})
        if what == "plants":
            b = s.plants(int(q["i"])) if s.kind == "live" else None
            return (b, "bin") if b is not None else js({"none": True})
        if what == "ground":
            b = s.ground()
            return (b, "bin") if b is not None else js({"none": True})
        if what == "packet":
            b = s.packet(int(q["i"]))
            return (b, "bin") if b is not None else js({"end": True})
        if what == "hurry":
            s.hurry = True  # without the lock, which the packet holds
            return js({"ok": True})
        if what == "why":
            return js(s.why(int(q["who"]), int(q["month"])))
        if what == "save":
            return js(s.save(self.root, str(q.get("name", ""))))
        if what == "keep-start":
            return js(s.save_start(self.root, str(q.get("name", ""))))
        return js(s.act(what, q))


def _with_place(s):
    head, arrays = s.head()
    return head | {"packets": len(s.packets)}, arrays


def handler(hub: Hub, port: int):
    folder = resources.files("palimpsest") / "page"
    names = {"/": "index.html"} | {f"/{n}": n for n in ("index.html", "style.css", "app.js")}
    pages = {k: ((folder / n).read_bytes(), n.rsplit(".", 1)[1]) for k, n in names.items()}  # read once: the page must match the code this process runs
    hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}

    class H(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def reply(self, code, body, kind):
            self.send_response(code)
            self.send_header("Content-Type", TYPES[kind])
            if kind == "bin":
                self.send_header("Content-Encoding", "deflate")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if self.headers.get("Host") in hosts and self.path in pages:
                self.reply(200, *pages[self.path])
            else:
                self.reply(404, b"not found", "txt")

        def do_POST(self):
            n = int(self.headers.get("Content-Length") or 0)
            if n > 100_000:
                self.close_connection = True
                return self.reply(413, b"too long", "txt")
            raw = self.rfile.read(n)
            # Another site's page cannot send this header without a preflight, which this server never grants.
            if self.headers.get("X-Viewer") != "1" or self.headers.get("Host") not in hosts:
                return self.reply(403, b"forbidden", "txt")
            try:
                q = json.loads(raw or b"{}")
                if not isinstance(q, dict):
                    raise ValueError("send an object")
                self.reply(200, *hub.handle(self.path, q))
            except KeyError as e:
                self.reply(400, f"missing or unknown: {e}".encode(), "txt")
            except LookupError as e:
                self.reply(410, str(e).encode(), "txt")
            except (ValueError, TypeError) as e:
                self.reply(400, str(e).encode(), "txt")
            except Exception as e:
                if isinstance(e, ModuleNotFoundError) and e.name == "wights":
                    return self.reply(400, b"deer and wolves need wights, which is not installed here: uv sync --extra deer", "txt")
                traceback.print_exc()
                self.reply(500, f"The simulator failed: {type(e).__name__}. The server's output has the details.".encode(), "txt")

        def log_message(self, *a):
            pass

    return H


def serve(port: int = 8795, root: Path = Path("runs")) -> ThreadingHTTPServer:
    s = ThreadingHTTPServer(("127.0.0.1", port), None)
    hub = Hub(root)
    s.RequestHandlerClass = handler(hub, s.server_address[1])
    if port:  # not for the tests, which take any port
        threading.Thread(target=hub.warm, daemon=True).start()
    return s
