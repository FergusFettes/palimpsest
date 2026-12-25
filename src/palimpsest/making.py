"""How a finished run of the country was made, told in words: its start, its seed, its ground and weather, and its rules.

The settings lie beside the run as runs/histories/NAME.made.json: arm (what weald's national driver was given), weald and wold (commits), began,
took_s, edges (the file of shore dates) and far (seeds in 100,000 that pass 12 km). A run without one is told from its own file alone.
but: what a run did in place of what its settings ask, {"Bogs": "None, by mistake."}, by the heading it is told under.

python -m palimpsest.making NAME --arm FILE [--weald COMMIT --weald-at FOLDER] [--wold COMMIT] [--edges FILE] [--began TIME] [--took SECONDS] [--but HEADING=TEXT] [--to FOLDER]"""

from __future__ import annotations

import argparse
import ast
import json
import re
import subprocess
from pathlib import Path

import numpy as np

from .history import FOLDER, History

SOUTH, EAST, NORTH, COAST_KM = 200_000, 500_000, 390_000, 10  # weald's bench_box/wold_national.py: which shore squares take seed from outside
NEVER = -1e8
DEATHS = {"background_max_age": "age", "slow_growth_forclim": "years of slow growth", "slow_young": "slow growth when young", "growth_table": "growing too little for their size", "cold_dieback": "hard winters",
          "flood_stress": "standing in water", "shade_young": "shade when young", "shade_light": "shade", "drought_young": "drought when young"}
WHAT = {  # each key of the arm and of its model block, in a few words
    "label": "The run's name on the machine that made it", "seed": "Number that starts the chance draws", "years": "Years run", "start": "Years before 1950 at which it begins", "block": "Squares worked together, for memory", "bounds": "Edges of the window, m", "state_copy": "How waiting blocks are kept, for memory", "checkpoint": "Where its state is kept, to go on from",
    "every": "One square worked in each so many by so many", "N": "Years between meetings of trees and water", "rep": "Single trees, or trees in size classes", "split": "Stands to each kind of ground in a square", "split_ground": "Stands are rich or poor by the share of rich soil", "air": "Past climate used",
    "edges": "File of dates at the shore", "seed_rain": "Seeds a m² a year sown everywhere", "far": "Shape of the far seed curve", "far_q": "Which guess of far seed", "founder": "How a far seed starts", "mapground": "Ground: centuries held, and the seed of the storms", "inputs": "Peat and sea file", "run": "File of grown bogs", "bare": "Squares without a bog file have no peat",
    "water_steps": "Water steps a month", "sweet": "File of rich and poor soil", "sweet_food": "Food in rich soil, 0 to 4", "sour_food": "Food in poor soil, 0 to 4", "rivers": "File of rivers", "deer": "Deer a km², held", "feed": "Frames of an outer run that seed its sides", "seed_file": "Seed arriving from an outer run", "drop": "Trees left out",
    "slots": "Places for trees in a stand", "patch_m2": "Ground a stand's trees stand on, m²", "n_bins": "Size classes", "bin_move": "How trees change class", "growth_mean": "Years over which slow growth is read", "climate": "Average climate or a new year's weather each year", "est_light": "Rule for light a seedling needs", "ground_layer": "Undergrowth", "ground_kinds": "Set of undergrowth plants", "ground_fields": "What is kept of the undergrowth",
    "growth_budget": "Growth held to the light each tree catches", "mortality": "What trees die of", "disturbance": "What clears whole stands", "disturbance_interval": "Years between clearings", "reset_besides_wind": "Years between clearings other than by wind", "soil_food": "Growth by food in the soil", "soil_food_lent": "Trees that borrow another's soil rule",
    "establishment": "Rule for how young trees come up", "seeds_end": "Which end of the seed counts", "young_m2": "Young trees a year for each m² of ripe crown, in the open", "entry_room": "Most young trees a year for each m² of ground, all kinds together", "vigour_sd": "How much trees of a kind differ in growth", "young_lump": "Young trees come in lots of this size, by chance", "observe_light": "Light at the floor is kept",
    "young_light": "Shade rule for young trees", "young_p0": "Chance a year of dying at the darkest light", "young_m": "Times the darkest light at which shade stops killing", "young_k": "How young trees grow in low light", "young_hazel_l0": "Darkest light hazel lives in", "young_hazel_seed": "Darkest light for hazel from seed", "drought_form": "Drought rule", "drought_slopes": "Which fit of drought", "drought_end": "Which end of the drought fit",
    "drought_keep": "Trees kept on the old drought limit", "entry_fit": "Where site limits act on young trees", "crowns": "How wide crowns are", "crown_elm": "Whose crowns elm has", "crown_hazel_cm2": "Hazel's trunk area for each m² of crown, cm²", "leaf_crown": "Leaf for each m² of crown, for bushes",
}


