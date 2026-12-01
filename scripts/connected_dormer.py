"""Source-bound three-plane DTU cap -> finite shared CAD, without hidden closure.

Plane fitting stays in fit_architectural_patch, projection in visible_patch_camera,
and native CAD/export/readback in build_open_patch. This consumer only supplies
the explicitly selected finite endpoints and adjacency between observed planes.
"""
import argparse
import json
import os
from pathlib import Path

os.environ['OMP_NUM_THREADS'] = '1'
os.environ['OPENBLAS_NUM_THREADS'] = '1'
import numpy as np
import open3d as o3d
from PIL import Image, ImageDraw
from scipy.spatial import cKDTree
from build123d import import_step

from build_open_patch import build, IDENTITY
from fit_architectural_patch import sha, ray_plane, intersect_planes
from fit_visible_patch import residual_summary
from visible_patch_camera import projection_camera, projection_ray, project


def camera_for(inputs, view):
    return projection_camera(np.loadtxt(inputs / 'calibration' / f'pos_{view:03d}.txt'), [1600, 1200])


def assemble(args):
    if args.out.exists():
        raise FileExistsError('Use a fresh CAD output directory')
    selection = json.loads(args.selection.read_text(encoding='utf8'))
    control = json.loads((args.planes / 'plane-inspection.json').read_text(encoding='utf8'))
    preparation = json.loads((args.planes / 'preparation.json').read_text(encoding='utf8'))
    cloud = args.inputs / 'photogrammetry' / 'tola024_l3.ply'
    if sha(cloud) != selection['source_cloud_sha256']:
        raise ValueError('Wrong observed cloud')
    raw_match = preparation['selection_sha256'] == selection['manual_preparation_sha256']
    semantic_match = (selection.get('manual_selection_semantic_sha256') is not None and
                      preparation.get('selection_semantic_sha256') == selection['manual_selection_semantic_sha256'])
    if not (raw_match or semantic_match):
        raise ValueError('Manual plane selection changed')
    roi = args.inputs / 'target-dormer' / 'projection-roi-observations.npz'
    if sha(roi) != preparation['observations_sha256']:
        raise ValueError('Plane control belongs to other observations')
    planes = {selection['label_order'][row['label']]: np.asarray(row['plane'], float)
              for row in control['surfaces']}
    cam = camera_for(args.inputs, selection['training_view'])
    vertices = {'C': np.linalg.solve(np.array([p[:3] for p in planes.values()]),
                                    -np.array([p[3] for p in planes.values()]))}
    endpoint_checks = []
    for name, spec in selection['outer_vertices'].items():
        pixel = np.asarray(spec['pixel'], float)
        if 'surface' in spec:
            vertices[name] = ray_plane(pixel / 4, cam, planes[spec['surface']])
            method = 'Original-photo ray / fitted plane'
        else:
            left, right = [planes[key] for key in spec['intersection']]
            anchor, tangent = intersect_planes(left, right)
            origin, direction = projection_ray(pixel, cam)
            # A finite endpoint constrained to the actual shared plane line.
            # The click specifies extent, not a new angle or an independent edge.
            ray_t, line_t = np.linalg.lstsq(np.column_stack((direction, -tangent)),
                                           anchor - origin, rcond=None)[0]
            if ray_t <= 0:
                raise ValueError('Shared endpoint behind the camera')
            vertices[name] = anchor + line_t * tangent
            method = 'Closest point on plane intersection to original-photo ray'
        uv, depth = project(vertices[name][None], cam)
        if depth[0] <= 0:
            raise ValueError('Endpoint behind camera')
        endpoint_checks.append(dict(vertex=name, method=method, clicked=pixel.tolist(),
                                    projected=uv[0].tolist(), residual_px=float(np.linalg.norm(uv[0] - pixel))))
    parameters = dict(format='open-patch-v1', scale=dict(status='unknown', nominal_mm_per_scene_unit=1),
        scene_transform=IDENTITY, vertices={key: value.tolist() for key, value in vertices.items()},
        faces=selection['faces'], edges=[], provenance=dict(
            source_cloud_sha256=sha(cloud), selection_sha256=sha(args.selection),
            manual_preparation_sha256=sha(args.planes / 'preparation.json'),
            manual_selection_match='Frozen raw bytes' if raw_match else 'Canonical JSON content; raw file SHA remains in preparation',
            planes_sha256=sha(args.planes / 'plane-inspection.json'),
            projection_sha256=sha(args.inputs / 'calibration' / 'pos_025.txt'),
            source_image_sha256=sha(args.inputs / 'photos' / 'rect_025_3_r5000.png'),
            plane_source='Manual inset regions on observed MVS, existing RANSAC/SVD; not automated segmentation',
            boundaries=selection['manual_actions'], scale='Unknown; no GT fit or physical measurements'))
    args.out.mkdir(parents=True)
    (args.out / 'selection.json').write_bytes(args.selection.read_bytes())
    (args.out / 'plane-inspection.json').write_bytes((args.planes / 'plane-inspection.json').read_bytes())
    (args.out / 'manual-preparation.json').write_bytes((args.planes / 'preparation.json').read_bytes())
    path = args.out / 'parameters.json'
    path.write_text(json.dumps(parameters, indent=2) + '\n', encoding='utf8')
    build(path, args.out / 'cad')
    (args.out / 'endpoint-checks.json').write_text(json.dumps(endpoint_checks, indent=2) + '\n', encoding='utf8')
    print(json.dumps(endpoint_checks, indent=2))


