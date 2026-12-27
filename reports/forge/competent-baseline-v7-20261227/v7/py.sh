#!/bin/sh
# v7 production drivers under the pinned interpreter (the v6/py.txt line, never eval'd; R0 pins its
# environment and environment_files, and preflight refuses any other interpreter). Offline, python -B.
# Usage: v7/py.sh v7/declarations/make_declarations_v7.py <step> [args...]   (paths relative to the caller's cwd)
CHECKOUT=/path/to/work/wt-candidate-v6
UV_OFFLINE=1 PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$CHECKOUT" exec uv run --offline --quiet --no-project \
  --python 3.12.0 --with-editable "$CHECKOUT" --with torch==2.15.0 --with numpy==2.5.5 --with scipy==1.18.1 \
  --with "matplotlib>=3.8,<4" --with "Pillow>=13.0.0,<14" python -B "$@"
