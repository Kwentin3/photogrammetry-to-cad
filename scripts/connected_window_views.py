"""Inspect the actual five-face STEP and its source-bound point support.

Native STEP tessellation is used for both pictures and finite distances. This
does not repair geometry, re-fit planes, hide missing points or assess metric
manufacturing accuracy. Selected-source distances are explicitly conditional
on the saved native-label association, not a completeness score for the room.
"""
import argparse
import json
import os
from pathlib import Path

os.environ['OMP_NUM_THREADS'] = '1'
os.environ['OPENBLAS_NUM_THREADS'] = '1'
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
import numpy as np
import open3d as o3d
from PIL import Image, ImageDraw
from scipy.spatial import cKDTree, Delaunay
from build123d import import_step

from fit_architectural_patch import read_ascii_xyz, sha
from fit_visible_patch import residual_summary
from visible_patch_camera import camera, project


def run(args):
    if args.out.exists() and any(args.out.iterdir()):
        raise ValueError('Use fresh evidence output')
    args.out.mkdir(parents=True, exist_ok=True)
    support = json.loads((args.support / 'support.json').read_text(encoding='utf-8'))
    parameters = json.loads(args.parameters.read_text(encoding='utf-8'))
    selection = json.loads(args.selection.read_text(encoding='utf-8'))
    scene = json.loads(args.scene.read_text(encoding='utf-8'))
    if any(sha(path) != support[key] for path, key in
           [(args.cloud, 'cloud_sha256'), (args.scene, 'scene_sha256')]):
        raise ValueError('Evidence observations differ from source-bound support')
    if parameters['provenance']['support_sha256'] != sha(args.support / 'support.json'):
        raise ValueError('CAD parameters refer to another support result')
    extent = parameters['provenance']['inner_extent']
    if sha(args.images / extent['image']) != extent['source_image_sha256']:
        raise ValueError('Finite boundary source photograph changed')
    shape = import_step(args.step)
    if not shape.is_valid:
        raise ValueError('Invalid STEP')
    xyz, _ = read_ascii_xyz(args.cloud)
    all_observations = cKDTree(xyz)
    source = {row['id']: row for row in support['groups']}
    vertices, triangles, face_meshes = [], [], []
    # Do not rely on STEP face order: bind by saved parameters through nearest
    # plane coefficients, whose source is already declared by geometry owner.
    plane_field = parameters['provenance']['plane_source']
    remaining = set(source)
    for face in shape.faces():
        points, tris = face.tessellate(.001)
        points = np.array([list(p) for p in points])
        tris = np.asarray(tris, int)
        candidates = []
        for name in remaining:
            plane = np.asarray(source[name][plane_field])
            candidates.append((np.max(abs(points @ plane[:3] + plane[3])), name))
        distance, name = min(candidates)
        if distance > 1e-6:
            raise ValueError('STEP face cannot be bound to fitted source plane')
        remaining.remove(name)
        faces = o3d.geometry.TriangleMesh(o3d.utility.Vector3dVector(points),
                                        o3d.utility.Vector3iVector(tris))
        face_meshes.append((name, points, tris, faces))
        triangles.extend((tris + len(vertices)).tolist())
        vertices.extend(points.tolist())
    mesh = o3d.geometry.TriangleMesh(o3d.utility.Vector3dVector(vertices),
                                    o3d.utility.Vector3iVector(triangles))
    if not o3d.io.write_triangle_mesh(str(args.out / 'cad-readback.ply'), mesh):
        raise ValueError('Native tessellation export failed')
    point_rows = []
    colors = {'wall': '#80b69f', 'top': '#d79d4d', 'left': '#6b9ed1',
              'right': '#a58cd3', 'sill': '#dc7998'}
    np.random.seed(56)
    for name, points, tris, faces in face_meshes:
        row = source[name]
        indices_path = args.support / (name + '-indices.npz')
        if sha(indices_path) != row['indices_sha256']:
            raise ValueError('Source point/vertex IDs changed')
        indices = np.load(indices_path)
        observed = xyz[indices['holdout']]
        total_holdout = len(observed)
        if name == 'wall':
            # A display crop is not a physical wall edge. Limit this forward
            # comparison to its in-plane framing, but keep points over the hole:
            # a mistaken window-wall membership must not disappear from scoring.
            crop = np.array([parameters['vertices']['w' + str(i)] for i in range(4)])
            normal = np.asarray(row[plane_field])[:3]
            axis = crop[1] - crop[0]
            axis /= np.linalg.norm(axis)
            frame2 = np.array([axis, np.cross(normal, axis)])
            inside = Delaunay((crop - crop[0]) @ frame2.T).find_simplex((observed - crop[0]) @ frame2.T) >= 0
            observed = observed[inside]
        ray_scene = o3d.t.geometry.RaycastingScene(nthreads=1)
        ray_scene.add_triangles(o3d.t.geometry.TriangleMesh.from_legacy(faces))
        distance = ray_scene.compute_distance(o3d.core.Tensor(observed.astype(np.float32))).numpy() if len(observed) else np.array([])
        o3d.utility.random.seed(56)
        sampled = np.asarray(faces.sample_points_uniformly(3000).points)
        # All associated points are retained in this reverse reference, including
        # RANSAC rejects. A small source-to-model residual is not manufactured by
        # scoring only the model's fitted inliers.
        reference = xyz[indices['selected']]
        reverse, _ = cKDTree(reference).query(sampled, workers=1)
        reverse_all, _ = all_observations.query(sampled, workers=1)
        point_rows.append(dict(surface=name, selected_source_points=len(reference),
            spatial_holdout_points=len(observed), cad_samples=len(sampled),
            source_holdout_before_display_scope=total_holdout,
            excluded_outside_unmeasured_display_crop=total_holdout - len(observed),
            observation_to_finite_cad=residual_summary(distance, .012),
            finite_cad_to_associated_observations=residual_summary(reverse, .012),
            finite_cad_to_all_observations=residual_summary(reverse_all, .012),
            limitation='Conditional native-label/radius support; not full-scene recall or independent depth truth'))
    # A rigid display frame only. The original source/STEP coordinates remain
    # untouched, and the frame is recorded in the evidence receipt.
    vv = parameters['vertices']
    origin = np.asarray(vv['o0'])
    right = np.asarray(vv['o1']) - origin
    right /= np.linalg.norm(right)
    up = origin - np.asarray(vv['o3'])
    up -= right * (up @ right)
    up /= np.linalg.norm(up)
    frame = np.array([right, np.cross(up, right), up])
    transform = lambda points: (np.asarray(points) - origin) @ frame.T
    all_points = transform(vertices)
    low, high = all_points.min(0), all_points.max(0)
    spans = np.maximum(high - low, .1 * max(high - low))
    for index, (elev, azim) in enumerate([(10, -65), (15, -115), (65, -85)], 1):
        fig = plt.figure(figsize=(10, 8))
        ax = fig.add_subplot(111, projection='3d')
        for name, points, tris, _ in face_meshes:
            pp = transform(points)
            ax.add_collection3d(Poly3DCollection(pp[tris], facecolors=colors[name],
                edgecolors='none', alpha=.85, antialiased=False))
        for edge in shape.edges():
            pp = transform([list(edge.position_at(t)) for t in [0, 1]])
            shared = sum(any(edge.is_same(other) for other in face.edges()) for face in shape.faces()) > 1
            ax.plot(*pp.T, color='#126537' if shared else '#334352', lw=2.5 if shared else 1.5)
        for setter, a, b, span in zip([ax.set_xlim, ax.set_ylim, ax.set_zlim], low, high, spans):
            setter((a + b) / 2 - span * .57, (a + b) / 2 + span * .57)
        ax.set_box_aspect(spans)
        ax.view_init(elev=elev, azim=azim)
        ax.set_axis_off()
        ax.set_title('Actual STEP: wall with aperture and four visible narrow surfaces\n'
                     'Green: shared edges. Outer wall perimeter: display crop. Scale unknown.')
        fig.savefig(args.out / f'step-view-{index:02d}.png', dpi=160, bbox_inches='tight')
        plt.close(fig)
    # Inspect point identity before treating a fitted label as an observed wall.
    for image in selection['training_images']:
        cam = camera(scene, image)
        im = Image.open(args.images / image).resize((1040, 780))
        draw = ImageDraw.Draw(im)
        for name, row in source.items():
            indices = np.load(args.support / (name + '-indices.npz'))['selected']
            uv, depth = project(xyz[indices], cam)
            uv /= 4
            valid = np.isfinite(uv).all(1) & (depth > 0) & (uv >= 0).all(1) & (uv < [1040, 780]).all(1)
            uv = uv[valid]
            for point in uv[::max(1, len(uv) // (500 if name == 'wall' else 900))]:
                draw.ellipse((point[0] - 1, point[1] - 1, point[0] + 1, point[1] + 1), fill=colors[name])
        draw.rectangle((0, 0, 1040, 32), fill='black')
        draw.text((8, 8), 'AV5M source membership, before RANSAC rejection; candidate labels are not ground truth', fill='white')
        im.save(args.out / ('raw-support-' + image + '.png'))
    receipt = dict(step_sha256=sha(args.step), parameters_sha256=sha(args.parameters),
        support_sha256=sha(args.support / 'support.json'),
        source_cloud_sha256=support['cloud_sha256'], rows=point_rows,
        rigid_display_origin=origin.tolist(), rigid_display_rotation_rows=frame.tolist(),
        limitations=['Scale unknown', 'Association-conditioned support is not complete-room recall',
                     'No independent physical truth', 'Photo/finite-boundary checks remain separate'])
    (args.out / 'finite-support.json').write_text(json.dumps(receipt, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(point_rows, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ['step', 'parameters', 'support', 'cloud', 'scene', 'selection', 'images', 'out']:
        parser.add_argument('--' + name, type=Path, required=True)
    run(parser.parse_args())
