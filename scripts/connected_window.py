"""Saved final PlanarSplatting groups -> observed five-surface window patch.

This is an explicitly assisted local experiment, not window recognition. Native
RGB groups supply candidate membership; AV5M supplies independent point support.
Plane fitting, camera/ray geometry and open-CAD construction retain their existing
owners. The only new geometric step assembles intersections into shared finite
loops. It adds neither thickness nor a second/back wall.
"""
import argparse
import json
import os
from pathlib import Path
import shutil

os.environ['OMP_NUM_THREADS'] = '1'
os.environ['OPENBLAS_NUM_THREADS'] = '1'
import numpy as np
import open3d as o3d
from scipy.spatial import cKDTree

from build_open_patch import build, validate
from fit_architectural_patch import (fit_plane, intersect_planes, ray_plane,
                                     read_ascii_xyz, sha)
from fit_visible_patch import residual_summary, roi_mask
from visible_patch_camera import camera, project


RING = ['top', 'right', 'sill', 'left']


def source_groups(mesh_path, selection):
    if sha(mesh_path) != selection['source_final_mesh_sha256']:
        raise ValueError('Final native mesh differs from frozen selection')
    mesh = o3d.io.read_triangle_mesh(str(mesh_path))
    vertices = np.asarray(mesh.vertices)
    rgb = np.round(np.asarray(mesh.vertex_colors) * 255).astype(np.uint8)
    colors, labels = np.unique(rgb, axis=0, return_inverse=True)
    if len(colors) != 99:
        raise ValueError('Expected the saved99group final native B mesh')
    groups = {}
    for row in selection['native_groups']:
        group = row['sorted_rgb_index']
        indices = np.flatnonzero(labels == group)
        if colors[group].tolist() != row['rgb'] or len(indices) != row['native_vertices']:
            raise ValueError('Changed native RGB/vertex identity: ' + row['id'])
        groups[row['id']] = dict(row, indices=indices)
    return mesh, vertices, labels, groups


