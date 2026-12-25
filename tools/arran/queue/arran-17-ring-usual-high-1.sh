#!/usr/bin/env bash
# load: 6
# needs: margin.npz
# Mainland round Arran, usual bog, far seed high, seed 1; then the seed it sends over the sea
cd arran && C=6 ./run.sh ring usual high 1 11700 resume=true && [ -e ring-usual-high-1/frame_00000.npz ] && ./py.sh cross.py ring-usual-high-1 usual-high-1.npz && rm -f ring-usual-high-1/state.pkl
