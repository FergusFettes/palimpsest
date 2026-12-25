#!/usr/bin/env bash
# load: 6
# Arran at 1 km, parts bog, far seed high, seed 2
cd arran; until [ -e seed/parts-high.npz ]; do sleep 30; done
C=6 ./run.sh arran parts high 2 11700 resume=true && [ -e arran-parts-high-2/frame_00000.npz ] && rm -f arran-parts-high-2/state.pkl
