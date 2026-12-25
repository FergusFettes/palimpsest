#!/usr/bin/env bash
# load: 6
# needs: parts-low-3.npz
# Arran at 1 km, parts bog, far seed low, seed 3, by its own mainland
cd arran && C=6 ./run.sh arran parts low 3 11700 resume=true && [ -e arran-parts-low-3/frame_00000.npz ] && rm -f arran-parts-low-3/state.pkl
