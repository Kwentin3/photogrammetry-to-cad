"""Native Open3D multi-patch control on the same frozen raw30k, no prompts/GT."""
import argparse
import json
from pathlib import Path
import time

import numpy as np
import open3d as o3d
from scipy.spatial import ConvexHull

from cloud_cad_prepare import sha
from fit_architectural_patch import fit_plane


def run(args):
    started=time.time()
    data=np.load(args.input)
    xyz=data['scene_xyz']
    cloud=o3d.geometry.PointCloud(o3d.utility.Vector3dVector(xyz))
    cloud.estimate_normals(o3d.geometry.KDTreeSearchParamKNN(knn=30))
    cloud.orient_normals_consistent_tangent_plane(30)
    settings=dict(normal_variance_threshold_deg=60,coplanarity_deg=75,
                  outlier_ratio=.75,min_plane_edge_length=0,min_num_points=0)
    boxes=cloud.detect_planar_patches(**settings,search_param=o3d.geometry.KDTreeSearchParamKNN(knn=30))
    args.out.mkdir(parents=True,exist_ok=False)
    vertices,faces,records,source_indices={},[],[],{}
    for index,box in enumerate(boxes):
        key=f'patch{index:03d}'
        selected=np.asarray(box.get_point_indices_within_bounding_box(cloud.points),dtype=int)
        row=dict(id=key,native_box_center=np.asarray(box.center).tolist(),
                 native_box_R=np.asarray(box.R).tolist(),native_box_extent=np.asarray(box.extent).tolist(),
                 selected_points=len(selected))
        if len(selected)<30:
            row.update(status='missing',reason='Existing plane fitter requires at least30 support points')
            records.append(row)
            continue
        plane,keep,center,axes,singular=fit_plane(xyz[selected],args.threshold)
        support=selected[keep]
        uv=(xyz[support]-center)@axes.T
        hull=ConvexHull(uv)
        boundary=center+uv[hull.vertices]@axes
        ids=[]
        for j,point in enumerate(boundary):
            name=f'{key}-v{j}'
            vertices[name]=point.tolist();ids.append(name)
        faces.append(dict(id=key,outer=ids,holes=[]))
        source_indices[key]=data['scene_indices'][support]
        row.update(status='fit',plane=plane.tolist(),inliers=len(keep),
                   convex_support_area=float(hull.volume),hull_vertices=len(boundary),
                   singular_values=singular.tolist())
        records.append(row)
    model=dict(format='open-patch-v1',scale=dict(status='unknown',nominal_mm_per_scene_unit=1),
               scene_transform=np.eye(4,dtype=int).tolist(),vertices=vertices,faces=faces,edges=[],
               provenance=dict(input_sha256=sha(args.input),method='Native Open3D detect_planar_patches defaults; KNN30 normals and consistent tangent orientation',
                               analytic_fit='Existing fit_architectural_patch.fit_plane RANSAC/SVD; shared threshold, iterations2000,seed42',
                               boundary='Convex observed inlier support hull; native box selects support only; no true boundary/hole/topology recovery',
                               no_gt=True,no_prompts=True,no_axis_alignment=True))
    (args.out/'parameters.json').write_text(json.dumps(model,indent=2),encoding='utf8')
    np.savez_compressed(args.out/'native-support-source-indices.npz',**source_indices)
    names=list(vertices)
    points=np.asarray([vertices[name] for name in names])
    triangles=[]
    for face in faces:
        ids=[names.index(name) for name in face['outer']]
        triangles.extend((ids[0],ids[i],ids[i+1]) for i in range(1,len(ids)-1))
    if triangles:
        mesh=o3d.geometry.TriangleMesh(o3d.utility.Vector3dVector(points),o3d.utility.Vector3iVector(triangles))
        o3d.io.write_triangle_mesh(str(args.out/'surfaces.ply'),mesh)
    report=dict(method='Native Open3D detect_planar_patches, no learned model',open3d=o3d.__version__,
                input_sha256=sha(args.input),points=len(xyz),native_settings=settings,knn=30,
                normal_orientation='Native orient_normals_consistent_tangent_plane30; points unchanged',
                fit_threshold_scene=args.threshold,fit_iterations=2000,fit_seed=42,
                native_boxes=len(boxes),finite_faces=len(faces),surfaces=records,
                elapsed_seconds=time.time()-started,physical_scale='unknown',
                claim='Automatic multi-patch geometry, not complete object topology; no physical tolerance or hidden surface claim')
    (args.out/'geometry.json').write_text(json.dumps(report,indent=2),encoding='utf8')
    print(json.dumps(report))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input',type=Path,required=True)
    parser.add_argument('--threshold',type=float,required=True)
    parser.add_argument('--out',type=Path,required=True)
    run(parser.parse_args())
