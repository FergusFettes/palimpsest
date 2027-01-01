"""Tables of every rule and number of fire, native ranges, seed from outside, opened boxes and weald's box preset, joined to the live code: `palimpsest provenance`.
`missing` lists what has no record. The walk itself is walk.py, copied from wold."""

import csv
from pathlib import Path

from .walk import Book

HERE = Path(__file__).parent
BOOK = Book("palimpsest", ("models.fire", "models.native", "models.drift", "models.zoom", "models.boxes"), HERE / "records.yaml", not_rules={
    "models.fire": {"NEEDLE", "BROAD", "OPEN", "MONTH_DAYS", "SUB", "RING", "BETWEEN"},
    "models.boxes": {"EXPOSED"},
    "models.native": {"FAULT", "BORDER", "NORTH", "MARCH", "MINCH", "WASH", "ENGLAND", "WALES", "ATLAS"},  # pieces of REGIONS and LIMITS
})  # fmt: skip


def missing(sources: Path | None = None) -> dict[str, list]:
    """What wold's walk finds; with docs/sources.tsv, also what is cited and not listed there."""
    rec, more = BOOK.records(), {}
    rows = [(name, r) for part in ("rules", "tables") for name, r in rec[part].items()]
    if sources:
        with open(sources, newline="") as f:
            known = {r["key"] for r in csv.DictReader(f, delimiter="\t")}
        more["cited and not listed"] = sorted({k for _, r in rows for k in r["cite"]} - known)
    return BOOK.missing() | more | {"read, and no source to read": sorted(name for name, r in rows if r["read"] != "none" and not r["cite"])}


WORD, SAID = {"prior": "assumed"}, {"source": ", read there", "secondhand": ", as another gives it", "unread": ", unread", "none": ""}


def numbers() -> str:
    """docs/numbers.md"""
    rec, held = BOOK.records(), BOOK.module_tables()
    cell = lambda v: str(v).replace("|", "\\|")  # noqa: E731
    kind = lambda r: WORD.get(r["status"], r["status"]) + (SAID[r["read"]] if r["cite"] else "")  # noqa: E731
    table = lambda head, rows: ["| " + " | ".join(head) + " |", "|" + "---|" * len(head), *("| " + " | ".join(map(cell, r)) + " |" for r in rows), ""]  # noqa: E731
    count = [r for r in BOOK.tables()["count"] if r["of"] != "constants"]
    many = [[r["of"], *(r[s] for s in BOOK.statuses), sum(r[s] for s in BOOK.statuses)] for r in count]
    return "\n".join([
        "# Every number and rule that is palimpsest's own", "",
        "Fire, native ranges, seed from outside, boxes opened from a history, and how weald's box preset is asked for. Made by `palimpsest provenance` from `src/palimpsest/provenance/records.yaml` and the code; a test holds it to both. How trees grow and die, how water moves and how deer live is in the "
        "same tables of weald, wold and wights.", "",
        "**Published**: as the source has it. **Adapted**: changed from the source. **Assumed**: nobody has given it, or no source was written down. None was moved to suit a record. Sources by key are in [sources.tsv](sources.tsv).", "",
        *table(["", *(WORD.get(s, s) for s in BOOK.statuses), "all"], many),
        "## Rules", "", *table(["Rule", "As", "Kind", "From", "Note", "Numbers inside", "Where"], [
            [k, f"`{r['equation']}`", kind(r), ", ".join(r["cite"]), r["how"], "; ".join(f"{n} {w}" for n, w in r.get("numbers", {}).items()), ", ".join(f"`{c}`" for c in r["code"])] for k, r in rec["rules"].items()]),
        "## Numbers and tables", "", *table(["Name", "What", "Value", "Kind", "From"], [
            [f"`{k}`", r["what"], v if len(str(v := held[k])) < 25 else "in the code", kind(r), ", ".join(r["cite"])] for k, r in rec["tables"].items()]),
    ]).rstrip() + "\n"
