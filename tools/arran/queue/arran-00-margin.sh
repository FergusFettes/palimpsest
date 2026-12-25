#!/usr/bin/env bash
# load: 1
# Seed on the margins of Arran's ring, dated by all Britain's own run; waits for that run
cd arran; O=britain-singles-1.out
until grep -q "frames kept in" $O; do sleep 60; done
D=$(grep -o "frames kept in [^)]*" $O | tail -1 | cut -c16-); exec ./py.sh margin.py "$D" margin.npz
