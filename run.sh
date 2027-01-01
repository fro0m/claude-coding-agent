#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
# Run Qt in the project environment without changing your login shell.
if [[ ! -x .venv/bin/python ]]; then
    echo 'Run bash setup.sh first.' >&2
    exit 1
fi
exec .venv/bin/python main.py "$@"
