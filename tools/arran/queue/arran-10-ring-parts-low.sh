#!/usr/bin/env bash
# load: 6
# Mainland round Arran, parts bog, far seed low; then the seed it sends over the sea
cd arran; until [ -e seed/margin.npz ]; do sleep 30; done
C=6 ./run.sh ring parts low 1 11700 resume=true && [ -e ring-parts-low-1/frame_00000.npz ] && ./py.sh cross.py ring-parts-low-1 parts-low.npz && rm -f ring-parts-low-1/state.pkl
