"""One native PyCOLMAP sparse reconstruction from original JPEGs only.
--rehearsal inspects headers/hashes and constructs API options, never executes SfM.
"""
import os
os.environ['OMP_NUM_THREADS']='8';os.environ['OPENBLAS_NUM_THREADS']='8'
import argparse,hashlib,json,time,sqlite3
from pathlib import Path
import numpy as np
import pycolmap as pc
from PIL import Image
P=argparse.ArgumentParser();P.add_argument('--images',required=True);P.add_argument('--out',required=True);P.add_argument('--manifest');P.add_argument('--rehearsal',action='store_true');a=P.parse_args()
assert pc.__version__=='4.2.1',pc.__version__
O=Path(a.out);assert not O.exists(),'Refusing existing/partial reconstruction';O.mkdir(parents=True)
def sha(p):
 with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def serial(x):
 if isinstance(x,dict):return {str(k):serial(v) for k,v in x.items()}
 if isinstance(x,(list,tuple,set)):return [serial(v) for v in x]
 if isinstance(x,(str,int,float,bool)) or x is None:return x
 return str(x)
images=sorted(Path(a.images).glob('*.jpg'));assert len(images)==77 and len(list(Path(a.images).iterdir()))==77
records=[]
for image in images:
 with Image.open(image) as im:
  ex=im.getexif();tags=dict(ex);tags.update(ex.get_ifd(34665));metadata={str(k):str(tags.get(k,'')) for k in (271,272,274,37386,41989,42036)}
  records.append(dict(name=image.name,bytes=image.stat().st_size,sha256=sha(image),size=list(im.size),exif=metadata))
groups={k:sorted({json.dumps(r[k],sort_keys=True) for r in records}) for k in ('size','exif')}
assert len(groups['size'])==1,'SINGLE camera needs same image dimensions'
# Make/model/orientation/focal/lens must be consistent; timestamps are irrelevant.
assert len(groups['exif'])==1,'SINGLE camera EXIF mismatch requires root decision'
if a.manifest:
 expected=json.loads(Path(a.manifest).read_text())['images'];assert records==expected,'Original JPEG identity changed'
reader=pc.ImageReaderOptions();reader.camera_model='SIMPLE_RADIAL';reader.camera_params='';reader.existing_camera_id=-1
extract=pc.FeatureExtractionOptions();extract.max_image_size=2400;extract.num_threads=8;extract.use_gpu=True;extract.gpu_index='0';extract.sift.max_num_features=8192
match=pc.FeatureMatchingOptions();match.num_threads=8;match.use_gpu=True;match.gpu_index='0'
pair=pc.ExhaustivePairingOptions()
verify=pc.TwoViewGeometryOptions();verify.ransac.random_seed=42;verify.ransac.num_threads=1
mapping=pc.IncrementalPipelineOptions();mapping.num_threads=8;mapping.random_seed=42;mapping.max_runtime_seconds=1000;mapping.mapper.num_threads=8;mapping.mapper.random_seed=42;mapping.triangulation.random_seed=42
if a.rehearsal and not pc.has_cuda:
 # Windows wheel cannot validate GPU availability. Check identical option shape
 # with CPU flags only; requested exact CUDA options remain unchanged below.
 check_extract=pc.FeatureExtractionOptions(extract.todict());check_extract.use_gpu=False
 check_match=pc.FeatureMatchingOptions(match.todict());check_match.use_gpu=False
else:check_extract,check_match=extract,match
assert reader.check() and check_extract.check() and check_match.check() and pair.check() and mapping.check(),'Invalid native options'
options=dict(camera_mode='SINGLE',device='cuda',reader=reader.todict(),extraction=extract.todict(),matching=match.todict(),pairing=pair.todict(),verification=verify.todict(),mapping=mapping.todict(),input_path='')
manifest=dict(status='API_HEADER_REHEARSAL' if a.rehearsal else 'STARTED_NOT_COMPLETE',pycolmap=pc.__version__,has_cuda=pc.has_cuda,images=records,input_bytes=sum(x['bytes'] for x in records),exif_consistency=groups,options=serial(options),resource_contract=dict(threads=8,total_timeout_seconds=1200,mapping_native_timeout_seconds=1000,address_space_GiB=20),independence='Only original77JPEG and native EXIF/default initial focal; empty new database, no imported poses/calibration/points, input_path empty; no AV input accessed')
(O/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
if a.rehearsal:
 print(json.dumps(dict(status=manifest['status'],images=len(records),bytes=manifest['input_bytes'],exif_consistency=groups,full_native_executed=False),indent=2));raise SystemExit(0)
assert pc.has_cuda,'Operator must use native pip pycolmap-cuda12==4.2.1; no silent CPU fallback'
assert a.manifest,'Actual run requires the rehearsed original JPEG manifest'
pc.set_random_seed(42);start=time.time();db=O/'database.db';sparse=O/'sparse';sparse.mkdir()
pc.extract_features(db,Path(a.images),camera_mode=pc.CameraMode.SINGLE,reader_options=reader,extraction_options=extract,device=pc.Device.cuda)
pc.match_exhaustive(db,matching_options=match,pairing_options=pair,verification_options=verify,device=pc.Device.cuda)
maps=pc.incremental_mapping(db,Path(a.images),sparse,options=mapping,input_path='')
summary=[]
for model_id,rec in maps.items():
 rec.update_point_3d_errors();dest=sparse/str(model_id);rec.write(dest);rec.write_text(dest);rec.export_PLY(dest/'sparse.ply')
 registered=[dict(image_id=int(i),name=rec.images[i].name,center=np.asarray(rec.images[i].projection_center()).tolist(),rotation_world_to_camera=np.asarray(rec.images[i].cam_from_world().rotation.matrix()).tolist(),observations=int(rec.images[i].num_points3D)) for i in rec.reg_image_ids()]
 errors=[p.error for p in rec.points3D.values() if p.has_error()]
 tracks=[p.track.length() for p in rec.points3D.values()]
 row=dict(model_id=int(model_id),registered=len(registered),missing_names=sorted(set(r['name'] for r in records)-set(r['name'] for r in registered)),num_points=int(rec.num_points3D()),num_observations=int(rec.compute_num_observations()),mean_track_length=rec.compute_mean_track_length(),mean_reprojection_error=rec.compute_mean_reprojection_error(),error_quantiles=np.quantile(errors,[0,.5,.9,.95,1]).tolist() if errors else [],track_length_quantiles=np.quantile(tracks,[0,.5,.9,.95,1]).tolist() if tracks else [],cameras={int(k):dict(model=v.model_name,params=v.params.tolist(),width=v.width,height=v.height,prior_focal=v.has_prior_focal_length) for k,v in rec.cameras.items()},registered_images=registered)
 summary.append(row)
con=sqlite3.connect(str(db));database=dict(images=con.execute('SELECT count(*) FROM images').fetchone()[0],cameras=con.execute('SELECT count(*) FROM cameras').fetchone()[0],verified_pairs=con.execute('SELECT count(*) FROM two_view_geometries WHERE rows>0').fetchone()[0],verified_inlier_matches=con.execute('SELECT sum(rows) FROM two_view_geometries').fetchone()[0]);con.close()
report=dict(status='ACTUAL_NATIVE_SPARSE',models=summary,database=database,elapsed_seconds=time.time()-start,largest_model_registered=max((r['registered'] for r in summary),default=0),limitations='Independent reconstruction is not scene truth. Root coverage/observation gate precedes any new dense reconstruction. Pose comparison permits only one global Sim3 fitted on common named cameras; no ICP or per-camera adjustment.')
(O/'result.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
