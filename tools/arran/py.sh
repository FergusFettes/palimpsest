#!/usr/bin/env bash
cd wold; export WOLD_OUT=out WOLD_RAW_PATH=raw JAX_PLATFORMS=cpu
exec uv run --project weald-fine --no-sync --with-editable wold --with-editable weald-petform python "$@"
