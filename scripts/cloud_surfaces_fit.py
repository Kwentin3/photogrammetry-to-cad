"""Native Point-SAM masks -> existing plane fit and finite supported hulls.

Convex support hulls are finite display surfaces; they do not establish hidden
boundaries or holes. Native Point2CAD receives a separate xyz+segmentID file.
"""
import argparse
import json
from pathlib import Path

import numpy as np
from scipy.spatial import ConvexHull

from cloud_cad_prepare import sha
from fit_architectural_patch import fit_plane, intersect_planes
from fit_visible_patch import residual_summary


def line_interval(origin, direction, center, axes, hull, tolerance):
    """Clip a 3D plane-intersection line to a convex support polygon."""
    p, d = (origin - center) @ axes.T, direction @ axes.T
    lower, upper = -np.inf, np.inf
    for equation in hull.equations:
        a, b = equation[:2] @ d, equation[:2] @ p + equation[2] - tolerance
        if abs(a) < 1e-12:
            if b > 0:
                return None
        elif a > 0:
            upper = min(upper, -b / a)
        else:
            lower = max(lower, -b / a)
    return [lower, upper] if lower < upper and np.isfinite([lower, upper]).all() else None


def run(args):
    data = np.load(args.input)
    inference = json.loads((args.prediction / 'inference.json').read_text(encoding='utf-8'))
    if sha(args.input) != inference['input_sha256']:
        raise ValueError('Inference belongs to another raw-cloud sample')
    native = np.load(args.prediction / 'native-masks.npz')
    xyz = data['scene_xyz']
    logits = np.stack([native['logits'][i, r['selected_candidate']]
                       for i, r in enumerate(inference['records'])])
    labels = np.argmax(logits, axis=0)
    assigned = np.max(logits, axis=0) > 0
    args.out.mkdir(parents=True, exist_ok=False)
    # This is predicted segmentation only; no original/source coordinates rotate.
    np.savetxt(args.out / 'point2cad-input.xyzc', np.column_stack((xyz[assigned], labels[assigned])), fmt='%.9g')
    np.savez_compressed(args.out / 'point2cad-source-ids.npz',
                        source_ids=data['scene_indices'][assigned], labels=labels[assigned],
                        sample_indices=np.flatnonzero(assigned))
    vertices, faces, edge_records, surfaces, fit_data = {}, [], [], [], []
    for i, target in enumerate(inference['records']):
        selected = np.flatnonzero(logits[i] > 0)
        record = dict(id=target['id'], mask_points=len(selected))
        if len(selected) < 100:
            record.update(status='missing', reason='Too few predicted points')
            surfaces.append(record)
            continue
        # Fit is descriptive: this split measures mask consistency, not external GT.
        holdout = selected[np.arange(len(selected)) % 5 == 0]
        train = selected[np.arange(len(selected)) % 5 != 0]
        plane, keep, center, axes, singular = fit_plane(xyz[train], args.threshold)
        support = xyz[train[keep]]
        projected = (support - center) @ axes.T
        hull = ConvexHull(projected)
        boundary = center + projected[hull.vertices] @ axes
        ids = []
        for j, point in enumerate(boundary):
            key = f'{target["id"]}-h{j}'
            vertices[key] = point.tolist()
            ids.append(key)
        faces.append(dict(id=target['id'], outer=ids, holes=[]))
        fit_data.append((target['id'], plane, center, axes, hull))
        record.update(status='fit', plane=plane.tolist(), train=len(train), inliers=len(keep),
                      holdout=len(holdout), holdout_residual=residual_summary(abs(xyz[holdout] @ plane[:3] + plane[3]), args.threshold),
                      support_spans=np.ptp(projected, axis=0).tolist(), singular_values=singular.tolist(),
                      convex_support_area=float(hull.volume), hull_vertices=len(boundary),
                      boundary='Convex observed-support hull only; holes/true object boundaries unknown')
        surfaces.append(record)
    for i, left in enumerate(fit_data):
        for right in fit_data[i + 1:]:
            if np.linalg.norm(np.cross(left[1][:3], right[1][:3])) < 1e-6:
                continue
            origin, direction = intersect_planes(left[1], right[1])
            intervals = [line_interval(origin, direction, item[2], item[3], item[4], args.threshold)
                         for item in (left, right)]
            if any(value is None for value in intervals):
                continue
            lo, hi = max(v[0] for v in intervals), min(v[1] for v in intervals)
            if hi <= lo:
                continue
            key = f'{left[0]}-{right[0]}-intersection'
            ids = [key + '-0', key + '-1']
            for name, parameter in zip(ids, (lo, hi)):
                vertices[name] = (origin + parameter * direction).tolist()
            edge_records.append(dict(id=key, vertices=ids))
    model = dict(format='open-patch-v1', scale=dict(status='unknown', nominal_mm_per_scene_unit=1),
                 scene_transform=np.eye(4, dtype=int).tolist(), vertices=vertices, faces=faces, edges=edge_records,
                 provenance=dict(input_sha256=sha(args.input), inference_sha256=sha(args.prediction / 'inference.json'),
                                 masks='Native selected Point-SAM masks, explicit point prompts',
                                 fit='Existing fit_architectural_patch.fit_plane RANSAC/SVD',
                                 boundary='Convex support hull, no hole recovery or hidden extrapolation',
                                 intersections='Plane intersections clipped to both hulls plus explicit threshold tolerance; separate curves, no claimed shared-face topology'))
    (args.out / 'parameters.json').write_text(json.dumps(model, indent=2), encoding='utf-8')
    with (args.out / 'surfaces.obj').open('w', encoding='utf-8') as stream:
        names = list(vertices)
        for name in names:
            stream.write('v ' + ' '.join(map(str, vertices[name])) + '\n')
        for face in faces:
            stream.write('f ' + ' '.join(str(names.index(name) + 1) for name in face['outer']) + '\n')
        for edge in edge_records:
            stream.write('l ' + ' '.join(str(names.index(name) + 1) for name in edge['vertices']) + '\n')
    report = dict(surfaces=surfaces, finite_intersections=len(edge_records), threshold_scene=args.threshold,
                  source_sha256=sha(args.input), native_masks_sha256=sha(args.prediction / 'native-masks.npz'),
                  point2cad_assigned_points=int(assigned.sum()),
                  point2cad_label_policy='Highest positive native logit among prompted masks; unassigned points omitted, no GT labels',
                  topology='PARTIAL: independent finite faces and clipped intersections; no observed holes/complete shared boundaries',
                  coordinate_frame='Original retained scene; scale unknown')
    (args.out / 'geometry.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(json.dumps(report))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, required=True)
    parser.add_argument('--prediction', type=Path, required=True)
    parser.add_argument('--threshold', type=float, required=True)
    parser.add_argument('--out', type=Path, required=True)
    run(parser.parse_args())
