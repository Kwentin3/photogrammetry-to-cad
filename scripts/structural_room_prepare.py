#!/usr/bin/env python3
"""Prepare fixed-pose PlanarSplatting inputs with existing slicing + COLMAP.

Run in the existing photo-lines environment. No SfM, triangulation, fitting,
learned inference, annotation transfer, or pose optimisation is performed.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

import numpy as np
import pycolmap


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument("--locations", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--max-dim", type=int, default=1040)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    loc = json.loads(Path(args.locations).read_text(encoding="utf-8-sig"))
    benchmark = json.loads((root / "examples/learned-room/benchmark.json").read_text(encoding="utf-8"))
    out = Path(args.output).resolve()
    out.mkdir(parents=True, exist_ok=True)
    model = pycolmap.Reconstruction(loc["colmap_sparse"])
    receipts = {}
    for key in ("first", "second"):
        target = benchmark[key]
        names = ["IMG_20261126_" + suffix + ".jpg" for suffix in target["automatic_mapping_training"]]
        controls = ["IMG_20261126_" + suffix + ".jpg" for suffix in target["control_views"]]
        assert not set(names).intersection(controls)
        case = out / key
        case.mkdir(exist_ok=True)
        view_path = case / "views.json"
        write_json(view_path, names)
        subprocess.run([
            sys.executable, str(root / "scripts/photo_lines.py"),
            "--model", loc["colmap_sparse"], "--images", loc["original_images"],
            "--output", str(case / "slice"), "--view-list", str(view_path),
            "--prepare-only",
        ], check=True)
        undistorted = case / "colmap"
        if undistorted.exists():
            raise FileExistsError(f"Refusing to overwrite prepared input: {undistorted}")
        options = pycolmap.UndistortCameraOptions()
        options.max_image_size = args.max_dim
        pycolmap.undistort_images(
            undistorted, case / "slice/input/sparse", case / "slice/input/images",
            image_names=names, num_threads=1, undistort_options=options,
        )
        prepared = pycolmap.Reconstruction(undistorted / "sparse")
        poses = []
        depths = {}
        for image in prepared.images.values():
            original = next(v for v in model.images.values() if v.name == image.name)
            poses.append(float(np.max(np.abs(image.cam_from_world().matrix() - original.cam_from_world().matrix()))))
            z = [(image.cam_from_world() * prepared.points3D[p.point3D_id].xyz)[2]
                 for p in image.points2D if p.has_point3D()]
            z = np.asarray(z)
            positive = z[z > 0]
            if len(positive) < 11:
                raise ValueError(f"Insufficient native sparse depth support: {image.name}")
            depths[image.name] = dict(count=len(positive), z_p10_median_p90=np.percentile(positive, [10, 50, 90]).tolist())
        if max(poses) > 1e-12:
            raise ValueError("Undistortion changed fixed poses")
        cams = [dict(id=c.camera_id, model=c.model_name, width=c.width, height=c.height, params=c.params.tolist())
                for c in prepared.cameras.values()]
        if len(cams) != 1 or cams[0]["model"] != "PINHOLE":
            raise ValueError("Native COLMAP demo requires one PINHOLE camera")
        receipts[key] = dict(
            target=target["id"] if "id" in target else target["target"],
            training_images=names, excluded_controls=controls,
            cameras=cams, sparse_points=prepared.num_points3D(),
            max_pose_matrix_difference=max(poses), sparse_depth_support=depths,
            source_image_sha256={name: sha256(Path(loc["original_images"]) / name) for name in names},
            pycolmap=pycolmap.__version__, max_dim=args.max_dim,
            frame="unchanged AV/COLMAP; no scale or rotation applied", physical_scale="unknown",
            preprocessing="existing photo_lines.py --prepare-only; native pycolmap.undistort_images, one thread",
        )
        write_json(case / "receipt.json", receipts[key])
    write_json(out / "receipt.json", receipts)
    print(json.dumps(receipts, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    os.environ.setdefault("OMP_NUM_THREADS", "1")
    main()
