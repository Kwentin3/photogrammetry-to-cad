"""Bounded manual-semantic LSD -> native LIMAP line triangulation pilot.

Input camera poses are read by pycolmap; native undistortion keeps each K with
its image. Annotations select detections, never supply segment endpoints.
Only the training entries of selection.json are opened.
"""
import argparse
import copy
import itertools
import json
from pathlib import Path

import cv2
import limap
import limap.estimators.triangulation as triangulation
import numpy as np
import pycolmap
import pytlsd


def write_json(path, obj):
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False), encoding="utf-8")


def segment_dist(points, segment):
    a, b = np.asarray(segment)
    t = ((points-a) @ (b-a))/np.sum((b-a)**2)
    foot = a+np.clip(t, 0, 1)[:, None]*(b-a)
    return np.linalg.norm(points-foot, axis=1)


def cross2(a, b):
    return a[..., 0]*b[..., 1]-a[..., 1]*b[..., 0]


def project(points, image, cam):
    local = image.cam_from_world() * points
    return cam.img_from_cam(local), local[:, 2]


def targets(row):
    c = np.asarray(row['window_corners'], dtype=float)*4
    return dict(window_top=c[[0, 1]], window_right=c[[1, 2]],
                window_bottom=c[[2, 3]], window_left=c[[3, 0]],
                wall_corner=np.asarray(row['corner_segment'], dtype=float)*4)


def select_segments(detections, target, corridor=12, angle_deg=12):
    direction = target[1]-target[0]
    length = np.linalg.norm(direction)
    direction /= length
    candidates = []
    for index, seg in enumerate(detections):
        seg = seg[:4].reshape(2, 2).astype(float)
        delta = seg[1]-seg[0]
        size = np.linalg.norm(delta)
        if size < 15:
            continue
        angle = np.degrees(np.arccos(np.clip(abs(delta @ direction)/size, 0, 1)))
        across = np.abs(cross2(direction, seg-target[0]))
        along = (seg-target[0]) @ direction
        overlap = max(0, min(along.max(), length)-max(along.min(), 0))
        if angle > angle_deg or across.max() > corridor or overlap < 15:
            continue
        score = float(across.mean()+angle*0.2-0.02*overlap)
        if delta @ direction < 0:
            seg = seg[::-1]
        candidates.append(dict(index=index, segment=seg.tolist(), score=score,
                               angle_deg=float(angle), offset_px=float(across.mean()),
                               annotation_overlap_fraction=float(overlap/length),
                               length_px=float(size)))
    return sorted(candidates, key=lambda c: c['score'])


