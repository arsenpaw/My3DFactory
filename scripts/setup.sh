#!/usr/bin/env bash
# One-time setup: project venv with CadQuery + cairosvg, then show the active printer/plastic profile.
set -euo pipefail
cd "$(dirname "$0")/.."

if ! command -v uv >/dev/null; then
  echo "uv not found. Install it (https://docs.astral.sh/uv/) or create .venv with Python 3.11+ and: pip install cadquery cairosvg" >&2
  exit 1
fi
if [ "$(uname)" = "Darwin" ] && ! ls /opt/homebrew/lib/libcairo.* /usr/local/lib/libcairo.* >/dev/null 2>&1; then
  echo "note: cairosvg needs the cairo library. On macOS: brew install cairo" >&2
fi

[ -x .venv/bin/python ] || uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python cadquery cairosvg
.venv/bin/python -c "import cadquery, cairosvg; print('cadquery', cadquery.__version__, 'ok')"
echo
.venv/bin/python scripts/config.py
