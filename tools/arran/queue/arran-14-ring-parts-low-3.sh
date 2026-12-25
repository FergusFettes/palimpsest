#!/usr/bin/env bash
# load: 6
# needs: margin.npz
# Mainland round Arran, parts bog, far seed low, seed 3; then the seed it sends over the sea
cd arran && C=6 ./run.sh ring parts low 3 11700 resume=true && [ -e ring-parts-low-3/frame_00000.npz ] && ./py.sh cross.py ring-parts-low-3 parts-low-3.npz && rm -f ring-parts-low-3/state.pkl
