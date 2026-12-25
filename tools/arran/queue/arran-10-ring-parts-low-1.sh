#!/usr/bin/env bash
# load: 6
# needs: margin.npz
# Mainland round Arran, parts bog, far seed low, seed 1; then the seed it sends over the sea
cd arran && C=6 ./run.sh ring parts low 1 11700 resume=true && [ -e ring-parts-low-1/frame_00000.npz ] && ./py.sh cross.py ring-parts-low-1 parts-low-1.npz && rm -f ring-parts-low-1/state.pkl
