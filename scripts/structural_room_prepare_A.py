#!/usr/bin/env python3
"""Native AV export, existing track repair/slicing, native Sim3 and undistortion.

This changes only representation/units. It does not estimate cameras or geometry.
The source scene/photo paths and exporter come from private locators.
"""
import argparse
import copy
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

import numpy as np
import pycolmap
from PIL import Image


def dump(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def sha(path):
    value = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            value.update(block)
    return value.hexdigest()


def verify_native_boundary(scene, candidate, out):
    """Check observed pixels and native pose/image representation before priors."""
    model = pycolmap.Reconstruction(out / "fixed")
    expected = {Path(row["path"]).name: row for row in candidate["selected_images"]}
    source_observations = {(int(obs["observationId"]), int(point["landmarkId"])): np.asarray(obs["x"], float)
                           for point in scene["structure"] for obs in point["observations"]}
    observation_differences = []
    reprojection = []
    for image in model.images.values():
        for point in image.points2D:
            if not point.has_point3D():
                continue
            key = (image.image_id, point.point3D_id)
            observation_differences.append(float(np.max(np.abs(point.xy - source_observations[key]))))
            projected = model.cameras[image.camera_id].img_from_cam(image.cam_from_world() * model.points3D[point.point3D_id].xyz)
            reprojection.append(float(np.linalg.norm(projected - point.xy)))
    orientations = []
    for view in scene["views"]:
        name = Path(view["path"]).name
        exported = out / "native-export/images" / name
        if sha(exported) != expected[name]["sha256"]:
            raise ValueError("Native export changed original JPEG bytes")
        with Image.open(exported) as image:
            if image.size != (int(view["width"]), int(view["height"])):
                raise ValueError("Decoded photo orientation disagrees with AV image dimensions")
            orientations.append(dict(image=name, decoded_size=list(image.size), exif_orientation=image.getexif().get(274),
                                     original_sha256_preserved=True))
    if max(observation_differences) > .05:
        raise ValueError("Native export moved source feature observations")
    result = dict(source_feature_pairs=len(source_observations), compared_feature_pairs=len(observation_differences),
                  max_source_to_export_feature_coordinate_difference_px=max(observation_differences),
                  native_reprojection_residual_median_p95_px=np.percentile(reprojection, [50, 95]).tolist(),
                  photos=orientations, rotation_or_exif_transpose_applied=False)
    if (out / "colmap").exists():
        result["undistorted"] = []
        prepared = pycolmap.Reconstruction(out / "colmap/sparse")
        for image in prepared.images.values():
            with Image.open(out / "colmap/images" / image.name) as photo:
                cam = prepared.cameras[image.camera_id]
                if photo.size != (cam.width, cam.height):
                    raise ValueError("Undistorted pixels and K dimensions disagree")
                result["undistorted"].append(dict(image=image.name, decoded_size=list(photo.size), exif_orientation=photo.getexif().get(274)))
    dump(out / "pixel-boundary-receipt.json", result)
    return result


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--exporter", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--photo-alias", type=Path, help="ASCII junction to original photos for the native Windows exporter")
    parser.add_argument("--reuse-native-export", type=Path, help="Retained original native export; no re-export or SfM")
    parser.add_argument("--target-extent", type=float, default=2.0, help="Root-frozen representation extent, chosen before priors")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    candidate = json.loads(args.candidate.read_text(encoding="utf-8-sig"))
    benchmark = json.loads((root / "examples/spatial-reconstruction/benchmark.json").read_text(encoding="utf-8"))["A"]
    native_out = args.output.absolute()
    out = args.output.resolve()
    if out.exists():
        raise FileExistsError("Use a new output; preserve prior native preparation")
    out.mkdir(parents=True)
    scene_path = Path(candidate["camera_scene"]["path"])
    if sha(scene_path) != benchmark["scene_sha256"]:
        raise ValueError("Source AV scene changed after benchmark freeze")
    scene = json.loads(scene_path.read_text(encoding="utf-8"))
    original = copy.deepcopy(scene)
    photos = {Path(row["path"]).name: Path(row["path"]) for row in candidate["selected_images"]}
    if args.photo_alias:
        photos = {name: args.photo_alias.absolute() / name for name in photos}
        for row in candidate["selected_images"]:
            if sha(photos[Path(row["path"]).name]) != row["sha256"]:
                raise ValueError("Photo alias does not preserve the frozen original")
    for view in scene["views"]:
        name = Path(view["path"]).name
        view["path"] = str(photos[name].absolute()).replace("\\", "/")
    comparison = copy.deepcopy(scene)
    for before, after in zip(original["views"], comparison["views"]):
        after["path"] = before["path"]
    assert comparison == original
    local_scene = out / "source-local.sfm"
    dump(local_scene, scene)
    exporter_sha = sha(args.exporter)
    if exporter_sha != "b9e36db56aa5b5603457e7b7ed17a539561e8b269254290a54b811fab3d48e6a":
        raise ValueError("Expected the accepted Goal46 native exporter")
    env = os.environ.copy()
    env["ALICEVISION_ROOT"] = str(args.exporter.parent.parent)
    env["OMP_NUM_THREADS"] = "1"
    if args.reuse_native_export:
        # Reuse ORIGINAL native coordinates, never transform an already normalised model.
        shutil.copytree(args.reuse_native_export / "native-export", out / "native-export")
        dump(out / "native-export-provenance.json", dict(
            original_native_export_reused=True, upstream_scene_sha256=sha(scene_path),
            original_model_sha256={name: sha(args.reuse_native_export / "native-export/sparse/0" / name)
                                   for name in ("cameras.txt", "images.txt", "points3D.txt")},
            source_is_normalized_model=False, new_SfM_or_export=False))
    else:
        with (out / "native-export.log").open("w", encoding="utf-8") as log:
            subprocess.run([str(args.exporter), "--input", str(native_out / "source-local.sfm"),
                            "--output", str(native_out / "native-export"), "--copyImages", "true",
                            "--maxCoresAvailable", "1", "--maxMemoryAvailable", "1073741824"],
                           check=True, env=env, stdout=log, stderr=subprocess.STDOUT)
    fixed = out / "fixed"
    subprocess.run([sys.executable, str(root / "scripts/repair_colmap_tracks.py"),
                    "--input", str(out / "native-export/sparse/0"),
                    "--output", str(fixed), "--receipt", str(out / "track-repair.json")], check=True)
    model = pycolmap.Reconstruction(fixed)
    if model.num_reg_images() != 20:
        raise ValueError("Native export did not preserve all twenty source views")
    verify_native_boundary(original, candidate, out)
    # Check native export against source values, without constructing a camera.
    source_centers = {int(row["poseId"]): np.asarray(row["pose"]["transform"]["center"], float)
                      for row in original["poses"]}
    centers = max(float(np.max(np.abs(image.projection_center() - source_centers[image.image_id])))
                  for image in model.images.values())
    if centers > 1e-5:
        raise ValueError("Native exporter camera-center error exceeds text precision allowance")
    before = copy.deepcopy(model)
    center = np.array([.1535439, -.05753335, .0314248])
    if args.target_extent <= 0:
        raise ValueError("Target extent must be positive")
    scale = args.target_extent / .1857064
    sim = pycolmap.Sim3d(scale, pycolmap.Rotation3d(), -scale * center)
    model.transform(sim)
    transform = np.eye(4)
    transform[:3, :3] *= scale
    transform[:3, 3] = -scale * center
    point_error = max(float(np.max(np.abs(point.xyz - sim * before.points3D[key].xyz)))
                      for key, point in model.points3D.items())
    camera_error = max(float(np.max(np.abs(image.projection_center() - sim * before.images[key].projection_center())))
                       for key, image in model.images.items())
    if max(point_error, camera_error) > 1e-12:
        raise ValueError("Native Sim3 did not transform cameras/points consistently")
    normalized = out / "normalized-model"
    normalized.mkdir()
    model.write_text(normalized)
    names = benchmark["photo_training"]
    controls = benchmark["photo_controls"]
    assert len(names) == 16 and not set(names).intersection(controls)
    dump(out / "views.json", names)
    subprocess.run([sys.executable, str(root / "scripts/photo_lines.py"),
                    "--model", str(normalized), "--images", str(out / "native-export/images"),
                    "--output", str(out / "slice"), "--view-list", str(out / "views.json"),
                    "--prepare-only"], check=True)
    options = pycolmap.UndistortCameraOptions()
    options.max_image_size = 1040
    pycolmap.undistort_images(out / "colmap", out / "slice/input/sparse", out / "slice/input/images",
                             image_names=names, num_threads=1, undistort_options=options)
    prepared = pycolmap.Reconstruction(out / "colmap/sparse")
    by_name = {image.name: image for image in model.images.values()}
    pose_delta = max(float(np.max(np.abs(image.cam_from_world().matrix() - by_name[image.name].cam_from_world().matrix())))
                     for image in prepared.images.values())
    if pose_delta > 1e-12:
        raise ValueError("Slicing/undistortion changed normalized fixed poses")
    cameras = [dict(model=c.model_name, width=c.width, height=c.height, params=c.params.tolist())
               for c in prepared.cameras.values()]
    assert len(cameras) == 1 and cameras[0]["model"] == "PINHOLE"
    depth_support = {}
    for image in prepared.images.values():
        z = np.asarray([(image.cam_from_world() * prepared.points3D[p.point3D_id].xyz)[2]
                        for p in image.points2D if p.has_point3D()])
        z = z[z > 0]
        if len(z) < 11:
            raise ValueError("Insufficient native sparse depth alignment support")
        depth_support[image.name] = dict(points=len(z), p10_median_p90=np.percentile(z, [10, 50, 90]).tolist())
    receipt = dict(source_scene_sha256=sha(scene_path), source_path_change_only=True,
                   exporter_sha256=exporter_sha, native_export_camera_center_error=centers,
                   pycolmap=pycolmap.__version__, training=names, excluded_controls=controls,
                   cameras=cameras, sparse_points=prepared.num_points3D(),
                   normalization=dict(formula="normalized=scale*(scene-center)", scale=scale,
                                      center=center.tolist(), rotation="identity",
                                      scene_to_normalized=transform.tolist(),
                                      normalized_to_scene=np.linalg.inv(transform).tolist(),
                                      raw_source_bbox_max_extent=.1857064,
                                      target_bbox_max_extent=args.target_extent,
                                      meaning="root-frozen unit representation; not physical scale or shape fit"),
                   native_Sim3_point_error=point_error, native_Sim3_camera_error=camera_error,
                   normalized_pose_max_difference=pose_delta, depth_support=depth_support,
                   semantic_annotations_or_reference_input=False, physical_scale="unknown")
    dump(out / "receipt.json", receipt)
    verify_native_boundary(original, candidate, out)
    print(json.dumps(receipt, indent=2))


if __name__ == "__main__":
    main()
