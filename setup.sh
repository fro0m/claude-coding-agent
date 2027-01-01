#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
# Verify Python, create a project-local environment and install pinned dependencies.
python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3,11) else "Use Python 3.11 or newer")'
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m pip check
echo 'Ready. Start the client with ./run.sh'
