#!/usr/bin/env bash
# run.sh KIND GROUND FAR SEED YEARS [key=json ...]
cd arran; A=$(python3 arm.py "$@") || exit 1
export WOLD_OUT=out WOLD_RAW_PATH=raw JAX_PLATFORMS=cpu NPROC=${C:-4} OMP_NUM_THREADS=${C:-4} NUMBA_NUM_THREADS=${C:-4} PYTHONUNBUFFERED=1
cd wold; exec uv run --project weald-fine --no-sync --with-editable wold --with-editable weald-petform python -I wold_national.py "$A"
