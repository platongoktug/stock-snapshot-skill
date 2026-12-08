#!/bin/sh
# Double-click on macOS (or run: sh start.command) to open the app window.
cd "$(dirname "$0")" || exit 1
exec python3 scripts/app.py --window "$@"
