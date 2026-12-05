#!/bin/sh
# Usage: ./run.sh register_a.csv register_b.csv matches.csv
# Offline, single process, Python standard library only. See SETUP.md.
set -eu
if [ "$#" -ne 3 ]; then
  echo "usage: ./run.sh register_a.csv register_b.csv matches.csv" >&2
  exit 2
fi
DIR=$(cd "$(dirname "$0")" && pwd)
PY=${PYTHON:-}
if [ -z "$PY" ]; then
  for c in python3 python; do
    if command -v "$c" >/dev/null 2>&1; then PY=$c; break; fi
  done
fi
if [ -z "$PY" ]; then echo "error: python 3 not found (see SETUP.md)" >&2; exit 127; fi
PYTHONPATH="$DIR${PYTHONPATH:+:$PYTHONPATH}" PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 \
  exec "$PY" -B -m reconciler.main "$@"
