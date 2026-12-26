#!/usr/bin/env bash
# run.sh KIND GROUND FAR SEED YEARS [key=json ...]
cd ${SCRATCH:?}/arran; A=$(python3 arm.py "$@") || exit 1
export WOLD_OUT=${SCRATCH:?}/arran/out WOLD_RAW_PATH=${WOLD_AT:?}/data/raw JAX_PLATFORMS=cpu NPROC=${C:-4} OMP_NUM_THREADS=${C:-4} NUMBA_NUM_THREADS=${C:-4} PYTHONUNBUFFERED=1
cd ${SCRATCH:?}/arran/wold; exec uv run --project ${TREES:?}/weald-fine --no-sync --with-editable ${SCRATCH:?}/arran/wold --with-editable ${TREES:?}/weald-petform python -I ${TREES:?}/weald-petform/bench_box/wold_national.py "$A"
