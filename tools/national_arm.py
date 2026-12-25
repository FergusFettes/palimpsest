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
    20-year means, and a single tree's death by slow growth on its mean of ten (weald 4621a14 or later). Classes can not carry that mean: `one_year_deaths`."""
    model = {"climate": "yearly"} | arm.get("model", {})
    if arm.get("rep") == "individuals" and "growth_table" in model.get("mortality", ()):
        model = {"growth_mean": 10} | model
    return arm | {"model": model}


def one_year_deaths(arm: dict) -> bool:
    """Its grown trees die by a table of ten years' growth read on one year's, so too fast wherever the weather changes: goes on the run's label."""
    model = arm.get("model", {})
    return "growth_table" in model.get("mortality", ()) and not model.get("growth_mean")


def arm(driver: str, choices: dict, own: dict, change: dict | None = None) -> dict:
    change = change or {}
    if odd := sorted(set(own) - OWN):
        raise SystemExit(f"{odd} are choices, not this run's own: put them in the choices file or in the change")
    if odd := sorted(set(choices) & OWN):
        raise SystemExit(f"the choices file sets {odd}, which each run says for itself")
    if isinstance(change.get("model"), dict):  # the model block is changed key by key, not thrown away
        change = change | {"model": choices.get("model", {}) | change["model"]}
    out = choices | change | own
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
    path, choices, own, *change = sys.argv[1:]
    was, change = json.loads(Path(choices).read_text()), json.loads(change[0]) if change and change[0] else {}
    new = by_the_year(arm(Path(path).read_text(), was, json.loads(own), change))
    for k in sorted(new):
        print(f"  {k}: {json.dumps(new[k])}" + (f"   CHANGED from {json.dumps(was.get(k))}" if k in change else "   climate yearly by default" if k == "model" and "climate" not in was.get("model", {}) else ""), file=sys.stderr)
    if one_year_deaths(new):
        print("LABEL IT: grown trees die too fast in it", file=sys.stderr)
    print(json.dumps(new))
