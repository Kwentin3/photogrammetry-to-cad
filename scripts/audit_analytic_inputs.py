"""Check the preserved room inputs against their prior owner receipts and real cameras."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.spatial.transform import Rotation

from repair_colmap_tracks import read_model
from visible_patch_camera import camera, project


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(scene_path, images, sparse, acceptance_path, cloud_path, cloud_manifest, selection, out):
    scene=json.loads(scene_path.read_text(encoding='utf8'))
    prior=json.loads(acceptance_path.read_text(encoding='utf8'))
    assert sha(scene_path)==prior['frozen_scene_sha256']
    expected={x['name']:x['sha256'] for x in prior['images']}
    actual={p.name:p for p in images.glob('*.jpg')}
    assert len(actual)==77 and set(actual)==set(expected)
    photo_manifest=[]
    for name,p in sorted(actual.items()):
        digest=sha(p)
        with Image.open(p) as im:
            assert im.size==(4160,3120)
        assert digest==expected[name], name
        photo_manifest.append(dict(name=name,sha256=digest,size=[4160,3120]))
    cloud_records=json.loads(cloud_manifest.read_text(encoding='utf8'))
    cloud_sha=sha(cloud_path)
    assert cloud_sha==next(x['sha256'] for x in cloud_records if x['path']=='raw-fused-native.ply')
    stats,_=read_model(sparse)
    assert stats['changed_point2D_indices']==0
    raw=[x for x in (sparse/'images.txt').read_text().splitlines() if not x.startswith('#')]
    params=next(x.split() for x in (sparse/'cameras.txt').read_text().splitlines() if x and not x.startswith('#'))
    assert params[1]=='FULL_OPENCV' and params[2:4]==['4160','3120']
    fx,fy,cx,cy,k1,k2,p1,p2,k3,k4,k5,k6=map(float,params[4:])
    assert (p1,p2,k4,k5,k6)==(0,0,0,0,0)
    max_rot=max_center=max_px=0.
    checked=[]
    for row in raw[::2]:
        f=row.split(); name=f[9]
        cam=camera(scene,name)
        rot=Rotation.from_quat([float(f[i]) for i in [2,3,4,1]]).as_matrix()
        t=np.array(f[5:8],float)
        center=-rot.T@t
        max_rot=max(max_rot,float(np.max(abs(rot-cam['rotation'].T))))
        max_center=max(max_center,float(np.linalg.norm(center-cam['center'])))
        # Same real world points projected through both imported and source camera.
        uv=np.array([(u,v) for u in np.linspace(-1.1,1.1,15) for v in np.linspace(-.85,.85,11)])
        world=np.column_stack((uv,np.ones(len(uv))))@cam['rotation'].T+cam['center']
        av,z=project(world,cam)
        local=world@rot.T+t; xy=local[:,:2]/local[:,2:]
        r2=np.sum(xy*xy,axis=1)
        projected=xy*(1+k1*r2+k2*r2**2+k3*r2**3)[:,None]*[fx,fy]+[cx,cy]
        err=np.linalg.norm(av-projected,axis=1)
        max_px=max(max_px,float(err.max()))
        checked.append(dict(name=name,samples=len(uv),max_px=float(err.max())))
    assert len(checked)==77 and max_px<.006 and max_rot<1e-12 and max_center<1e-12
    result=dict(status='PASS',jpeg_count=77,photo_manifest=photo_manifest,
                scene_sha256=sha(scene_path),cloud_sha256=cloud_sha,
                sparse_sha256={n:sha(sparse/n) for n in ['cameras.txt','images.txt','points3D.txt']},
                reciprocal_tracks=stats,checked_registered_cameras=len(checked),
                max_rotation_error=max_rot,max_center_error=max_center,
                projection_grid_samples_per_camera=165,max_export_projection_error_original_px=max_px,
                selection_sha256=sha(selection),
                scale='unknown',axes='native PLY = AV cameras world; no OBJ [1,-1,-1] transformation',
                dependencies='Holdout photographs participated upstream in SfM/dense, excluded only from analytical fitting/tuning')
    out.parent.mkdir(parents=True,exist_ok=True)
    out.write_text(json.dumps(result,indent=2)+'\n',encoding='utf8')
    print(json.dumps({k:v for k,v in result.items() if k not in ['photo_manifest','sparse_sha256']},indent=2))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ['scene','images','sparse','acceptance','cloud','cloud-manifest','selection','out']:
        p.add_argument('--'+name,type=Path,required=True)
    a=p.parse_args()
    run(a.scene,a.images,a.sparse,a.acceptance,a.cloud,a.cloud_manifest,a.selection,a.out)
