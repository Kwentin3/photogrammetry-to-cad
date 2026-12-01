#!/usr/bin/env python3
"""Three static inspection views; display sampling only, no geometry mutation."""
import argparse
import hashlib
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
import numpy as np
import open3d as o3d


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument("--surface", type=Path, required=True)
    parser.add_argument("--data-dir", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--scope", choices=["full", "region"], default="region")
    parser.add_argument("--title", default="PlanarSplatting: actual native surface")
    args = parser.parse_args()
    if args.out_dir.exists():
        raise FileExistsError("Use a fresh view directory")
    manifest = json.loads((args.data_dir / "manifest.json").read_text(encoding="utf-8"))
    observed = args.data_dir / manifest["outputs"]["raw-crop"]["file"]
    if sha(observed) != manifest["outputs"]["raw-crop"]["sha256"]:
        raise ValueError("Changed raw observations")
    mesh = o3d.io.read_triangle_mesh(str(args.surface))
    vertices, faces = np.asarray(mesh.vertices), np.asarray(mesh.triangles)
    points = np.asarray(o3d.io.read_point_cloud(str(observed)).points)
    if not len(faces) or not np.isfinite(vertices).all():
        raise ValueError("Expected actual finite native mesh")
    candidate_ids = np.arange(len(faces))
    if args.scope == "region":
        low, high = np.asarray(manifest["crop_bbox"], float)
        tri = vertices[faces]
        intersect = (tri.min(axis=1) <= high).all(axis=1) & (tri.max(axis=1) >= low).all(axis=1)
        candidate_ids = candidate_ids[intersect]
    else:
        low = np.minimum(vertices.min(axis=0), points.min(axis=0))
        high = np.maximum(vertices.max(axis=0), points.max(axis=0))
    rng = np.random.default_rng(54)
    selected_faces = np.sort(rng.choice(candidate_ids, min(50000, len(candidate_ids)), replace=False))
    selected_points = np.sort(rng.choice(len(points), min(5000, len(points)), replace=False))
    center = (low + high) / 2
    half = max(float((high - low).max()) * .55, 1e-5)
    args.out_dir.mkdir(parents=True)
    files = []
    for index, azimuth in enumerate([45, 135, 225], 1):
        fig = plt.figure(figsize=(9, 8), dpi=140)
        ax = fig.add_subplot(111, projection="3d")
        collection = Poly3DCollection(vertices[faces[selected_faces]], alpha=.42, linewidths=.08,
                                      facecolor="#23a99c", edgecolor="#26776f", rasterized=True)
        ax.add_collection3d(collection)
        sample = points[selected_points]
        ax.scatter(sample[:, 0], sample[:, 1], sample[:, 2], c="#303945", s=.6, alpha=.65, depthshade=False)
        ax.set_xlim(center[0] - half, center[0] + half)
        ax.set_ylim(center[1] - half, center[1] + half)
        ax.set_zlim(center[2] - half, center[2] + half)
        ax.set_box_aspect((1, 1, 1))
        ax.view_init(elev=22, azim=azimuth)
        ax.set_xlabel("scene X")
        ax.set_ylabel("scene Y")
        ax.set_zlabel("scene Z")
        ax.set_title(f"{args.title}\n{args.scope} display; unknown physical scale; view {index}")
        fig.text(.05, .025,
                 f"Cyan: {len(selected_faces)}/{len(faces)} display triangles; dark: {len(selected_points)}/{len(points)} raw points.\n"
                 "Apparent gaps can come from display sampling; use full comparison.html for the complete native surface.",
                 fontsize=8)
        path = args.out_dir / f"view-{index:02d}.png"
        fig.savefig(path, bbox_inches="tight")
        plt.close(fig)
        files.append(dict(file=path.name, sha256=sha(path), azimuth=azimuth, elevation=22))
    result = dict(surface_sha256=sha(args.surface), observation_sha256=sha(observed), scope=args.scope,
                  full_native_triangles=len(faces), displayed_triangles=len(selected_faces),
                  regional_candidate_triangles=len(candidate_ids), displayed_points=len(selected_points),
                  display_center=center.tolist(), display_half_extent=half,
                  seed=54, fitted=False, geometry_written_or_modified=False,
                  regional_display_meaning="Frozen rawbbox visibility framing only; outside geometry retained and unassessed, not classified as false",
                  files=files)
    (args.out_dir / "receipt.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
