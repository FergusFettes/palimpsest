"""Where each tree is native in Great Britain today, by broad region, so that seed from outside comes only from what grows there
by itself. Stand-alone: it needs numpy only, and takes positions on the British National Grid."""

from __future__ import annotations

import numpy as np

SOFT_M = 25_000.0  # a region's edge is this wide on each side; assumed

# Corners in km on the National Grid, running well out to sea. Drawn by hand from general geography; neighbours share corners.
FAULT = [(-100, 600), (200, 640), (229, 682), (252, 701), (277, 722), (302, 742), (318, 745), (387, 786), (800, 830)]  # the Highland Boundary Fault
BORDER = [(-100, 515), (285, 525), (300, 548), (332, 567), (360, 585), (378, 610), (400, 655), (800, 720)]
NORTH = [(-100, 420), (250, 405), (330, 385), (400, 395), (485, 415), (540, 408), (800, 408)]  # Mersey to Humber
MARCH = [(330, 385), (328, 300), (355, 240), (355, 175)]  # England and Wales
MINCH = [(-100, 770), (80, 770), (95, 845), (125, 885), (165, 920), (205, 984), (310, 984), (350, 978), (800, 975)]  # the Minch and the Pentland Firth
WASH = [(355, 175), (390, 235), (500, 262), (560, 300), (640, 335), (800, 340)]  # Severn to the Norfolk coast
REGIONS = {
    "Highlands and Inner Hebrides": [*FAULT, *reversed(MINCH)],
    "Outer Hebrides, Orkney and Shetland": [*MINCH, (800, 1400), (-100, 1400)],
    "Southern Scotland": [*BORDER, *reversed(FAULT)],
    "Northern England": [*NORTH, *reversed(BORDER)],
    "Midlands and East Anglia": [*WASH, (800, 408), (540, 408), (485, 415), (400, 395), *MARCH[:-1]],
    "South-east England": [*WASH, (800, -100), (380, -100), (380, 100)],
    "South-west England": [(355, 175), (380, 100), (380, -100), (-100, -100), (-100, 160), (285, 160)],
    "South-east Wales": [(355, 175), (355, 240), (285, 240), (285, 160)],
    "North and west Wales": [(285, 160), (285, 240), (355, 240), (328, 300), (330, 385), (250, 405), (-100, 420), (-100, 160)],
}
ENGLAND = ("Northern England", "Midlands and East Anglia", "South-east England", "South-west England")
WALES = ("South-east Wales", "North and west Wales")

ATLAS = "Plant Atlas 2020 (BSBI), species account read 22 December 2026, https://plantatlas2020.org/atlas/2cd4p9h."
# species: regions, source, the words it rests on, what is not settled. A species not listed is native throughout.
LIMITS = {
    "beech": (("South-east England", "South-east Wales"), ATLAS + "fa2", "as a native it is thought to be restricted to south-eastern England and south-eastern Wales",
              "The Atlas adds that the range has never been precisely defined."),
    "lime": ((*ENGLAND, *WALES), ATLAS + "w3q", "T. cordata is native in England and Wales", "Planting has made the exact range impossible to map. Within these regions warmth sets its limit."),
    "pine": (("Highlands and Inner Hebrides",), ATLAS + "fwn", "occurs as a native in Scotland; the native range is defined by the Caledonian Pinewood Inventory",
             "The southernmost wood is Glen Falloch (Glasgow Naturalist 23(3), 1998, p. 16), north of the Highland fault; the northernmost is in Sutherland, so the outer islands have none. The inventory itself is not read. Native today: pine once grew further out."),
    "yew": ((*ENGLAND, *WALES), "Thomas and Polwart 2003, Biological Flora of the British Isles, p. 490, https://doi.org/10.1046/j.1365-2745.2003.00783.x",
            "whether yew is native to Scotland has been debated",
            "DISPUTED, and left out of Scotland by our choice: the same page has apparently native yews from Perth and Argyll to Orkney. Its native woods are mostly on chalk and limestone, which a range cannot say; the Plant Atlas could not tell native from planted."),
}
EVERYWHERE = {  # native throughout as far as the accounts say, with what they leave open
    "ash": (ATLAS + "yxr", "In the north of Scotland the Atlas has it native on limestone only."),
    "holly": (ATLAS + "yp2", "Planting has hidden its native range."), "oak": (ATLAS + "vse", "Both oaks. The exact range of Quercus robur cannot be drawn."),
    "elm": (ATLAS + "25t", ""), "alder": (ATLAS + "v6v", ""), "hazel": (ATLAS + "r9", ""), "aspen": (ATLAS + "vrf", ""), "juniper": (ATLAS + "8r1", ""),
    "rowan": (ATLAS + "w2c", ""), "birch": (ATLAS + "bmf", ""), "willow": (ATLAS + "1ss", ""),
}


def _inside(x, y, corners):
    """How far each point lies inside a region, m; negative outside."""
    p = np.array(corners, float) * 1000
    q = np.roll(p, -1, 0)
    near, odd = np.full(np.shape(x), np.inf), np.zeros(np.shape(x), bool)
    for (ax, ay), (bx, by) in zip(p, q, strict=True):
        dx, dy = bx - ax, by - ay
        t = np.clip(((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy), 0, 1)
        near = np.minimum(near, np.hypot(x - ax - t * dx, y - ay - t * dy))
        if ay != by:
            odd ^= ((ay > y) != (by > y)) & (x < ax + (y - ay) * dx / dy)
    return np.where(odd, near, -near)


def regions(x, y) -> dict:
    """Share of each region at points on the National Grid (m): 1 well inside, 0 well outside, falling evenly over the edge."""
    w = {k: np.clip(0.5 + 0.5 * _inside(x, y, c) / SOFT_M, 0, 1) for k, c in REGIONS.items()}
    total = np.maximum(sum(w.values()), 1e-9)
    return {k: v / total for k, v in w.items()}


def share(x, y, taxa) -> np.ndarray:
    """How native each species is at each point, 0 to 1, (..., species)."""
    r = regions(np.asarray(x, float), np.asarray(y, float))
    one = np.ones(np.shape(x))
    return np.stack([sum(r[k] for k in LIMITS[t][0]) if t in LIMITS else one for t in taxa], -1)
