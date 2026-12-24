# /// script
# requires-python = ">=3.12"
# dependencies = ["zstandard", "numpy"]
# ///
"""landsim's water run, from its tar, as a history: peat depth, water table and kind of wetland.
uv run tools/from_landsim.py <water__run50.zarr.tar> <store.zarr> <out.npz>

The whole of landsim's ground: Britain, Ireland, the shelf while it was land, and the near coast of the continent. From
the store only the ground height is read, for shading."""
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


def height(store: Path) -> np.ndarray:
    folder = store / "static/elevation"
    m = json.loads((folder / "zarr.json").read_text())
    n = m["chunk_grid"]["configuration"]["chunk_shape"]
    if m["shape"] != [1300, 1100] or [c["name"] for c in m["codecs"]] != ["bytes", "zstd"]:
        raise ValueError(f"landsim's height is stored in a new way: {m['shape']}, {m['codecs']}")
    kind, out = np.dtype(m["data_type"]).newbyteorder("<"), np.zeros((1300, 1100), "f4")
    for p in folder.glob("c/*/*"):
        y, x = int(p.parent.name) * n[0], int(p.name) * n[1]
        c = np.frombuffer(zstandard.ZstdDecompressor().decompress(p.read_bytes(), max_output_size=n[0] * n[1] * kind.itemsize), kind).reshape(n)
        to = out[y:y + n[0], x:x + n[1]]
        to[:] = np.where(c == m["attributes"]["nodata"], 0, c * m["attributes"]["scale"])[:to.shape[0], :to.shape[1]]
    return out


if __name__ == "__main__":
    data, about = read(Path(sys.argv[1]))
    land = data["wetland_type"] != 255
    with history.Writer(Path(sys.argv[3]), years_bp=about["years_bp"], land=land, west=WEST, north=NORTH, elevation=height(Path(sys.argv[2])), cell_m=KM, title="landsim, water and peat",
                        credit=f"landsim run50, code {about['code_sha'][:7]}, settings {about['params_hash']}", faults="landsim's old model, kept to compare with. Sea and ice are drawn alike.") as w:
        w.layer(data["peat_depth"], key="peat_depth", label="Peat depth", group="Peat and water", lo=0, step=0.01, unit="m", max=4, ramp="soil", digits=2)
        w.layer(data["water_table_depth"], key="water_table", label="Depth to water in summer", group="Peat and water", lo=0, step=0.01, unit="m", max=3, ramp="dry", none=-32768, digits=2, text="Below nought the water stands above the ground.")
        w.layer(data["wetland_type"], key="wetland", label="Wetland", group="Peat and water", none=255,
                labels=["None", "Fen", "Raised bog", "Blanket bog", "Carr", "Marsh", "Saltmarsh"], colours=["#dcd9c4", "#6fa287", "#a35d6a", "#7a4a63", "#3f6f58", "#8fb7c9", "#c9a25a"])
