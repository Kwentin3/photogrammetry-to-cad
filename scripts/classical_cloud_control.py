"""One classical finite planar patch from train-only raw observations.

The existing extract_plane owner fits the plane and convex support. This
adapter represents its output as an open face, with no extrusion or solid.
"""
import argparse
import json
from pathlib import Path

import numpy as np
import open3d as o3d
from scipy.spatial import ConvexHull

from extract_plane import extract_plane
from assess_analytic_patch import finite_distance


def run(train_path,holdout_path,out):
    if out.exists():
        raise ValueError('Use a new output directory')
    cloud=o3d.io.read_point_cloud(str(train_path))
    points=np.asarray(cloud.points)
    low,high=points.min(0),points.max(0)
    threshold=float(np.max(high-low)*.01)
    out.mkdir(parents=True)
    patch=extract_plane(train_path,roi=np.r_[low-1e-9,high+1e-9],
                        meters_per_unit=.001,distance_mm=threshold,
                        scale_status='unverified',
                        scale_note='Nominal coefficient1 preserves original scene coordinates; no physical millimetres or unit cube are known.',
                        support_path=out/'support.ply')
    (out/'extraction.json').write_text(json.dumps(patch,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    plane=patch['plane']
    center=np.array(plane['origin_mm'])
    axes=np.array([plane['x_axis'],plane['y_axis']])
    uv=np.array(patch['outline_mm'])
    vertices=center+uv@axes
    ids=['v'+str(i) for i in range(len(vertices))]
    model=dict(format='open-patch-v1',scale=dict(status='unknown',nominal_mm_per_scene_unit=1),
               scene_transform=np.eye(4,dtype=int).tolist(),vertices=dict(zip(ids,vertices.tolist())),
               faces=[dict(id='dominant-convex-patch',outer=ids,holes=[])],edges=[],
               provenance=dict(method='Existing extract_plane.extract_plane native RANSAC and convex_outline',
                               input=patch['source'],meaning='One finite convex observed-support patch only, not full-object or topology recovery',
                               approximation='Convex support can bridge missing data; no measured physical boundary, hole or thickness'))
    (out/'parameters.json').write_text(json.dumps(model,indent=2)+'\n',encoding='utf8')
    query=np.asarray(o3d.io.read_point_cloud(str(holdout_path)).points)
    planar=(query-center)@axes.T
    normal_distance=np.abs((query-center)@np.array(plane['normal']))
    inside=(planar@ConvexHull(uv).equations[:,:2].T+ConvexHull(uv).equations[:,2]<=1e-10).all(1)
    edge_distance=np.min(np.stack([finite_distance(planar,uv[[i,(i+1)%len(uv)]])[0]
                                   for i in range(len(uv))]),axis=0)
    finite=np.hypot(normal_distance,np.where(inside,0,edge_distance))
    report=dict(train_points=len(points),native_support=patch['selection']['plane_points'],
                holdout_points=len(query),threshold_scene_units=threshold,
                threshold_meaning='1% of raw training extent, a disclosed fit setting, not manufacturing tolerance',
                finite_face_distance_scene=dict(zip(['median','p95','max'],np.quantile(finite,[.5,.95,1]).tolist())),
                holdout_fraction_within_fit_threshold=float((finite<=threshold).mean()),
                physical_scale='unknown',faces=1,solids=0,
                coverage_meaning='Fraction of all object held-out observations supported by this one patch; other surfaces remain missing',
                reference='Photogrammetric spatial holdout, not independent truth')
    (out/'metrics.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf8')
    print(json.dumps(report,indent=2))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ['train','holdout','out']:p.add_argument('--'+name,type=Path,required=True)
    a=p.parse_args();run(a.train,a.holdout,a.out)
