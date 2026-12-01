#!/usr/bin/env python3
"""Map original-scene native PlanarSplatting rectangle vertices to open CAD.

No fitting, snapping, trimming, inferred holes, angle constraints or welding.
Select at most32 whole native primitives by frozen scope and native area for
bounded representation cost. This is not a method of improving the geometry.
"""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import open3d as o3d

from build_open_patch import validate
from fit_visible_patch import roi_mask
from visible_patch_camera import camera


def sha(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument("--native-rectangles", type=Path, required=True)
    parser.add_argument("--data-dir", type=Path, required=True)
    parser.add_argument("--benchmark", type=Path, required=True)
    parser.add_argument("--scene", type=Path, help="Frozen B AV scene; no new camera model")
    parser.add_argument("--normalization-receipt", type=Path, help="A native preparation receipt, applied by structural_room_frame.py beforehand")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--limit", type=int, default=32)
    args = parser.parse_args()
    if args.out.exists() or not 1 <= args.limit <= 32:
        raise ValueError("Use new output and a bounded representation limit1..32")
    benchmark = json.loads(args.benchmark.read_text(encoding="utf-8"))
    manifest = json.loads((args.data_dir / "manifest.json").read_text(encoding="utf-8"))
    if manifest["benchmark_sha256"] != sha(args.benchmark):
        raise ValueError("Changed frozen benchmark")
    node = manifest["node"]
    if manifest["source_cloud_sha256"] != benchmark[node]["cloud_sha256"]:
        raise ValueError("Changed raw observation identity")
    mesh = o3d.io.read_triangle_mesh(str(args.native_rectangles))
    vertices = np.asarray(mesh.vertices)
    triangles = np.asarray(mesh.triangles)
    if not len(vertices) or len(vertices) % 4 or not np.isfinite(vertices).all():
        raise ValueError("Expected actual native4vertices per rectangle")
    count = len(vertices) // 4
    base = np.arange(count)[:, None] * 4
    expected = np.concatenate([base + [0, 1, 2], base + [2, 3, 0]])
    if not np.array_equal(triangles, expected):
        raise ValueError("Not the author's raw rectangle mesh; do not infer quads from a merged mesh")
    quads = vertices.reshape(count, 4, 3)
    centers = quads.mean(axis=1)
    area = (np.linalg.norm(np.cross(quads[:, 1] - quads[:, 0], quads[:, 2] - quads[:, 0]), axis=1)
            + np.linalg.norm(np.cross(quads[:, 3] - quads[:, 2], quads[:, 0] - quads[:, 2]), axis=1)) / 2
    low, high = np.asarray(manifest["crop_bbox"])
    scope = (centers >= low).all(axis=1) & (centers <= high).all(axis=1)
    frame = {"node": node, "scene_transform": "identity original source scene"}
    if node == "B":
        if args.scene is None or sha(args.scene) != benchmark[node]["scene_sha256"]:
            raise ValueError("Need frozen B scene for the existing ROI owner")
        scene = json.loads(args.scene.read_text(encoding="utf-8"))
        for view in benchmark[node]["raw_crop_views"]:
            scope &= roi_mask(centers, camera(scene, view["image"]), np.asarray(view["polygon"]) / [1040, 780], False)
        scope_meaning = "Whole native rectangle center inside frozen B rawbbox and both broad photo rectangles; no clipping"
    elif node == "A":
        if args.normalization_receipt is None:
            raise ValueError("A requires the approved inverse frame receipt")
        frame_record = json.loads(args.native_rectangles.with_suffix(args.native_rectangles.suffix + ".frame.json").read_text(encoding="utf-8"))
        if (frame_record["direction"] != "normalized_to_scene"
                or frame_record["normalization_receipt_sha256"] != sha(args.normalization_receipt)
                or frame_record["output_sha256"] != sha(args.native_rectangles)):
            raise ValueError("A rectangle mesh lacks the approved native inverse transformation")
        frame["inverse_applied_before_this_adapter"] = frame_record
        scope_meaning = "Whole native rectangle center inside frozen raw object bbox; outside output unassessed background, no clipping"
    else:
        raise ValueError("Expected frozen A or B")
    identity = np.eye(4, dtype=int).tolist()
    result = dict(format="open-patch-v1", scale=dict(status="unknown", nominal_mm_per_scene_unit=1),
                  scene_transform=identity, vertices={}, faces=[], edges=[])
    candidates = np.flatnonzero(scope)
    candidates = sorted(candidates.tolist(), key=lambda i: (-area[i], i))[:args.limit]
    retained, rejected = [], []
    for primitive_id in candidates:
        ids = [f"p{primitive_id}_v{j}" for j in range(4)]
        patch_vertices = {name: point.tolist() for name, point in zip(ids, quads[primitive_id])}
        face = dict(id=f"native_primitive_{primitive_id}", outer=ids, holes=[])
        single = dict(format="open-patch-v1", scale=result["scale"], scene_transform=identity,
                      vertices=patch_vertices, faces=[face], edges=[])
        try:
            validate(single)
        except ValueError as error:
            rejected.append(dict(native_primitive=primitive_id, reason=str(error), coordinates_changed=False))
            continue
        result["vertices"].update(patch_vertices)
        result["faces"].append(face)
        retained.append(primitive_id)
    total_area = float(area.sum())
    scope_area = float(area[scope].sum())
    provenance = dict(native_rectangle_mesh_sha256=sha(args.native_rectangles),
                      observation_manifest_sha256=sha(args.data_dir / "manifest.json"),
                      benchmark_sha256=sha(args.benchmark), frame=frame,
                      native_primitive_count=count, native_total_rectangle_area=total_area,
                      center_scope_primitive_count=int(scope.sum()), center_scope_rectangle_area=scope_area,
                      attempted_primitive_ids=candidates, retained_primitive_ids=retained,
                      rejected_native_geometry=rejected, representation_limit=args.limit,
                      retained_rectangle_area=float(area[retained].sum()),
                      retained_native_area_fraction=float(area[retained].sum() / total_area) if total_area else 0,
                      retained_center_scope_area_fraction=float(area[retained].sum() / scope_area) if scope_area else 0,
                      area_fraction_meaning="Sum of native rectangle areas including overlaps; not unique surface coverage or completeness",
                      scope=scope_meaning, selection="Frozen scope, then largest native rectangle area, stable primitive-id tie-break; representation cost only",
                      manual_actions="No vertex/normal/edge clicks, semantic correspondences or post-control tuning; inherited frozen ROI/bbox and explicit32face cap",
                      geometric_meaning="Unjoined optimized rectangular primitives, not measured physical face boundaries, semantic contours, a room shell, or a complete object",
                      fitted=False, trimmed=False, closed=False, added_hidden_faces=False,
                      source_native_geometry_retained_separately=True)
    result["provenance"] = provenance
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.with_suffix(".selection.json").write_text(json.dumps(provenance, indent=2) + "\n", encoding="utf-8")
    if not retained:
        raise ValueError("No source rectangles passed native CAD validation; selection receipt preserved")
    validate(result)
    args.out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(provenance, indent=2))


if __name__ == "__main__":
    main()
