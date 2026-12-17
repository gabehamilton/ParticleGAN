#!/bin/sh
# H1-path parity: the v4 H1-path tests (byte copies) against the v5 modules, in v4's environment (wt-master-0181).
V5="$(cd "$(dirname "$0")/.." && pwd)"
CHECKOUT=/Users/gabehamilton/Documents/Codex/2026-11-10/i-m-thinking-about-what-would/work/wt-master-0181
cd "$V5" && PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$CHECKOUT" uv run --quiet --no-project --python 3.12 \
  --with torch==2.15.0 --with numpy --with scipy --with "matplotlib>=3.8,<4" --with "Pillow>=13.0.0,<14" \
  --with "pytest>=8,<10" python -B -m pytest -p no:cacheprovider h1tests "$@"
