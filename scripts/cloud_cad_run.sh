#!/usr/bin/env bash
# Exactly the two frozen Goal54 clouds, code-only inference.
set -euo pipefail
ROOT=${1:?Task root}
SOURCE=${2:?Source checkout containing scripts}
INPUTS=${3:?Directory containing A-input-v2 and B-input-v2}
NOTEBOOK="$ROOT/author/cad-recode/demo.ipynb"
NOTEBOOK_SHA=$(sha256sum "$NOTEBOOK" | cut -d' ' -f1)
mkdir -p "$ROOT/results/cad-recode"
for node in A B; do
  timeout --kill-after=20s 900s "$ROOT/envs/cad-recode/bin/python" \
    "$SOURCE/scripts/cloud_cad_predict.py" \
    --input "$INPUTS/$node-input-v2/input.npz" \
    --notebook "$NOTEBOOK" --notebook-sha256 "$NOTEBOOK_SHA" \
    --weights "$ROOT/weights/cad-recode-v1.5" \
    --tokenizer "$ROOT/weights/Qwen2-1.5B-tokenizer" --attention eager \
    --out "$ROOT/results/cad-recode/$node"
done
