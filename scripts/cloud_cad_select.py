"""Select among the fixed CAD candidates using valid native geometry and train only.

Uses the author's demo Chamfer formula: 8192 surface samples, scipy cKDTree,
sum of the two mean squared nearest distances in normalized [0,1] units.
The observed side is the same frozen 8192 raw training points, not a GT mesh.
Generated Python is never imported or executed here.
"""
import argparse
import hashlib
import json
from pathlib import Path


def run(args):
    import numpy as np
    import scipy
    from scipy.spatial import cKDTree

    data = np.load(args.input)
    transform = json.loads((args.input.parent / 'transform.json').read_text(encoding='utf8'))
    pool = data['cad_pre_fps_scene_indices']
    lookup = {int(value): index for index, value in enumerate(data['scene_indices'])}
    raw = data['scene_xyz'][[lookup[int(value)] for value in pool]]
    observed = (raw - transform['center']) / transform['inverse_scene_scale'] / 2 + .5
    rows = []
    trimesh_version = None
    for label, directory in args.candidate:
        directory = Path(directory)
        record = dict(candidate=label, directory=str(directory), accepted=False,
                      train_chamfer_squared=None)
        inspection = directory / 'inspection.json'
        if not inspection.exists():
            record['reason'] = 'No successful native execution/STEP roundtrip receipt'
            diagnostic = directory / 'INVALID-diagnostics.json'
            if diagnostic.exists():
                invalid = json.loads(diagnostic.read_text(encoding='utf8'))
                record['native'] = invalid['native']
                record['brep_errors'] = invalid['brep_errors']
        else:
            import trimesh
            trimesh_version = trimesh.__version__
            receipt = json.loads(inspection.read_text(encoding='utf8'))
            if not receipt['scene']['valid'] or not receipt['step_readback']['valid']:
                raise ValueError('An accepted receipt contains invalid native geometry')
            surface = directory / 'scene.stl'
            mesh = trimesh.load_mesh(surface, force='mesh')
            predicted, _ = trimesh.sample.sample_surface(mesh, 8192, seed=54)
            predicted = (predicted - transform['center']) / transform['inverse_scene_scale'] / 2 + .5
            raw_distance, _ = cKDTree(observed).query(predicted, k=1)
            pred_distance, _ = cKDTree(predicted).query(observed, k=1)
            score = float(np.mean(np.square(raw_distance)) + np.mean(np.square(pred_distance)))
            record.update(accepted=True, train_chamfer_squared=score,
                          surface_sha256=hashlib.sha256(surface.read_bytes()).hexdigest(),
                          source_sha256=receipt['source_sha256'])
        rows.append(record)
    valid = [row for row in rows if row['accepted']]
    chosen = min(valid, key=lambda row: row['train_chamfer_squared'])['candidate'] if valid else None
    report = dict(selected=chosen, candidates=rows, holdout_used=False, repair=False,
                  observed_pool_source_ids_sha256=hashlib.sha256(pool.tobytes()).hexdigest(),
                  sample_count=8192, surface_sampling_seed=54,
                  metric='Author demo sum of two mean squared cKDTree distances; normalized [0,1]',
                  deviation='Frozen observed raw train pool replaces GT mesh sampling',
                  numpy=np.__version__, scipy=scipy.__version__, trimesh=trimesh_version)
    args.out.write_text(json.dumps(report, indent=2), encoding='utf8')
    print(json.dumps(report))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, required=True)
    parser.add_argument('--candidate', nargs=2, action='append', required=True, metavar=('LABEL', 'NATIVE_OUTPUT'))
    parser.add_argument('--out', type=Path, required=True)
    run(parser.parse_args())
