#!/usr/bin/env bash
# One approved bounded alternative: immutable seed0 plus exactly2 FPS pool-order variants.
set -euo pipefail
ROOT=${1:?Task root}
SOURCE=${2:?Source checkout}
INPUTS=${3:?Directory containing frozen A-input-v2/B-input-v2}
NOTEBOOK="$ROOT/author/cad-recode/demo.ipynb"
NOTEBOOK_SHA=$(sha256sum "$NOTEBOOK" | cut -d' ' -f1)
for seed in 1 2; do
  mkdir -p "$ROOT/results/cad-recode/fps-order-variation/seed$seed"
  for node in A B; do
    timeout --kill-after=10s 120s "$ROOT/envs/cad-recode/bin/python" \
      "$SOURCE/scripts/cloud_cad_predict.py" \
      --input "$INPUTS/$node-input-v2/input.npz" \
      --notebook "$NOTEBOOK" --notebook-sha256 "$NOTEBOOK_SHA" \
      --weights "$ROOT/weights/cad-recode-v1.5" \
      --tokenizer "$ROOT/weights/Qwen2-1.5B-tokenizer" \
      --attention eager --sampling-seed "$seed" \
      --out "$ROOT/results/cad-recode/fps-order-variation/seed$seed/$node"
  done
done