def _item(title: str, text: str, guess: bool = False) -> dict:
    return {"title": title, "text": text, "guess": guess}


def shores(h: History) -> list[int]:
    """0 inland, 1 the south shore, 2 the east, 3 both, by cell of the run: the squares that take seed from the continent, by the driver's own rule."""
    from scipy.ndimage import distance_transform_edt

    nx, ny, m = h.head["nx"], h.head["ny"], h.head["cell_m"]
    land = np.zeros(nx * ny, bool)
    land[h.cell] = h.layer("land")[0] > 0
    land = land.reshape(ny, nx)
    coast = land & (distance_transform_edt(land) * m / 1000 <= COAST_KM)
    north, east = h.head["north"] - (np.arange(ny) + 0.5) * m, h.head["west"] + (np.arange(nx) + 0.5) * m
    south = coast & (north[:, None] < SOUTH)
    return (south + 2 * (coast & (east[None] > EAST) & (north[:, None] < NORTH))).reshape(-1)[h.cell].tolist()


def _seed(h: History, made: dict) -> dict:
    """When each tree is let in from each shore, and how much of the ground it then has in the run."""
    e, by = made["edges"], {x["key"]: x for x in h.head["layers"]}
    lead = by.get("lead", {})
    colour = dict(zip([s.lower() for s in lead.get("labels", [])], lead.get("colours", []), strict=False))
    dropped = made["arm"].get("drop", [])
    kinds = [(t, d) for t, d in zip(e["taxa"], e["south_east_bp"], strict=True) if f"crown_{t}" in by and t not in dropped]
    means = h.means([f"crown_{t}" for t, _ in kinds])
    rows = []
    for t, dates in kinds:
        cover = [None if v is None else round(v / 100, 2) for v in means[f"crown_{t}"]]  # crown m2 a ha to a share of the ground, %
        said = [str(e.get("said", {}).get(f"{t} {s}", "")) for s in ("south", "east")]
        rows.append(dict(name=t, colour=colour.get(t, "#777777"), dates=[None if d < NEVER else round(d) for d in dates], cores=[_cores(s) for s in said], cover=cover, far=(made.get("far") or {}).get(t)))
    rows.sort(key=lambda r: -max(d or 0 for d in r["dates"]))
    return dict(rows=rows, start=made["arm"]["start"], shores=shores(h), source=_source(e))


def _cores(said: str) -> str:
    if said.startswith("before"):
        return "There before the run begins, by the lake cores"
    if m := re.match(r"(\d+) cores$", said):
        return f"{m[1]} lake and bog cores"
    return "Older date kept: too few cores facing this shore" if said else ""


def _source(e: dict) -> str:
    if "said" in e:
        return "The dates come from pollen in lake and bog cores on the far shore: Brittany to the Paris basin for the south, the Low Countries and western Germany for the east. A tree is let in once the earliest quarter of the good cores have it. No British pollen was used."
    where = ", ".join(f"{k} {v}" for k, v in e.get("countries", {}).items())
    return f"The dates are the middle ones of {e.get('sites', 'some')} pollen sites on the continent" + (f" ({where})" if where else "") + ". No British pollen was used."


def _start(a: dict) -> list[dict]:
    out = [_item("Bare ground", "No tree stands anywhere in Britain at the start, and no seed lies in the soil." if not a.get("seed_rain") else f"No tree stands at the start, but {a['seed_rain']:g} seeds of every kind fall on each m² everywhere, every year.")]
    out.append(_item("Today's coast", "The land has the shape it has now all through. The land bridge and the drowned North Sea plain are not there."))
    out.append(_item("Peat", "Hardly any yet. Bogs and fens grow by the century. That was worked out beforehand and handed to the run."))
    return out


def _spread(a: dict) -> list[dict]:
    out = [_item("From the shore", f"From its date on, one seed of a tree falls on each m² of shore land every year, for good. Shore land is what lies within {COAST_KM} km of the sea on the coasts marked on the map.", True)]
    out.append(_item("Up to 12 km", "After that a tree must spread by its own seed. Each kind has its own usual distance, and only trees old enough bear seed."))
    if a.get("far"):
        level = a.get("far_q")
        out.append(_item("Beyond 12 km", "Now and then a seed lands far off and starts a tree there, by chance." + (f" The run uses the {level} of three guesses." if isinstance(level, str) else "") + " Willow, aspen, juniper, yew and holly have none: no count was found.", True))
    else:
        out.append(_item("Beyond 12 km", "Nothing. No seed goes farther than 12 km from its tree, so slow trees reach the north late or never."))
    return out


