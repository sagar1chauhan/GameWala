#!/usr/bin/env bash
# Builds gamewala-project.zip at the repo root (same rules as create_zip.py; Windows: py scripts\create_zip.py)
set -euo pipefail
cd "$(dirname "$0")/.."
python3 scripts/create_zip.py
