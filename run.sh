#!/bin/bash
# Start the co-host on Mac/Linux.  ./run.sh [--dry-run | devices]
cd "$(dirname "$0")"
[ -f .env ] && set -a && . ./.env && set +a
export PYTHONPATH=src:.
if [ "$1" = "devices" ]; then exec .venv/bin/python -m cohost.devices; fi
if [ "$1" = "eval" ]; then exec .venv/bin/python evals/talk.py; fi
exec .venv/bin/python -m cohost.main "$@"
