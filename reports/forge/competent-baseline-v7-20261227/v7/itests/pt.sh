#!/bin/sh
# v7 phase-A itests: the v6/py.txt interpreter (wt-candidate-v6, read only) + pytest, offline, python -B.
# Usage: v7/itests/pt.sh [pytest args...]   e.g. v7/itests/pt.sh -q -m "not slow"
V7="$(cd "$(dirname "$0")/.." && pwd)"
CHECKOUT=/path/to/work/wt-candidate-v6
cd "$V7" && UV_OFFLINE=1 PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$CHECKOUT" uv run --offline --quiet --no-project \
  --python 3.12.0 --with-editable "$CHECKOUT" --with torch==2.15.0 --with numpy==2.5.5 --with scipy==1.18.1 \
  --with "matplotlib>=3.8,<4" --with "Pillow>=13.0.0,<14" --with "pytest>=8,<10" \
  python -B -m pytest -p no:cacheprovider itests "$@"
