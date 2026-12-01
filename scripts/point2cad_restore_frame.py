"""Restore native Point2CAD mesh/topology exports to the exact input frame.

The author owns normalization. Derive and check its affine map from the actual
input/output coordinate arrays; do not reimplement PCA, scale or pose selection.
"""
import argparse
import json
from pathlib import Path
import sys

import numpy as np
import trimesh

from cloud_cad_prepare import sha


def run(args):
    sys.path.insert(0, str(args.author.resolve()))
    from point2cad.utils import normalize_points
    original = np.loadtxt(args.input).astype(np.float32)
    if original.ndim != 2 or original.shape[1] != 4 or not np.isfinite(original).all():
        raise ValueError('Expected native finite XYZ+surfaceID input')
    xyz = original[:, :3]
    normalized = normalize_points(xyz)
    coefficients, _, rank, _ = np.linalg.lstsq(np.column_stack((xyz, np.ones(len(xyz)))), normalized, rcond=None)
    if rank != 4:
        raise ValueError('Input cannot uniquely bind a full3D affine normalization map')
    forward = np.eye(4)
    forward[:3] = coefficients.T
    inverse = np.linalg.inv(forward)
    replay = trimesh.transform_points(xyz, forward)
    replay_error = float(np.linalg.norm(replay - normalized, axis=1).max())
    inverse_error = float(np.linalg.norm(trimesh.transform_points(normalized, inverse) - xyz, axis=1).max())
    if replay_error > 1e-5:
        raise ValueError('Derived map does not reproduce native normalized coordinates')
    args.out.mkdir(parents=True, exist_ok=False)
    artifacts = []
    for stage in ('unclipped', 'clipped'):
        path = args.native_out / stage / 'mesh.ply'
        mesh = trimesh.load_mesh(path, process=False)
        mesh.apply_transform(inverse)
        output = args.out / (stage + '-scene.ply')
        mesh.export(output)
        artifacts.append(dict(stage=stage, native_sha256=sha(path), scene_sha256=sha(output),
                              vertices=len(mesh.vertices), faces=len(mesh.faces)))
    topology_path = args.native_out / 'topo/topo.json'
    topology = json.loads(topology_path.read_text(encoding='utf-8'))
    for curve in topology['curves']:
        curve['pv_points'] = trimesh.transform_points(np.asarray(curve['pv_points']), inverse).tolist()
    if topology['corners']:
        topology['corners'] = trimesh.transform_points(np.asarray(topology['corners']), inverse).tolist()
    (args.out / 'topology-scene.json').write_text(json.dumps(topology, indent=2), encoding='utf-8')
    report = dict(input_sha256=sha(args.input), native_normalizer_sha256=sha(args.author / 'point2cad/utils.py'),
                  owner='Native point2cad.utils.normalize_points on the exact float32 CLI input',
                  forward_input_to_native=forward.tolist(), inverse_native_to_input=inverse.tolist(),
                  replay_max_error_normalized=replay_error, inverse_max_error_input_units=inverse_error,
                  artifacts=artifacts, native_topology_sha256=sha(topology_path),
                  restored_topology_sha256=sha(args.out / 'topology-scene.json'),
                  intersection_curves=len(topology['curves']), corners=len(topology['corners']),
                  claim='Representation transform only; original input units preserved, no GT registration, new fit, angle constraint, metric accuracy or STEP claim')
    (args.out / 'frame.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(json.dumps(report))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--author', type=Path, required=True)
    parser.add_argument('--input', type=Path, required=True)
    parser.add_argument('--native-out', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    run(parser.parse_args())
