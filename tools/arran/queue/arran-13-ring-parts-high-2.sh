#!/usr/bin/env bash
# load: 6
# needs: margin.npz
# Mainland round Arran, parts bog, far seed high, seed 2; then the seed it sends over the sea
cd arran && C=6 ./run.sh ring parts high 2 11700 resume=true && [ -e ring-parts-high-2/frame_00000.npz ] && ./py.sh cross.py ring-parts-high-2 parts-high-2.npz && rm -f ring-parts-high-2/state.pkl
