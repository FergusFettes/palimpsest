"""1.3 How large fires in the open grow, against England's upland wildfires, 2009-10 to 2020-21."""

import numpy as np
from fires import many

CHECK = dict(id="1.3", mark="share under 1 ha within 10 points of the record's 91.8 %, on both grounds", data=["shares written here"], licence="Forestry Commission 2023, Open Government Licence", kind="spent",
             expected="fails: 60 to 75 % under 1 ha, as in the average year on 22 December", levels=["full"], minutes=3)
SMALL, LARGE, MEAN = 0.918, 0.02, 8.0  # upland: under 1 ha; 50 ha and more; ha, 20,000 in 2,494 fires


def run(level, data):
    parts, off = {}, []
    for place in ("lakes_fine", "humber_fine"):
        ha = np.array([f["ha"] for f in many(place, "open")])
        parts |= {f"{place} under 1 ha": float((ha < 1).mean()), f"{place} 50 ha up": float((ha >= 50).mean()), f"{place} mean ha": float(ha.mean()), f"{place} fires": len(ha)}
        off.append(abs(float((ha < 1).mean()) - SMALL))
    return dict(value=max(off), unit="share of fires", n=2, passed=max(off) < 0.1, parts=parts,
                note=f"record: {LARGE:.0%} of 50 ha up, mean {MEAN:g} ha. The record holds only fires the brigades were called to, and the model has no one who puts fires out")
