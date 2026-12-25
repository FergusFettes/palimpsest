#!/usr/bin/env bash
# load: 0
# needs: frame_00000.npz frame_00000.npz frame_00000.npz frame_00000.npz frame_00000.npz frame_00000.npz frame_00000.npz frame_00000.npz
# Arran's table, when all eight islands are done
cd arran && ./py.sh table.py > arran-first.md; cat arran-first.md
