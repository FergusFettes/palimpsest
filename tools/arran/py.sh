#!/usr/bin/env bash
cd ${SCRATCH:?}/arran/wold; export WOLD_OUT=${SCRATCH:?}/arran/out WOLD_RAW_PATH=${WOLD_AT:?}/data/raw JAX_PLATFORMS=cpu
exec uv run --project ${TREES:?}/weald-fine --no-sync --with-editable ${SCRATCH:?}/arran/wold --with-editable ${TREES:?}/weald-petform python "$@"
