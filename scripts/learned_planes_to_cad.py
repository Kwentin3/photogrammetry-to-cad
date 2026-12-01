"""Retained A display topology + frozen learned hybrid geometry -> native CAD input.

Representation adapter only: uses the existing build_open_patch.py consumer.
It neither creates thickness nor fits planes, fills learned mask holes, repairs
topology or reruns RANSAC. Outer boundaries remain explicitly unmeasured crops.
"""
import argparse
import copy
import json
from pathlib import Path

import numpy as np

from learned_planes import sha


def export(geometry_path, template_path, output):
    if output.exists():
        raise ValueError('Preserve prior CAD input; choose a new output path')
    result = json.loads(geometry_path.read_text(encoding='utf-8'))
    model = copy.deepcopy(json.loads(template_path.read_text(encoding='utf-8')))
    if model['source_sha256'] != result['cloud_sha256']:
        raise ValueError('Retained topology belongs to another cloud')
    if set(model['vertices']) != {'w0', 'w1', 'w2', 'w3', 'h0', 'h1', 'h2', 'h3', 's1', 's2'}:
        raise ValueError('Expected the retained two-wall, one-window A display topology')
    planes = {surface['id']: np.asarray(surface['plane']) for surface in result['surfaces'] if surface['status'] == 'fit'}
    main, side = planes['wall_rois'], planes['side_rois']
    joint = np.asarray(result['intersection']['origin'])
    direction = np.asarray(result['intersection']['direction'])
    vertices = {key: np.asarray(value) for key, value in model['vertices'].items()}
    # Only unmeasured display crops move to the already fitted planes/joint.
    for key in ['w0', 'w3']:
        point = vertices[key]
        vertices[key] = point - (point @ main[:3] + main[3]) * main[:3]
    for key in ['s1', 's2']:
        point = vertices[key]
        vertices[key] = point - (point @ side[:3] + side[3]) * side[:3]
    for key in ['w1', 'w2']:
        vertices[key] = joint + ((vertices[key] - joint) @ direction) * direction
    edges = result['edges']
    for key, point in zip(['h0', 'h1', 'h2', 'h3'],
                          [edges['window_top'][0], edges['window_top'][1],
                           edges['window_right'][1], edges['window_bottom'][1]]):
        vertices[key] = np.asarray(point)
    model.update(format='open-patch-v1',
                 scale=dict(status='unknown', nominal_mm_per_scene_unit=1.),
                 scene_transform=np.eye(4, dtype=int).tolist(),
                 vertices={key: value.tolist() for key, value in vertices.items()})
    model.pop('nominal_mm_per_scene_unit', None)
    model['provenance'] = dict(
        planes='Frozen native learned plane membership + retained AV5M + classical RANSAC/SVD; no new fit during CAD export',
        window=result['edges_contribution'],
        common_edge='Intersection of fitted planes; outer endpoints retain projected unmeasured display crop, not observed hidden endpoints',
        crop='Retained A display crop projected onto fitted planes/joint; no thickness or added hidden surfaces',
        manual_topology='Retained A two faces, one hole, one shared edge; inherited semantic annotations remain manual',
        template_sha256=sha(template_path), geometry_sha256=sha(geometry_path),
        native_inference_sha256=result['inference_sha256'],
        learned_native_boundary='Raw predicted segmentation holes/components are separate OBJ artifacts; this CAD hole uses the explicit inherited manual frame contour')
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(model, indent=2) + '\n', encoding='utf-8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--geometry', type=Path, required=True)
    parser.add_argument('--template', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    export(args.geometry, args.template, args.out)
