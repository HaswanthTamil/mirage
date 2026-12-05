#!/usr/bin/env bash
# Run the full evaluation-engine test suite.
#
# Usage:
#   scripts/test.sh                 # quiet suite
#   scripts/test.sh -v              # verbose
#   scripts/test.sh tests/test_api.py -k retry
#   PYTHON=python3.12 scripts/test.sh
set -euo pipefail
cd "$(dirname "$0")/.."

PYTHON="${PYTHON:-.venv/bin/python}"
if [ ! -x "$PYTHON" ]; then
  PYTHON="${PYTHON_FALLBACK:-python3}"
fi

echo "Running tests with $PYTHON"
"$PYTHON" -m compileall -q app scripts tests
exec "$PYTHON" -m pytest -q "$@"
