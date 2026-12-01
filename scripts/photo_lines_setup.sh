#!/usr/bin/env bash
# In a task-owned Linux PyTorch CUDA runtime. No system Python mutation.
set -euo pipefail
: "${PHOTO_WORK:?Set the task-owned PHOTO working directory}"
# Official upstream checkpoints; native older GlueStick/SuperPoint loaders.
export TORCH_FORCE_NO_WEIGHTS_ONLY_LOAD=1
export LIMAP_WEIGHTS_PATH="$PHOTO_WORK/weights"
export OMP_NUM_THREADS=2
export OPENBLAS_NUM_THREADS=2
python -c 'import torch,torchvision; print(torch.__version__,torch.cuda.is_available(),torchvision.__version__); assert torch.cuda.is_available()'
python -m venv --system-site-packages "$PHOTO_WORK/venv"
PY="$PHOTO_WORK/venv/bin/python"
"$PY" -m pip install --only-binary=:all: \
  'pylimap==2.0.0' 'pycolmap==4.2.0' 'pytlsd==0.0.2' \
  'numpy==2.2.6' 'scipy==1.16.3' 'opencv-python==4.12.0.88' \
  'omegaconf==2.4.0' 'pillow==12.3.0' 'scikit-image' 'kornia' \
  'einops' 'matplotlib' 'scikit-learn'
# Official LIMAP v2.0.0 pins. No training/refinement extension compilation.
"$PY" -m pip install --no-deps \
  'git+https://github.com/cvg/DeepLSD.git@88c589d' \
  'git+https://github.com/cvg/GlueStick.git@7d81673' \
  'git+https://github.com/cvg/Hierarchical-Localization.git@a3e5731d7d3211bb0ea1eeaf8a759b705c154a02'
"$PY" -c 'import limap,pycolmap; from limap.image.line.register_detector import get_detector; import deeplsd,gluestick,hloc; print(limap.__version__,pycolmap.__version__)'
"$PY" -m pip freeze > "$PHOTO_WORK/environment-freeze.txt"
