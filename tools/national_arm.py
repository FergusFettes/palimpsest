"""One run's settings for weald's national driver: a shared file of choices, plus this run's own keys.
python tools/national_arm.py DRIVER.py CHOICES.json '{"label": ..., "years": ...}'  -> the arm, one line; the settings by name on stderr.
Refused: a key the driver never reads, and a run's own key that would quietly change a choice."""
import json
import re
import sys
from pathlib import Path

OWN = {"label", "seed", "years", "start", "bounds", "block", "state_copy"}  # what a run may say for itself without it being a choice


def keys_read(driver: str) -> set[str]:
    return set(re.findall(r"""\barm(?:\.get\(|\[)["'](\w+)["']""", driver)) | set(re.findall(r"""["'](\w+)["'] (?:not )?in arm\b""", driver))


def by_the_year(arm: dict) -> dict:
    """The driver deals a new weather every year, so what was counted over years is read over years, unless the run names it itself: frost and lime's seed on
    20-year means, and death by slow growth on a mean of ten (weald aaea57d or later; single trees from 4621a14)."""
    model = {"climate": "yearly"} | arm.get("model", {})
    if "growth_table" in model.get("mortality", ()):
        model = {"growth_mean": 10} | model
    return arm | {"model": model}


def one_year_deaths(arm: dict) -> bool:
    """Its grown trees die by a table of ten years' growth read on one year's, so too fast wherever the weather changes: goes on the run's label."""
    model = arm.get("model", {})
    return "growth_table" in model.get("mortality", ()) and not model.get("growth_mean")


BOGS = {"usual": "peat-nation-68f4a91/nation-washes-3.0-lakes.npz", "working": "bogs-in-parts-68f4a91/sixteenth-warmth.npz"}  # the two bounds of peat in wet ground: usual the wet one, working the dry


def bog_file(choices: dict, change: dict, word: str) -> str:
    """The set grown on the same ground as the inputs: peat-nation-68f4a91-before is the ground before peat and silt (wold 706a457 or later), and wold refuses a mixed pair."""
    folder, name = BOGS[word].split("/")
    before = str((choices | change).get("inputs", "")).split("/")[0].endswith("-before")
    return f"{folder}{'-before' if before else ''}/{name}"


def with_bogs(choices: dict, change: dict, word: str) -> dict:
    """The change with the bog file the word names. Refused: a choices file or a change that names another, and none named at all."""
    if word not in BOGS:
        raise SystemExit("name the bogs: BOGS=usual (the wet bound) or BOGS=working (the dry bound); show both")
    file = bog_file(choices, change, word)
    for where, d in (("the choices file", choices), ("EXTRA", change)):
        if d.get("run", file) != file:
            raise SystemExit(f"BOGS={word} is {file}, but {where} names {d['run']}")
    return change | {"run": file}


def named_end(new: dict) -> None:
    m = new.get("model", {})
    if m.get("drought_form") == "line" and m.get("drought_end") not in ("kind", "hard"):
        raise SystemExit("the drought line has two ends and no middle: DROUGHT=hard or DROUGHT=kind")


def arm(driver: str, choices: dict, own: dict, change: dict | None = None) -> dict:
    change = change or {}
    if odd := sorted(set(own) - OWN):
        raise SystemExit(f"{odd} are choices, not this run's own: put them in the choices file or in the change")
    if odd := sorted(set(choices) & OWN):
        raise SystemExit(f"the choices file sets {odd}, which each run says for itself")
    if isinstance(change.get("model"), dict):  # the model block is changed key by key, not thrown away
        change = change | {"model": choices.get("model", {}) | change["model"]}
    out = choices | change | own
    if out.get("model", {}).get("growth_budget") == "light" and "sunshine" not in out.get("mapground", {}):
        raise SystemExit("growth_budget light needs mapground's sunshine named: true, each square's own light, or false, one 9.84 MJ for all")
    if odd := sorted(set(out) - keys_read(driver)):
        raise SystemExit(f"the driver does not read {odd}")
    return out


if __name__ == "__main__":
    if sys.argv[1:2] == ["--by-the-year"]:  # an arm written by hand, on stdin
        new = by_the_year(json.load(sys.stdin))
        if one_year_deaths(new):
            print("LABEL IT: grown trees die too fast in it", file=sys.stderr)
        print(json.dumps(new))
        sys.exit(0)
    word = sys.argv.pop()[7:] if sys.argv[-1].startswith("--bogs=") else None
    end = sys.argv.pop()[10:] if sys.argv[-1].startswith("--drought=") else ""
    path, choices, own, *change = sys.argv[1:]
    was, change = json.loads(Path(choices).read_text()), json.loads(change[0]) if change and change[0] else {}
    if end:
        change = change | {"model": change.get("model", {}) | {"drought_end": end}}
    change = change if word is None else with_bogs(was, change, word)
    new = by_the_year(arm(Path(path).read_text(), was, json.loads(own), change))
    named_end(new)
    for k in sorted(new):
        print(f"  {k}: {json.dumps(new[k])}" + (f"   CHANGED from {json.dumps(was.get(k))}" if k in change else "   climate yearly by default" if k == "model" and "climate" not in was.get("model", {}) else ""), file=sys.stderr)
    if one_year_deaths(new):
        print("LABEL IT: grown trees die too fast in it", file=sys.stderr)
    print(json.dumps(new))
