# Interfaces

## Time

A whole number of months from the start. At each moment the loop does three things, in this order:

1. Every process whose exchange is due covers its steps up to now, then all of them publish. While they run they see
   only what was published before now, so the order they are listed in cannot change the result.
2. Actors whose turn it is get a view and return commands.
3. Commands sent for this moment are carried out.

The setting `begins` gives year 0 a date, 1000 to 2100; 0 is a world without dates. With recorded weather a dated year has
its own weather where the record reaches (1950 to 2025), and one after it is dealt from the last 30 recorded.

## Processes

A process acts everywhere, at each of its steps. Subclass `Process` and declare:

| | |
|---|---|
| `step` | months in one of its own steps: 12 for trees, 3 for something seasonal |
| `exchange` | months between publications, a multiple of `step`. It sets how old its fields can be when others read them |
| `reads` | field name -> `"last"`, as it stood when the step began, or `"mean"`, weighted by time over the step |
| `writes` | fields it publishes. Each field has one writer |
| `events` | written fields that are zero unless something happened. A quiet one is not published again, so nothing stops to read it |
| `visible` | written fields that actors may see |
| `handles` | command kinds that change it |
| `knobs` | settings an experimenter may turn |

and write `start`, `begin`, `run(t0, t1, fields)`, `publish`, `effect`, `state` and `load`. `run` is called with fields that
hold for every step in the span; the loop splits the span where a field changed. So `exchange` never changes what the
process itself reads. All parts share one grid.

## Commands

`Command(actor, time, kind, place, size, what)`, the same for a player and a policy. `place` is (x, y) in metres from the
north-west corner and `size` is a radius in metres. A circle acts on the share of each cell it covers, so it means the
same area at every cell size; the answer gives that area. With `path`, a list of points, it is one brush stroke of that radius, and ground it crosses twice counts once. `judge` in `commands.py` checks and prices every command
and does not know who sent it.

| Kind | Does |
|---|---|
| `clear` | fells all trees in the circle |
| `plant` | adds 2500 saplings a hectare of the species in `what`, on ground that can hold trees |
| `move` | puts the actor somewhere else |

A circle that covers part of a cell thins the whole cell by that share, because weald has no places inside a cell. In 100 m cells a 300 m clearing is a real gap.

**A command between two steps.** Every process first covers the whole steps behind it. Then the command acts. So trees
felled in June are those standing at the end of last year, and this year runs without them. In the live viewer the
world has already run up to one exchange past the picture, and a click acts there; the page jumps to that year.

**Experiments** (`Experiment(time, part, knob, value)`) are a separate type with a separate log. Processes read the change
from their next whole step. A run with `scientific: true` refuses them.

**Paint** (`Paint(time, area, where, how)`) sets down or takes away trees, free of cost, and is logged with the experiments. The loop works out the share of each
cell inside `area` and asks every part's `within(where)` which cells to keep; a part with `paints = True` then gets `paint(share, where, how)`. The last paintings can be undone until
something else happens, and leave no trace in the log. A world's `start` setting is a list of them, done before month 0 and not logged, so a scientific run may
have a starting forest although it refuses painting.

`native: "today"` in a Drift lets in only species native to each place today (`models/native.py`); it is the usual in Britain and cannot be set on the island.

**A storm sent by hand** (`Blow(time, how)`) is an experiment too. `how` holds `gust` in m/s, the same over open ground everywhere. The part with `blows = True` takes it at once and
answers with stems and basal area felled, and stems standing and felled by height. Trees that fall count as `died`.

**Drift** (`Drift(time, how)`) sets the seed that comes from outside the map, for the one part with `drifts = True`, from its next whole step. It is free and logged with
the experiments; a world's `drift` setting is the same thing from month 0. With no `edges` the amount is seeds per m² a year, the same everywhere. With edges it is the
crown cover of a wood beyond them, whose seed comes in by weald's dispersal curve and seed numbers. weald only takes one number for all species, so `models/drift.py` adds
the field inside its runner.

