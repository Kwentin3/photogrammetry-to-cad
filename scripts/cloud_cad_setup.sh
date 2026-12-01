#!/usr/bin/env bash
# Native CAD-Recode code-only environment; generated code never runs here.
set -euo pipefail
ROOT=${1:?Provide the task root}
mkdir -p "$ROOT/author" "$ROOT/weights/cad-recode-v1.5" "$ROOT/weights/Qwen2-1.5B-tokenizer" "$ROOT/envs"
mkdir -p "$ROOT/author/pytorch3d-ref"
for name in sample_farthest_points.py utils.py; do
  destination=$name
  [[ "$name" == utils.py ]] && destination=ops_utils.py
  curl --fail --location --connect-timeout 20 --max-time 60 \
    "https://raw.githubusercontent.com/facebookresearch/pytorch3d/06a76ef8ddd00b6c889768dfc990ae8cb07c6f2f/pytorch3d/ops/$name" \
    --output "$ROOT/author/pytorch3d-ref/$destination"
done
curl --fail --location --connect-timeout 20 --max-time 60 \
  'https://raw.githubusercontent.com/facebookresearch/pytorch3d/06a76ef8ddd00b6c889768dfc990ae8cb07c6f2f/LICENSE' \
  --output "$ROOT/author/pytorch3d-ref/LICENSE"
if [[ ! -d "$ROOT/author/cad-recode/.git" ]]; then
  git clone https://github.com/filaPro/cad-recode.git "$ROOT/author/cad-recode"
fi
git -C "$ROOT/author/cad-recode" checkout 03e3262119b38939feaa44b8368ad8db99243d47
python3 -m venv "$ROOT/envs/cad-recode"
PY="$ROOT/envs/cad-recode/bin/python"
"$PY" -m pip install --upgrade pip==24.3.1 --index-url https://pypi.org/simple
"$PY" -m pip install torch==2.5.1 --index-url https://download.pytorch.org/whl/cu124
"$PY" -m pip install numpy==1.26.4 transformers==4.47.1 safetensors==0.4.5 huggingface-hub==0.27.0
aria2c -c -x8 -s8 --file-allocation=none --connect-timeout=20 --timeout=30 \
  --max-tries=3 --retry-wait=3 --lowest-speed-limit=1024 \
  --dir="$ROOT/weights/cad-recode-v1.5" --out=model.safetensors \
  'https://huggingface.co/filapro/cad-recode-v1.5/resolve/765e8cc315a1a77bd8c69ccd0b403bad20ce35e8/model.safetensors?download=true'
echo '6fe6acab9baf5ce03cc529750ea0adba14d0e25df642d8642993952061a05d6c  '"$ROOT/weights/cad-recode-v1.5/model.safetensors" | sha256sum -c -
for name in config.json generation_config.json; do
  curl --fail --location --connect-timeout 20 --max-time 60 \
    "https://huggingface.co/filapro/cad-recode-v1.5/resolve/765e8cc315a1a77bd8c69ccd0b403bad20ce35e8/$name?download=true" \
    --output "$ROOT/weights/cad-recode-v1.5/$name"
done
for name in config.json tokenizer.json tokenizer_config.json vocab.json merges.txt; do
  curl --fail --location --connect-timeout 20 --max-time 60 \
    "https://huggingface.co/Qwen/Qwen2-1.5B/resolve/8a16abf2848eda07cc5253dec660bf1ce007ad7a/$name?download=true" \
    --output "$ROOT/weights/Qwen2-1.5B-tokenizer/$name"
done
"$PY" -m pip freeze > "$ROOT/envs/cad-recode-freeze.txt"
"$PY" -c 'import torch,transformers; print(torch.__version__, torch.version.cuda,transformers.__version__,torch.cuda.is_available())'
