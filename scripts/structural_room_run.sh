#!/usr/bin/env bash
# One native room run. Root supplies the remote deadline/resource owner.
set -euo pipefail
STRUCTURAL_WORK="${1:?absolute structural-room work directory required}"
NODE="${2:-first}"
case "$NODE" in first|second) ;; *) echo "Expected first or second" >&2; exit 2;; esac
test "${STRUCTURAL_WORK:0:1}" = /
set +u
source /opt/conda/etc/profile.d/conda.sh
conda activate "$STRUCTURAL_WORK/env-base"
set -u
export OMP_NUM_THREADS=4 OPENBLAS_NUM_THREADS=4 MKL_NUM_THREADS=4
export TORCH_HOME="$STRUCTURAL_WORK/weights" PYOPENGL_PLATFORM=egl
test -f "$TORCH_HOME/hub/checkpoints/metric_depth_vit_large_800k.pth"
test -f "$STRUCTURAL_WORK/prepared/$NODE/colmap/sparse/cameras.bin"
test -f "$STRUCTURAL_WORK/room.conf"
test ! -e "$STRUCTURAL_WORK/results/$NODE/data.pth"
cd "$STRUCTURAL_WORK/author"
# EGL/runtime acceptance belongs to setup and is not repeated per scene.
python run_demo_colmap.py -d "$STRUCTURAL_WORK/prepared/$NODE/colmap" -o "$STRUCTURAL_WORK/results/$NODE" --conf_path "$STRUCTURAL_WORK/room.conf"
