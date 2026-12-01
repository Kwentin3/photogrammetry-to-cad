#!/usr/bin/env python3
"""Apply the recorded PlanarSplatting A similarity/inverse through Open3D.

Keep both source and transformed artifacts. No registration, fitting, crop,
cleanup, welding, normal estimation, topology change or scale calibration.
"""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import open3d as o3d


def sha(path):
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--receipt", type=Path, required=True)
    parser.add_argument("--direction", choices=["scene_to_normalized", "normalized_to_scene"], required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError("Preserve earlier source/output")
    frame = json.loads(args.receipt.read_text(encoding="utf-8-sig"))["normalization"]
    matrix = np.asarray(frame[args.direction], float)
    mesh = o3d.io.read_triangle_mesh(str(args.input))
    if mesh.has_triangles():
        geometry = mesh
        points = np.asarray(mesh.vertices).copy()
        triangles = len(mesh.triangles)
    else:
        geometry = o3d.io.read_point_cloud(str(args.input))
        points = np.asarray(geometry.points).copy()
        triangles = 0
    if len(points) == 0:
        raise ValueError("Empty input geometry")
    geometry.transform(matrix)
    if geometry.has_vertex_normals() if triangles else geometry.has_normals():
        geometry.normalize_normals()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    if triangles:
        ok = o3d.io.write_triangle_mesh(str(args.output), geometry)
        transformed = np.asarray(geometry.vertices)
    else:
        ok = o3d.io.write_point_cloud(str(args.output), geometry)
        transformed = np.asarray(geometry.points)
    if not ok:
        raise ValueError("Native Open3D write failed")
    inverse = np.linalg.inv(matrix)
    restored = transformed @ inverse[:3, :3].T + inverse[:3, 3]
    result = dict(source_sha256=sha(args.input), output_sha256=sha(args.output),
                  normalization_receipt_sha256=sha(args.receipt), direction=args.direction,
                  matrix=matrix.tolist(), points=len(points), triangles=triangles,
                  max_roundtrip_coordinate_error=float(np.max(np.abs(restored - points))),
                  changed_topology=False, cropped=False, fitted=False, physical_scale="unknown")
    args.output.with_suffix(args.output.suffix + ".frame.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
