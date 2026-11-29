"""One conservative native Open3D SOR; preserve exact source point indices."""
import os
os.environ['OMP_NUM_THREADS']='2';os.environ['OPENBLAS_NUM_THREADS']='2'
import argparse,hashlib,json,time
from pathlib import Path
import numpy as np
import open3d as o3d
p=argparse.ArgumentParser();p.add_argument('--source',required=True);p.add_argument('--out',required=True);a=p.parse_args()
src=Path(a.source);out=Path(a.out);assert not out.exists();out.mkdir(parents=True)
def sha(p):
 with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
assert sha(src)=='031b5ad476468b8dbc3fa48d2ff369eff178556f9b0fa803b9db14322c896902'
start=time.time();cloud=o3d.io.read_point_cloud(str(src));n=len(cloud.points);assert n==2115097
kept,ids=cloud.remove_statistical_outlier(nb_neighbors=20,std_ratio=3.0,print_progress=True)
ids=np.asarray(ids,dtype=np.int64);mask=np.ones(n,dtype=bool);mask[ids]=False;removed_ids=np.flatnonzero(mask);removed=cloud.select_by_index(removed_ids.tolist())
assert np.array_equal(np.asarray(kept.points),np.asarray(cloud.points)[ids])
assert np.array_equal(np.asarray(removed.points),np.asarray(cloud.points)[removed_ids])
for name,obj in [('kept',kept),('removed',removed)]:assert o3d.io.write_point_cloud(str(out/(name+'.ply')),obj,write_ascii=False,compressed=False)
for name,obj in [('kept',kept),('removed',removed)]:
 reread=o3d.io.read_point_cloud(str(out/(name+'.ply')))
 assert np.array_equal(np.asarray(reread.points),np.asarray(obj.points)),('Readback changed coordinates',name)
 del reread
assert np.array_equal(np.sort(np.concatenate([ids,removed_ids])),np.arange(n)), 'Partition mismatch'
assert sha(src)=='031b5ad476468b8dbc3fa48d2ff369eff178556f9b0fa803b9db14322c896902', 'Source changed'
np.save(out/'kept-source-indices.npy',ids);np.save(out/'removed-source-indices.npy',removed_ids)
report=dict(status='ACTUAL_SOR',source=str(src),source_sha256=sha(src),open3d=o3d.__version__,operation='remove_statistical_outlier',parameters=dict(nb_neighbors=20,std_ratio=3.0),input_points=n,kept_points=len(ids),removed_points=len(removed_ids),elapsed_seconds=time.time()-start,source_order_and_coordinates_verified=True,binary_ply_readback_exact=True,partition_complete_disjoint=True,source_unchanged_sha256_verified=True,files={p.name:sha(p) for p in out.iterdir()},limits='Cleaning removes points only; no missing surface reconstruction; metric units unknown; review thin chair parts, doorway/window openings and source photos before accepting.')
(out/'manifest.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
