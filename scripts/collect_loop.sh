#!/bin/sh
# Usage: collect_loop.sh START END. Passes, then quiet-moment controls. Safe to restart.
cd "$(dirname "$0")/.." || exit 1
python scripts/collect.py "$1" "$2" >> data/collect.log 2>&1
python scripts/ghosts.py "$1" "$2" >> data/collect.log 2>&1
tail -1 data/collect.log
