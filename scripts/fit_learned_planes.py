"""Transfer native learned plane labels to AV5M, reusing accepted projection/fit."""
import argparse
import json
import os
from pathlib import Path

os.environ['OMP_NUM_THREADS'] = '1'
os.environ['OPENBLAS_NUM_THREADS'] = '1'
import cv2
import numpy as np
import open3d as o3d

from visible_patch_camera import camera, project
from fit_visible_patch import roi_mask, residual_summary
from fit_architectural_patch import read_ascii_xyz, fit_plane, ray_plane, intersect_planes
from learned_planes import sha


def run(args):
    if args.out.exists() and any(args.out.iterdir()):
        raise ValueError('Use a fresh output directory')
    args.out.mkdir(parents=True, exist_ok=True)
    scene = json.loads(args.scene.read_text(encoding='utf-8'))
    selection = json.loads(args.selection.read_text(encoding='utf-8'))
    xyz, _ = read_ascii_xyz(args.cloud)
    views = selection['training']
    if 'surface_seeds_for_label_postselection' in selection:
        views = [dict(view, surface_seeds=selection['surface_seeds_for_label_postselection'][view['image']]) for view in views]
    inference = json.loads((args.predictions / 'inference.json').read_text(encoding='utf-8'))
    prediction_records = {v['image']: v for v in inference['records']}
    keys = list(views[0].get('surface_seeds', views[0].get('surface_rois', {'wall_rois': [], 'side_rois': []})))
    masks, pixels, cameras, label_choices = [], [], [], []
    for view in views:
        cam = camera(scene, view['image'])
        cameras.append(cam)
        record = prediction_records[view['image']]
        if sha(args.images / view['image']) != record['source_sha256']:
            raise ValueError('Learned prediction source differs from retained baseline image')
        if list(cam['size'].astype(int)) != record['original_size']:
            raise ValueError('Prediction original dimensions differ from AV camera')
        native = np.load(args.predictions / (Path(view['image']).stem + '.npz'))
        labels = native['labels']
        height, width = labels.shape
        if record['output_size'] != [width, height]:
            raise ValueError('Native label dimensions differ from inference record')
        uv, depth = project(xyz, cam)
        # cv2 resize pixel-center convention; label lookup is nearest-neighbour.
        scaled = (uv + .5) / cam['size'] * [width, height] - .5
        valid = np.isfinite(scaled).all(1) & (depth > 0)
        valid &= (scaled >= -.5).all(1) & (scaled < np.asarray([width, height]) - .5).all(1)
        ij = np.floor(np.where(valid[:, None], scaled, -1) + .5).astype(int)
        # Reuse the existing native-depth visibility owner, with the full image ROI.
        visible = roi_mask(xyz, cam, [[0, 0], [1, 0], [1, 1], [0, 1]], True)
        point_labels = np.zeros(len(xyz), dtype=labels.dtype)
        point_labels[valid & visible] = labels[ij[valid & visible, 1], ij[valid & visible, 0]]
        per_surface = {}
        chosen = {}
        rois = view.get('surface_rois', view)
        for key in keys:
            if 'surface_seeds' in view:
                seed = np.asarray(view['surface_seeds'][key]) * [width / 1040, height / 780]
                label = int(labels[int(seed[1]), int(seed[0])]) or None
                chosen[key] = dict(label=label, semantic_seed_preview=view['surface_seeds'][key])
                per_surface[key] = (point_labels == label) if label is not None else np.zeros(len(xyz), bool)
                continue
            seed_mask = np.zeros(labels.shape, np.uint8)
            for polygon in rois[key]:
                cv2.fillPoly(seed_mask, [np.round(np.asarray(polygon) * [width / 1040, height / 780]).astype(np.int32)], 1)
            values, counts = np.unique(labels[seed_mask.astype(bool)], return_counts=True)
            choices = [(int(n), int(label)) for label, n in zip(values, counts) if label > 0]
            label = max(choices)[1] if choices else None
            chosen[key] = dict(label=label, seed_overlap_pixels=max(choices)[0] if choices else 0)
            per_surface[key] = (point_labels == label) if label is not None else np.zeros(len(xyz), bool)
        label_choices.append(chosen)
        masks.append(per_surface)
        pixels.append(uv)
    cells = np.floor(np.clip(np.nan_to_num(pixels[0] / 4, nan=-10000, posinf=10000, neginf=-10000), -10000, 10000) / 20).astype(np.int64)
    reserved = (cells[:, 0] + 2 * cells[:, 1]) % 5 == 0
    threshold = args.threshold if args.threshold is not None else selection['plane_fit']['distance_threshold_scene_units']
    report = dict(cloud_sha256=sha(args.cloud), scene_sha256=sha(args.scene),
                  selection_sha256=sha(args.selection), inference_sha256=sha(args.predictions / 'inference.json'),
                  scale='unknown', units='native PLY scene units',
                  learned_contribution='Native per-image plane membership; no monocular metric depths or normals set scene geometry',
                  selection='Native label at frozen semantic click, or largest label overlap with inherited ROI polygons; full label support, not polygon crop. First two train views intersect, third reports consistency.',
                  human_contribution='Explicit seed clicks or inherited ROI vertices and semantic surface grouping; automatic label choice. No learned output supplied before inference.',
                  spatial_holdout='Same first-view20x20preview cells, (x+2y)%5==0, before RANSAC',
                  depth_selection='Existing roi_mask4originalpx cells / .03scene units',
                  label_choices=label_choices, surfaces=[])
    report['same_label_for_both_surfaces'] = [bool(len(keys) == 2 and choices[keys[0]]['label'] is not None and choices[keys[0]]['label'] == choices[keys[1]]['label']) for choices in label_choices]
    if args.accepted_a:
        accepted = json.loads((args.accepted_a / 'result.json').read_text(encoding='utf-8'))
        if any(accepted[k] != report[k] for k in ['cloud_sha256', 'scene_sha256']):
            raise ValueError('Frozen A holdout belongs to another cloud or camera scene')
        report['shared_frozen_A_holdout'] = 'Exactly retained A spatial holdout indices, independent of learned membership; compares plane placement on same reference support'
    depth_control = None
    if args.a_depth:
        if not args.accepted_a:
            raise ValueError('A-depth comparison requires retained A shared holdout indices')
        depth_control = json.loads(args.a_depth.read_text(encoding='utf-8'))
        if not depth_control.get('depth_selection') or any(depth_control[k] != report[k] for k in ['cloud_sha256', 'scene_sha256']):
            raise ValueError('A-depth control source or visibility mode differs')
        report['A_depth_control_sha256'] = sha(args.a_depth)
    planes = []
    for key in keys:
        chosen = masks[0][key] & masks[1][key]
        train, holdout = np.flatnonzero(chosen & ~reserved), np.flatnonzero(chosen & reserved)
        item = dict(id=key, selected=int(chosen.sum()), train=len(train), holdout=len(holdout),
                    # Legacy field: raw overlap denominator includes third-view
                    # out-of-FOV/occluded points. assess_learned_membership.py
                    # reports the visibility-qualified counts without refitting.
                    third_view_label_agreement=float(np.mean(masks[2][key][chosen])) if chosen.any() and len(masks) > 2 else None)
        if min(len(train), len(holdout)) < 30:
            item.update(status='missing', reason='Insufficient AV support shared by two learned labels')
            report['surfaces'].append(item)
            continue
        plane, keep, center, axes, singular = fit_plane(xyz[train], threshold)
        planes.append((key, plane))
        support = train[keep]
        item.update(status='fit', plane=plane.tolist(), inliers=len(keep),
                    holdout_residual=residual_summary(abs(xyz[holdout] @ plane[:3] + plane[3]), threshold),
                    support_spans_scene=np.ptp((xyz[support] - center) @ axes.T, axis=0).tolist(),
                    singular_values=singular.tolist())
        if args.accepted_a:
            frozen_indices = np.load(args.accepted_a / (key + '-indices.npz'))['holdout']
            item['same_frozen_A_holdout_residual'] = residual_summary(abs(xyz[frozen_indices] @ plane[:3] + plane[3]), threshold)
            controls = {'A-default': next(s for s in accepted['surfaces'] if s['id'] == key)}
            if depth_control:
                controls['A-depth'] = next(s for s in depth_control['surfaces'] if s['id'] == key)
            item['classical_controls_on_same_frozen_A_holdout'] = {}
            for name, baseline in controls.items():
                baseline_plane = np.asarray(baseline['plane'])
                item['classical_controls_on_same_frozen_A_holdout'][name] = dict(
                    residual=residual_summary(abs(xyz[frozen_indices] @ baseline_plane[:3] + baseline_plane[3]), threshold),
                    selected=baseline['selected'], train=baseline['train'], inliers=baseline['inliers'],
                    original_own_holdout_median=baseline['holdout_median'], original_own_holdout_p95=baseline['holdout_p95'])
        np.savez_compressed(args.out / (key + '-indices.npz'), train=train, holdout=holdout, support=support)
        cloud = o3d.geometry.PointCloud(o3d.utility.Vector3dVector(xyz[support]))
        o3d.io.write_point_cloud(str(args.out / (key + '-support.ply')), cloud)
        # Finite observed label boundaries lifted onto the fitted plane. They are
        # segmentation boundaries, not guaranteed material edges or CAD topology.
        label = label_choices[0][key]['label']
        data = np.load(args.predictions / (Path(views[0]['image']).stem + '.npz'))
        contours, hierarchy = cv2.findContours((data['labels'] == label).astype(np.uint8), cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
        polylines = []
        boundary_structure = []
        rejected_contours = []
        for contour_index, contour in enumerate(contours):
            if len(contour) < 3:
                rejected_contours.append(dict(source_contour_index=contour_index, reason='Fewer than three distinct contour vertices'))
                continue
            original = (contour[:, 0].astype(float) + .5) / [data['labels'].shape[1], data['labels'].shape[0]] * cameras[0]['size'] - .5
            preview = original / 4
            try:
                polyline = np.array([ray_plane(p, cameras[0], plane) for p in preview])
                if not np.isfinite(polyline).all():
                    raise ValueError('Non-finite ray/plane boundary intersection')
            except ValueError as error:
                rejected_contours.append(dict(source_contour_index=contour_index, reason=str(error)))
                continue
            polylines.append(polyline.tolist())
            parent = int(hierarchy[0, contour_index, 3])
            ancestor, depth = parent, 0
            while ancestor != -1:
                depth += 1
                ancestor = int(hierarchy[0, ancestor, 3])
            boundary_structure.append(dict(source_contour_index=contour_index,
                                           source_parent_contour=parent, nesting_depth=depth,
                                           is_hole=bool(depth % 2), vertices=len(polyline)))
        item['finite_segmentation_boundaries'] = polylines
        item['boundary_hierarchy'] = boundary_structure
        item['rejected_boundary_contours'] = rejected_contours
        item['raw_boundary_contour_count'] = len(contours)
        item['boundary_meaning'] = 'Closed image-mask boundaries including holes and disconnected components; may be occlusion, image border or inference artifact. Not established material edges. No filled surface or convex hull.'
        with (args.out / (key + '-boundaries.obj')).open('w', encoding='ascii') as stream:
            count = 1
            for polyline, topology in zip(polylines, boundary_structure):
                stream.write('g contour_' + str(topology['source_contour_index']) + '_parent_' + str(topology['source_parent_contour']) + '\n')
                for point in polyline:
                    stream.write('v ' + ' '.join(map(str, point)) + '\n')
                stream.write('l ' + ' '.join(map(str, [*range(count, count + len(polyline)), count])) + '\n')
                count += len(polyline)
        report['surfaces'].append(item)
    if len(planes) == 2 and np.linalg.norm(np.cross(planes[0][1][:3], planes[1][1][:3])) >= 1e-10:
        origin, direction = intersect_planes(planes[0][1], planes[1][1])
        report['intersection'] = dict(origin=origin.tolist(), direction=direction.tolist(),
                                      finite_extent=None, reason='Infinite intersection only; no implied finite edge')
        report['acute_unoriented_plane_angle_degrees'] = float(np.degrees(np.arccos(np.clip(abs(planes[0][1][:3] @ planes[1][1][:3]), 0, 1))))
        if 'window_corners' in views[0]:
            # Same manual contour/ray-plane construction as A, explicitly kept
            # apart from the fully predicted segmentation boundary artifacts.
            main = dict(planes)['wall_rois']
            corners = np.array([ray_plane(p, cameras[0], main) for p in views[0]['window_corners']])
            ends = np.array([ray_plane(p, cameras[0], main) for p in views[0]['corner_segment']])
            ends = origin + np.outer((ends - origin) @ direction, direction)
            report['edges'] = {name: corners[[i, (i + 1) % 4]].tolist() for i, name in enumerate(selection['target_edges'][:4])}
            report['edges']['wall_corner'] = ends.tolist()
            report['edges_contribution'] = 'Learned memberships determine fitted planes; inherited manual window corners supply four finite contour edges, inherited corner segment only supplies visible extent of plane intersection. This is a manually assisted hybrid, not native learned edge inference.'
        elif 'target_segments' in views[0]:
            main = dict(planes)['dark_wall']
            edges = {}
            for name, segment in views[0]['target_segments'].items():
                ends = np.array([ray_plane(p, cameras[0], main) for p in segment])
                if name == 'wall_ceiling':
                    ends = origin + np.outer((ends - origin) @ direction, direction)
                edges[name] = ends.tolist()
            report['edges'] = edges
            report['edges_contribution'] = 'Learned memberships determine dark-wall/ceiling planes; frozen manual visible door segments are ray-plane lifted, and seam extent is projected onto analytical plane intersection. Occlusion endpoints remain truncated. Manually assisted hybrid, not learned edge inference.'
    elif len(planes) == 2:
        report['intersection'] = dict(status='degenerate', finite_extent=None,
                                      reason='Fitted planes are numerically parallel/coincident; no shared edge or hybrid contour is manufactured')
    (args.out / 'geometry.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({s['id']: {k: v for k, v in s.items() if k not in ['finite_segmentation_boundaries']} for s in report['surfaces']}, indent=2))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    for name in ['cloud', 'scene', 'images', 'selection', 'predictions', 'out']:
        p.add_argument('--' + name, type=Path, required=True)
    p.add_argument('--accepted-a', type=Path, help='First node only: evaluate new planes on identical retained A spatial holdout indices')
    p.add_argument('--a-depth', type=Path, help='Retained classical A visibility=True result.json; no new baseline fitting')
    p.add_argument('--threshold', type=float, help='Frozen first-node RANSAC scene-unit threshold, required when transfer selection has no plane_fit entry')
    run(p.parse_args())
