#!/usr/bin/env bash
# load: 6
# Mainland round Arran, none bog, far seed low; then the seed it sends over the sea
cd arran; until [ -e seed/margin.npz ]; do sleep 30; done
C=6 ./run.sh ring none low 1 11700 resume=true && [ -e ring-none-low-1/frame_00000.npz ] && ./py.sh cross.py ring-none-low-1 none-low.npz && rm -f ring-none-low-1/state.pkl