def _ground(a: dict) -> list[dict]:
    g, out = a.get("mapground", {}), []
    air = {"hadcm3_fine": "A climate model's average for six dates, 12,000 years ago to today, with straight lines between them", "hadcm3": "A climate model's average for every thousand years", "trace": "A climate model's average for every century"}.get(a.get("air", "hadcm3"), "A climate model's average")
    out.append(_item("Climate", f"{air}, laid over today's local differences."))
    out.append(_item("Weather", "Real British years, 1971 to 2010, shuffled five at a time and shifted to the climate of the day. So droughts and cold winters come at true strength, but not on true dates."))
    if (n := g.get("held", 1)) > 1:
        out.append(_item("Held centuries", f"Climate, peat and sea are worked out for one century in {n}, which stands for the next too."))
    out.append(_item("Water", f"Soil water is worked out {'once' if a.get('water_steps', 4) == 1 else str(a.get('water_steps', 4)) + ' times'} a month. Trees and water see each other's changes every {a.get('N', 10)} years."))
    dry = "bogs-in-parts" in a.get("run", "")
    out.append(_item("Bogs", ("The drier of two guesses: bog takes only a part of each square, and starts too late in many." if dry else "The wetter of two guesses: a square with bog is bog all over, so it takes too much of the hills.") + " The truth is thought to lie between.", True))
    if a.get("sweet"):
        out.append(_item("Rich and poor soil", f"Rain washes lime out of the soil over the centuries. Each kind of ground is split into {a.get('split', 1)} stands, rich or poor by the share still rich in that century.", True))
    storms = "storm" in a.get("model", {}).get("disturbance", "reset")
    out.append(_item("Storms", "Each year has one strongest gale, drawn from today's storms, over the whole country at once. Tall trees fall first, and short ones are sheltered." if storms and g.get("storms") is not None else "None."))
    return out


def _trees(a: dict) -> list[dict]:
    m, out = a.get("model", {}), []
    if a.get("rep") == "individuals":
        out.append(_item("Single trees", f"Every tree is followed on its own. A stand has room for {m.get('slots', 256)} trees" + (f" on {m['patch_m2']:g} m², and stands for all the ground like it in its square." if m.get("patch_m2") else ".")))
    else:
        out.append(_item("Trees in classes", f"Trees are not followed one by one. Those of a kind in a stand are counted in {m.get('n_bins', 10)} classes of size."))
    if (rule := m.get("establishment", "forclim1994_seeded")) == "counted_young":
        out.append(_item("Young trees", "How many come up follows from how much ripe crown of the kind stands there and the light at the floor. The rates are from counts where there are any, and some rest on very little." + (f" All kinds share room for {m['entry_room']:g} a m² a year." if m.get("entry_room") else ""), True))
    else:
        out.append(_item("Young trees", "How many come up follows an older forest model's rule, by light and seed." if rule.startswith("forclim") else f"By the rule named {rule}."))
    deaths = [DEATHS.get(k, k) for k in m.get("mortality", ("background_max_age", "slow_growth_forclim", "cold_dieback", "flood_stress"))]
    out.append(_item("What kills them", (", ".join(deaths[:-1]) + " and " + deaths[-1]).capitalize() + "."))
    if m.get("drought_form") == "line":
        keep = m.get("drought_keep", [])
        out.append(_item("Drought", "Dry years slow each kind by its own amount, from tree rings. " + ("This is the harsher of the two ends that fit." if m.get("drought_end") == "hard" else "This is the kinder of the two ends that fit.") + (f" {' and '.join(keep).capitalize()} {'keeps' if len(keep) == 1 else 'keep'} an older limit." if keep else ""), True))
    else:
        out.append(_item("Drought", "Each kind has a limit of dryness. Growth falls as it nears, and no young come up past it."))
    kind = m.get("disturbance", "reset")
    if kind == "storm+reset":
        out.append(_item("Clearings", f"Besides gales, a whole stand is cleared by chance about once in {m['reset_besides_wind']:,g} years, for all other causes.", True))
    elif kind == "reset":
        out.append(_item("Clearings", f"A whole stand is cleared by chance about once in {m.get('disturbance_interval', 300):g} years. That stands for every cause, gales too.", True))
    if m.get("ground_layer", "off") != "off":
        out.append(_item("Undergrowth", "Grass, bramble and other low plants grow under the trees and take light and room from seedlings."))
    return out