def run(args):
    cv2.setNumThreads(1)
    out = Path(args.output)
    out.mkdir(parents=True, exist_ok=True)
    selection = json.loads(Path(args.selection).read_text(encoding='utf-8'))
    recon = pycolmap.Reconstruction(args.model)
    original_cameras = {i: copy.deepcopy(c) for i, c in recon.cameras.items()}
    views = {}
    for row in selection['training']:
        image = next(i for i in recon.images.values() if i.name == row['image'])
        original = original_cameras[image.camera_id]
        bitmap = pycolmap.Bitmap.read(str(Path(args.images)/image.name), True)
        if bitmap is None:
            raise RuntimeError(f'Cannot read training image {image.name}')
        options = pycolmap.UndistortCameraOptions()
        undistorted_bitmap, undistorted_camera = pycolmap.undistort_image(options, bitmap, original)
        rgb = undistorted_bitmap.to_array()
        scale = min(1.0, args.max_dim/max(rgb.shape[:2]))
        rgb = cv2.resize(rgb, (round(rgb.shape[1]*scale), round(rgb.shape[0]*scale)))
        undistorted_camera.rescale(rgb.shape[1], rgb.shape[0])
        # All training share one input camera; setting it only after undistortion
        # preserves the original calibration in original_cameras.
        camera = recon.cameras[image.camera_id]
        camera.model = undistorted_camera.model
        camera.width, camera.height = undistorted_camera.width, undistorted_camera.height
        camera.params = undistorted_camera.params
        gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
        detections = pytlsd.lsd(gray.astype(np.float64))
        annotated = targets(row)
        detected = {}
        canvas = rgb.copy()
        for j, (label, coords) in enumerate(annotated.items()):
            rays = original.cam_from_img(coords)
            target = camera.img_from_cam(np.c_[rays, np.ones(len(rays))])
            candidates = select_segments(detections, target)
            detected[label] = dict(annotation_undistorted=target.tolist(),
                                   candidates=candidates, selected=candidates[0] if candidates else None)
            cv2.line(canvas, *[tuple(np.round(p).astype(int)) for p in target], (255, 255, 0), 1)
            if candidates:
                segment = candidates[0]['segment']
                cv2.line(canvas, *[tuple(np.round(p).astype(int)) for p in segment], (255, 0, 0), 3)
                cv2.putText(canvas, label, tuple(np.round(segment[0]).astype(int)),
                            cv2.FONT_HERSHEY_SIMPLEX, .4, (0, 0, 255), 1)
        cv2.imwrite(str(out/(image.name+'.png')), cv2.cvtColor(canvas, cv2.COLOR_RGB2BGR))
        views[image.name] = dict(image=image, original_camera=original, camera=copy.deepcopy(camera),
                                detections=detected, lsd_count=len(detections))
    # Fixture: exact projected 3D line in the actual fixed camera poses, pinhole K.
    first, second = list(views.values())[:2]
    seed = next(np.asarray(p.xyz) for p in recon.points3D.values()
                if all((v['image'].cam_from_world()*p.xyz)[2] > 0.1 for v in views.values()))
    known = np.array([seed, seed+np.array([.05, .03, .02])])
    projected = [project(known, v['image'], v['camera'])[0] for v in [first, second]]
    line = triangulation.triangulate_line(limap.geometry.Line2d(projected[0]), first['image'],
                                          limap.geometry.Line2d(projected[1]), second['image'])
    recovered = np.array([line.start, line.end]) if line is not None else np.full((2, 3), np.nan)
    error = float(np.max(np.linalg.norm(recovered-known, axis=1)))
    if not error < 1e-7:
        raise RuntimeError(f'Native line fixture failed: {error}')
    results = {}
    for label in selection['target_edges']:
        pairs = []
        for (name1, v1), (name2, v2) in itertools.combinations(views.items(), 2):
            s1, s2 = [v['detections'][label]['selected'] for v in [v1, v2]]
            if s1 is None or s2 is None:
                continue
            line = triangulation.triangulate_line(limap.geometry.Line2d(np.array(s1['segment'])), v1['image'],
                                                  limap.geometry.Line2d(np.array(s2['segment'])), v2['image'])
            if line is None:
                continue
            xyz = np.array([line.start, line.end])
            if not np.isfinite(xyz).all():
                continue
            diagnostics = {}
            for name, view in views.items():
                selected = view['detections'][label]['selected']
                if selected is None:
                    continue
                samples = xyz[0]+np.linspace(0, 1, 101)[:, None]*(xyz[1]-xyz[0])
                px, depth = project(samples, view['image'], view['camera'])
                target = np.array(selected['segment'])
                delta = target[1]-target[0]
                infinite = abs(cross2(delta, px-target[0]))/np.linalg.norm(delta)
                finite = segment_dist(px, target)
                diagnostics[name] = dict(infinite_median_px=float(np.median(infinite)),
                                         infinite_p95_px=float(np.percentile(infinite, 95)),
                                         finite_median_px=float(np.median(finite)),
                                         finite_p95_px=float(np.percentile(finite, 95)),
                                         positive_depth=bool(np.all(depth > 0)),
                                         role='pair' if name in [name1, name2] else 'third_training')
            third = [d for d in diagnostics.values() if d['role'] == 'third_training']
            score = max((d['infinite_p95_px'] for d in third), default=float('inf'))
            pairs.append(dict(pair=[name1, name2], endpoints=xyz.tolist(),
                              length_scene_units=float(np.linalg.norm(xyz[1]-xyz[0])),
                              training=diagnostics, third_view_score=score))
        pairs.sort(key=lambda p: p['third_view_score'])
        results[label] = dict(candidates=pairs, selected=pairs[0] if pairs else None)
    serial_views = {name:dict(lsd_count=v['lsd_count'], detections=v['detections'],
                              undistorted_camera=dict(model=v['camera'].model.name,
                                  width=v['camera'].width, height=v['camera'].height,
                                  params=v['camera'].params.tolist())) for name, v in views.items()}
    result = dict(versions=dict(limap=limap.__version__, pycolmap=pycolmap.__version__, opencv=cv2.__version__),
                  method='LSD + frozen semantic matching + native LIMAP pair triangulate_line + third-training selection',
                  settings=dict(max_dim=args.max_dim, corridor_px=12, angle_deg=12, min_length_px=15,
                                score='offset_mean + 0.2*angle_deg - 0.02*annotation_overlap_px'),
                  fixture=dict(max_endpoint_error_scene_units=error), views=serial_views, targets=results,
                  limitations=['No dense, sparse landmarks or plane A used for real line inference.',
                               'Five labels in each of three views are manual semantic correspondences.',
                               'Finite endpoints come only from selected LSD segment in first pair view.',
                               'The candidate is frozen before holdout; no CAD topology is inferred here.'])
    write_json(out/'photo-lines-result.json', result)
    print(json.dumps(dict(fixture=error, detected={n:{k:bool(d['selected']) for k,d in v['detections'].items()} for n,v in views.items()},
                          targets={k:dict(length=v['selected']['length_scene_units'], third=v['selected']['third_view_score']) if v['selected'] else None for k,v in results.items()}), indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument('--model', required=True)
    parser.add_argument('--images', required=True)
    parser.add_argument('--selection', required=True)
    parser.add_argument('--output', required=True)
    parser.add_argument('--max-dim', type=int, default=1040)
    run(parser.parse_args())
