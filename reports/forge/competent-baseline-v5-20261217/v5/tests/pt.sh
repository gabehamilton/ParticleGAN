#!/bin/sh
# Run the v5 tests on the read-only candidate checkout (fixture from tests/conftest.py), numpy/scipy pinned to the
# draw platform (as v5/py.txt).
# Usage: tests/pt.sh [pytest args...]   e.g. tests/pt.sh -m "not slow" -q
V5="$(cd "$(dirname "$0")/.." && pwd)"
CHECKOUT=/Users/gabehamilton/Documents/Codex/2026-11-10/i-m-thinking-about-what-would/work/wt-candidate-v4
cd "$V5" && PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$CHECKOUT" uv run --quiet --no-project --python 3.12.0 \
  --with-editable "$CHECKOUT" --with torch==2.15.0 --with numpy==2.5.5 --with scipy==1.18.1 --with "matplotlib>=3.8,<4" \
  --with "Pillow>=13.0.0,<14" --with "pytest>=8,<10" python -B -m pytest -p no:cacheprovider tests "$@"
