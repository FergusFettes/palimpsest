#!/usr/bin/env bash
# load: 6
# needs: usual-low-1.npz
# Arran at 1 km, usual bog, far seed low, seed 1, by its own mainland
cd arran && C=6 ./run.sh arran usual low 1 11700 resume=true && [ -e arran-usual-low-1/frame_00000.npz ] && rm -f arran-usual-low-1/state.pkl
