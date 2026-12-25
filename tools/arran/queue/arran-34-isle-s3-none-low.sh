#!/usr/bin/env bash
# load: 6
# Arran at 1 km, none bog, far seed low, seed 3
cd arran; until [ -e seed/none-low.npz ]; do sleep 30; done
C=6 ./run.sh arran none low 3 11700 resume=true && [ -e arran-none-low-3/frame_00000.npz ] && rm -f arran-none-low-3/state.pkl
