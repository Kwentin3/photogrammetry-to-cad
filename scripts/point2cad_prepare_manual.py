"""Prepare an explicitly manual Point2CAD control from calibrated image ROIs.

The observation owner supplies XYZ, source IDs and already projected pixels.
Optional plane inspection delegates to the existing fitting owner. This helper
neither projects geometry nor claims automatic segmentation.
"""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from scipy.spatial import Delaunay

from cloud_cad_prepare import sha


def run(args):
    observation = np.load(args.observations)
    projection = np.load(args.projection)
    selection = json.loads(args.selection.read_text(encoding='utf-8'))
    if selection['purpose'] != 'manual-oracle-control-only':
        raise ValueError('Explicit manual control purpose is required')
    for name, path in (('observations', args.observations), ('projection', args.projection)):
        if sha(path) != selection[name + '_sha256']:
            raise ValueError(f'Selection belongs to another {name} artifact')
    ids = observation['source_ids']
    if not np.array_equal(ids, projection['source_ids']) or len(np.unique(ids)) != len(ids):
        raise ValueError('Projection and XYZ must share unique source point IDs')
    xyz = observation['xyz']
    pixels = projection[selection['pixels_key']]
    depth = projection[selection['depths_key']]
    if xyz.shape != (len(ids), 3) or pixels.shape != (len(ids), 2) or depth.shape != (len(ids),):
        raise ValueError('XYZ/pixel/depth shape mismatch')
    valid = np.isfinite(xyz).all(1) & np.isfinite(pixels).all(1) & np.isfinite(depth) & (depth > 0)
    labels = np.full(len(ids), -1, dtype=int)
    records = []
    for label, surface in enumerate(selection['surfaces']):
        polygon = np.asarray(surface['polygon_xy'], dtype=float)
        if polygon.ndim != 2 or polygon.shape[1] != 2 or not np.isfinite(polygon).all():
            raise ValueError('Expected finite 2D polygon vertices')
        keep = valid & (Delaunay(polygon).find_simplex(pixels) >= 0)
        if np.any(labels[keep] >= 0):
            raise ValueError('Manual surface polygons overlap on actual points')
        if keep.sum() < 20:
            raise ValueError('Native Point2CAD requires at least20points per surface')
        labels[keep] = label
        records.append(dict(id=surface['id'], native_label=label, points=int(keep.sum()),
                            polygon_xy=surface['polygon_xy'],
                            depth_percentiles=np.percentile(depth[keep], [0, 5, 50, 95, 100]).tolist()))
    assigned = labels >= 0
    args.out.mkdir(parents=True, exist_ok=False)
    np.savetxt(args.out / 'manual-input.xyzc', np.column_stack((xyz[assigned], labels[assigned])), fmt='%.9g')
    np.savez_compressed(args.out / 'manual-source-ids.npz', source_ids=ids[assigned], labels=labels[assigned])
    (args.out / 'selection.json').write_bytes(args.selection.read_bytes())
    report = dict(purpose=selection['purpose'], automatic_segmentation=False, gt_used=False,
                  observations_sha256=sha(args.observations), projection_sha256=sha(args.projection),
                  selection_sha256=sha(args.selection), native_input_sha256=sha(args.out / 'manual-input.xyzc'),
                  selection_semantic_sha256=hashlib.sha256(json.dumps(
                      selection, sort_keys=True, separators=(',', ':'), ensure_ascii=False).encode('utf-8')).hexdigest(),
                  points=int(assigned.sum()), unassigned_points=int((~assigned).sum()), surfaces=records,
                  geometry_transform='None; exact observed XYZ',
                  limitation='Manual image polygons may include occluded/background points; inspect native geometry before treating as a reliable solver oracle')
    (args.out / 'preparation.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    if args.fit_threshold is not None:
        from fit_architectural_patch import fit_plane
        from fit_visible_patch import residual_summary
        fitted, planes = [], []
        for label in range(len(records)):
            points = xyz[labels == label]
            plane, keep, _, _, singular = fit_plane(points, args.fit_threshold)
            fitted.append(dict(label=label, points=len(points), inliers=len(keep),
                               plane=plane.tolist(), threshold_native_units=args.fit_threshold,
                               residual=residual_summary(np.abs(points @ plane[:3] + plane[3]), args.fit_threshold),
                               singular_values=singular.tolist()))
            planes.append(plane)
        angles = [dict(labels=[i, j], unoriented_angle_deg=float(np.degrees(
            np.arccos(np.clip(abs(planes[i][:3] @ planes[j][:3]), 0, 1)))))
            for i in range(len(planes)) for j in range(i + 1, len(planes))]
        inspection = dict(purpose='manual-oracle-consistency-inspection',
                          manual_input='Explicit source-photo inset polygons; no GT',
                          owner='Existing fit_architectural_patch.fit_plane, RANSAC2000/seed42/SVD',
                          constraints='No right angles/axis alignment/thickness imposed',
                          surfaces=fitted, plane_angles=angles)
        (args.out / 'plane-inspection.json').write_text(json.dumps(inspection, indent=2), encoding='utf-8')
    print(json.dumps(report))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--observations', type=Path, required=True)
    parser.add_argument('--projection', type=Path, required=True)
    parser.add_argument('--selection', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--fit-threshold', type=float, help='Optional existing plane-fit inspection, in unchanged input units')
    args = parser.parse_args()
    if args.fit_threshold is not None and args.fit_threshold <= 0:
        parser.error('Fit threshold must be positive')
    run(args)
