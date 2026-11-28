"""Read immutable native PLY with Open3D; serialize only ordered XYZ, no geometry edits."""
import os,sys,argparse,resource,json,hashlib,time
from pathlib import Path
P=argparse.ArgumentParser();P.add_argument('--native',required=True);P.add_argument('--expected-sha256',required=True);P.add_argument('--out',required=True);P.add_argument('--memory-gib',type=int,required=True)
A=P.parse_args();assert sys.platform=='linux','Export on the authorized compute host'
assert 1<=A.memory_gib<=20;limit=A.memory_gib*1024**3;resource.setrlimit(resource.RLIMIT_AS,(limit,limit));os.environ['OMP_NUM_THREADS']='2';os.environ['OPENBLAS_NUM_THREADS']='2'
import numpy as np,open3d as o3d
def sha(p):
 h=hashlib.sha256()
 with Path(p).open('rb') as f:
  for b in iter(lambda:f.read(4*1024*1024),b''):h.update(b)
 return h.hexdigest()
start=time.monotonic();native=Path(A.native);out=Path(A.out);assert not out.exists(),'Refusing overwrite';assert sha(native)==A.expected_sha256.lower(),'Wrong immutable native PLY'
with native.open('rb') as stream:
 header=[]
 while True:
  line=stream.readline(65536).decode('ascii').strip();header.append(line)
  if line=='end_header':break
  assert len(header)<1024 and line,'Invalid or oversized native PLY header'
 assert header[0]=='ply';declared_vertices=int(next(x.split()[-1] for x in header if x.startswith('element vertex ')))
cloud=o3d.io.read_point_cloud(str(native),remove_nan_points=False,remove_infinite_points=False);xyz=np.asarray(cloud.points)
assert xyz.shape==(declared_vertices,3) and len(xyz)>0 and np.isfinite(xyz).all(),'Native declared count mismatch or invalid coordinates; filtering is forbidden'
out.mkdir(parents=True);target=out/'dense-ordered.xyz';np.savetxt(target,xyz,fmt='%.17g')
check=np.loadtxt(target,dtype=np.float64);assert check.shape==xyz.shape and np.array_equal(check,xyz),'Count/order/coordinate roundtrip mismatch'
assert sha(native)==A.expected_sha256.lower(),'Native file changed during export'
report=dict(status='NATIVE_OPEN3D_XYZ_IDENTITY_PASS',native=str(native),native_sha256=sha(native),native_bytes=native.stat().st_size,xyz=str(target),xyz_sha256=sha(target),xyz_bytes=target.stat().st_size,points=len(xyz),xyz_dtype=str(xyz.dtype),ascii_format='%.17g',count_equal=True,order_preserved=True,coordinate_array_equal=True,maximum_absolute_coordinate_difference=float(np.max(abs(check-xyz))),method='Open3D read_point_cloud without NaN/Inf removal; np.asarray points in reader order -> %.17g XYZ; np.loadtxt -> exact array_equal. No normalization, alignment, filtering, normals, invented visibility, or pointViews conversion.',open3d_version=o3d.__version__,numpy_version=np.__version__,script_sha256=sha(__file__),memory_limit_bytes=limit,threads=2,peak_rss_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,elapsed_seconds=time.monotonic()-start)
report['native_declared_vertex_count']=declared_vertices
report['order']='Open3D reader order'
(out/'xyz-identity.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8');print(json.dumps(report),flush=True)
