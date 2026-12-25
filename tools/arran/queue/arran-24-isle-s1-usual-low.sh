#!/usr/bin/env bash
# load: 6
# Arran at 1 km, usual bog, far seed low, seed 1
cd arran; until [ -e seed/usual-low.npz ]; do sleep 30; done
C=6 ./run.sh arran usual low 1 11700 resume=true && [ -e arran-usual-low-1/frame_00000.npz ] && rm -f arran-usual-low-1/state.pkl
