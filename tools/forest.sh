#!/usr/bin/env bash
# Today's forest in the viewer, by weald's preset for boxes: tools/forest.sh [wicken|lakes|breckland] [PORT]. Ctrl-C stops it.
set -euo pipefail
P="$HOME/worldtree/personal"
export WOLD_RAW_PATH="$P/wold/data/raw:$P/sim/data/raw" WOLD_OUT="$P/wold/out"
cd "$(dirname "$0")/.."
case "${1:-wicken}" in
  wicken) name=Wicken box="[555000,269000,556000,270000]" ;;
  lakes) name="Lake District" box="[331000,508000,332000,509000]" ;;
  breckland) name=Breckland box="[587000,278000,588000,279000]" ;; # dry; oak is at its most near year 200, then beech takes it
  *) echo "wicken, lakes or breckland" >&2; exit 2 ;;
esac
port="${2:-$(uv run --extra deer python -c 'import socket; s = socket.socket(); s.bind(("127.0.0.1", 0)); print(s.getsockname()[1])')}"
uv run --extra deer palimpsest serve --port "$port" &
trap 'kill $! 2>/dev/null' EXIT
at="http://127.0.0.1:$port"
until curl -sf -o /dev/null "$at/"; do kill -0 $! || exit 1; sleep 0.3; done
echo "Making $name, up to a minute the first time."
id=$(curl -sf -H "X-Viewer: 1" -d "{\"world\":\"place\",\"name\":\"$name\",\"box\":$box,\"size\":100,\"model\":\"boxes\",\"precision\":\"float32\"}" "$at/new" | sed 's/.*"id": *"\([^"]*\)".*/\1/')
echo "$at/#$id"
[ -n "${NO_BROWSER:-}" ] || open "$at/#$id"
wait
