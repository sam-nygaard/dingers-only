#!/bin/bash
# The morning run: pull new data, rebuild the CSVs, grab any new photos.
set -euo pipefail
cd "$(dirname "$0")/.."

.venv/bin/python pipeline/pull.py
.venv/bin/python pipeline/export.py
.venv/bin/python pipeline/headshots.py
