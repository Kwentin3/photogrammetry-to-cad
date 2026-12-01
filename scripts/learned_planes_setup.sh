#!/usr/bin/env bash
# Run after photo_lines_setup.sh in its task-owned venv; runtime image suffices.
set -euo pipefail
: "${PHOTO_WORK:?Set task-owned PHOTO directory}"
: "${GEOMETRY_WORK:?Set task-owned GEOMETRY directory}"
PY="$PHOTO_WORK/venv/bin/python"
mkdir -p "$GEOMETRY_WORK"
"$PY" -c 'import sys,torch; assert (3,10)<=sys.version_info[:2]<(3,13); assert torch.cuda.is_available(); print(sys.version,torch.__version__)'
git clone https://github.com/alpayozkan/PixelwisePlanarity.git "$GEOMETRY_WORK/PixelwisePlanarity"
git -C "$GEOMETRY_WORK/PixelwisePlanarity" checkout 06c997dc22fa6d90c9e5629dd56c37db70e7e4a9
git -C "$GEOMETRY_WORK/PixelwisePlanarity" submodule update --init MoGe
test "$(git -C "$GEOMETRY_WORK/PixelwisePlanarity/MoGe" rev-parse HEAD)" = 8147f21883be489543e47e7a4d6134833ef992c7
# Source installs contain Python only. Region growing uses torch + cc3d wheels.
"$PY" -m pip install --only-binary=:all: 'open3d==0.19.0' 'pandas==2.3.3' \
  'connected-components-3d==3.26.1' 'huggingface-hub==1.1.5' 'h5py==3.15.1' \
  'trimesh==4.10.0' 'plyfile==1.1.3' 'imageio==2.37.2' 'natsort==8.4.0'
"$PY" -m pip install --no-deps \
  'git+https://github.com/EasternJournalist/utils3d.git@3fab839f0be9931dac7c8488eb0e1600c236e183' \
  "$GEOMETRY_WORK/PixelwisePlanarity/MoGe" "$GEOMETRY_WORK/PixelwisePlanarity"
"$PY" -c 'from limap.image.groups.planelib import get_plane_detector; from pxwplanar.shared.segmentation import compute_planar_segments; from pxwplanar.moge_backend import MoGeModel; import cc3d; print("geometry native imports OK")'
# Official self-contained native checkpoint, no base-weight fallback download.
"$PY" -c 'from huggingface_hub import hf_hub_download; import sys,hashlib; p=hf_hub_download("alpayozkan/pxwplanar-moge2-planarity","model.pt",revision="c09bd3361e64ff0dec473d6adc9456472e698d97",local_dir=sys.argv[1]); h=hashlib.sha256(); f=open(p,"rb"); [h.update(b) for b in iter(lambda:f.read(8*1024*1024),b"")]; assert h.hexdigest()=="305325096a80f541e430ccbb1b6581af67b3ef9d3c92f8d9384dc7aaae9f3952"; print(p,h.hexdigest())' "$GEOMETRY_WORK/weights"
"$PY" -m pip freeze > "$GEOMETRY_WORK/environment-freeze.txt"
