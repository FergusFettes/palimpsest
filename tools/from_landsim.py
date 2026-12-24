# /// script
# requires-python = ">=3.12"
# dependencies = ["zstandard", "numpy"]
# ///
"""landsim's water run, from its tar, as a history: peat depth, water table and kind of wetland.
uv run tools/from_landsim.py <water__run50.zarr.tar> <britain.npz, from tools/mask.py> <out.npz>

Only cells that are Great Britain on wold's map are kept, so Ireland, the shelf and the continent are left out."""
import importlib.util
import json
import sys
import tarfile
from pathlib import Path

import numpy as np
import zstandard

spec = importlib.util.spec_from_file_location("history", Path(__file__).parents[1] / "src/palimpsest/history.py")
history = importlib.util.module_from_spec(spec)
spec.loader.exec_module(history)
WEST, NORTH, KM = -250_000, 1_240_000, 1000  # landsim's regions/britain.yaml
WANT = {"peat_depth": "<u2", "water_table_depth": "<i2", "wetland_type": "u1"}


def read(tar: Path) -> tuple[dict, dict]:
    data, about, unzip = {}, {}, zstandard.ZstdDecompressor()
    fill = {"peat_depth": 0, "water_table_depth": -32768, "wetland_type": 255}
    with tarfile.open(tar) as T:
        for m in T:
            p = m.name.split("/")
            if p[-1].startswith("._") or not m.isfile():
                continue
            if p[-2:] == ["run50.zarr", "zarr.json"]:
                about = json.loads(T.extractfile(m).read())["attributes"]
            elif len(p) == 7 and p[2] in WANT and p[3] == "c":
                k, (t, y, x) = p[2], map(int, p[4:])
                if k not in data:
                    data[k] = np.full((118, 1300, 1100), fill[k], WANT[k])
                c = np.frombuffer(unzip.decompress(T.extractfile(m).read(), max_output_size=256 * 256 * 2), WANT[k]).reshape(256, 256)
                to = data[k][t, y * 256:(y + 1) * 256, x * 256:(x + 1) * 256]
                to[:] = c[:to.shape[0], :to.shape[1]]
    return data, about


if __name__ == "__main__":
    data, about = read(Path(sys.argv[1]))
    with np.load(sys.argv[2]) as m:
        gb, west, north = m["land"], int(m["west"]), int(m["north"])
    r, c = (NORTH - north) // KM, (west - WEST) // KM
    cut = lambda a: a[:, r:r + gb.shape[0], c:c + gb.shape[1]]
    data = {k: cut(v) for k, v in data.items()}
    land = gb & (data["wetland_type"] != 255)
    with history.Writer(Path(sys.argv[3]), years_bp=about["years_bp"], land=land, west=west, north=north, cell_m=KM, title="landsim, water and peat",
                        credit=f"landsim run50, code {about['code_sha'][:7]}, settings {about['params_hash']}", faults="landsim's old model, kept to compare with.") as w:
        w.layer(data["peat_depth"], key="peat_depth", label="Peat depth", group="Peat and water", lo=0, step=0.01, unit="m", max=4, ramp="soil", digits=2)
        w.layer(data["water_table_depth"], key="water_table", label="Depth to water in summer", group="Peat and water", lo=0, step=0.01, unit="m", max=3, ramp="dry", none=-32768, digits=2, text="Below nought the water stands above the ground.")
        w.layer(data["wetland_type"], key="wetland", label="Wetland", group="Peat and water", none=255,
                labels=["None", "Fen", "Raised bog", "Blanket bog", "Carr", "Marsh", "Saltmarsh"], colours=["#dcd9c4", "#6fa287", "#a35d6a", "#7a4a63", "#3f6f58", "#8fb7c9", "#c9a25a"])
