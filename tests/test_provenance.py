"""Every number has a source or is called assumed, and the files shared with wold are as wold has them."""

import hashlib
from pathlib import Path

import yaml

import palimpsest
from palimpsest import cards, provenance

SRC, ROOT = Path(palimpsest.__file__).parent, Path(__file__).parents[1]
COPIED = {"provenance/walk.py": "99482bd7565cbc79d08968ce579bec30886d6e182c57a01ad418bfd96a3e3f32",  # wold 7b3c355
          "cards.py": "f57a20e732261e2181a67a16e7bdd432c078ae0fd8cc929044e4307b9b788201"}  # wold ad5c640  # fmt: skip


def test_every_number_has_a_record():
    assert not {k: v for k, v in provenance.missing(ROOT / "docs/sources.tsv").items() if v}


def test_the_page_of_numbers_is_made_from_the_records():
    assert provenance.numbers() == (ROOT / "docs/numbers.md").read_text(), "run `uv run palimpsest provenance`"


def test_a_number_without_a_record_is_told(tmp_path, monkeypatch):
    rec = provenance.BOOK.records()
    del rec["rules"]["how long a fire burns"]["numbers"][240], rec["tables"]["models.fire.CREEP"]
    rec["rules"]["how native, by place"]["cite"] = ["nobody"]
    (tmp_path / "records.yaml").write_text(yaml.safe_dump(rec))
    monkeypatch.setattr(provenance, "BOOK", provenance.Book(**(provenance.BOOK.__dict__ | {"records_file": tmp_path / "records.yaml"})))
    got = provenance.missing(ROOT / "docs/sources.tsv")
    assert got["numbers with no record"] == ["models.fire.minutes: 240"] and got["tables with no record"] == ["models.fire.CREEP"]
    assert got["cited and not listed"] == ["nobody"]


def test_shared_files_are_as_wold_has_them():
    for name, mark in COPIED.items():
        assert hashlib.sha256((SRC / name).read_bytes()).hexdigest() == mark, f"{name}: change it in wold, then copy it"


def test_every_check_is_listed_and_readable():
    listed = {i: c for card in yaml.safe_load((ROOT / "checks/cards.yaml").read_text()).values() for i, c in card["checks"].items()}
    found = {cards.load(p).CHECK["id"] for p in (ROOT / "checks").glob("c[0-9]*_*.py")}
    assert found == {i for i, c in listed.items() if not c.get("parked") and not c.get("void")}
