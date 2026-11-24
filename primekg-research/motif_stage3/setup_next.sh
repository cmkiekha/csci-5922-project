#!/usr/bin/env bash
set -euo pipefail
python -m pip install torch==2.8.0 --index-url https://download.pytorch.org/whl/cpu
python -m pip install torch-scatter==2.1.2 torch-sparse==0.6.18 --only-binary=:all: -f https://data.pyg.org/whl/torch-2.8.0+cpu.html
python -m pip install torch-geometric==2.4.0 numpy==2.3.5 scipy==1.17.0 pandas==2.2.3 scikit-learn==1.8.0 matplotlib==3.10.8 easydict pyyaml requests tqdm psutil
if [ ! -d upstream/.git ]; then
  git clone https://github.com/HxyScotthuang/MOTIF.git upstream
fi
git -C upstream checkout 30b2ff3c64892a14f1715b3e929855fc1abd2c81
python operator_checks.py
python next_stage.py checks
