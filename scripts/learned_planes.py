"""Native LIMAP PxwPlanar inference; segmentation export, no camera adjustment."""
import argparse
import hashlib
import json
import time
from pathlib import Path

import numpy as np


def sha(path):
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(8 * 1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def infer(args):
    import cv2
    import torch
    import limap
    from limap.image.groups import planelib

    if args.out.exists() and any(args.out.iterdir()):
        raise ValueError('Use a fresh output directory')
    assert torch.cuda.is_available(), 'GPU experiment requires CUDA'
    args.out.mkdir(parents=True, exist_ok=True)
    benchmark = json.loads(args.benchmark.read_text(encoding='utf-8'))
    ids = benchmark[args.node]['detector_control_training']
    options = planelib.DetectorOptions()
    options.pxwplanar_options.model_path = str(args.checkpoint)
    detector = planelib.get_plane_detector('pxwplanar', options)
    records = []
    for suffix in ids:
        matches = list(args.images.glob('*_' + suffix + '.jpg'))
        if len(matches) != 1:
            raise ValueError(f'Expected one source for {suffix}, got {len(matches)}')
        source = matches[0]
        image = cv2.imread(str(source))
        if image is None:
            raise ValueError('Cannot read source image')
        h, w = image.shape[:2]
        width, height = 1040, round(h * 1040 / w)
        image = cv2.resize(image, (width, height), interpolation=cv2.INTER_AREA)
        # Native detector accepts paths; PNG preserves the exact resized input.
        input_path = args.out / (source.stem + '-input.png')
        cv2.imwrite(str(input_path), image)
        torch.cuda.reset_peak_memory_stats()
        started = time.monotonic()
        labels, normals, depth, planarity = detector.detect_plane_mask_with_normals(input_path)
        torch.cuda.synchronize()
        elapsed = time.monotonic() - started
        np.savez_compressed(args.out / (source.stem + '.npz'), labels=labels,
                            normals=normals, depth=depth, planarity_mask=planarity)
        # Deterministic colors are display only; zero stays black.
        colors = np.random.default_rng(52).integers(35, 255, (int(labels.max()) + 1, 3), dtype=np.uint8)
        colors[0] = 0
        cv2.imwrite(str(args.out / (source.stem + '-planes.jpg')), colors[labels])
        record = dict(image=source.name, source_sha256=sha(source), input_sha256=sha(input_path),
                      original_size=[w, h], output_size=[width, height], seconds=elapsed,
                      plane_count=int(labels.max()), pixel_counts=np.bincount(labels.ravel().astype(int)).tolist(),
                      peak_cuda_allocated_bytes=torch.cuda.max_memory_allocated())
        records.append(record)
        print(json.dumps(record), flush=True)
    report = dict(method='LIMAP public PxwPlanar.detect_plane_mask_with_normals',
                  limap_version=limap.__version__, torch_version=torch.__version__,
                  benchmark_sha256=sha(args.benchmark), checkpoint_sha256=sha(args.checkpoint),
                  node=args.node, input_policy='Full RGB, area resize long side1040, native internal512x768; raw distorted image grid',
                  parameters=dict(tokens=1600, planarity=.3, normal_degrees=5., relative_depth=.025,
                                  neighbors=8, min_num_pixels=500),
                  geometry_boundary='Labels only transferred using original AV projection; learned monocular metric depth is not scene scale',
                  records=records)
    (args.out / 'inference.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--images', type=Path, required=True)
    parser.add_argument('--benchmark', type=Path, required=True)
    parser.add_argument('--checkpoint', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--node', choices=['first', 'second'], required=True)
    infer(parser.parse_args())
