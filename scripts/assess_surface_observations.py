"""Assess an actual scene-frame surface against frozen raw observations.

Native Open3D distances measure consistency/coverage, not independent metric
truth. No ICP, registration, shape repair or physical scale is introduced.
"""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import open3d as o3d

from visible_patch_camera import camera
from fit_visible_patch import roi_mask


def sha(path):
    h=hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda:stream.read(8*1024*1024),b''):h.update(block)
    return h.hexdigest()


def summary(values,extent,radius):
    values=np.asarray(values)
    if not len(values):
        return None
    return dict(samples=len(values),median=float(np.median(values)),p95=float(np.quantile(values,.95)),
                max=float(values.max()),p95_fraction_of_source_extent=float(np.quantile(values,.95)/extent),
                fraction_within_support_radius=float((values<=radius).mean()))


def run(surface,data_dir,benchmark,out,radius,regional=False,scene_path=None):
    if out.exists() or radius<=0 or not np.isfinite(radius):
        raise ValueError('Use a fresh output file and a finite positive disclosed radius')
    manifest=json.loads((data_dir/'manifest.json').read_text(encoding='utf8'))
    config=json.loads(benchmark.read_text(encoding='utf8'))
    if manifest['benchmark_sha256']!=sha(benchmark):
        raise ValueError('Benchmark differs from frozen data preparation')
    node=manifest['node']
    if regional and node=='B' and (scene_path is None or sha(scene_path)!=config[node]['scene_sha256']):
        raise ValueError('Regional B assessment requires the frozen B scene')
    if manifest['source_cloud_sha256']!=config[node]['cloud_sha256']:
        raise ValueError('Wrong source observation identity')
    paths={name:data_dir/manifest['outputs'][name]['file'] for name in ['raw-crop','holdout']}
    for name,path in paths.items():
        if sha(path)!=manifest['outputs'][name]['sha256']:
            raise ValueError('Wrong frozen observation role/content: '+name)
    observed=o3d.io.read_point_cloud(str(paths['raw-crop']))
    held=o3d.io.read_point_cloud(str(paths['holdout']))
    xyz=np.asarray(observed.points)
    extent=float(np.ptp(xyz,axis=0).max())
    mesh=o3d.io.read_triangle_mesh(str(surface))
    report=dict(node=node,surface_sha256=sha(surface),data_manifest_sha256=sha(data_dir/'manifest.json'),
                benchmark_sha256=sha(benchmark),physical_scale='unknown',frame='Original source scene; no registration or alignment applied',
                support_radius_scene_units=radius,
                support_radius_meaning='Disclosed observation-consistency setting, not accuracy/manufacturing tolerance',
                raw_observations=len(observed.points),reserved_observations=len(held.points),
                vertices=len(mesh.vertices),triangles=len(mesh.triangles),source_max_extent=extent,
                reference='Raw photogrammetric observations, upstream shared images/cameras. No independent GT.',
                interpretation='Unobserved predicted area can be completion or unsupported geometry, not automatically false; watertightness is not accuracy.')
    if not len(mesh.triangles):
        report.update(status='no_surface_triangles',distances=None)
    else:
        if not np.isfinite(np.asarray(mesh.vertices)).all():
            raise ValueError('Nonfinite actual geometry')
        scene=o3d.t.geometry.RaycastingScene()
        scene.add_triangles(o3d.t.geometry.TriangleMesh.from_legacy(mesh))
        distances=scene.compute_distance(o3d.core.Tensor(np.asarray(held.points),dtype=o3d.core.Dtype.Float32)).numpy()
        o3d.utility.random.seed(54)
        samples=mesh.sample_points_uniformly(number_of_points=100000 if regional else 20000)
        outside_fraction=0.
        sample_count=len(samples.points)
        if regional:
            sampled=np.asarray(samples.points)
            low,high=np.asarray(manifest['crop_bbox'])
            selected=(sampled>=low).all(1)&(sampled<=high).all(1)
            if node=='B':
                scene_config=json.loads(scene_path.read_text(encoding='utf8'))
                for view in config[node]['raw_crop_views']:
                    selected &= roi_mask(sampled,camera(scene_config,view['image']),
                                         np.array(view['polygon'])/[1040,780],False)
            outside_fraction=float((~selected).mean())
            samples=samples.select_by_index(np.flatnonzero(selected).tolist())
            if node=='B':
                report['assessment_scope']='Frozen broad B image rectangles plus raw-crop bounding box; no geometry clipping/repair, endpoint invention or new fit'
                report['scope_visibility']='Source crop uses approximate original-cloud visibility; prediction samples use ROI/FOV/bbox only, no independent depth truth'
            else:
                report['assessment_scope']='Frozen A raw-observation bounding box for explicit object-vs-full-photo-field comparison; complete native mesh retained, no geometry clipping/repair or new fit'
                report['scope_visibility']='Bounding-box membership only; not a silhouette, segmentation, occlusion test or independent depth truth'
        else:
            report['assessment_scope']='Complete native output; no regional exclusion'
        reverse=samples.compute_point_cloud_distance(observed)
        report.update(status='evaluated',
                      reserved_observation_to_surface=summary(distances,extent,radius),
                      sampled_surface_to_all_observations=summary(reverse,extent,radius),
                      sampling=f'Native Open3D uniform area sampling{sample_count},seed54; regional selection if explicit; numerical summary, not exact surface maximum',
                      sampled_surface_points_inside_scope=len(samples.points),
                      sampled_surface_fraction_outside_scope=outside_fraction,
                      outside_scope_meaning='Reported separately; not declared false merely because outside a cropped reference',
                      topology=dict(watertight=mesh.is_watertight(),orientable=mesh.is_orientable(),
                                    edge_manifold_allowing_boundary=mesh.is_edge_manifold(allow_boundary_edges=True)))
    out.parent.mkdir(parents=True,exist_ok=True)
    out.write_text(json.dumps(report,indent=2)+'\n',encoding='utf8')
    print(json.dumps(report,indent=2))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ['surface','data-dir','benchmark','out']:p.add_argument('--'+name,type=Path,required=True)
    p.add_argument('--support-radius',type=float,required=True)
    p.add_argument('--regional',action='store_true',help='Explicit frozen common-region evaluation: A raw bbox; B raw bbox plus photo ROIs. Retain full native geometry')
    p.add_argument('--scene',type=Path,help='Original B camera scene for regional selection')
    a=p.parse_args();run(a.surface,a.data_dir,a.benchmark,a.out,a.support_radius,a.regional,a.scene)
