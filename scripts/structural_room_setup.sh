#!/usr/bin/env bash
# Native installation recipe for the isolated PlanarSplatting experiment.
# Provider image is the pinned pytorch2.3.1/cu121 DEVEL image; no nested Docker.
# Invoke only under the root-owned remote resource/deadline process group.
set -euo pipefail
STRUCTURAL_WORK="${1:?absolute structural-room work directory required}"
test "${STRUCTURAL_WORK:0:1}" = /
export MAX_JOBS=2 TORCH_CUDA_ARCH_LIST=8.6 OMP_NUM_THREADS=4 OPENBLAS_NUM_THREADS=4 MKL_NUM_THREADS=4
nvcc --version
g++ --version
test -f "$STRUCTURAL_WORK/planarsplat-native-source.tar.gz"
test -f "$STRUCTURAL_WORK/pytorch3d-0.7.8-py310_cu121_pyt231.tar.bz2"
printf '%s  %s\n' 24badc432510a4717ba9ca08032f225d0df30e29ac2dc429065a954264a3d0aa "$STRUCTURAL_WORK/pytorch3d-0.7.8-py310_cu121_pyt231.tar.bz2" | sha256sum -c -

# Native system dependencies used by Open3D/pyrender's headless EGL path.
apt-get update
apt-get install -y --no-install-recommends libegl1 libegl-mesa0 libgl1 libgl1-mesa-dri libxrender1 libglu1-mesa libusb-1.0-0 libglib2.0-0 aria2
set +u
source /opt/conda/etc/profile.d/conda.sh
# Native clone of the exact provider-image runtime already checked on this GPU.
# A fresh SAT solve selected a broken MKL ABI; keep that failed prefix separately.
conda create -y -p "$STRUCTURAL_WORK/env-base" --clone /opt/conda --copy
conda activate "$STRUCTURAL_WORK/env-base"
# Exact official prebuilt; dependencies match the explicitly created environment.
conda install -y -p "$STRUCTURAL_WORK/env-base" "$STRUCTURAL_WORK/pytorch3d-0.7.8-py310_cu121_pyt231.tar.bz2"
set -u
if test ! -f "$STRUCTURAL_WORK/author/run_demo_colmap.py"; then
    mkdir -p "$STRUCTURAL_WORK/author"
    tar -xzf "$STRUCTURAL_WORK/planarsplat-native-source.tar.gz" -C "$STRUCTURAL_WORK/author" --strip-components=1
fi
cd "$STRUCTURAL_WORK/author"
python -m pip install -r requirements.txt typing_extensions==4.16.0 pyrender==0.1.45 pyglet==1.5.27 addict==2.4.0 open3d==0.18.0
python -c 'import numpy,torch; assert numpy.__version__=="1.26.1"; assert torch.__version__.split("+")[0]=="2.3.1"; print(numpy.__version__,torch.__version__)'
python -m pip install ninja
python -m pip install --no-build-isolation submodules/diff-rect-rasterization submodules/quaternion-utils
python -m pip check
PYOPENGL_PLATFORM=egl python -c 'import torch,open3d,pyrender,diff_rect_rasterization,quaternion_utils; from pytorch3d.ops import knn_points; print(torch.__version__,torch.version.cuda,torch.cuda.is_available()); assert torch.__version__.split("+")[0]=="2.3.1"; assert torch.cuda.is_available()'
python -m pip freeze > "$STRUCTURAL_WORK/environment-actual.txt"
conda list --explicit > "$STRUCTURAL_WORK/conda-actual.txt"
PYOPENGL_PLATFORM=egl python run_demo_colmap.py --help
PYOPENGL_PLATFORM=egl python -c 'from utils_demo.run_metric3d import metric3d_vit_large; m=metric3d_vit_large(pretrain=False); print(type(m).__name__,sum(p.numel() for p in m.parameters())); del m'
# One actual EGL render per installed runtime, before scene processing.
PYOPENGL_PLATFORM=egl python - <<'PY'
import numpy as np
import pyrender
import trimesh
scene = pyrender.Scene()
mesh = trimesh.Trimesh(vertices=[[-.5,-.5,-1],[.5,-.5,-1],[0,.5,-1]], faces=[[0,1,2]], process=False)
scene.add(pyrender.Mesh.from_trimesh(mesh))
scene.add(pyrender.PerspectiveCamera(yfov=1.0), pose=np.eye(4))
renderer = pyrender.OffscreenRenderer(32,32)
try:
    color, depth = renderer.render(scene)
    assert np.isfinite(depth).all() and (depth > 0).any()
    print('native EGL render PASS', color.shape, float(depth.max()))
finally:
    renderer.delete()
PY

export TORCH_HOME="$STRUCTURAL_WORK/weights"
mkdir -p "$TORCH_HOME/hub/checkpoints"
aria2c --continue=true --split=4 --max-connection-per-server=4 --max-concurrent-downloads=1 --file-allocation=none --connect-timeout=20 --timeout=30 --max-tries=3 --summary-interval=5 --checksum=sha-256=15328ffc42b528b95f188687418f6f03b3f123eb34ccdbd686c112abbea6d972 --dir="$TORCH_HOME/hub/checkpoints" --out=metric_depth_vit_large_800k.pth https://huggingface.co/JUGGHM/Metric3D/resolve/80d2d1410afb4b23cd9d18c6be9144483d4b70b6/metric_depth_vit_large_800k.pth
printf '%s  %s\n' 15328ffc42b528b95f188687418f6f03b3f123eb34ccdbd686c112abbea6d972 "$TORCH_HOME/hub/checkpoints/metric_depth_vit_large_800k.pth" | sha256sum -c -
