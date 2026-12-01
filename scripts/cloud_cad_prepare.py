"""Raw reconstruction cloud -> preserved scene samples and reversible model input.

Input may be an unsegmented PLY or retained .npy XYZ/RGB arrays. Crop bounds,
when provided, are a declared spatial selection, never GT surface membership.
"""
import argparse
import hashlib
import json
from pathlib import Path


def sha(path):
    value = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            value.update(block)
    return value.hexdigest()


def run(args):
    import numpy as np
    import open3d as o3d
    if args.input.suffix.lower() == '.npy':
        xyz = np.load(args.input)
        rgb = np.load(args.rgb) if args.rgb else np.zeros_like(xyz)
    else:
        cloud = o3d.io.read_point_cloud(str(args.input))
        xyz = np.asarray(cloud.points)
        rgb = np.asarray(cloud.colors) if cloud.has_colors() else np.zeros_like(xyz)
    if xyz.ndim != 2 or xyz.shape[1] != 3 or not np.isfinite(xyz).all() or rgb.shape != xyz.shape:
        raise ValueError('Expected finite XYZ and corresponding RGB')
    if rgb.max() > 1:
        rgb = rgb / 255.
    original_count = len(xyz)
    indices = np.arange(len(xyz))
    source_indices = np.load(args.source_indices)['train'] if args.source_indices else indices
    if source_indices.shape != indices.shape:
        raise ValueError('Source-index map differs from the training cloud')
    if args.crop:
        bounds = np.asarray(args.crop).reshape(2, 3)
        keep = ((xyz >= bounds[0]) & (xyz <= bounds[1])).all(1)
        xyz, rgb, indices, source_indices = xyz[keep], rgb[keep], indices[keep], source_indices[keep]
    if len(xyz) < 256:
        raise ValueError('Too few observed cloud points')
    center = (xyz.min(0) + xyz.max(0)) / 2
    inverse_scale = float(np.ptp(xyz, axis=0).max() / 2.)
    if inverse_scale <= 0:
        raise ValueError('Degenerate cloud extent')
    random = np.random.RandomState(0)
    before_fps = random.choice(len(xyz), min(8192, len(xyz)), replace=False)
    pre = (xyz[before_fps] - center) / inverse_scale
    cloud = o3d.geometry.PointCloud(o3d.utility.Vector3dVector(pre))
    cad_points = np.asarray(cloud.farthest_point_down_sample(256).points)
    sam_indices = np.random.RandomState(0).choice(len(xyz), min(args.sam_points, len(xyz)), replace=False)
    sam_xyz, sam_rgb = xyz[sam_indices], rgb[sam_indices]
    sam_center = sam_xyz.mean(0)
    sam_radius = float(np.linalg.norm(sam_xyz - sam_center, axis=1).max())
    args.out.mkdir(parents=True, exist_ok=False)
    np.savez_compressed(args.out / 'input.npz', cad_points=cad_points.astype('float32'),
                        cad_pre_fps_train_indices=indices[before_fps],
                        cad_pre_fps_scene_indices=source_indices[before_fps],
                        scene_xyz=sam_xyz.astype('float64'), rgb=sam_rgb.astype('float32'),
                        train_indices=indices[sam_indices], scene_indices=source_indices[sam_indices],
                        sam_xyz=((sam_xyz - sam_center) / sam_radius).astype('float32'))
    transform = dict(center=center.tolist(), inverse_scene_scale=inverse_scale,
                     forward='x_normalized=(x_scene-center)/inverse_scene_scale',
                     inverse_cad='x_scene=x_cad/100*inverse_scene_scale+center',
                     scale_status='unknown', crop=args.crop,
                     sam_center=sam_center.tolist(), sam_radius=sam_radius)
    (args.out / 'transform.json').write_text(json.dumps(transform, indent=2), encoding='utf-8')
    report = dict(input_sha256=sha(args.input), rgb_sha256=sha(args.rgb) if args.rgb else None,
                  source_indices_sha256=sha(args.source_indices) if args.source_indices else None,
                  source_points=original_count, crop_points=len(xyz),
                  sam_points=len(sam_indices), pre_fps_points=len(before_fps), cad_points=256,
                  open3d=o3d.__version__, random_seed=0,
                  preprocessing='Raw points only; native Open3D FPS default start0; no resampling from reference mesh',
                  input_npz_sha256=sha(args.out / 'input.npz'), transform=transform)
    (args.out / 'manifest.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(json.dumps(report))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, required=True)
    parser.add_argument('--rgb', type=Path)
    parser.add_argument('--source-indices', type=Path)
    parser.add_argument('--crop', type=float, nargs=6, metavar=('X0', 'Y0', 'Z0', 'X1', 'Y1', 'Z1'))
    parser.add_argument('--sam-points', type=int, default=30000)
    parser.add_argument('--out', type=Path, required=True)
    run(parser.parse_args())
