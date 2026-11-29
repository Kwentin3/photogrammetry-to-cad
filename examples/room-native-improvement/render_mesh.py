"""One existing mesh -> existing fixed-camera cache format, no reconstruction.
Run one mesh per authorized Linux process after fusion has finished.
"""
import os,sys,argparse,resource,json,hashlib,gc,time
from pathlib import Path
P=argparse.ArgumentParser();P.add_argument('--mesh',required=True);P.add_argument('--expected-sha256',required=True);P.add_argument('--views-source',required=True);P.add_argument('--out',required=True);P.add_argument('--memory-gib',type=int,required=True)
P.add_argument('--mesh-frame',choices=['av-obj','sfm'],default='av-obj',help='AV OBJ needs diag(1,-1,-1); OpenMVS SfM geometry is already in the ray frame')
A=P.parse_args();assert sys.platform=='linux','Remote compute host only; Windows Job budget must not be bypassed'
assert 1<=A.memory_gib<=20
limit=A.memory_gib*1024**3;resource.setrlimit(resource.RLIMIT_AS,(limit,limit))
os.environ['OMP_NUM_THREADS']='2';os.environ['OPENBLAS_NUM_THREADS']='2'
import numpy as np,open3d as o3d
from PIL import Image
def sha(path):
 h=hashlib.sha256()
 with Path(path).open('rb') as f:
  for b in iter(lambda:f.read(4*1024*1024),b''):h.update(b)
 return h.hexdigest()
start=time.monotonic();V=Path(A.views_source);O=Path(A.out);M=Path(A.mesh)
assert not O.exists(),'Refusing overwrite of previous/partial cache'
assert sha(M)==A.expected_sha256.lower(),'Wrong exact mesh'
camera_sha=sha(V/'cameras.json');assert camera_sha=='8b9bdfd291368b23f44e052a3a0910697cd1ee08564658cafd2d506f54b32a14'
manifest=json.loads((V/'cameras.json').read_text());O.mkdir(parents=True)
m=o3d.io.read_triangle_mesh(str(M),enable_post_processing=False);assert len(m.triangles)>0
vertices=len(m.vertices);faces=len(m.triangles)
if A.mesh_frame=='av-obj':np.asarray(m.vertices)[:]*=[1,-1,-1]
scene=o3d.t.geometry.RaycastingScene(nthreads=2);scene.add_triangles(o3d.t.geometry.TriangleMesh.from_legacy(m));del m;gc.collect()
stats=[];files=[]
for c in manifest['cameras']:
 code=Path(c['camera']).stem[-6:];rp=V/'rays'/(code+'.npz');assert sha(rp)==c['ray_sha256'];rays=np.load(rp)['rays'];assert rays.shape==(780,1040,6)
 hit=scene.cast_rays(o3d.core.Tensor(rays),nthreads=2);depth=hit['t_hit'].numpy();normal=hit['primitive_normals'].numpy();valid=np.isfinite(depth)&(depth>0)
 shade=(45+190*abs(normal@np.array(c['camera_to_world'])[2])).clip(0,255).astype('uint8');rgb=np.full((780,1040,3),[238,241,244],dtype='uint8');rgb[valid]=shade[valid,None]
 np.savez_compressed(O/(code+'.npz'),depth=depth,valid=valid);Image.fromarray(rgb).save(O/(code+'.png'))
 for ext in ('.npz','.png'):
  p=O/(code+ext);files.append(dict(path=p.name,sha256=sha(p),bytes=p.stat().st_size))
 stats.append(dict(camera=code,ray_sha256=sha(rp),hit=int(valid.sum()),no_hit=int((~valid).sum())));print(code,stats[-1],flush=True)
 del rays,hit,depth,normal,valid,shade,rgb;gc.collect()
del scene;gc.collect();assert sha(M)==A.expected_sha256.lower(),'Mesh changed during read'
report=dict(mesh=str(M.resolve()),mesh_sha256=sha(M),camera_manifest_sha256=camera_sha,vertices=vertices,faces=faces,files=files,stats=stats,elapsed_seconds=time.monotonic()-start,peak_rss_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,virtual_memory_limit_bytes=limit,open3d_version=o3d.__version__,numpy_version=np.__version__,threads=2,axes='native OBJ -> SfM diag(+1,-1,-1)' if A.mesh_frame=='av-obj' else 'SfM identity',shading='45+190*abs(dot(primitive_normal,cameraForward)); fixed two-sided grayscale',script_sha256=sha(__file__))
report.update(memory_limit_bytes=limit,threads=2,elapsed_seconds=time.monotonic()-start,peak_rss_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,open3d_version=o3d.__version__,python_version=sys.version)
(O/'run.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8');print('CACHE_COMPLETE',json.dumps(report),flush=True)
