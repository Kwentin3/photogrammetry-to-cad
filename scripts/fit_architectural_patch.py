"""Pilot A: two photo-selected planes and finite window contour in native PLY axes.

Uses the qualified PR42 radialk3 camera owner. Does not infer hidden wall limits.
All geometric outputs retain scene units, physical scale unknown.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path

os.environ['OMP_NUM_THREADS'] = '1'
os.environ['OPENBLAS_NUM_THREADS'] = '1'
import numpy as np
import open3d as o3d
from scipy.spatial import ConvexHull

from visible_patch_camera import camera, project, projection_ray
from fit_visible_patch import roi_mask


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read_ascii_xyz(path):
    with Path(path).open('rb') as f:
        header = []
        while True:
            line = f.readline().decode('ascii').strip()
            if not line:
                raise ValueError('Invalid PLY header')
            header.append(line)
            if line == 'end_header':
                break
        if 'format ascii 1.0' not in header:
            raise ValueError('This pilot expects the preserved ASCII AV raw export')
        n = int(next(x for x in header if x.startswith('element vertex ')).split()[-1])
        xyz = np.loadtxt(f, usecols=(0, 1, 2))
    if xyz.shape != (n, 3) or not np.isfinite(xyz).all():
        raise ValueError('PLY point count/finite mismatch')
    return xyz, header


def roi(points, cam, polygons, depth_selection):
    chosen = np.zeros(len(points), bool)
    for poly in polygons:
        chosen |= roi_mask(points, cam, np.array(poly)/[1040,780], depth_selection)
    return chosen


def fit_plane(points, threshold, iterations=2000, fixed_inliers=None):
    if fixed_inliers is None:
        cloud = o3d.geometry.PointCloud(o3d.utility.Vector3dVector(points))
        o3d.utility.random.seed(42)
        _, keep = cloud.segment_plane(threshold, 3, iterations)
    else:
        keep = fixed_inliers
    support = points[keep]
    if len(support) < 30:
        raise ValueError('Insufficient plane support')
    center = support.mean(0)
    _, singular, vh = np.linalg.svd(support-center, full_matrices=False)
    normal = vh[-1]
    if normal[np.argmax(abs(normal))] < 0:
        normal = -normal
    return np.r_[normal, -normal@center], np.array(keep), center, vh[:2], singular


def undistorted_ray(pixel, cam):
    """Ray at a quarter-resolution preview pixel; radialk3 or supplied P."""
    if 'projection_matrix' in cam:
        return projection_ray(np.asarray(pixel) * 4, cam)
    distorted = (np.array(pixel)*4-cam['size']/2-cam['principal'])/cam['focal']
    xy = distorted.copy()
    k = cam['distortion']
    for _ in range(30):
        r2 = xy@xy
        xy = distorted/(1+k[0]*r2+k[1]*r2**2+k[2]*r2**3)
    direction = np.r_[xy, 1.] @ cam['rotation'].T
    direction /= np.linalg.norm(direction)
    return cam['center'], direction


def ray_plane(pixel, cam, plane):
    origin, direction = undistorted_ray(pixel, cam)
    distance = -(origin@plane[:3]+plane[3])/(direction@plane[:3])
    if distance <= 0:
        raise ValueError('Intersection behind camera')
    return origin + distance*direction


def intersect_planes(a, b):
    direction = np.cross(a[:3], b[:3])
    direction /= np.linalg.norm(direction)
    origin = np.linalg.lstsq(np.array([a[:3], b[:3], direction]),
                             [-a[3], -b[3], 0], rcond=None)[0]
    return origin, direction


def fixture():
    rng = np.random.default_rng(123)
    uv = rng.uniform(-1, 1, (400, 2))
    xyz = np.column_stack((uv, .3+.2*uv[:, 0]-.1*uv[:, 1]))
    outliers = rng.uniform(-1, 1, (80, 3))
    plane, keep, *_ = fit_plane(np.vstack([xyz, outliers]), 1e-5)
    residual = abs(xyz@plane[:3]+plane[3])
    assert residual.max() < 1e-10 and len(keep) >= 400
    second = np.array([1., 0., 0., -.5])
    p, d = intersect_planes(plane, second)
    assert abs(p@plane[:3]+plane[3]) < 1e-10
    assert abs(p@second[:3]+second[3]) < 1e-10
    assert abs(d@plane[:3]) < 1e-10
    return dict(points=480, true_plane_points=400, ransac_support=len(keep),
                max_true_residual=float(residual.max()), intersections_checked=True)


def run(cloud_path, scene_path, selection_path, out, depth_selection=False, accepted_support_dir=None):
    if out.exists() and any(out.iterdir()):
        raise ValueError('Use a new empty output directory')
    out.mkdir(parents=True, exist_ok=True)
    config = json.loads(selection_path.read_text(encoding='utf8'))
    scene = json.loads(scene_path.read_text(encoding='utf8'))
    xyz, header = read_ascii_xyz(cloud_path)
    cams = [camera(scene, v['image']) for v in config['training']]
    xy, _ = project(xyz, cams[0])
    cells = np.floor(np.clip(np.nan_to_num(xy/4, nan=-10000, posinf=10000, neginf=-10000),-10000,10000)/20).astype(np.int64)
    reserved = (cells[:, 0]+2*cells[:, 1]) % 5 == 0
    planes, support_data = [], []
    report = dict(cloud_sha256=sha(cloud_path), scene_sha256=sha(scene_path),
                  selection_sha256=sha(selection_path), points=len(xyz), ply_header=header,
                  scale='unknown', units='native PLY scene units',
                  photo_assistance='Manual disjoint wall ROIs, intersect first two training views; first-view window contour ray/plane intersection',
                  depth_selection=depth_selection, depth_owner='PR42 roi_mask: 4px nearest depth, tolerance .03 scene units',
                  fixture=fixture(), surfaces=[])
    if accepted_support_dir:
        accepted=json.loads((accepted_support_dir/'result.json').read_text())
        for field in ['cloud_sha256','scene_sha256','selection_sha256']:
            if accepted[field]!=report[field]:
                raise ValueError('Accepted support source mismatch: '+field)
        report['fit_replay']='Recompute SVD from frozen RANSAC support; fresh RANSAC is a new exploratory fit'
    for key in ['wall_rois', 'side_rois']:
        chosen = roi(xyz, cams[0], config['training'][0][key], depth_selection)
        chosen &= roi(xyz, cams[1], config['training'][1][key], depth_selection)
        train_idx = np.flatnonzero(chosen & ~reserved)
        test_idx = np.flatnonzero(chosen & reserved)
        if min(len(train_idx), len(test_idx)) < 30:
            raise ValueError(f'{key}: insufficient independent spatial support {len(train_idx)}/{len(test_idx)}')
        fixed=None
        if accepted_support_dir:
            indices_file=accepted_support_dir/(key+'-indices.npz')
            stored=np.load(indices_file)
            if not np.array_equal(stored['train'],train_idx) or not np.array_equal(stored['holdout'],test_idx):
                raise ValueError('Accepted support train/holdout differs')
            fixed=np.searchsorted(train_idx,stored['support'])
            if not np.array_equal(train_idx[fixed],stored['support']):
                raise ValueError('Accepted support must belong to training only')
            report.setdefault('support_input_sha256',{})[key]=sha(indices_file)
        plane, inliers, center, axes, _ = fit_plane(xyz[train_idx], config['plane_fit']['distance_threshold_scene_units'],fixed_inliers=fixed)
        planes.append(plane)
        support_data.append(xyz[train_idx[inliers]])
        residual = abs(xyz[test_idx]@plane[:3]+plane[3])
        coords = (xyz[train_idx[inliers]]-center)@axes.T
        hull = ConvexHull(coords)
        item = dict(id=key, plane=plane.tolist(), selected=int(chosen.sum()),
                    train=len(train_idx), inliers=len(inliers), holdout=len(test_idx),
                    holdout_median=float(np.median(residual)), holdout_p95=float(np.quantile(residual,.95)),
                    support_convex_area_scene_squared=float(hull.volume),
                    support_spans_scene=np.ptp(coords, axis=0).tolist(),
                    holdout_rule=config['spatial_holdout'])
        report['surfaces'].append(item)
        np.savez_compressed(out/(key+'-indices.npz'), train=train_idx, support=train_idx[inliers], holdout=test_idx)
    report['normal_angle_degrees'] = float(np.degrees(np.arccos(np.clip(planes[0][:3]@planes[1][:3],-1,1))))
    report['acute_unoriented_plane_angle_degrees'] = min(report['normal_angle_degrees'],180-report['normal_angle_degrees'])
    joint, direction = intersect_planes(*planes)
    corners = np.array([ray_plane(p, cams[0], planes[0]) for p in config['training'][0]['window_corners']])
    if direction@(corners[:2].mean(0)-corners[2:].mean(0)) < 0:
        direction = -direction
    joint_ends = np.array([ray_plane(p, cams[0], planes[0]) for p in config['training'][0]['corner_segment']])
    joint_ends = joint + np.outer((joint_ends-joint)@direction, direction)
    edges = {name: corners[[i,(i+1)%4]].tolist() for i,name in enumerate(config['target_edges'][:4])}
    edges['wall_corner'] = joint_ends.tolist()
    report['edges'] = edges
    report['intersection'] = dict(origin=joint.tolist(), direction=direction.tolist(), adjacent=['wall_rois','side_rois'])
    # The window contour is observed; outer face limits are intentionally display crops.
    u = np.cross(direction, planes[0][:3]); u /= np.linalg.norm(u)
    if (corners.mean(0)-joint)@u < 0:
        u = -u
    uv = np.column_stack(((corners-joint)@u, (corners-joint)@direction))
    width, height = np.ptp(uv, axis=0)
    left = uv[:,0].max()+width*.12
    bottom, top = uv[:,1].min()-height*.15, uv[:,1].max()+height*.15
    wall_outer = np.array([joint+left*u+top*direction, joint+top*direction,
                           joint+bottom*direction, joint+left*u+bottom*direction])
    side_u = np.cross(direction,planes[1][:3]); side_u /= np.linalg.norm(side_u)
    if (support_data[1].mean(0)-joint)@side_u < 0:
        side_u=-side_u
    side_width=width*.3
    side_outer = np.array([wall_outer[1],wall_outer[1]+side_width*side_u,
                           wall_outer[2]+side_width*side_u,wall_outer[2]])
    vertices = {f'w{i}':v.tolist() for i,v in enumerate(wall_outer)}
    vertices.update({f'h{i}':v.tolist() for i,v in enumerate(corners)})
    vertices.update(s1=side_outer[1].tolist(),s2=side_outer[2].tolist())
    model = dict(format='open-patch-v1',scale=dict(status='unknown',nominal_mm_per_scene_unit=1.),
                 scene_transform=np.eye(4,dtype=int).tolist(),
                 vertices=vertices,
                 faces=[dict(id='window_wall',outer=['w0','w1','w2','w3'],holes=[['h0','h1','h2','h3']]),
                        dict(id='adjoining_wall',outer=['w1','s1','s2','w2'],holes=[])],
                 provenance=dict(planes='A spatial-train RANSAC+SVD',window='first training photo outer frame/wall contour mapped to wall plane; not hidden structural opening',
                                 common_edge='analytical intersection of fitted planes; endpoints are display crop',
                                 crop='Unmeasured display boundaries; no thickness', manual_topology='Agent assigned two surfaces, adjacency and one hole'),
                 source_sha256=report['cloud_sha256'], selection_sha256=report['selection_sha256'])
    (out/'model.json').write_text(json.dumps(model,indent=2)+'\n',encoding='utf8')
    (out/'result.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf8')
    print(json.dumps({k:report[k] for k in ['points','surfaces','normal_angle_degrees']},indent=2))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fixture',action='store_true')
    parser.add_argument('--depth-selection',action='store_true')
    parser.add_argument('--accepted-support-dir',type=Path,help='Replay accepted SVD fit using preserved source-bound train/support/holdout indices')
    for name in ['cloud','scene','selection','out']:
        parser.add_argument('--'+name,type=Path)
    args=parser.parse_args()
    if args.fixture:
        print(json.dumps(fixture()))
    else:
        run(args.cloud,args.scene,args.selection,args.out,args.depth_selection,args.accepted_support_dir)


if __name__=='__main__':
    main()
