"""Finding a place in Britain by name or grid reference. Names are Ordnance Survey open data."""

from __future__ import annotations

import csv
import gzip
import io
import json
import re
import threading
import unicodedata
import zipfile
from pathlib import Path

from .cuts import HOME
from .scenery import NAMES, RAW

# kind in the file: (what the page calls it, how early it comes among equal matches)
KINDS = {"City": ("city", 9), "Town": ("town", 8), "Island": ("island", 7), "Hill Or Mountain Ranges": ("hills", 7), "Valley": ("valley", 6), "Inland Water": ("water", 6),
         "Village": ("village", 6), "Hill Or Mountain": ("hill", 5), "Tidal Water": ("sea loch or estuary", 5), "Estuary": ("estuary", 5), "Bay": ("bay", 4), "Hamlet": ("hamlet", 4),
         "Other Landcover": ("land", 4), "Wetland": ("wetland", 4), "Woodland Or Forest": ("wood", 3), "Other Settlement": ("settlement", 3), "Suburban Area": ("suburb", 3),
         "Coastal Headland": ("headland", 3), "Cirque Or Hollow": ("corrie or hollow", 3), "Beach": ("beach", 2), "Other Coastal Landform": ("coast", 2), "Waterfall": ("waterfall", 2),
         "Cliff Or Slope": ("slope", 2), "Other Landform": ("landform", 2)}
LETTERS = "ABCDEFGHJKLMNOPQRSTUVWXYZ"
_lock, _index = threading.Lock(), {}


def fold(s: str) -> str:
    s = unicodedata.normalize("NFKD", s.casefold())
    return re.sub(r"[^a-z0-9]+", " ", "".join(c for c in s if not unicodedata.combining(c)).replace("'", "").replace("’", "")).strip()


def _read(raw: Path) -> list:
    out = {}
    with zipfile.ZipFile(raw / NAMES) as z:
        for f in z.namelist():
            if not (f.startswith("Data/") and f.endswith(".csv")):
                continue
            for r in csv.reader(io.TextIOWrapper(z.open(f), "utf-8-sig")):
                if r[7] not in KINDS:
                    continue
                x, y = float(r[8]), float(r[9])
                size = max(float(r[14]) - float(r[12]), float(r[15]) - float(r[13])) if r[12] and r[14] else 0
                k = (r[2], r[7], int(x) // 3000, int(y) // 3000)
                if k not in out or out[k][6] < size:
                    out[k] = [r[2], r[4], r[7], r[24] or r[21] or r[27], round(x), round(y), round(size)]
    return list(out.values())


def index(raw=RAW, home=HOME) -> list:
    """Every named place that is not a road, a postcode or a building. Read once from the 100 MB file, then kept."""
    with _lock:
        if not _index:
            kept = Path(home) / "places-1.json.gz"
            if kept.exists():
                rows = json.loads(gzip.decompress(kept.read_bytes()))
            elif (raw / NAMES).exists():
                rows = _read(raw)
                kept.parent.mkdir(parents=True, exist_ok=True)
                part = kept.with_suffix(".part")
                part.write_bytes(gzip.compress(json.dumps(rows).encode(), 3))
                part.rename(kept)
            else:
                rows = []
            _index["rows"] = [(fold(r[0]), fold(r[1]), *r) for r in rows]
        return _index["rows"]


def grid_ref(s: str) -> tuple[int, int, int] | None:
    """(x, y, size) of the middle of a grid reference: NH, NH22, NH 215 228, or 221500 822800."""
    s = s.upper().strip()
    if m := re.fullmatch(r"(\d{6})[ ,]+(\d{6,7})", s):
        return int(m[1]), int(m[2]), 0
    m = re.fullmatch(r"([A-HJ-Z]{2})((?:\d\d){0,5})", s.replace(" ", ""))
    if not m:
        return None
    i, j = (LETTERS.index(c) for c in m[1])
    e, n = (i - 2) % 5 * 5 + j % 5, 19 - i // 5 * 5 - j // 5
    if not (0 <= e < 7 and 0 <= n < 13):
        return None
    d = len(m[2]) // 2
    size = 10 ** (5 - d)
    return e * 100_000 + int(m[2][:d] or 0) * size + size // 2, n * 100_000 + int(m[2][d:] or 0) * size + size // 2, size


def find(text: str, most=12, rows=None) -> list[dict]:
    q = fold(text)
    out = []
    if (g := grid_ref(text)) and g[2] <= 10_000:
        out.append(dict(n=text.upper().strip(), kind="grid reference", area="", x=g[0], y=g[1], size=g[2]))
    if len(q) < 2:
        return out
    hits = []
    for a, b, n, alt, kind, area, x, y, size in index() if rows is None else rows:
        if q in a or q in b:
            s = max(4 if q == t else 3 if t.startswith(q + " ") else 2 if t.startswith(q) else 1 if " " + q in t else 0 for t in (a, b) if q in t)
            hits.append((-s, -KINDS[kind][1], -size, n, alt, kind, area, x, y))
    for s, _, size, n, alt, kind, area, x, y in sorted(hits)[:most]:
        out.append(dict(n=n, alt=alt, kind=KINDS[kind][0], area=area, x=x, y=y, size=-size))
    return out[:most]
