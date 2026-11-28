#!/usr/bin/env bash
# Start the family tree web server.  Builds the data first if it is missing.
set -e
cd "$(dirname "$0")"
if [ ! -f public/data/family.json ]; then
  echo "No data yet — running the build step (this converts all the photos and takes a couple of minutes)…"
  ../.venv/bin/python build.py
fi
exec python3 server.py --open "$@"
