#!/usr/bin/env bash
# Frozen explicit raw-point prompts, never native GT-forward evaluation.
set -euo pipefail
ROOT=${1:?Task root}
SOURCE=${2:?Source checkout containing scripts}
INPUTS=${3:?Directory containing A-input-v2 and B-input-v2}
echo '3fbd79237677ae91e3e1925067b84b2a4a1e3103e3e9796c9c41cb2d3a0989fe  '"$INPUTS/A-input-v2/prompts.json" | sha256sum -c -
echo 'cd233a32f9f16157167ce741e2ad7ad45c7cbdb464e01d4e294307e3ed2629b0  '"$INPUTS/B-input-v2/prompts.json" | sha256sum -c -
mkdir -p "$ROOT/results/point-sam"
for node in A B; do
  timeout --kill-after=20s 900s "$ROOT/envs/point-sam/bin/python" \
    "$SOURCE/scripts/cloud_surfaces_predict.py" \
    --input "$INPUTS/$node-input-v2/input.npz" \
    --author "$ROOT/author/Point-SAM" \
    --weights "$ROOT/weights/Point-SAM/model.safetensors" \
    --prompts "$INPUTS/$node-input-v2/prompts.json" \
    --prompt-mode legacy-multimask --color-mode legacy-unit \
    --out "$ROOT/results/point-sam/$node"
done
