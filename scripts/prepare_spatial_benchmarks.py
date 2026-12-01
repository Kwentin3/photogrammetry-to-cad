"""Freeze raw cloud crops and spatial holdouts before Goal54 model inference.

Camera/visibility are owned by the accepted AV helpers. No plane fit, reference
mesh, labels, predicted geometry, registration or shape regularization enters.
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
    digest=hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda:stream.read(8*1024*1024),b''):
            digest.update(block)
    return digest.hexdigest()


def prepare(cloud_path,scene_path,config_path,node,out):
    if out.exists():
        raise ValueError('Preserve accepted data; choose a new output directory')
    config=json.loads(config_path.read_text(encoding='utf8'))
    options=config[node]
    if sha(cloud_path)!=options['cloud_sha256'] or sha(scene_path)!=options['scene_sha256']:
        raise ValueError('Frozen source identity mismatch')
    cloud=o3d.io.read_point_cloud(str(cloud_path))
    points=np.asarray(cloud.points)
    if len(points)!=options['source_points'] or not np.isfinite(points).all():
        raise ValueError('Expected finite original source points')
    selected=np.ones(len(points),bool)
    evidence=[]
    scene=json.loads(scene_path.read_text(encoding='utf8'))
    for view in options.get('raw_crop_views',[]):
        cam=camera(scene,view['image'])
        mask=roi_mask(points,cam,np.array(view['polygon'])/[1040,780],True)
        selected &= mask
        evidence.append(dict(image=view['image'],source_visible_roi_points=int(mask.sum())))
    indices=np.flatnonzero(selected)
    if len(indices)<100:
        raise ValueError('Insufficient raw observations in selected crop')
    crop=points[indices]
    low,high=crop.min(0),crop.max(0)
    span=float(np.max(high-low))
    if span<=0:
        raise ValueError('Degenerate input extent')
    cells=np.clip(np.floor((crop-low)/span*10).astype(np.int32),0,9)
    keys=cells[:,0]+10*cells[:,1]+100*cells[:,2]
    occupied=np.unique(keys)
    reserved=np.random.default_rng(54).choice(occupied,max(1,round(len(occupied)*.2)),replace=False)
    held=np.isin(keys,reserved)
    if held.all() or not held.any():
        raise ValueError('Spatial split must have both roles')
    out.mkdir(parents=True)
    np.savez_compressed(out/'source-indices.npz',crop=indices,train=indices[~held],
                        holdout=indices[held],reserved_voxel_keys=reserved)
    outputs={}
    for name,chosen in [('raw-crop',indices),('train',indices[~held]),('holdout',indices[held])]:
        path=out/(name+'.ply')
        piece=cloud.select_by_index(chosen.tolist())
        if not o3d.io.write_point_cloud(str(path),piece,write_ascii=True):
            raise RuntimeError('Native PLY write failed')
        replay=o3d.io.read_point_cloud(str(path))
        if not np.allclose(np.asarray(replay.points),points[chosen],rtol=2e-6,atol=1e-8):
            raise ValueError('Native ASCII export changed coordinates beyond text precision')
        outputs[name]=dict(file=path.name,points=len(chosen),sha256=sha(path),has_rgb=replay.has_colors())
    result=dict(node=node,source_cloud_sha256=options['cloud_sha256'],
                source_scene_sha256=options['scene_sha256'],benchmark_sha256=sha(config_path),
                source_points=len(points),crop_points=len(indices),crop_bbox=[low.tolist(),high.tolist()],
                crop_evidence=evidence,crop_owner='Existing roi_mask with native AV projection and approximate4px/.03scene visibility; no fitted surface or reference geometry',
                split=dict(grid=10,seed=54,occupied_cells=len(occupied),reserved_cells=reserved.tolist(),
                           meaning='20% occupied world-axis voxel cells, not guaranteed20% of points; infer/fit only train.ply'),
                original_world_frame_preserved=True,physical_scale='unknown',outputs=outputs,
                indices_sha256=sha(out/'source-indices.npz'),
                limitation='Shared photogrammetric source; held-out points are observation consistency, not independent metric truth. Images participated upstream SfM/dense.')
    (out/'manifest.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf8')
    print(json.dumps(result,indent=2))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ['cloud','scene','benchmark','out']:
        parser.add_argument('--'+name,type=Path,required=True)
    parser.add_argument('--node',choices=['A','B'],required=True)
    args=parser.parse_args()
    prepare(args.cloud,args.scene,args.benchmark,args.node,args.out)