def fit_support(mesh_path, cloud_path, scene_path, selection_path, output, surface_rois=None):
    """Native label transfer only; existing fit_plane owns RANSAC/SVD."""
    selection = json.loads(selection_path.read_text(encoding='utf-8'))
    if sha(cloud_path) != selection['source_cloud_sha256'] or sha(scene_path) != selection['source_scene_sha256']:
        raise ValueError('Observation cloud or camera scene differs from freeze')
    mesh, vertices, labels, groups = source_groups(mesh_path, selection)
    xyz, _ = read_ascii_xyz(cloud_path)
    bound = selection['association']['maximum_distance_scene']
    # The upper bound is the actual frozen admission criterion, not a later
    # filter after an expensive unconstrained all-scene nearest-neighbour query.
    distance, nearest = cKDTree(vertices).query(xyz, workers=1, distance_upper_bound=bound)
    admitted = np.isfinite(distance)
    point_labels = np.full(len(xyz), -1, dtype=np.int64)
    point_labels[admitted] = labels[nearest[admitted]]
    scene = json.loads(scene_path.read_text(encoding='utf-8'))
    roi_config = json.loads(surface_rois.read_text(encoding='utf-8')) if surface_rois else None
    cam = camera(scene, selection['training_images'][0])
    pixels, depth = project(xyz, cam)
    cells = np.floor(np.clip(np.nan_to_num(pixels / 4, nan=-10000,
        posinf=10000, neginf=-10000), -10000, 10000) / 20).astype(np.int64)
    reserved = (cells[:, 0] + 2 * cells[:, 1]) % 5 == 0
    report = dict(selection_sha256=sha(selection_path),
        final_mesh_sha256=sha(mesh_path), cloud_sha256=sha(cloud_path), scene_sha256=sha(scene_path),
        association=selection['association'], source_points=len(xyz),
        native_vertex_count=len(vertices), native_triangle_count=len(mesh.triangles),
        groups=[], scale='unknown', claim='Candidate membership is not ground truth')
    if roi_config:
        report['additional_training_rois'] = dict(sha256=sha(surface_rois), config=roi_config)
    for name, row in groups.items():
        native = vertices[row['indices']]
        native_plane, _, _, _, _ = fit_plane(native, .012, fixed_inliers=np.arange(len(native)))
        chosen = (point_labels == row['sorted_rgb_index']) & (depth > 0)
        roi_counts = []
        if roi_config:
            roi_masks = []
            for view in roi_config['views']:
                if view['image'] not in selection['training_images']:
                    raise ValueError('Control photograph cannot select source fit points')
                mask = np.zeros(len(xyz), dtype=bool)
                for polygon in view['surface_rois'][name]:
                    mask |= roi_mask(xyz, camera(scene, view['image']), np.asarray(polygon) / [1040, 780], True)
                roi_masks.append(mask)
                roi_counts.append(dict(image=view['image'], native_associated_visible_points=int(np.count_nonzero(chosen & mask))))
            combination = roi_config.get('combination', {}).get(name, 'intersection')
            if combination not in ['intersection', 'union_visible_rois']:
                raise ValueError('Unknown explicit training ROI combination')
            chosen &= np.logical_or.reduce(roi_masks) if combination == 'union_visible_rois' else np.logical_and.reduce(roi_masks)
        train = np.flatnonzero(chosen & ~reserved)
        holdout = np.flatnonzero(chosen & reserved)
        item = {key: value for key, value in row.items() if key != 'indices'}
        item.update(native_plane=native_plane.tolist(), selected=int(chosen.sum()),
                    train=len(train), holdout=len(holdout))
        if roi_config:
            item.update(training_roi_counts=roi_counts, training_roi_combination=combination)
        support = np.array([], dtype=np.int64)
        if len(train) >= 30 and len(holdout) >= 10:
            plane, keep, center, axes, singular = fit_plane(xyz[train],
                selection['association']['plane_fit_threshold_scene'])
            support = train[keep]
            item.update(status='fit', plane=plane.tolist(), inliers=len(support),
                support_spans_scene=np.ptp((xyz[support] - center) @ axes.T, axis=0).tolist(),
                singular_values=singular.tolist(),
                holdout_residual=residual_summary(abs(xyz[holdout] @ plane[:3] + plane[3]), .012),
                native_on_same_holdout=residual_summary(abs(xyz[holdout] @ native_plane[:3] + native_plane[3]), .012))
        else:
            item.update(status='missing', reason='Insufficient independently reported AV5M support')
        indices_path = output / (name + '-indices.npz')
        np.savez_compressed(indices_path, native_vertices=row['indices'],
                            selected=np.flatnonzero(chosen), train=train, holdout=holdout, support=support)
        item['indices_sha256'] = sha(indices_path)
        report['groups'].append(item)
    (output / 'support.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    return report


def assemble(support_path, scene_path, selection_path, extent_path, images, output, native_planes=False):
    """Finite loops on already fitted planes, with explicit assisted endpoints."""
    support = json.loads(support_path.read_text(encoding='utf-8'))
    selection = json.loads(selection_path.read_text(encoding='utf-8'))
    extent = json.loads(extent_path.read_text(encoding='utf-8'))
    if support['selection_sha256'] != sha(selection_path) or sha(scene_path) != support['scene_sha256']:
        raise ValueError('Support fit belongs to another frozen input')
    if sha(images / extent['image']) != extent['source_image_sha256']:
        raise ValueError('Finite boundary annotation refers to another original photograph')
    if not native_planes and any(row['status'] != 'fit' for row in support['groups']):
        raise ValueError('Missing raw surface support; do not manufacture a complete node')
    field = 'native_plane' if native_planes else 'plane'
    planes = {row['id']: np.asarray(row[field], float) for row in support['groups']}
    cam = camera(json.loads(scene_path.read_text(encoding='utf-8')), extent['image'])
    if extent['image'] not in selection['training_images']:
        raise ValueError('Control photograph cannot set a finite boundary')
    inner_pixels = np.asarray(extent['inner_corners_preview'], float)
    if inner_pixels.shape != (4, 2):
        raise ValueError('Exactly four explicit observed inner corner points required')
    outer, inner, joints = [], [], []
    for index in range(4):
        previous, following = RING[index - 1], RING[index]
        matrix = np.array([planes[name][:3] for name in ['wall', previous, following]])
        condition = float(np.linalg.cond(matrix))
        if condition > 100:
            raise ValueError('Ill-conditioned surface triple; no forced corner')
        corner = np.linalg.solve(matrix, [-planes[name][3] for name in ['wall', previous, following]])
        origin, direction = intersect_planes(planes[previous], planes[following])
        # Reuse the accepted ray/plane and finite-line-extent construction. The
        # click sets one finite scalar along an already fitted shared line;
        # it does not supply a 3-D point, normal, angle or hidden depth.
        observation = ray_plane(inner_pixels[index], cam, planes[following])
        endpoint = origin + ((observation - origin) @ direction) * direction
        outer.append(corner)
        inner.append(endpoint)
        joints.append(dict(index=index, adjacent=[previous, following],
            triple_condition=condition, manual_inner_pixel_preview=inner_pixels[index].tolist(),
            ray_to_joint_adjustment_scene=float(np.linalg.norm(endpoint - observation)),
            finite_length_scene=float(np.linalg.norm(endpoint - corner))))
    outer, inner = np.asarray(outer), np.asarray(inner)
    center = outer.mean(axis=0)
    crop = center + (outer - center) * float(extent['display_crop_factor'])
    vertices = {prefix + str(i): point.tolist() for prefix, points in
                [('w', crop), ('o', outer), ('i', inner)] for i, point in enumerate(points)}
    faces = [dict(id='window_wall_with_hole', outer=['w0', 'w1', 'w2', 'w3'],
                  holes=[['o0', 'o1', 'o2', 'o3']])]
    for i, name in enumerate(RING):
        j = (i + 1) % 4
        faces.append(dict(id=name, outer=[f'o{i}', f'o{j}', f'i{j}', f'i{i}'], holes=[]))
    parameters = dict(format='open-patch-v1', scale=dict(status='unknown', nominal_mm_per_scene_unit=1),
        scene_transform=np.eye(4, dtype=int).tolist(), vertices=vertices, faces=faces, edges=[],
        provenance=dict(support_sha256=sha(support_path), selection_sha256=sha(selection_path),
            finite_extent_sha256=sha(extent_path), final_mesh_sha256=support['final_mesh_sha256'],
            cloud_sha256=support['cloud_sha256'], scene_sha256=support['scene_sha256'],
            plane_source=field, topology='Five semantically selected observed surfaces; eight explicit shared vertex-id edges',
            window='Hole derives from wall/narrow-plane intersections, not an inherited manual wall polygon',
            joints=joints, inner_extent=extent,
            crop='Unmeasured affine display crop on front-wall plane; not a physical material boundary',
            constraints='No orthogonality, equal depth, parallel frame, hidden back face, thickness or physical scale'))
    validate(parameters)
    parameters_path = output / 'parameters.json'
    parameters_path.write_text(json.dumps(parameters, indent=2) + '\n', encoding='utf-8')
    inspection = build(parameters_path, output / 'CAD')
    result = dict(edges={label: outer[[i, (i + 1) % 4]].tolist() for i, label in enumerate(
        ['window_top', 'window_right', 'window_bottom', 'window_left'])},
        inner_edges={name: inner[[i, (i + 1) % 4]].tolist() for i, name in enumerate(RING)},
        joint_edges={str(i): [outer[i].tolist(), inner[i].tolist()] for i in range(4)},
        provenance=parameters['provenance'], inspection=inspection,
        meaning='Finite connected assisted window node; scale and hidden structure unknown')
    (output / 'geometry.json').write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
    (output / 'inner-geometry.json').write_text(json.dumps(dict(edges=result['inner_edges'],
        provenance=parameters['provenance'], step_sha256=inspection['step_sha256']), indent=2) + '\n', encoding='utf-8')
    return result


def accepted_wall(support_dir, accepted_dir, contract_path, output):
    """Represent one already accepted plane/support; never import its old hole."""
    report = json.loads((support_dir / 'support.json').read_text(encoding='utf-8'))
    contract = json.loads(contract_path.read_text(encoding='utf-8'))
    if sha(accepted_dir / 'result.json') != contract['source_report_sha256'] or sha(
            accepted_dir / 'wall_rois-indices.npz') != contract['source_indices_sha256']:
        raise ValueError('Wall artifacts differ from the explicitly accepted source contract')
    old = json.loads((accepted_dir / 'result.json').read_text(encoding='utf-8'))
    if any(report[key] != old[key] for key in ['cloud_sha256', 'scene_sha256']):
        raise ValueError('Accepted wall belongs to another observation cloud/frame')
    if old.get('depth_selection') is not True:
        raise ValueError('Expected the explicitly selected accepted A-depth wall fit')
    wall = next(row for row in old['surfaces'] if row['id'] == 'wall_rois')
    indices_path = accepted_dir / 'wall_rois-indices.npz'
    indices = np.load(indices_path)
    selected = np.sort(np.r_[indices['train'], indices['holdout']])
    if len(selected) != wall['selected'] or len(indices['support']) != wall['inliers']:
        raise ValueError('Accepted wall report and source point IDs disagree')
    if not np.isin(indices['support'], indices['train']).all() or len(np.unique(selected)) != len(selected):
        raise ValueError('Accepted wall support is not an unchanged training subset')
    for row in report['groups']:
        source = support_dir / (row['id'] + '-indices.npz')
        if sha(source) != row['indices_sha256']:
            raise ValueError('Changed source support IDs')
        destination = output / source.name
        if row['id'] != 'wall':
            shutil.copyfile(source, destination)
            continue
        native = np.load(source)['native_vertices']
        np.savez_compressed(destination, native_vertices=native, selected=selected,
            train=indices['train'], holdout=indices['holdout'], support=indices['support'])
        for key in ['holdout_residual', 'native_on_same_holdout', 'singular_values']:
            row.pop(key, None)
        row.update(plane=wall['plane'], selected=wall['selected'], train=wall['train'],
            holdout=wall['holdout'], inliers=wall['inliers'], indices_sha256=sha(destination),
            support_spans_scene=wall['support_spans_scene'],
            accepted_wall_report=dict(source_report_sha256=sha(accepted_dir / 'result.json'),
                source_indices_sha256=sha(indices_path), original_surface=wall,
                transferred='Plane coefficients and exact source train/support/holdout IDs only',
                old_hole_imported=False, old_other_plane_imported=False),
            membership_meaning='Accepted Goal50 wall observations; native-radius admission removed for this wall only')
    report['accepted_wall_probe'] = dict(parent_support_sha256=sha(support_dir / 'support.json'),
        source_report_sha256=sha(accepted_dir / 'result.json'),
        reason='Observed source selection bias around filled native wall; reuse existing fitted owner, no new fit or old hole')
    (output / 'support.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='action', required=True)
    fit = sub.add_parser('fit-support')
    for name in ['mesh', 'cloud', 'scene', 'selection', 'out']:
        fit.add_argument('--' + name, type=Path, required=True)
    fit.add_argument('--surface-rois', type=Path, help='Explicit additional two-view training semantic ROIs; preserves native membership')
    wall = sub.add_parser('accepted-wall')
    for name in ['support', 'accepted', 'contract', 'out']:
        wall.add_argument('--' + name, type=Path, required=True)
    cad = sub.add_parser('assemble')
    for name in ['support', 'scene', 'selection', 'extent', 'images', 'out']:
        cad.add_argument('--' + name, type=Path, required=True)
    cad.add_argument('--native-planes', action='store_true')
    args = parser.parse_args()
    if args.out.exists() and any(args.out.iterdir()):
        raise ValueError('Use a fresh output; preserve accepted and failed candidates')
    args.out.mkdir(parents=True, exist_ok=True)
    if args.action == 'fit-support':
        result = fit_support(args.mesh, args.cloud, args.scene, args.selection, args.out, args.surface_rois)
        print(json.dumps([{k: v for k, v in row.items() if k != 'indices'} for row in result['groups']], indent=2))
    elif args.action == 'accepted-wall':
        result = accepted_wall(args.support, args.accepted, args.contract, args.out)
        print(json.dumps(result['accepted_wall_probe'], indent=2))
    else:
        result = assemble(args.support, args.scene, args.selection, args.extent, args.images, args.out, args.native_planes)
        print(json.dumps(result['inspection'], indent=2))


if __name__ == '__main__':
    main()
