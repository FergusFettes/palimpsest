#!/usr/bin/env bash
# load: 1
# Arran's table, when all 18 are done or 3 days have gone
cd arran; for i in $(seq 4320); do [ "$(ls -d arran-{none,parts,usual}-{low,high}-{1,2,3}/frame_00000.npz 2>/dev/null | wc -l)" -ge 18 ] && break; sleep 60; done
./py.sh table.py > arran-first-18.md; cat arran-first-18.md
