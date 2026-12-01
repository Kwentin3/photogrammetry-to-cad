#!/usr/bin/env bash
# Native isolated Point-SAM environment; run only on the approved GPU lease.
set -euo pipefail
ROOT=${1:?Provide the task root}
mkdir -p "$ROOT/author" "$ROOT/weights/Point-SAM" "$ROOT/envs"
if [[ ! -d "$ROOT/author/Point-SAM/.git" ]]; then
  git clone https://github.com/zyc00/Point-SAM.git "$ROOT/author/Point-SAM"
fi
git -C "$ROOT/author/Point-SAM" checkout 25f4fd9675479f3c951e830771595855ff7ed466
git -C "$ROOT/author/Point-SAM" submodule update --init third_party/torkit3d
python3 -m venv --system-site-packages "$ROOT/envs/point-sam"
PY="$ROOT/envs/point-sam/bin/python"
"$PY" -m pip install timm==0.9.16 hydra-core==1.3.2 safetensors==0.4.5 einops==0.8.0 ninja==1.11.1.3
export MAX_JOBS=2 FORCE_CUDA=1
"$PY" -m pip install --no-build-isolation "$ROOT/author/Point-SAM/third_party/torkit3d"
aria2c -c -x8 -s8 --file-allocation=none --connect-timeout=20 --timeout=30 \
  --max-tries=3 --retry-wait=3 --lowest-speed-limit=1024 \
  --dir="$ROOT/weights/Point-SAM" --out=model.safetensors \
  'https://huggingface.co/yuchen0187/Point-SAM/resolve/fb2cd5cd8047e3681491d82fc41b880a9a914fc8/model.safetensors?download=true'
echo 'bfe0aa4fee2d3c08251271e597954e6a2d26209d003c724d0ff049f578410ab2  '"$ROOT/weights/Point-SAM/model.safetensors" | sha256sum -c -
"$PY" -m pip freeze > "$ROOT/envs/point-sam-freeze.txt"
"$PY" -c 'import torch,timm,torkit3d; print(torch.__version__, torch.version.cuda,timm.__version__,torch.cuda.is_available())'
nvcc --version
c++ --version | head -n1
