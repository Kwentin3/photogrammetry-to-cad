"""Evaluate a frozen cap STEP against later-acquired DTU STL; never fit/align."""
import argparse
import json
import os
from pathlib import Path

os.environ['OMP_NUM_THREADS'] = '1'
os.environ['OPENBLAS_NUM_THREADS'] = '1'
import numpy as np
import open3d as o3d
from scipy.spatial import cKDTree
from build123d import import_step
from assess_surface_observations import sha
from connected_dormer import camera_for
from fit_visible_patch import roi_mask, residual_summary
from visible_patch_camera import project


def run(args):
    if args.out.exists():
        raise FileExistsError('Use a fresh reference assessment directory')
    receipt = json.loads((args.reference.parent / 'reference-receipt.json').read_text(encoding='utf8'))
    if sha(args.reference) != receipt['sha256']:
        raise ValueError('Wrong structured-light reference')
    params = json.loads((args.model / 'parameters.json').read_text(encoding='utf8'))
    selection = json.loads((args.inputs/'target-dormer'/'selection.json').read_text(encoding='utf8'))
    raw = np.load(args.inputs/'target-dormer'/'projection-roi-observations.npz')
    projection = np.load(args.inputs/'target-dormer'/'projection.npz')
    cam = camera_for(args.inputs, 25)
    projected, _ = project(raw['xyz'], cam)
    # Check the added rectified-camera format against the pre-existing, frozen
    # dataset preparation on its real points, not a synthetic identity matrix.
    camera_difference = float(np.max(abs(projected - projection['pixels25'])))
    if camera_difference > 1e-8:
        raise ValueError('Camera owner disagrees with frozen source projection')
    reference_cloud = o3d.io.read_point_cloud(str(args.reference))
    xyz = np.asarray(reference_cloud.points)
    selected = []
    for start in range(0,len(xyz),250000):
        chunk = xyz[start:start+250000]
        keep = roi_mask(chunk, cam, np.asarray(selection['polygon_xy'])/[1600,1200], False)
        selected.append(chunk[keep])
    reference = np.concatenate(selected)
    if not len(reference):
        raise ValueError('No reference in the frozen observation scope')
    raw_tree, ref_tree = cKDTree(raw['xyz']), cKDTree(reference)
    shape = import_step(args.model/'cad'/'model.step')
    surface_rows, samples_all, triangles_all, vertices_all = [], [], [], []
    for face_index, face in enumerate(shape.faces()):
        vertices, triangles = face.tessellate(.01)
        vertices = np.array([list(v) for v in vertices])
        triangles = np.asarray(triangles,int)
        mesh = o3d.geometry.TriangleMesh(o3d.utility.Vector3dVector(vertices),o3d.utility.Vector3iVector(triangles))
        o3d.utility.random.seed(56+face_index)
        samples = np.asarray(mesh.sample_points_uniformly(4000).points)
        raw_dist, _ = raw_tree.query(samples,workers=1)
        ref_dist, _ = ref_tree.query(samples,workers=1)
        samples_all.append(np.column_stack((samples,raw_dist,ref_dist)))
        # Bind readback face to its explicit parameter polygon; STEP order is
        # not a semantic label. Same polygon centroid survives planar export.
        candidates = []
        for spec in params['faces']:
            vv = np.array([params['vertices'][name] for name in spec['outer']])
            normal = np.cross(vv[1]-vv[0],vv[2]-vv[0]); normal/=np.linalg.norm(normal)
            candidates.append((np.max(abs((vertices-vv[0])@normal)),spec['id']))
        deviation, label = min(candidates)
        if deviation > 1e-6:
            raise ValueError('Readback face no longer lies on a declared plane')
        surface_rows.append(dict(surface=label, area_samples=len(samples),
            finite_cad_to_raw=residual_summary(raw_dist,.75), finite_cad_to_reference=residual_summary(ref_dist,.75)))
        triangles_all.extend((triangles+len(vertices_all)).tolist()); vertices_all.extend(vertices.tolist())
    mesh = o3d.geometry.TriangleMesh(o3d.utility.Vector3dVector(vertices_all),o3d.utility.Vector3iVector(triangles_all))
    ray = o3d.t.geometry.RaycastingScene(nthreads=1)
    ray.add_triangles(o3d.t.geometry.TriangleMesh.from_legacy(mesh))
    forward = ray.compute_distance(o3d.core.Tensor(reference.astype(np.float32))).numpy()
    raw_to_ref, _ = ref_tree.query(raw['xyz'],workers=1)
    args.out.mkdir(parents=True)
    np.savez_compressed(args.out/'sample-distances.npz',xyz_raw_gt=np.concatenate(samples_all))
    report = dict(step_sha256=sha(args.model/'cad'/'model.step'), parameters_sha256=sha(args.model/'parameters.json'),
        reference_sha256=sha(args.reference), reference_total_points=len(xyz), reference_in_scope=len(reference),
        scope='Exactly frozen source photo25 observation ROI; no GT crop tuning, ICP, fit or main labels',
        units='Original DTU coordinates; inherited source calibration/STL registration, no independent scale attestation',
        rectified_camera_agreement_max_px=camera_difference, surfaces=surface_rows,
        reference_to_finite_cad=residual_summary(forward,.75), raw_mvs_to_reference=residual_summary(raw_to_ref,.75),
        limitations=['Reference ROI contains gutter and source-occluded background; no completeness claim outside three selected macro faces',
                     'Macro-plane approximation omits cladding relief and rounded seams; all errors remain reported',
                     'Initial v1/planes/ROI predate reference acquisition. Later source-photo endpoint corrections were made with reference already available, without GT fitting/ICP/labels; no blind-validation claim.'])
    (args.out/'reference-check.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf8')
    print(json.dumps(report,indent=2))


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ['inputs','model','reference','out']:
        parser.add_argument('--'+name,type=Path,required=True)
    run(parser.parse_args())