def inspect(args):
    parameters_path = args.model / 'parameters.json'
    parameters = json.loads(parameters_path.read_text(encoding='utf8'))
    selection = json.loads(args.selection.read_text(encoding='utf8'))
    if sha(args.selection) != parameters['provenance']['selection_sha256']:
        raise ValueError('Selection changed after CAD construction')
    if args.out.exists():
        raise FileExistsError('Use a fresh evidence directory')
    args.out.mkdir(parents=True)
    shape = import_step(args.model / 'cad' / 'model.step')
    points, triangles = shape.tessellate(.01)
    points = np.array([list(p) for p in points])
    triangles = np.asarray(triangles, int)
    mesh = o3d.geometry.TriangleMesh(o3d.utility.Vector3dVector(points), o3d.utility.Vector3iVector(triangles))
    o3d.io.write_triangle_mesh(str(args.out / 'cad-readback.ply'), mesh)
    roi = np.load(args.inputs / 'target-dormer' / 'projection-roi-observations.npz')
    observed = roi['xyz'].astype(np.float64)
    scene = o3d.t.geometry.RaycastingScene(nthreads=1)
    scene.add_triangles(o3d.t.geometry.TriangleMesh.from_legacy(mesh))
    forward = scene.compute_distance(o3d.core.Tensor(observed.astype(np.float32))).numpy()
    o3d.utility.random.seed(56)
    sampled = np.asarray(mesh.sample_points_uniformly(12000).points)
    reverse, _ = cKDTree(observed).query(sampled, workers=1)
    stats = dict(observation_to_finite_cad=residual_summary(forward, .75),
                 finite_cad_to_all_roi_observations=residual_summary(reverse, .75),
                 source_points=len(observed), cad_area_samples=len(sampled),
                 limitation='Full observation ROI includes gutter/background/unmodeled relief; no GT, ICP or physical accuracy check')
    names = list(parameters['vertices'])
    vv = np.array([parameters['vertices'][name] for name in names])
    readback_vertices = np.array([list(vertex.center()) for vertex in shape.vertices()])
    displacement, correspondence = cKDTree(readback_vertices).query(vv, workers=1)
    if len(readback_vertices) != len(vv) or displacement.max() > 1e-6:
        raise ValueError('Photo overlay vertices differ from actual STEP readback')
    vv = readback_vertices[correspondence]
    photo_rows = []
    for view in [selection['training_view']] + selection['control_views']:
        cam = camera_for(args.inputs, view)
        uv, depth = project(vv, cam)
        im = Image.open(args.inputs / 'photos' / f'rect_{view:03d}_3_r5000.png').convert('RGB')
        draw = ImageDraw.Draw(im)
        for face in parameters['faces']:
            ids = [names.index(name) for name in face['outer']]
            draw.line([tuple(point) for point in uv[ids + ids[:1]]], fill='#00efab', width=3)
        for name, point in zip(names, uv):
            draw.text(tuple(point + [4, -12]), name, fill='#f000d0')
        manual = selection.get('control_vertices', {}).get(str(view), {})
        errors = []
        for name, pixel in manual.items():
            draw.ellipse((pixel[0]-4, pixel[1]-4, pixel[0]+4, pixel[1]+4), outline='#ff4b42', width=2)
            errors.append(dict(vertex=name, residual_px=float(np.linalg.norm(uv[names.index(name)] - pixel))))
        row = dict(view=view, role='training' if view == selection['training_view'] else 'control',
                   source_image_sha256=sha(args.inputs / 'photos' / f'rect_{view:03d}_3_r5000.png'),
                   source_camera_sha256=sha(args.inputs / 'calibration' / f'pos_{view:03d}.txt'),
                   vertices=errors, all_in_front=bool((depth > 0).all()))
        if errors:
            row['p95_px'] = float(np.quantile([item['residual_px'] for item in errors], .95))
            row['max_px'] = max(item['residual_px'] for item in errors)
        photo_rows.append(row)
        draw.rectangle((0, 0, 1600, 28), fill='black')
        legend = 'historical initial controls in red' if manual else 'cold source controls are assessed separately'
        draw.text((8,8), f'Actual STEP / photo {view}. Green CAD; {legend}; scale unknown.', fill='white')
        im.save(args.out / f'photo-{view:03d}.png')
    report = dict(step_sha256=sha(args.model/'cad'/'model.step'), parameters_sha256=sha(parameters_path),
                  selection_sha256=sha(args.selection), finite_observation_consistency=stats, photo_controls=photo_rows,
                  gates=selection['acceptance'])
    origin = np.asarray(parameters['vertices']['C'])
    horizontal = np.asarray(parameters['vertices']['T2']) - origin
    horizontal /= np.linalg.norm(horizontal)
    normal = np.cross(np.asarray(parameters['vertices']['T0'])-origin,
                      np.asarray(parameters['vertices']['T1'])-origin)
    normal /= np.linalg.norm(normal)
    frame = np.array([horizontal, np.cross(normal, horizontal), normal])
    report['display_frame'] = dict(origin=origin.tolist(), rotation_rows=frame.tolist(),
        meaning='Rigid display frame only, not measured vertical or changed scene coordinates/angles')
    report['step_overlay_vertex_max_displacement_scene'] = float(displacement.max())
    (args.out / 'shape-check.json').write_text(json.dumps(report, indent=2)+'\n', encoding='utf8')
    # Same actual STEP, with original coordinates and explicit open boundaries.
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from mpl_toolkits.mplot3d.art3d import Poly3DCollection
    for index, (elev, azim) in enumerate([(20, -65), (25, 30), (65, -90)], 1):
        fig = plt.figure(figsize=(8,7))
        ax = fig.add_subplot(projection='3d')
        for color, face in zip(['#e1a75b','#78b5cf','#a691ca'], parameters['faces']):
            poly = (np.array([parameters['vertices'][key] for key in face['outer']])-origin) @ frame.T
            ax.add_collection3d(Poly3DCollection([poly], facecolor=color, edgecolor='#234c45', alpha=.85))
        shown = (vv-origin) @ frame.T
        low, high = shown.min(0), shown.max(0)
        span = max(high-low)
        for setter, a, b in zip([ax.set_xlim,ax.set_ylim,ax.set_zlim],low,high):
            setter((a+b)/2-span*.56,(a+b)/2+span*.56)
        ax.set_box_aspect([1,1,1]); ax.view_init(elev=elev,azim=azim)
        ax.set_title('Three observed cap faces: shared edges, no hidden closure\nRigid display frame only; original STEP coordinates unchanged')
        fig.savefig(args.out / f'step-view-{index}.png', dpi=140, bbox_inches='tight'); plt.close(fig)
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=['assemble','inspect'])
    for field in ['inputs','selection','out']:
        parser.add_argument('--'+field,type=Path,required=True)
    parser.add_argument('--planes', type=Path)
    parser.add_argument('--model', type=Path)
    args = parser.parse_args()
    (assemble if args.mode == 'assemble' else inspect)(args)
