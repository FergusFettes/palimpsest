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
    path, choices, own, *change = sys.argv[1:]
    was, change = json.loads(Path(choices).read_text()), json.loads(change[0]) if change and change[0] else {}
    new = arm(Path(path).read_text(), was, json.loads(own), change)
    for k in sorted(new):
        print(f"  {k}: {json.dumps(new[k])}" + (f"   CHANGED from {json.dumps(was.get(k))}" if k in change else ""), file=sys.stderr)
    print(json.dumps(new))
