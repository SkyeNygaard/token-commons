#!/usr/bin/env bash
# Re-creates this study's tables into the folder given. Run from the top of the project.
set -euo pipefail
python3 "$(dirname "$0")/make_pairs.py" "$1"
