#!/usr/bin/env bash
# load: 6
# Mainland round Arran, usual bog, far seed high; then the seed it sends over the sea
cd arran; until [ -e seed/margin.npz ]; do sleep 30; done
C=6 ./run.sh ring usual high 1 11700 resume=true && [ -e ring-usual-high-1/frame_00000.npz ] && ./py.sh cross.py ring-usual-high-1 usual-high.npz && rm -f ring-usual-high-1/state.pkl
