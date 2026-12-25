#!/usr/bin/env bash
# load: 6
# Mainland round Arran, none bog, far seed high; then the seed it sends over the sea
cd arran; until [ -e seed/margin.npz ]; do sleep 30; done
C=6 ./run.sh ring none high 1 11700 resume=true && [ -e ring-none-high-1/frame_00000.npz ] && ./py.sh cross.py ring-none-high-1 none-high.npz && rm -f ring-none-high-1/state.pkl