**A fire lit by hand** (`Light(time, place, how)`) is an experiment too. `how` holds `month`, `dry_days`, `wind` in m/s, `source` (the bearing it blows from) and `hours`.
The part with `lights = True` runs it to its end, and every part with `burns = True` gets `burn(event)` at once.

## Fire

`disturbance` chooses what kills besides age and want: `reset` (weald's own, whole stands once in 300 years, the default), `none`, `fire`, `storm` or `storm+fire`. The reset stands for
fire and storms, so it is off when either is on; any other name stops the run. wold's scour is water and stays separate.

| Who | Publishes | Meaning |
|---|---|---|
| fire | `burned` (cell, habitat) | share of the stand that burned this year, 0 to 1 |
| fire | `fire_intensity` (cell) | how hard, in kW per metre of front; the hardest, if two fires met |
| trees | `cover_needle`, `cover_broad` (cell) | crown cover of needle trees and of broadleaves, 0 to 1. The rest is open ground and burns as heather |
| ground | `dtr` (cell, month) | gap between day's high and night's low, °C |

Both fire fields are published at the end of a year. Trees apply them before they grow the next one.

**weald decides which trees die**, by its `Runner.burn`, from species, trunk and intensity. Burnt broadleaves do not sprout again yet.
**Wanted:** fuel, from whoever comes to hold it: fine litter, grass and dwarf shrubs, in kg/m².
**Wanted from wold:** wind speed and direction, humidity, days with rain and lightning, by month. Until then `models/fire.py` uses the stand-ins listed at its top.
Storms could use the same two-part form: a share and a strength per stand.

**Not modelled:** burning peat and soil, fires that last more than half a day, fire fighting, spotting, what fire does to soil.

## Actors

A policy has `every` (months between turns) and `act(view) -> [Command]`. It must hold no memory of its own, since only
its settings are saved. A player has no policy; its commands arrive through `World.submit`.

A `View` holds the date, the actor's place and work, and the visible fields with the date each was published. `whole_map`
shows everything; `within(radius)` turns the rest to NaN. Sight limits what an actor knows, not what it may do: a command
outside its sight is judged like any other.

## Log and replay

`log.jsonl` holds joins and commands, refused ones too; `experiments.jsonl` holds experiments. Entries share one numbering.
`run.json` holds settings, seed, model commits, a hash of this package's source and, for Britain, of the ground store's manifest. `replay` builds a new world, applies the
entries at their dates, stops if any answer differs from the recorded one, and compares a hash of the whole state.
Policies do not think again in a replay, since what they sent is in the log. A version that could not be read is stored as
`unknown` and never counts as a match. The same bits are expected on the same machine and library versions only.

## Packets

The page receives a JSON head and bytes: one or more dated pictures as layers, then a breakdown per cell. The first head
says what the layers are, how to colour them, and which tools and knobs exist. A recorded run is the same packets in a file.

`plants` answers for a packet with weald's ground plants as layers of (kind, month, ny, nx), where a world was begun with them.

A ground part also gives `layers()`, a list of (what it is, 16-bit numbers) made with `models/layers.py`, and `scenery()`, pictures
to draw around the square. The page asks for them when it opens a world and after a knob is turned. A save keeps them in
`ground.bin` as they stood at the end; runs saved before this have none and show only the forest.

## Histories

A finished run of the whole country, one picture a century or so, is a file in `runs/histories/<name>.npz`; the page
at `#past` plays it, two side by side. `history.py` states the format and has a `Writer` that needs only numpy, so a
run on another machine can write one: any named layer a cell, as whole numbers with a step, or a list of kinds with
colours. `lead` and `share_<species>` get the chart of shares. `faults` is shown under the map at all times.
Each file has its own extent and its own land in each frame, so sea that was land is drawn; the means are over Great
Britain wherever a run covers it, so that two runs compare.
`tools/from_landsim.py` makes one from landsim's water run.

In a live world `c`, or the button beside the clock, puts two maps of it side by side: `Atlas.follow` gives the second
the camera, clock and tools of the first, and only the layer is its own.
