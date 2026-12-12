#!/usr/bin/env bash
# Python 3.12+ on Linux x86_64 with a C++ compiler. Creates .venv and clones the pinned MOTIF code.
set -euo pipefail
cd "$(dirname "$0")"
python3 -m venv .venv
. .venv/bin/activate
pip install setuptools wheel
pip install torch==2.8.0 ${TORCH_INDEX:+--index-url "$TORCH_INDEX"}  # TORCH_INDEX=https://download.pytorch.org/whl/cpu: CPU-only build
pip install torch-scatter==2.1.2 --no-build-isolation   # compiles for a few minutes
pip install -r requirements.txt
if [ ! -d upstream ]; then
  git clone https://github.com/HxyScotthuang/MOTIF.git upstream
  git -C upstream checkout 30b2ff3c64892a14f1715b3e929855fc1abd2c81
fi
python -m pytest -q tests
