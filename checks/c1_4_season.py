"""1.4 When fires over 0.1 ha burn, by kind of ground, against the Scottish fire service's records, 2009 to 2020."""

import numpy as np
from fires import COVERS, many

CHECK = dict(id="1.4", mark="mean miss under 10 points over three kinds of ground and three seasons", data=["shares written here"], licence="Scottish Government, wildfire records, Open Government Licence", kind="spent",
             expected="fails: too flat, 15 to 25 points, spring too low, as in the average year on 22 December", levels=["full"], minutes=3)
SEASONS = {"spring": (3, 4, 5), "summer": (6, 7, 8), "winter": (11, 12, 1, 2)}
RECORD = {"open": (0.86, 0.10, 0.04), "pine": (0.64, 0.28, 0.02), "broadleaf": (0.69, 0.31, 0.00)}


def run(level, data):
    parts, miss, even = {}, [], []
    for cover in COVERS:
        month = np.array([f["month"] for f in many("lakes_fine", cover) if f["ha"] > 0.1])
        for (name, months), seen in zip(SEASONS.items(), RECORD[cover], strict=True):
            got = float(np.isin(month, months).mean())
            parts[f"{cover} {name}"] = got
            miss.append(abs(got - seen))
            even.append(abs(len(months) / 12 - seen))
        parts[f"{cover} fires"] = len(month)
    return dict(value=float(np.mean(miss)), unit="share of fires", n=len(miss), baseline=float(np.mean(even)), passed=float(np.mean(miss)) < 0.1, parts=parts,
                note="opened on 22 December 2026, so no fresh test of anything since. Lake District ground, not Scottish; the baseline spreads fires evenly over the year")
