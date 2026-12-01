"""Separate photo RGB feature variant on an unchanged frozen Point-SAM pool.

Use the input owner's saved calibrated projections. This is single-view photo
color, not native MVS color or visibility/depth reconstruction.
"""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image

from cloud_cad_prepare import sha


def run(args):
    original = np.load(args.input / 'input.npz')
    projection = np.load(args.projection)
    ids = projection['source_ids']
    if len(np.unique(ids)) != len(ids):
        raise ValueError('Projection source IDs must be unique')
    index = {int(source): i for i, source in enumerate(ids)}
    rows = np.array([index[int(source)] for source in original['scene_indices']])
    pixels = projection[args.pixels_key][rows]
    if pixels.shape != (len(rows), 2) or not np.isfinite(pixels).all():
        raise ValueError('Expected one finite calibrated pixel per frozen point')
    photo = np.asarray(Image.open(args.photo).convert('RGB'))
    nearest = np.rint(pixels).astype(int)
    if np.any(nearest < 0) or np.any(nearest >= np.array([photo.shape[1], photo.shape[0]])):
        raise ValueError('A projected point is outside the source photo')
    values = {key: original[key] for key in original.files}
    values['rgb'] = photo[nearest[:, 1], nearest[:, 0]].astype('float32') / 255.
    args.out.mkdir(parents=True, exist_ok=False)
    np.savez_compressed(args.out / 'input.npz', **values)
    check = np.load(args.out / 'input.npz')
    unchanged = all(np.array_equal(check[key], original[key]) for key in original.files if key != 'rgb')
    if not unchanged:
        raise ValueError('Feature variant changed frozen geometry or point identity')
    prompts = json.loads((args.input / 'prompts.json').read_text(encoding='utf-8'))
    if prompts['input_sha256'] != sha(args.input / 'input.npz'):
        raise ValueError('Prompts belong to another original input')
    prompts['input_sha256'] = sha(args.out / 'input.npz')
    prompts['photo_feature_variant'] = True
    (args.out / 'prompts.json').write_text(json.dumps(prompts, indent=2), encoding='utf-8')
    (args.out / 'transform.json').write_bytes((args.input / 'transform.json').read_bytes())
    report = dict(original_input_sha256=sha(args.input / 'input.npz'),
                  output_input_sha256=sha(args.out / 'input.npz'), photo_sha256=sha(args.photo),
                  projection_sha256=sha(args.projection), pixels_key=args.pixels_key,
                  source_ids_sha256=hashlib.sha256(original['scene_indices'].tobytes()).hexdigest(),
                  geometry_and_pool_unchanged=unchanged, prompt_points_unchanged=True,
                  rgb_range=[float(values['rgb'].min()), float(values['rgb'].max())],
                  rgb_channel_means=values['rgb'].mean(0).tolist(),
                  method='Nearest integer pixel in one source photo using saved calibrated projection/source IDs',
                  limitation='Photo color only; occluded/background points inherit foreground photo pixels. No visibility reconstruction, geometry change, native MVS color, GT or manual color palette.')
    (args.out / 'manifest.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(json.dumps(report))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, required=True)
    parser.add_argument('--projection', type=Path, required=True)
    parser.add_argument('--pixels-key', default='pixels25')
    parser.add_argument('--photo', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    run(parser.parse_args())
