"""Bound native Point2CAD's dense grid memory with a fixed observed subset.

Preserve labels and original source identities. This changes observation density,
not solver settings, XYZ, labels or hidden geometry.
"""
import argparse
import json
from pathlib import Path

import numpy as np

from cloud_cad_prepare import sha


def run(args):
    points = np.loadtxt(args.input)
    if points.ndim != 2 or points.shape[1] != 4 or not np.isfinite(points).all():
        raise ValueError('Expected finite native XYZ+surfaceID input')
    labels = points[:, 3].astype(int)
    if not np.array_equal(points[:, 3], labels):
        raise ValueError('Surface IDs must be integers')
    if args.source_ids:
        source = np.load(args.source_ids)
        ids = source['source_ids']
        if len(ids) != len(points) or not np.array_equal(source['labels'], labels):
            raise ValueError('Source identities/labels differ from native input rows')
        identity = 'Original observation source IDs from native input writer'
    else:
        ids = np.arange(len(points))
        identity = 'Zero-based row in the immutable author XYZC input'
    rng = np.random.default_rng(args.seed)
    indices = []
    counts = []
    for label in np.unique(labels):
        candidates = np.flatnonzero(labels == label)
        selected = rng.choice(candidates, min(args.max_points_per_surface, len(candidates)), replace=False)
        indices.extend(selected.tolist())
        counts.append(dict(label=int(label), original=len(candidates), selected=len(selected)))
    indices = np.sort(indices)
    args.out.mkdir(parents=True, exist_ok=False)
    np.savetxt(args.out / 'input.xyzc', points[indices], fmt='%.17g')
    check = np.loadtxt(args.out / 'input.xyzc')
    if not np.array_equal(check, points[indices]):
        raise ValueError('Native input serialization changed selected XYZ or labels')
    np.savez_compressed(args.out / 'source-ids.npz', source_ids=ids[indices],
                        input_row_indices=indices, labels=labels[indices])
    report = dict(original_input_sha256=sha(args.input), sampled_input_sha256=sha(args.out / 'input.xyzc'),
                  original_source_ids_sha256=sha(args.source_ids) if args.source_ids else None,
                  source_ids_sha256=sha(args.out / 'source-ids.npz'),
                  identity=identity, seed=args.seed, max_points_per_surface=args.max_points_per_surface,
                  original_points=len(points), selected_points=len(indices), surfaces=counts,
                  method='NumPy default_rng fixed random subset per existing label, original row order',
                  xyz_and_labels_unchanged=True, solver_modified=False,
                  reason='Native create_grid retains dense grid×upsampled-input distances; three3GiB-bounded CPU cases use the same observation-density rule')
    (args.out / 'sampling.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(json.dumps(report))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, required=True)
    parser.add_argument('--source-ids', type=Path)
    parser.add_argument('--max-points-per-surface', type=int, default=512)
    parser.add_argument('--seed', type=int, default=56)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    if args.max_points_per_surface < 20:
        parser.error('Native Point2CAD requires at least20points per surface')
    run(args)
