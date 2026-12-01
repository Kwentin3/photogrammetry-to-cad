"""Reproduce only the frozen DTU24 light3/Tola dormer observations.

Uses official ZIP members, fsspec HTTP ranges and standard zipfile CRC checking.
No GT download, segmentation, fitting, model invocation or coordinate transform.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from datetime import datetime, timezone
from io import BytesIO
import hashlib
import json
from pathlib import Path
import time
import zipfile
import zlib


BENCHMARK = Path(__file__).resolve().parents[1] / 'examples/connected-cad/object-benchmark.json'
MIB = 1024 * 1024


def sha(data):
    return hashlib.sha256(data).hexdigest()


def json_bytes(value):
    # The accepted Windows write_text records use CRLF without a final newline.
    # Explicit newlines reproduce their hashes on Linux as well as Windows.
    return json.dumps(value, indent=2).replace('\n', '\r\n').encode('utf-8')


def verify_payload(path, spec):
    digest = hashlib.sha256()
    crc = 0
    size = 0
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(MIB), b''):
            digest.update(chunk)
            crc = zlib.crc32(chunk, crc)
            size += len(chunk)
    if (size, digest.hexdigest(), f'{crc:08x}') != (spec['bytes'], spec['sha256'], spec['crc32']):
        raise ValueError(f'Payload differs from frozen source: {path}')


def acquire(out, specs, deadline):
    import aiohttp
    import fsspec

    photos = [s for s in specs if s['path'].startswith('inputs/photos/')]
    other_archives = sorted({s['source_archive'] for s in specs if s not in photos})
    groups = [photos[index::4] for index in range(4)]
    groups += [[s for s in specs if s['source_archive'] == archive] for archive in other_archives]

    def fetch(group):
        missing = [s for s in group if not (out / s['path']).is_file()]
        if not missing:
            return
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError('Preparation deadline reached')
        with fsspec.open(missing[0]['source_archive'], 'rb', block_size=MIB,
                         cache_type='blockcache',
                         client_kwargs={'timeout': aiohttp.ClientTimeout(total=min(60, remaining))}) as remote:
            with zipfile.ZipFile(remote) as archive:
                for spec in missing:
                    if time.monotonic() >= deadline:
                        raise TimeoutError('Preparation deadline reached')
                    member = archive.getinfo(spec['source_member'])
                    if (member.file_size, f'{member.CRC:08x}') != (spec['bytes'], spec['crc32']):
                        raise ValueError('Official archive member changed')
                    data = archive.read(member)  # zipfile verifies the member CRC.
                    if sha(data) != spec['sha256']:
                        raise ValueError('Official payload changed')
                    path = out / spec['path']
                    path.parent.mkdir(parents=True, exist_ok=True)
                    temporary = path.with_name(path.name + '.dtu24-part')
                    try:
                        temporary.write_bytes(data)
                        temporary.replace(path)
                    finally:
                        temporary.unlink(missing_ok=True)

    # Four photo shards; cloud/calibration use the same bounded pool afterwards.
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(fetch, groups))


def exact_file(path, data, verify_only):
    if path.is_file():
        if path.read_bytes() != data:
            raise ValueError(f'Existing frozen file differs: {path}')
    elif verify_only:
        raise FileNotFoundError(path)
    else:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)


def array_file(path, arrays, verify_only, single=False):
    import numpy as np

    if path.is_file():
        actual = np.load(path, allow_pickle=False)
        if single:
            matches = np.array_equal(actual, arrays)
        else:
            with actual:
                matches = set(actual.files) == set(arrays) and all(
                    np.array_equal(actual[key], value) for key, value in arrays.items())
        if not matches:
            raise ValueError(f'Derived observations differ: {path}')
    elif verify_only:
        raise FileNotFoundError(path)
    else:
        path.parent.mkdir(parents=True, exist_ok=True)
        if single:
            np.save(path, arrays)
        else:
            np.savez_compressed(path, **arrays)


def previews(out, data, cameras, selection):
    from PIL import Image, ImageDraw
    from visible_patch_camera import projection_camera, project

    directory = out / 'verification'
    directory.mkdir(exist_ok=True)
    for view in [1, 25, 49]:
        path = directory / f'cloud-projection-{view:03d}.jpg'
        if path.exists():
            continue
        spec = cameras[view-1]
        cam = projection_camera(spec['P_world_to_pixel'], [1600, 1200])
        uv, depth = project(data['xyz'][::80], cam)
        keep = (depth > 0) & (uv[:, 0] >= 0) & (uv[:, 0] < 1600) & (uv[:, 1] >= 0) & (uv[:, 1] < 1200)
        with Image.open(out / spec['image']) as source:
            image = source.convert('RGB')
        draw = ImageDraw.Draw(image)
        for x, y in uv[keep]:
            draw.ellipse((x-1, y-1, x+1, y+1), fill=(20, 255, 20))
        image.resize((800, 600)).save(path, quality=90)
    sheet = directory / 'photos-contact-sheet.jpg'
    if not sheet.exists():
        image = Image.new('RGB', (2240, 1820), 'white')
        draw = ImageDraw.Draw(image)
        for index, spec in enumerate(cameras):
            x, y = (index % 7)*320, (index // 7)*260
            with Image.open(out / spec['image']) as source:
                thumb = source.convert('RGB')
            thumb.thumbnail((320, 240))
            image.paste(thumb, (x, y))
            draw.text((x+4, y+242), f'DTU24 light3 view{index+1:03d}', fill='black')
        image.save(sheet, quality=85)
    target = directory / 'target-dormer-photo025.jpg'
    if not target.exists():
        with Image.open(out / selection['source_image']) as source:
            image = source.convert('RGB')
        polygon = [tuple(point) for point in selection['polygon_xy']]
        ImageDraw.Draw(image).line(polygon + [polygon[0]], fill=(255, 0, 255), width=4)
        image.save(target, quality=90)


def prepare(args):
    import numpy as np
    from matplotlib.path import Path as Polygon
    from PIL import Image
    from visible_patch_camera import projection_camera, project

    started = time.monotonic()
    benchmark = json.loads(BENCHMARK.read_text(encoding='utf-8'))
    specs = benchmark['input_files']
    if len(specs) != 100 or sum(s['bytes'] for s in specs) != 139775568:
        raise ValueError('Unexpected DTU24 input manifest')
    if sum(s['bytes'] for s in specs) > args.max_payload_mib * MIB:
        raise ValueError('Selected payload exceeds the stated cap')
    existing_bytes = sum(p.stat().st_size for p in args.out.rglob('*') if p.is_file())
    missing_paths = {s['path'] for s in specs if not (args.out / s['path']).is_file()}
    missing_bytes = sum(s['bytes'] for s in specs if s['path'] in missing_paths)
    if existing_bytes + missing_bytes + 20*MIB > args.max_disk_mib * MIB:
        raise ValueError('Output plus selected payload exceeds the stated disk cap')
    for spec in specs:
        path = args.out / spec['path']
        if path.is_file():
            verify_payload(path, spec)
        elif args.verify_only:
            raise FileNotFoundError(path)
    if not args.verify_only:
        acquire(args.out, specs, started + args.max_seconds)
    for spec in specs:
        verify_payload(args.out / spec['path'], spec)

    cameras = []
    for index in range(1, 50):
        image = f'inputs/photos/rect_{index:03d}_3_r5000.png'
        with Image.open(args.out / image) as photo:
            if photo.size != (1600, 1200):
                raise ValueError('Unexpected photograph dimensions')
            photo.verify()
        matrix_path = f'inputs/calibration/pos_{index:03d}.txt'
        matrix = np.loadtxt(args.out / matrix_path)
        projection_camera(matrix, [1600, 1200])  # Validate via existing camera owner.
        cameras.append(dict(image=image, source_matrix=matrix_path, width=1600,
                            height=1200, P_world_to_pixel=matrix.tolist()))
    camera_data = json_bytes(dict(
        projection_convention='homogeneous pixels = P @ [X,Y,Z,1]; dataset supplied right-image camera matrices in shared STL frame; no fresh GT alignment',
        cameras=cameras))
    if sha(camera_data) != benchmark['cameras']['normalized_json_sha256']:
        raise ValueError('Camera conversion differs from accepted input')
    exact_file(args.out / 'inputs/cameras.json', camera_data, args.verify_only)

    cloud = args.out / 'inputs/photogrammetry/tola024_l3.ply'
    with cloud.open('rb') as stream:
        header = b''
        while not header.endswith(b'end_header\n') and len(header) < 4096:
            line = stream.readline()
            if not line:
                raise ValueError('Incomplete native PLY header')
            header += line
        if b'format binary_little_endian 1.0' not in header:
            raise ValueError('Unexpected frozen DTU PLY layout')
        # This exact SHA-bound DTU member has XYZ, normals and diffuse RGB.
        data = np.fromfile(stream, dtype=[('xyz', '<f4', 3), ('normal', '<f4', 3), ('rgb', 'u1', 3)])
    if len(data) != 825071 or not np.isfinite(data['xyz']).all():
        raise ValueError('Unexpected native cloud vertices')
    cam25 = projection_camera(np.asarray(cameras[24]['P_world_to_pixel']), [1600, 1200])
    pixels, depths = project(data['xyz'], cam25)
    selection = benchmark['roi_selection_record']
    ids = np.flatnonzero((depths > 0) & Polygon(selection['polygon_xy']).contains_points(pixels)).astype(np.int64)
    if len(ids) != 35329:
        raise ValueError('Observation ROI differs from accepted source IDs')
    buffer = BytesIO()
    np.save(buffer, ids)
    if sha(buffer.getvalue()) != benchmark['preparation_recipe']['source_ids_sha256']:
        raise ValueError('Native vertex ordering or ROI membership changed')
    target = args.out / 'inputs/target-dormer'
    array_file(target / 'projection-roi-source-ids.npy', ids, args.verify_only, single=True)
    array_file(target / 'projection-roi-observations.npz', dict(
        source_ids=ids, xyz=data['xyz'][ids], rgb=data['rgb'][ids], normal=data['normal'][ids]), args.verify_only)
    array_file(target / 'projection.npz', dict(
        source_ids=ids, pixels25=pixels[ids], depths25=depths[ids]), args.verify_only)
    exact_file(target / 'selection.json', json_bytes(selection), args.verify_only)

    # Historical baseline records stay byte-identical. The actual replay is
    # reported separately, so their pre-GT/pre-model statements retain their date.
    acquisition = deepcopy(benchmark['frozen_acquisition_record'])
    acquisition['files'] = specs
    for filename, record, expected in [
        ('acquisition-receipt.json', acquisition, benchmark['input_freeze']['receipt_sha256']),
        ('input-freeze.json', benchmark['frozen_input_record'], benchmark['input_freeze']['freeze_sha256'])]:
        raw = json_bytes(record)
        if sha(raw) != expected:
            raise ValueError(f'Historical frozen record changed: {filename}')
        exact_file(args.out / filename, raw, args.verify_only)
    if not args.verify_only:
        previews(args.out, data, cameras, selection)
    if time.monotonic() - started > args.max_seconds:
        raise TimeoutError('Preparation deadline reached; completed files can be verified on resume')
    result = dict(mode='verify-only' if args.verify_only else 'prepare',
        verified_files=100, verified_payload_bytes=139775568, source_points=len(data), roi_points=len(ids),
        downloaded_payloads=0 if args.verify_only else len(missing_paths),
        camera_count=49, source_ids_identical=True, projection_arrays_identical=True,
        native_roi_rgb_min=data['rgb'][ids].min(axis=0).tolist(),
        native_roi_rgb_max=data['rgb'][ids].max(axis=0).tolist(),
        units='native dataset coordinates; nominal CAD units, no independently established physical accuracy',
        historical_freeze_sha256=benchmark['input_freeze']['freeze_sha256'],
        benchmark_sha256=sha(BENCHMARK.read_bytes()), reference_read_or_downloaded=False,
        coordinate_transform=False, utc=datetime.now(timezone.utc).isoformat(), seconds=time.monotonic()-started)
    if not args.verify_only:
        (args.out / 'preparation-receipt.json').write_bytes(json_bytes(result))
    print(json.dumps(result, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True, help='Private dataset directory outside Git')
    parser.add_argument('--verify-only', action='store_true', help='Read-only: no network or file writes')
    parser.add_argument('--max-seconds', type=int, default=180, help='Preparation deadline, 1..180; also bound the process externally')
    parser.add_argument('--max-payload-mib', type=int, default=250, help='Selected native payload cap, 1..250 MiB; not a wire-traffic claim')
    parser.add_argument('--max-disk-mib', type=int, default=1000, help='Output directory cap, 1..1000 MiB')
    args = parser.parse_args()
    if not (1 <= args.max_seconds <= 180 and 1 <= args.max_payload_mib <= 250 and 1 <= args.max_disk_mib <= 1000):
        parser.error('Limits must stay within the documented caps')
    prepare(args)


if __name__ == '__main__':
    main()
