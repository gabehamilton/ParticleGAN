#!/bin/sh
# Run the v4 test suite in the bit-exact v3 environment (fixture policy from tests/conftest.py).
# Usage: tests/pt.sh [pytest args...]   e.g. tests/pt.sh -m "not slow" -x -q
V4="$(cd "$(dirname "$0")/.." && pwd)"
CHECKOUT=/Users/gabehamilton/Documents/Codex/2026-11-10/i-m-thinking-about-what-would/work/wt-master-0181
cd "$V4" && PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$CHECKOUT" uv run --quiet --no-project --python 3.12 \
  --with torch==2.15.0 --with numpy --with scipy --with "matplotlib>=3.8,<4" --with "Pillow>=13.0.0,<14" \
  --with "pytest>=8,<10" python -B -m pytest -p no:cacheprovider "$@"
