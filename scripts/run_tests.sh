#!/usr/bin/env bash
# Run the full SIPHI test suite.
# The core tests need only the standard library. The dashboard tests
# need FastAPI, so this script creates a virtualenv on first run and
# installs requirements.txt into it. Usage: ./scripts/run_tests.sh
set -e
cd "$(dirname "$0")/.."
if [ ! -d .venv ]; then
    python3 -m venv .venv
fi
.venv/bin/pip install -q -r requirements.txt
.venv/bin/python -m unittest discover -s tests -v