def _without(a: dict) -> list[str]:
    m = a.get("model", {})
    out = [] if a.get("deer") or m.get("browse", "off") != "off" else ["Deer or any other animal that eats trees"]
    out.append("People: no farming, felling, grazing or planting")
    if "fire" not in m.get("disturbance", "reset"):
        out.append("Fire")
    if m.get("ground_layer", "off") == "off":
        out.append("Undergrowth")
    if m.get("resprout", "none") == "none":
        out.append("Stumps that sprout again")
    return [*out, "Ireland, and the land now under the sea"]


def _flat(a: dict) -> list[dict]:
    m = a.get("model", {})
    show = lambda v: v if isinstance(v, str) else ", ".join(f"{k} {w:g}" for k, w in v) if isinstance(v, list) and v and isinstance(v[0], list) else json.dumps(v, ensure_ascii=False).strip('[]{}').replace('"', "")  # noqa: E731
    return [dict(key=k, what=WHAT.get(k, ""), value=show(v) or "none", trees=v is m.get(k) and k in m and k not in a) for k, v in [*((k, v) for k, v in a.items() if k != "model"), *m.items()]]


def told(h: History, made: dict | None) -> dict:
    """All that the page of a run shows."""
    head, first, last = h.head, int(h.years[0]), int(h.years[-1])
    out = dict(title=head["title"], running="still running" in head["title"], first=first, last=last, years_bp=h.years.tolist(), pictures=len(h.years), cell_m=head["cell_m"], cells=len(h.cell), nx=head["nx"], ny=head["ny"], cell=h.cell.tolist() if made else [],
               faults=[s for s in re.split(r"(?<=\.)\s+(?=[A-Z0-9])", head["faults"]) if s], credit=head["credit"], made=made is not None)
    if made is None:
        return out
    a = made["arm"]
    out = out | dict(weald=made.get("weald"), wold=made.get("wold"), began=made.get("began"), took_s=made.get("took_s"), draw=a.get("seed", 0), start=a["start"], end=a["start"] - a["years"], every=a.get("every", 1), stands=a.get("split", 1), single=a.get("rep") == "individuals", kinds=len(made["edges"]["taxa"]) - len(a.get("drop", [])) if made.get("edges") else None,
                      begins=_start(a), spread=_spread(a) if made.get("edges") else [], seed=_seed(h, made) if made.get("edges") else None, ground=_ground(a), trees=_trees(a), without=_without(a), settings=_flat(a))
    but = dict(made.get("but") or {})
    for x in (x for part in ("begins", "spread", "ground", "trees") for x in out[part]):
        x["wrong"] = x["title"] in but
        x["text"], x["guess"] = but.pop(x["title"], x["text"]), x["guess"] and not x["wrong"]
    if but:
        raise ValueError(f"nothing is told under {', '.join(but)}")
    return out


def beside(root: Path, name: str) -> dict | None:
    p = Path(root) / FOLDER / f"{name}.made.json"
    return json.loads(p.read_text()) if p.exists() else None


def _far(weald_at: Path, commit: str, level) -> dict | None:
    """Seeds of 100,000 that pass 12 km at the run's guess, by weald's own table; none before it had one."""
    source = subprocess.run(["git", "-C", str(weald_at), "show", f"{commit}:src/weald/run/national.py"], capture_output=True, text=True, check=True).stdout
    m = re.search(r"^FAR_SHARE_12KM = (\{.*?\})", source, re.M | re.S)
    return {k: v[("low", "middle", "high").index(level)] for k, v in ast.literal_eval(m[1]).items()} if m and level in ("low", "middle", "high") else None


def main():
    p = argparse.ArgumentParser(description="Keep how a run was made beside it.")
    p.add_argument("name")
    p.add_argument("--arm", type=Path, required=True)
    p.add_argument("--edges", type=Path)
    p.add_argument("--weald-at", type=Path)
    p.add_argument("--took", type=int)
    p.add_argument("--but", action="append", default=[], help="HEADING=what the run did instead")
    p.add_argument("--to", type=Path, default=Path("runs") / FOLDER)
    for k in ("weald", "wold", "began"):
        p.add_argument(f"--{k}")
    o = p.parse_args()
    a = json.loads(o.arm.read_text())
    made = dict(arm=a, weald=o.weald, wold=o.wold, began=o.began, took_s=o.took, edges=json.loads(o.edges.read_text()) if o.edges else None, far=_far(o.weald_at, o.weald, a.get("far_q")) if o.weald and o.weald_at and a.get("far") else None, but=dict(b.split("=", 1) for b in o.but))
    out = o.to / f"{o.name}.made.json"
    out.write_text(json.dumps(made, indent=1))
    print(out)


if __name__ == "__main__":
    main()
