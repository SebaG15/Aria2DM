#!/usr/bin/env bash
# Start Aria2DM Qt UI
# cd to the script's directory
cd "$(dirname "$0")"

# Execute Python app passing all arguments
exec python3 ariaflow_qt.py "$@"
