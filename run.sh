#!/bin/bash
# Start the co-host on Mac/Linux.  ./run.sh [--dry-run | devices]
cd "$(dirname "$0")"
[ -f .env ] && set -a && . ./.env && set +a
export PYTHONPATH=src:.
if [ "$1" = "devices" ]; then exec .venv/bin/python -m cohost.devices; fi
exec .venv/bin/python -m cohost.main "$@"
