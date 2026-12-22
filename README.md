# palimpsest

Runs separate land models together as one world, takes commands from players and simulated actors, and shows it
live. Trees come from [weald](../weald) and ground from [wold](../wold), each pinned to a commit in `pyproject.toml`.
It holds no biology or hydrology of its own.

```sh
uv run palimpsest serve                                   # http://127.0.0.1:8795, this machine only
uv run palimpsest record my-run --years 200 --clearer     # run without the page and save
uv run palimpsest record nevis --world britain --square NN17 --size 40
uv run palimpsest replay my-run                           # rebuild it from its log and compare every bit
uv run pytest
```

**Worlds.** An invented island (32, 64 or 128 cells across 7.7 km), and any 10 or 40 km square of
Britain in 1 km cells, read from ``. Name a square by its OS grid reference, such as
SE82, or click the small map. A 40 km square has the named one at its south-west corner. Two 10 km squares, on the
Humber and in the Lake District, also come in 100 m and 250 m cells from `wold/out/fine/`; their climate has no detail below 1 km. **Models:** `light` has 20 height classes, `full` has 40;
on the island `light` also drops the mix of dry and wet ground inside a cell.

**Map.** Layers for forest, water, climate and ground, each with its unit and whether it is measured, derived, assumed or
invented. Climate layers show the year or one month. Missing geology is hatched, although the trees get a neutral value there. Click a
species to map it alone. Space plays, 1 to 3 choose a tool, `[` and `]` set its radius, the wheel zooms, 0 shows the whole square.
Rivers, names and the land outside the square are pictures: the model never reads them. Rivers and names come from the Ordnance Survey
files in `wold/data/raw/`, and are left out if those are absent.

**Precision.** 64-bit by default. 32-bit is up to 1.9 times faster and for viewing only: it is written in the run's settings
and a scientific run refuses it.

**Tabs.** Each tab starts its own world. To share one, open its link or join it from the list. The server keeps the
eight worlds used last. *Save run* writes to `runs/<name>/`: settings, versions, log, final state, and the pictures.

**What is not real.** The page lists it under "What this rests on", behind the ⓘ button. Work costs are
invented numbers for play: clearing costs 1 a hectare, planting 2, walking 1 a kilometre. An actor starts with 1000,
gains 100 a year and can hold 2000.

| File | Holds |
|---|---|
| `parts.py` | grid, the `Process` interface, the board of dated fields |
| `world.py` | the loop, log, replay, save and load |
| `commands.py`, `actors.py` | commands, rules and prices; views and the scripted clearer |
| `models/` | the only code that knows weald and wold |
| `models/layers.py`, `models/scenery.py` | map layers and their status; rivers, names and backdrop |
| `session.py`, `server.py`, `page/` | packets, local server, page (`map.js` draws, `app.js` runs it) |

[docs/interfaces.md](docs/interfaces.md) says how to plug something in.
