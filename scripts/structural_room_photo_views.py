#!/usr/bin/env python3
"""Project native patch borders or full mesh open boundaries on control photos.

Use the existing AV projection owner, including original distortion. No target
edge association, reprojection fit, camera changes, shape correction or metric
score. Cyan borders are the explicitly recorded native representation, not
semantic contours; the optional surface path preserves full merged boundaries.
"""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from visible_patch_camera import camera, project


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--parameters", type=Path)
    source.add_argument("--surface", type=Path, help="Full native merged open boundary edges; display only, not a CAD/semantic selection")
    parser.add_argument("--normalization-receipt", type=Path, help="Required for A scene-frame surface")
    parser.add_argument("--benchmark", type=Path, required=True)
    parser.add_argument("--scene", type=Path, required=True)
    parser.add_argument("--photos", type=Path, required=True)
    parser.add_argument("--node", choices=["A", "B"], required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args()
    if args.out_dir.exists():
        raise FileExistsError("Use a new control-view output directory")
    benchmark = json.loads(args.benchmark.read_text(encoding="utf-8"))
    if sha(args.scene) != benchmark[args.node]["scene_sha256"]:
        raise ValueError("Need the frozen original camera scene")
    scene = json.loads(args.scene.read_text(encoding="utf-8"))
    if args.parameters:
        parameters = json.loads(args.parameters.read_text(encoding="utf-8"))
        if parameters["provenance"]["benchmark_sha256"] != sha(args.benchmark):
            raise ValueError("Geometry selection must be frozen against this benchmark before controls")
        vertices = {name: np.asarray(point, float) for name, point in parameters["vertices"].items()}
        edges = []
        for face in parameters["faces"]:
            loop = face["outer"]
            edges.extend((vertices[a], vertices[b]) for a, b in zip(loop, loop[1:] + loop[:1]))
        source_identity = dict(parameters_sha256=sha(args.parameters), selected_native_primitive_ids=parameters["provenance"]["retained_primitive_ids"])
        border_kind = "limited native CAD patch borders"
    else:
        import open3d as o3d
        if args.node == "A":
            record = json.loads(args.surface.with_suffix(args.surface.suffix + ".frame.json").read_text(encoding="utf-8"))
            if (args.normalization_receipt is None or record["direction"] != "normalized_to_scene"
                    or record["normalization_receipt_sha256"] != sha(args.normalization_receipt)
                    or record["output_sha256"] != sha(args.surface)):
                raise ValueError("A surface must use the approved inverse frame")
        mesh = o3d.io.read_triangle_mesh(str(args.surface))
        if not mesh.is_edge_manifold(allow_boundary_edges=True):
            raise ValueError("Expected native manifold-with-boundary surface for this display")
        vertices = np.asarray(mesh.vertices)
        indices = np.asarray(mesh.get_non_manifold_edges(allow_boundary_edges=False))
        edges = [(vertices[a], vertices[b]) for a, b in indices]
        source_identity = dict(native_surface_sha256=sha(args.surface), native_open_boundary_edges=len(edges), selected_native_primitive_ids=None)
        border_kind = "full native merged open boundaries"
    args.out_dir.mkdir(parents=True)
    rows = []
    for name in benchmark[args.node]["photo_controls"]:
        cam = camera(scene, name)
        path = args.photos / name
        with Image.open(path) as original:
            if original.size != tuple(cam["size"].astype(int)):
                raise ValueError("Original pixels and camera dimensions disagree")
            image = original.convert("RGB")
        width = 1040
        height = round(image.height * width / image.width)
        display_scale = np.asarray([width / image.width, height / image.height])
        image = image.resize((width, height))
        draw = ImageDraw.Draw(image)
        segments = 0
        for first, second in edges:
            samples = np.linspace(first, second, 101)
            xy, depth = project(samples, cam)
            xy *= display_scale
            valid = ((depth > 0) & np.isfinite(xy).all(axis=1)
                     & (xy[:, 0] >= 0) & (xy[:, 0] < width)
                     & (xy[:, 1] >= 0) & (xy[:, 1] < height))
            for i in np.flatnonzero(valid[:-1] & valid[1:]):
                draw.line([tuple(xy[i]), tuple(xy[i + 1])], fill="#00f2dc", width=2)
                segments += 1
        draw.rectangle([0, 0, width, 43], fill="black")
        draw.text((10, 7), f"{args.node} {name}: {border_kind}; unknown physical scale", fill="white")
        draw.text((10, 24), "Cyan: native borders, not semantic object contours. No occlusion test; no geometry fitting.", fill="white")
        target = args.out_dir / (Path(name).stem + ".png")
        image.save(target)
        rows.append(dict(image=name, source_photo_sha256=sha(path), output=target.name,
                         output_sha256=sha(target), drawn_line_samples=segments))
    result = dict(node=args.node, **source_identity,
                  benchmark_sha256=sha(args.benchmark), camera_scene_sha256=sha(args.scene),
                  interpretation=f"Qualitative projection of {border_kind}. These are not matched object/window/door contours or a finite-edge accuracy score.",
                  geometry_or_camera_changed=False, occlusion_inferred=False, rows=rows)
    (args.out_dir / "receipt.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
