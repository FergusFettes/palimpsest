#!/usr/bin/env bash
# seam.sh [pytest arguments]: the tests against weald, wold and wights as they stand beside this repo, not at our pins.
# By hand, and before a pin moves. THREE is the folder that holds the three.
set -eu
here=$(cd "$(dirname "$0")/.." && pwd); three=${THREE:-$here/..}
for r in weald wold wights; do echo "$r $(git -C "$three/$r" describe --always --dirty)" >&2; done
export PYTHONDONTWRITEBYTECODE=1 NUMBA_CACHE_DIR=${NUMBA_CACHE_DIR:-$HOME/.cache/palimpsest-seam}  # nothing is written into the three
[ $# -gt 0 ] || set -- tests/seam.py
cd "$here" && exec uv run --no-sync --with-editable "$three/weald" --with-editable "$three/wold" --with-editable "$three/wights" pytest -q -p no:cacheprovider "$@"
