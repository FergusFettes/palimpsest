# palimpsest

Runs separate land models together as one world, takes commands from players and simulated actors, and shows it
live. Trees come from [weald](https://github.com/FergusFettes/weald), pinned to a commit in `pyproject.toml`; ground from [wold](https://github.com/FergusFettes/wold), on PyPI as `wold-ground`; and deer from [wights](https://github.com/FergusFettes/wights), which is optional: `uv sync --extra deer`. Without it worlds have no deer or wolves.
It holds no biology or hydrology of its own.

[Winnow](winnow/README.md) asks what a smaller world must remember to reproduce the larger one.

```sh
uv run palimpsest serve                                   # http://127.0.0.1:8795, this machine only
uv run palimpsest record my-run --years 200 --clearer     # run without the page and save
uv run palimpsest record nevis --world britain --square NN17 --size 40
uv run palimpsest record affric --world place --size 100 --box 214000 818000 224000 828000
uv run palimpsest replay my-run                           # rebuild it from its log and compare every bit
uv run pytest
```

**Places.** Search for a name or a grid reference, or drag the box on the map of Britain, and choose 100 m, 250 m or 1 km cells, up to
40,000 of them. 1 km cells are read from this machine's own wold store if it has one, else from [wold's published data](https://huggingface.co/datasets/fergusfettes/wold-gb), 190 MB, fetched once. Finer ground is cut by wold when it is first asked for, in 10 to 40
seconds and without the network, from raw maps on this machine; so do recorded weather, rivers and place names need them (see *Data*). Cuts and the name index are kept in
`~/.cache/palimpsest/` (`PALIMPSEST_CACHE`), which may be deleted. They use 50 m terrain, leave out reservoirs, drains and canals, and follow rivers 20 km outside
the box, so a river that rises further away comes out too small. Climate has no detail below 1 km. The island is invented. **Models:** `light` has 10 diameter classes that keep the mean size of their stems, as weald's joined runs do now; `shared` has the 20 of before 24 December 2026, `full` has 40 of that kind, `height` has 20 height classes and weald's rules from before 22 December 2026;
on the island `light` also drops the mix of dry and wet ground inside a cell.

**Water.** On real ground wold's engine follows soil water, snow and a water table in every habitat, year by year. The crowns of the year before shade the ground and drink,
and the trees get back how far their thirst was met and how long their roots stood in water. Years are dealt in runs of five from the record kept nearest the square, as departures from the
square's own average year; *Info* says how far off that record is. Rain differs between years by the Met Office's 5 km grid; `--rain terraclimate` has the older, steadier rain, which runs saved before 24 December 2026 keep. Only the years 1950 to 2025 are dealt, so no worse drought can come. The *Weather* graph shows the last hundred. A stream lends the ground it reaches what it carries that
month; all streams have their dry months together, and what one square kilometre takes is not missed by the next. Low ground is likely too dry. `--ground wet`, the usual, has grass between crowns, floodplain soil that holds its water, fens, a floor at sea level and weald's limits on wet roots; `--ground dry` is the ground before 23 December 2026. No water comes from springs, uphill or floods. `--streams river` lends without limit. `--water bucket`
gives weald's older monthly bucket on the average year, which the island and runs saved before 23 December 2026 keep. The engine costs about 45 % more time a year.

**Deer.** The Deer tool lets go red deer from wights, each with its own sex, age, weight, fat and calf, stepped by the month. The map shows where every one stands each season at one
year a second, and each year when faster. The forest shades their food and shelters them; they do not eat the trees, because wights does not trust its browsing yet. Their food is wights' stand-in laid on our
habitats, so how many the land carries is not a finding: numbers boom and crash, and are not to be trusted from year to year (after a poor summer for grass most can die, at worst nine in ten). Lochs and sea put them off as fjords did collared Norwegian deer. They feel one air, the mean of the whole map, of the
same recorded year as the trees: high ground is no colder to them, and so far a hard winter hardly shows in how many die (1963: 20 % against 19.5 in an average year). Drought does not touch their grass. Cells up to 500 m and places up to 400 km². A thousand
deer cost about half a second a year. `deer: 500` in a world's settings starts with some.

**Fences, held herds, and with or without deer.** The *Fence* tool keeps deer out of whatever you draw a line round, by whole cells; no fence leaks or is jumped. *Keep at* in the Deer tool lets go enough deer for a density and culls back to it each autumn. The two trees in the top bar grow the same world again without deer, with the same luck, and set the two beside each other to read or print.

**Wolves.** Let go up to 100 at a time with the Deer tool. By default they kill until they are fed, 4.5 kg of deer a day each with what ravens and foxes take, however few deer are left; no deer come from outside, so they can take the last one and then starve. wights' older ways, which find less as deer thin out, are still there to choose.

On the map a pack goes from kill to kill, season by season, with a cross where each deer fell. The kills are the model's; how a pack spreads out and the way it takes are drawn, as the model keeps no place for a wolf.

**Runs of small ground** have a pin on the map of Britain. *Watch* makes one the map, with its own dates and layers, and *‹ Britain* goes back. A run told several ways, as Rannoch by its deer, opens as maps side by side on one clock.

**Rivers** are the Ordnance Survey's lines at the width wold gives their mean flow; point at one for its name, width and flow. Where wold's flow is far from what the river's length can carry, as on the lower Trent and the Don beside it, none is shown. The national network is wold's, kept outside git; a copy with the right checksum is kept in `~/.cache/palimpsest/rivers/`.

**Painting trees.** *Paint* sets down a mix of species, each with a share and a range of ages, by crown cover or by trees per hectare, with a brush, inside an
outline or over the whole area. It can replace what grows there, fill the gaps or only clear, and keep to a range of height, slope or habitat. It is free and
no actor can do it. weald has no ages: each age becomes the size that species reaches on that ground in full light. A species is left out where it grows too slowly
to live, and planting stops at 10,000 stems a hectare. What is painted at year 0 can be kept as a starting forest, in `runs/starts/`, and used for new runs. Undo works until time passes. The list of species searches common and Latin names, and says what limits each one here: cold, dry or wet. Those limits are weald's, on ground
watered as in the last ten or so years.

**Seed from outside.** *Seed* sets which species blow in from beyond the map, how much, and from where: the same everywhere, or from a wood along any of the four
edges. The usual is 0.02 seeds per m² a year, which is assumed, of each species native to the place.
Beech comes in only in south-east England and south-east Wales, lime and yew in England and Wales, pine in the Highlands, all others everywhere (Plant
Atlas 2020; yew in Scotland is disputed; by broad region, soft over 25 km each way). Ranges are today's: pine once grew further south. Untick *Only species native here today* for every species. Planting is not limited. There is no wind yet, so an edge is only a place, not a direction.

**Map.** Layers for forest, water, climate and ground, each with its unit and whether it is measured, derived, assumed or
invented. Climate layers show the year or one month. Missing geology is hatched, although the trees get a neutral value there. Click a
species to map it alone. Space plays, 1 to 6 choose a tool, `[` and `]` or the slider set the brush. Dragging moves the map when inspecting and works the brush otherwise (Shift moves the map). A brush larger than a cell
makes *Inspect* average what is inside it; the wheel zooms, 0 shows the whole square.
Rivers, names and the land outside the square are pictures: the model never reads them. Rivers and names come from the Ordnance Survey
files among the raw maps, and are left out if those are absent.

**Storms.** Off unless chosen when a world is made (`--disturbance storm`, or `storm+fire`); they then replace weald's random reset. wold gives each year's strongest gust,
one draw for the whole map, stronger where the land stands into the wind. weald fells stems by the load on the crown, less what taller neighbours shelter, against the roots' hold (after ForestGALES). Edges of a wood get no extra wind yet, and which species fall first is not to be trusted.
Not the default: with them the Lakes lose half their oak in 1,000 years against no disturbance at all, and only part of the cause is known (`git log --grep="Experiment: storm"`).
`--storm-adapt` says how far trees are used to the wind of their place: 0 unless set. wold's rule for hills passed on German hills and is
untried on British ones, and its lowland gusts run 10 to 13 % calm at three stations.

**Fire.** Off unless chosen as *Fire* or *Storms and fire* (`--disturbance fire`, `storm+fire`); it too replaces the reset. A set number
of fires is started each year (1 per 100 km², assumed; a slider changes it). Most fail to take. The rest spread by fuel, dryness, wind and slope for a few hours. Warmth, rain and wet
ground are those of the year the trees live, so a dry summer is a fire summer: in the Lakes a start took 12 % of the time in the summer of 1976, 3 % in 1963. The days between rains, the wind and the fuel are
stand-ins. Where only part of a cell can burn, fire gets through as it would over patches of 25 m strewn by chance; that width is a guess. The map shows
burned ground for that year, with layers for this year's fire and years since. *Light* starts one by hand in weather you choose, as an experiment. `tools/fire_record.py`
compares it with Britain's fire records: sizes are about right on open ground, the season is too flat.

**Storm** (an experiment) sends one gust over the whole map, as strong everywhere on open ground, and shows what fell. weald decides which trees: the wind's load on the crown, less what taller
neighbours shelter, against the roots' hold (after ForestGALES). Its rule is new, and which species fall first is not to be trusted.

**Grown starts and shocks.** `tools/shock.py` grows a wood on one of four shared boxes, keeps it in `runs/starts/`, and runs thirty years on from it with one written event (the droughts of 1976 and 1995, the winter of 1963, a gale, a fire after drought) beside the same wood without it. A start is refused once
weald, wold, the ground or its settings have changed. It says what an event does, not how often one comes, and is no use for questions of growth or arrival. The gale is one gust everywhere, not 1987's own map.

**Precision.** The page starts worlds in 32-bit, for trying things; `record` and code use 64-bit, for runs to keep. 32-bit is up to 1.9 times faster and gives nearly the same forest: on one
Humber square over 600 years shares moved by 0.003 points, where another seed moves them by 2.4. It is written in the run's settings
and a scientific run refuses it.

**Tabs.** A saved run can be played back or carried on. Each tab starts its own world. To share one, open its link or join it from the list. The server keeps the
eight worlds used last. *Save run* writes to `runs/<name>/`: settings, versions, log, final state, and the pictures.

**What is not real.** The page lists it under "What this rests on", behind the ⓘ button. Work costs are
invented numbers for play: clearing costs 1 a hectare, planting 2, walking 1 a kilometre. An actor starts with 1000,
gains 100 a year and can hold 2000. A player on the page has no limit until they tick *Limit my work*; scripted actors always do.

**Runs saved before 24 December 2026** can be watched, not carried on: weather and water were not yet a part of their own.

**Weald's box preset.** Off unless chosen as *Every tree by itself* (`--model boxes`). It runs the settings weald uses for its own boxes of Britain, taken from `weald.run.boxes` and named with their hash on the page,
with the middle numbers for young trees. Every tree is kept, so it is slow: 1 km² of 100 m cells is comfortable, and 2,500 cells is the most. It needs real ground. `tools/forest.sh wicken` (or `lakes`, `breckland`) makes one and opens it. A picture, not a proof:
cells, weather and edges differ from weald's runs, so its woods do not equal weald's tables.

**Bare squares.** weald clears each stand once in 300 years on average, all at once, for storms and fire. A stand here is one habitat in one cell, so at 100 m a hole is
up to a hectare with straight sides. The page blends dots across cell edges; *Show cells* turns that off.

| File | Holds |
|---|---|
| `parts.py` | grid, the `Process` interface, the board of dated fields |
| `world.py` | the loop, log, replay, save and load |
| `commands.py`, `actors.py` | commands, rules and prices; views and the scripted clearer |
| `models/` | the only code that knows weald and wold |
| `models/engine.py` | the year's weather and wold's water, set out before the others live it |
| `models/storm.py` | the year's strongest gust from wold; weald says which trees it fells |
| `models/fire.py` | where fire starts and spreads, and how hard it burns; weald says which trees it kills |
| `models/native.py` | where each species is native in Britain, with sources; needs numpy only |
| `models/zoom.py` | a box of a filed history opened at finer cells, seed coming in from the coarse map around it; so far by `tools/zoom_hold.py` only, not from the page |
| `models/layers.py`, `models/scenery.py` | map layers and their status; rivers, names and backdrop |
| `models/cuts.py`, `models/places.py` | ground cut on demand; finding a place by name |
| `session.py`, `server.py` | packets, local server |
| `web/` | the page, in Svelte and TypeScript. `app.svelte.ts` holds what is open and runs time, `atlas.js` draws the map, `layers.ts` colours it, `painter.svelte.ts` and `seeder.svelte.ts` hold those two tools, and each panel is one `.svelte` file |
| `page/` | the page as built from `web/`, kept in git so that running needs no Node. After a change: `npm install` once, then `npm run check` and `npm run build` in `web/`, and start the server again |

[docs/interfaces.md](docs/interfaces.md) says how to plug something in.

## Data

The island needs none. With nothing set, real places work at 1 km with the average year, and that is what they then get unless told otherwise: `--world britain`, or any place on the page. The rest needs files that are not fetched here; wold's README says how to get them.

| Variable | Names | If unset |
|---|---|---|
| `PALIMPSEST_CACHE` | what is made or fetched, and may be deleted | `~/.cache/palimpsest` |
| `PALIMPSEST_STORE` | a national 1 km store | `gb-68f4a91/natural` in `WOLD_OUT`, else the published one |
| `WOLD_OUT` | the folder of what wold has made here: stores, river lines, bogs | `wold/` in the cache |
| `WOLD_RAW_PATH` | folders of raw maps and weather records, colon separated | `raw/` in the cache |
| `WOLD_DATA` | another release of wold's data, as wold reads it | the one this wold was made with |

`tools/` holds records of what was run, kept as they ran. They also name `SCRATCH`, `TREES` (a folder of git worktrees), `RANNOCH`, `REPORTS`, `LOOK` (a script that runs a line on the rented machine), and `WEALD_AT`, `WOLD_AT`, `SIM_AT`, `PALIMPSEST_AT` for checkouts.

[NOTICE](NOTICE) credits everyone whose data or code comes with palimpsest or is drawn by it.

## Tests

`uv run pytest` runs everything, in some 15 minutes; it fetches nothing, and skips what needs wold's store, raw files or wights where they are missing. `uv run palimpsest cards` scores fire and outside seed (`checks/`; `--slow` for the longer ones).

## Results and sources

[docs/sources.tsv](docs/sources.tsv) lists every source a rule, number or test here leans on, and how far it was read; what weald, wold and wights lean on is in theirs.
[docs/numbers.md](docs/numbers.md) has every number of fire, native ranges and outside seed with where it comes from; `uv run palimpsest provenance` writes it, and a test fails on a number without a record.
Experiments and their results are the git log. A commit that states, settles or withdraws one ends with a block:

```
Experiment: storm-against-none
Verdict: forecast | adopted | off | failed | open | withdrawn
Finding: one line, with the number and what it is held against
Relies-on: weald:yew-measured
Replaces: an-older-name
```

A paper read or data drawn on goes in the same way, also when nothing came of it:

```
Source: davies2006
Read: full | part | abstract | secondhand | data | withdrawn
Took: what we got, with table, figure or page
Used-in: fire-instead-of-reset
Link: DOI or address
```

The forecast is a commit of its own, before the run. A pushed commit is never edited: a correction is a new commit, empty if no file changes, and the latest block is where the experiment stands.
