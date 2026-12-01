"""Third-view visibility/label accounting on frozen selected point indices; no fit."""
import argparse
import json
import os
from pathlib import Path

os.environ['OMP_NUM_THREADS'] = '1'
os.environ['OPENBLAS_NUM_THREADS'] = '1'
import numpy as np

from fit_architectural_patch import read_ascii_xyz
from fit_visible_patch import roi_mask
from visible_patch_camera import camera, project
from learned_planes import sha


def assess(args):
    if args.out.exists():
        raise ValueError('Preserve prior assessment; use a fresh output path')
    report = json.loads((args.fit / 'geometry.json').read_text(encoding='utf-8'))
    if sha(args.cloud) != report['cloud_sha256'] or sha(args.scene) != report['scene_sha256'] or sha(args.selection) != report['selection_sha256']:
        raise ValueError('Frozen fit/source mismatch')
    inference = json.loads((args.predictions / 'inference.json').read_text(encoding='utf-8'))
    if sha(args.predictions / 'inference.json') != report['inference_sha256']:
        raise ValueError('Frozen fit/native inference mismatch')
    selection = json.loads(args.selection.read_text(encoding='utf-8'))
    image = selection['training'][2]['image']
    record = next(r for r in inference['records'] if r['image'] == image)
    if sha(args.images / image) != record['source_sha256']:
        raise ValueError('Third-view retained source image mismatch')
    labels = np.load(args.predictions / (Path(image).stem + '.npz'))['labels']
    height, width = labels.shape
    xyz, _ = read_ascii_xyz(args.cloud)
    cam = camera(json.loads(args.scene.read_text(encoding='utf-8')), image)
    pixels, depth = project(xyz, cam)
    grid = (pixels + .5) / cam['size'] * [width, height] - .5
    in_fov = np.isfinite(grid).all(1) & (depth > 0) & (grid >= -.5).all(1) & (grid < np.asarray([width, height]) - .5).all(1)
    visible = in_fov & roi_mask(xyz, cam, [[0, 0], [1, 0], [1, 1], [0, 1]], True)
    ij = np.floor(np.where(visible[:, None], grid, -1) + .5).astype(int)
    point_labels = np.zeros(len(xyz), dtype=labels.dtype)
    point_labels[visible] = labels[ij[visible, 1], ij[visible, 0]]
    result = dict(frozen_fit_sha256=sha(args.fit / 'geometry.json'), image=image,
                  meaning='Third-view agreement on fixed first-two-view selected points, separating visibility; no RANSAC or new plane fitting',
                  occlusion_owner='Existing roi_mask4originalpx nearest-depth cells, tolerance.03scene units; approximate reconstructed-cloud visibility, not independent depth truth', surfaces=[])
    for surface in report['surfaces']:
        key = surface['id']
        if surface['status'] != 'fit':
            result['surfaces'].append(dict(id=key, status='no_frozen_fit'))
            continue
        indices = np.load(args.fit / (key + '-indices.npz'))
        chosen = np.union1d(indices['train'], indices['holdout'])
        eligible = chosen[visible[chosen]]
        label = report['label_choices'][2][key]['label']
        matching = int(np.sum(point_labels[eligible] == label)) if label is not None else 0
        result['surfaces'].append(dict(id=key, selected=len(chosen),
            outside_fov_nonfinite_or_behind=int(np.sum(~in_fov[chosen])),
            in_fov_but_occluded=int(np.sum(in_fov[chosen] & ~visible[chosen])),
            visible=len(eligible), visible_label_match=matching,
            visible_label_mismatch_or_nonplanar=len(eligible) - matching,
            raw_all_selected_overlap=matching / len(chosen),
            visible_label_agreement=matching / len(eligible) if len(eligible) else None))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    for name in ['cloud', 'scene', 'images', 'selection', 'predictions', 'fit', 'out']:
        p.add_argument('--' + name, type=Path, required=True)
    assess(p.parse_args())
