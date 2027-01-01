"""palimpsest serve | record | replay | provenance | cards"""

from __future__ import annotations

import argparse
import os
import time
from pathlib import Path


def main():
    ap = argparse.ArgumentParser(prog="palimpsest", description=__doc__)
    sub = ap.add_subparsers(dest="do", required=True)
    for name, text in (("serve", "open the viewer on 127.0.0.1"), ("record", "run a world without the page and save it"),
                       ("replay", "rebuild a saved run from its log and compare every bit")):
        p = sub.add_parser(name, help=text)
        p.add_argument("--runs", type=Path, default=Path("runs"))
        if name == "serve":
            p.add_argument("--port", type=int, default=8795)
        else:
            p.add_argument("name")
        if name == "record":
            p.add_argument("--world", default="island")
            p.add_argument("--size", type=int, default=64)
            p.add_argument("--square", default="", help="grid square for britain, like SE82")
            p.add_argument("--box", type=int, nargs=4, default=[], metavar=("WEST", "SOUTH", "EAST", "NORTH"), help="metres on the British grid, for --world place; --size is then the cell, 100, 250 or 1000")
            p.add_argument("--model", default="light", help="light, shared, full, height, or boxes: weald's own preset for boxes, every tree by itself")
            p.add_argument("--water", default="", choices=["engine", "bucket"], help="wold's engine year by year (usual on real ground), or weald's older monthly bucket")
            p.add_argument("--streams", default="", choices=["limited", "river"], help="streams that can run short (usual), or that lend without limit")
            p.add_argument("--ground", default="", choices=["wet", "dry"], help="wold's and weald's wet-ground rules of 23 December 2026 (usual with the engine), or the drier ones before")
            p.add_argument("--weather", default="", choices=["recorded", "average"], help="years as recorded (usual where this machine has the records), or the average year repeated")
            p.add_argument("--rain", default="", choices=["haduk", "terraclimate"], help="how rain differs between recorded years: the Met Office's 5 km grid (usual), or TerraClimate, which swings too little")
            p.add_argument("--begins", type=int, default=0, help="the date of year 0; its years then have their own recorded weather")
            p.add_argument("--seed", type=int, default=1)
            p.add_argument("--years", type=int, default=200)
            p.add_argument("--float32", action="store_true", help="faster 32-bit numbers, for trying things")
            p.add_argument("--every-species", action="store_true", help="let in seed of every species, not only those native to the place today")
            p.add_argument("--clearer", action="store_true", help="add the scripted clearer")
            p.add_argument("--disturbance", default="", help="what kills whole stands: reset (weald's random one, usual but with --model boxes, which has its own storms), none, fire, storm or storm+fire")
            p.add_argument("--storm-adapt", type=float, default=0.0, help="how far trees are used to the wind of their place, 0 to 1")
            p.add_argument("--starts", type=float, default=1.0, help="fires started per 100 km2 a year, with --disturbance fire")
            p.add_argument("--scientific", action="store_true", help="refuse experiments")
    p = sub.add_parser("provenance", help="write docs/numbers.md, every rule and number with where it comes from; fails if any has no record")
    p.add_argument("docs", nargs="?", type=Path, default=Path("docs"))
    p = sub.add_parser("cards", help="run the checks and print the scorecards")
    p.add_argument("only", nargs="*", help="cards or checks, such as 1 or 1.3; all if left out")
    p.add_argument("--checks", type=Path, default=Path("checks"))
    p.add_argument("--slow", action="store_true", help="run those over a minute too")
    p.add_argument("--no-save", action="store_true")
    a = ap.parse_args()
    if a.do == "cards":
        from .cards import cards

        raise SystemExit(cards(a.checks.resolve(), a.only, a.slow, not a.no_save))
    if a.do == "provenance":
        from . import provenance

        if lacks := {k: v for k, v in provenance.missing(a.docs / "sources.tsv").items() if v}:
            raise SystemExit("\n".join(f"{k}: {', '.join(v)}" for k, v in lacks.items()))
        (a.docs / "numbers.md").write_text(provenance.numbers())
        return
    os.environ.setdefault("JAX_COMPILATION_CACHE_DIR", str(a.runs.resolve() / ".jaxcache"))
    os.environ.setdefault("JAX_PERSISTENT_CACHE_MIN_COMPILE_TIME_SECS", "0.2")
    if a.do == "serve":
        from .server import serve

        s = serve(a.port, a.runs)
        print(f"http://127.0.0.1:{s.server_address[1]}", flush=True)
        try:
            s.serve_forever()
        except KeyboardInterrupt:
            pass
    elif a.do == "record":
        from .session import Live

        s = Live(dict(world=a.world, size=a.size, square=a.square, box=a.box, model=a.model, seed=a.seed, scientific=a.scientific, water=a.water, weather=a.weather, streams=a.streams, ground=a.ground, rain=a.rain, begins=a.begins, disturbance=a.disturbance or ("storm" if a.model == "boxes" else "reset"), starts=a.starts, storm_adapt=a.storm_adapt, precision="float32" if a.float32 else "float64"))
        if a.every_species:
            s.act("drift", {"how": s.trees.usual | {"native": ""}})
        if a.clearer:
            s.act("policy", {})
        t = time.perf_counter()
        while s.world.t < a.years * 12:
            s.packet(len(s.packets))
        print(f"{s.world.t // 12} years at {s.world.t / 12 / (time.perf_counter() - t):.1f} years/s")
        s.save(a.runs, a.name)
    else:
        from .build import differences, read_run, replay

        w, same = replay(a.runs / a.name)
        for d in differences(read_run(a.runs / a.name)[0]["settings"]["versions"], w.settings["versions"]):
            print(d)
        print("the same, bit for bit" if same else "NOT the same. If versions are listed above, use those to rebuild it.")
        raise SystemExit(0 if same else 1)
