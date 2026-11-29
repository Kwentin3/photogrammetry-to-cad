"""Offline fixed-camera paired comparison. No reconstruction or normalization.
Adapted from geometry/inspect_pair.py and views/compare_views.py.
Default mesh input is an existing, SHA-matched saved raycast. New raycasts
require explicit --allow-raycast and an executor/resource budget supplied outside.
"""
import os
os.environ['OMP_NUM_THREADS']='2';os.environ['OPENBLAS_NUM_THREADS']='2'
from pathlib import Path
import argparse,json,hashlib,gc
import numpy as np
from PIL import Image,ImageDraw
P=argparse.ArgumentParser()
P.add_argument('--baseline',default='D:/Share/Room-native-improvement-20261128/fusion/results/1M')
P.add_argument('--candidate',default='D:/Share/Room-native-improvement-20261128/fusion/results/5M')
P.add_argument('--baseline-label',default='1M');P.add_argument('--candidate-label',default='5M')
P.add_argument('--views-source',default='D:/Share/Room-meshing-50M/views')
P.add_argument('--baseline-mesh-cache');P.add_argument('--candidate-mesh-cache')
P.add_argument('--out',required=True);P.add_argument('--camera',action='append')
P.add_argument('--null-rehearsal',action='store_true');P.add_argument('--allow-raycast',action='store_true')
A=P.parse_args();V=Path(A.views_source);O=Path(A.out)
labels={'1M':A.baseline_label,'5M':A.candidate_label}
assert not O.exists(),'Refusing overwrite of previous/partial result'
def sha(p):
 h=hashlib.sha256()
 with Path(p).open('rb') as f:
  for b in iter(lambda:f.read(4*1024*1024),b''):h.update(b)
 return h.hexdigest()
camera_sha=sha(V/'cameras.json')
assert camera_sha=='8b9bdfd291368b23f44e052a3a0910697cd1ee08564658cafd2d506f54b32a14'
manifest=json.loads((V/'cameras.json').read_text());cams=[c for c in manifest['cameras'] if not A.camera or Path(c['camera']).stem[-6:] in A.camera]
assert cams and (not A.camera or len(cams)==len(A.camera))
regions=[('window','093748',(155,200,470,410)),('sofa','093748',(35,420,540,650)),('kitchen','093830',(160,350,610,640)),('doorway','093851',(420,210,850,640)),('floor','093907',(300,600,830,760)),('ceiling','093808',(80,20,590,190))]
cuts=[('window-horizontal','093748',(155,290,470,310),'x'),('sofa-horizontal','093748',(35,520,540,540),'x'),('floor-vertical','093907',(510,530,530,760),'y'),('ceiling-vertical','093808',(300,20,320,190),'y')]
W,H=1040,780
identities={}
for tag,root,cache in [('1M',A.baseline,A.baseline_mesh_cache),('5M',A.candidate,A.candidate_mesh_cache)]:
 root=Path(root);raw=root/'raw-fused-native.ply';mesh=root/'mesh.obj'
 assert raw.is_file() and mesh.is_file(),('Missing actual output',root)
 identities[tag]=dict(raw=str(raw.resolve()),raw_sha256=sha(raw),mesh=str(mesh.resolve()),mesh_sha256=sha(mesh))
 if cache:
  run=json.loads((Path(cache)/'run.json').read_text());assert run['mesh_sha256']==identities[tag]['mesh_sha256'] and run['camera_manifest_sha256']==camera_sha,('Wrong cached mesh/cameras',tag)
 elif not A.allow_raycast:raise SystemExit('No matching mesh cache for '+tag+'. Render sequentially on authorized native compute host with --allow-raycast; do not bypass local 2GiB budget.')
if A.null_rehearsal:
 assert len(cams)==1,'Rehearsal is one camera only'
 assert identities['1M']['raw_sha256']==identities['5M']['raw_sha256'] and identities['1M']['mesh_sha256']==identities['5M']['mesh_sha256'],'Not same actual input'
O.mkdir(parents=True)
def quant(x):
 x=np.asarray(x);return np.quantile(x,[0,.05,.5,.95,1]).tolist() if len(x) else []
def load_points(path):
 # Exact expected native AliceVision PLY contract, no generic format converter.
 with Path(path).open('rb') as f:
  header=[]
  while True:
   line=f.readline().decode('ascii').strip();header.append(line)
   if line=='end_header':break
   assert len(header)<100,'Invalid PLY header'
  assert header[0]=='ply' and header[1].startswith('format ascii 1.0')
  assert header[3:6]==['property float x','property float y','property float z']
  n=int(next(x.split()[-1] for x in header if x.startswith('element vertex ')))
  points=np.loadtxt(f,usecols=(0,1,2),dtype=np.float64)
 assert points.shape==(n,3) and np.isfinite(points).all();return points
def mesh_views(tag,root,cache):
 dest=O/tag;dest.mkdir();records=[]
 if not cache:
  import open3d as o3d
  m=o3d.io.read_triangle_mesh(str(Path(root)/'mesh.obj'),enable_post_processing=False)
  assert len(m.triangles)>0;np.asarray(m.vertices)[:]*=[1,-1,-1]
  scene=o3d.t.geometry.RaycastingScene(nthreads=2);scene.add_triangles(o3d.t.geometry.TriangleMesh.from_legacy(m));del m;gc.collect()
 for c in cams:
  code=Path(c['camera']).stem[-6:];rayfile=V/'rays'/(code+'.npz');assert sha(rayfile)==c['ray_sha256']
  if cache:
   saved=Path(cache)/(code+'.npz');z=np.load(saved);depth=z['depth'];valid=z['valid'];im=Image.open(Path(cache)/(code+'.png')).convert('RGB')
   cache_manifest=json.loads((Path(cache)/'run.json').read_text())
   if 'files' in cache_manifest:
    expected_files={f['path']:f['sha256'] for f in cache_manifest['files']}
    for ext in ('.npz','.png'):assert sha(Path(cache)/(code+ext))==expected_files[code+ext],('Cache transfer SHA mismatch',tag,code,ext)
    cached_ray=next(x['ray_sha256'] for x in cache_manifest['stats'] if code in x['camera']);assert cached_ray==c['ray_sha256'],('Cached ray identity mismatch',tag,code)
   records.append(dict(camera=code,source=str(saved),sha256=sha(saved),image_sha256=sha(Path(cache)/(code+'.png')),cache_run_sha256=sha(Path(cache)/'run.json'),ray_sha256=c['ray_sha256']))
  else:
   rays=np.load(rayfile)['rays'];hit=scene.cast_rays(o3d.core.Tensor(rays),nthreads=2);depth=hit['t_hit'].numpy();valid=np.isfinite(depth)&(depth>0);normal=hit['primitive_normals'].numpy()
   shade=(45+190*abs(normal@np.array(c['camera_to_world'])[2])).clip(0,255).astype('uint8');rgb=np.full((H,W,3),[238,241,244],np.uint8);rgb[valid]=shade[valid,None];im=Image.fromarray(rgb)
   records.append(dict(camera=code,source='new authorized raycast',ray_sha256=sha(rayfile)))
   del hit,normal,rays;gc.collect()
  assert depth.shape==(H,W) and valid.shape==(H,W)
  np.savez_compressed(dest/(code+'-mesh.npz'),depth=depth,valid=valid);im.save(dest/(code+'-mesh.png'))
 if not cache:del scene;gc.collect()
 return records
def raw_views(tag,root):
 points=load_points(Path(root)/'raw-fused-native.ply');stats=[];dest=O/tag
 for c in cams:
  code=Path(c['camera']).stem[-6:];R=np.array(c['camera_to_world']);C=np.array(c['center']);k=np.array(c['radialk3']);f=c['focal'];pp=np.array(c['pp'])
  turns=[x.real for x in np.roots([7*k[2],5*k[1],3*k[0],1]) if abs(x.imag)<1e-8 and x.real>0];limit=min(turns) if turns else np.inf
  buf=np.full(W*H,np.inf);sample_chunks={name:[] for name,cam,rect,axis in cuts if cam==code};allcounts={name:0 for name,cam,rect in regions if cam==code}
  for begin in range(0,len(points),200000):
   q=(points[begin:begin+200000]-C)@R.T;z=q[:,2];u=np.divide(q[:,:2],z[:,None],out=np.zeros((len(q),2)),where=z[:,None]!=0);r2=(u*u).sum(1)
   fac=1+k[0]*r2+k[1]*r2*r2+k[2]*r2*r2*r2;der=1+3*k[0]*r2+5*k[1]*r2*r2+7*k[2]*r2*r2*r2
   xy=((u*fac[:,None]*f+pp)+.5)/4-.5;valid=(z>0)&(r2<limit)&(fac>0)&(der>0)&(xy[:,0]>=0)&(xy[:,0]<W)&(xy[:,1]>=0)&(xy[:,1]<H)
   ids=np.flatnonzero(valid);pixel=np.floor(xy[ids]+.5).astype(int);inside=(pixel[:,0]<W)&(pixel[:,1]<H);ids=ids[inside];pixel=pixel[inside]
   np.minimum.at(buf,pixel[:,1]*W+pixel[:,0],np.linalg.norm(q[ids],axis=1))
   for name,cam,rect in regions:
    if cam==code:
     x0,y0,x1,y1=rect;allcounts[name]+=int((valid&(xy[:,0]>=x0)&(xy[:,0]<x1)&(xy[:,1]>=y0)&(xy[:,1]<y1)).sum())
   for name,cam,rect,axis in cuts:
    if cam==code:
     x0,y0,x1,y1=rect;select=valid&(xy[:,0]>=x0)&(xy[:,0]<x1)&(xy[:,1]>=y0)&(xy[:,1]<y1);sample_chunks[name].append(q[select])
  depth=buf.reshape(H,W);valid=np.isfinite(depth);rgb=np.full((H,W,3),[238,241,244],np.uint8);rgb[valid]=[30,40,55]
  np.savez_compressed(dest/(code+'-raw.npz'),depth=depth,valid=valid);Image.fromarray(rgb).save(dest/(code+'-raw.png'))
  for name,arrays in sample_chunks.items():np.save(dest/(name+'-raw.npy'),np.concatenate(arrays))
  for name,cam,rect in regions:
   if cam==code:
    x0,y0,x1,y1=rect;occ=valid[y0:y1,x0:x1];stats.append(dict(region=name,camera=code,rect=rect,raw_all_projecting_points=allcounts[name],occupied_pixels=int(occ.sum()),pixels=int(occ.size),point_pixel_occupancy=float(occ.mean())))
  print(tag,code,'raw points',len(points),'occupied',int(valid.sum()),flush=True)
 del points;gc.collect();return stats
report=dict(status='ACTUAL_COMPARISON' if not A.null_rehearsal else 'SAME_INPUT_REHEARSAL',labels=labels,identities=identities,camera_manifest_sha256=camera_sha,cameras=[c['camera'] for c in cams],regions={},mesh_sources={},paired=[],sections=[],method='Same fixed radialk3 source cameras and 1040x780 rays; raw SfM axes identity; native OBJ diag(1,-1,-1). Fixed grayscale, no alignment, normalization, interpolation, splat, smoothing, mesh-occlusion filtering of raw, or mesh-based raw clipping.')
for tag,root,cache in [('1M',A.baseline,A.baseline_mesh_cache),('5M',A.candidate,A.candidate_mesh_cache)]:
 report['mesh_sources'][tag]=mesh_views(tag,root,cache);report['regions'][tag]=raw_views(tag,root)
for c in cams:
 code=Path(c['camera']).stem[-6:];sheet=Image.new('RGB',(W*5,H+36),'white');d=ImageDraw.Draw(sheet)
 panels=[('Source '+code,Image.open(V/'photos'/(code+'.png')))]
 panels += [(labels[tag]+' '+kind,Image.open(O/tag/(code+'-'+kind+'.png'))) for kind in ('raw','mesh') for tag in ('1M','5M')]
 for col,(label,im) in enumerate(panels):d.text((col*W+8,10),label,fill='black');sheet.paste(im,(col*W,36))
 sheet.save(O/(code+'-photo-raw1M-raw5M-mesh1M-mesh5M.png'))
 for kind in ('raw','mesh'):
  b=np.load(O/'1M'/(code+'-'+kind+'.npz'));a=np.load(O/'5M'/(code+'-'+kind+'.npz'));common=b['valid']&a['valid'];gain=~b['valid']&a['valid'];loss=b['valid']&~a['valid'];diff=a['depth'][common]-b['depth'][common]
  rgb=np.full((H,W,3),[238,241,244],np.uint8);rgb[common]=[170,170,170];rgb[gain]=[0,180,200];rgb[loss]=[220,30,100]
  # Fixed absolute scene-unit scale, shared across cameras and variants; no percentile normalization.
  val=np.clip(diff/.25,-1,1);colors=np.full((len(diff),3),255.);colors[:,1]*=1-abs(val);colors[val>0,2]*=1-val[val>0];colors[val<0,0]*=1+val[val<0];rgb[common]=colors.astype('uint8')
  Image.fromarray(rgb).save(O/(code+'-'+kind+'-delta.png'))
  row=dict(camera=code,kind=kind,common=int(common.sum()),gain=int(gain.sum()),loss=int(loss.sum()),common_radial_shift_quantiles=quant(diff),common_radial_abs_shift_quantiles=quant(abs(diff)),nonzero_common=int((diff!=0).sum()),fixed_delta_color_saturation_scene_units=.25)
  report['paired'].append(row)
  if A.null_rehearsal:assert row['gain']==row['loss']==row['nonzero_common']==0,('Null mismatch',row)
 # Sections use full raw wedges, not the cloud's sampled front map.
 R=np.array(c['camera_to_world']);C=np.array(c['center']);rays=np.load(V/'rays'/(code+'.npz'))['rays'];yy,xx=np.mgrid[:H,:W]
 for name,cam,rect,axis in cuts:
  if cam!=code:continue
  x0,y0,x1,y1=rect;vals={};ai=0 if axis=='x' else 1
  for tag in ('1M','5M'):
   vals[tag+' raw']=np.load(O/tag/(name+'-raw.npy'));z=np.load(O/tag/(code+'-mesh.npz'));select=z['valid']&(xx>=x0)&(xx<x1)&(yy>=y0)&(yy<y1)
   vals[tag+' mesh']=(rays[select,:3]+rays[select,3:]*z['depth'][select,None]-C)@R.T
  joined=np.concatenate([v[:,[ai,2]] for v in vals.values()]);lo=joined.min(0);hi=joined.max(0);span=np.maximum(hi-lo,1e-9)
  # Full joint bounds: no point or changed layer is hidden by percentile clipping.
  panel=Image.new('RGB',(2600,860),'white');d=ImageDraw.Draw(panel)
  for col,kind in enumerate(('raw','mesh')):
   d.text((col*1300+8,8),name+' '+kind+' | blue '+labels['1M']+' red '+labels['5M']+' | camera '+axis+'/Z; FULL shared bounds',fill='black')
   for tag,color in [('1M',(20,70,210)),('5M',(220,80,60))]:
    v=vals[tag+' '+kind];xy=(v[:,[ai,2]]-lo)/span*[1180,680]+[col*1300+60,80]
    # Coincident samples get purple; use occupancy layers so second draw cannot hide first.
    mask=np.zeros((820,1300),bool);pix=np.rint(xy-[col*1300,0]).astype(int);mask[pix[:,1],pix[:,0]]=True
    if tag=='1M':first=mask
    else:
     arr=np.asarray(panel.crop((col*1300,0,(col+1)*1300,820))).copy();arr[first]=[20,70,210];arr[mask]=[220,80,60];arr[first&mask]=[130,40,150];panel.paste(Image.fromarray(arr),(col*1300,0))
   d=ImageDraw.Draw(panel);d.rectangle((col*1300+60,80,col*1300+1240,760),outline='black')
   for t in np.linspace(0,1,6):d.text((col*1300+60+1180*t,765),f'{lo[0]+t*span[0]:.4f}',fill='black');d.text((col*1300+5,80+680*t),f'{lo[1]+t*span[1]:.4f}',fill='black')
   d.text((col*1300+8,800),'Purple=overlap raster; ALL raw vs first mesh are unequal samples; wedge widens with depth.',fill='black')
  panel.save(O/(name+'-sections.png'));photo=Image.open(V/'photos'/(code+'.png')).convert('RGB');ImageDraw.Draw(photo).rectangle(rect,outline='red',width=3);photo.save(O/(name+'-source.png'))
  data={key.replace(' ','_'):value for key,value in vals.items()};np.savez_compressed(O/(name+'-sections.npz'),**data,roi=np.array(rect),full_plot_bounds=np.array([lo,hi]))
  report['sections'].append(dict(name=name,camera=code,rect=rect,axis=axis,full_plot_bounds=[lo.tolist(),hi.tolist()],sample_counts={k:len(v) for k,v in vals.items()}))
  if A.null_rehearsal:assert np.array_equal(vals['1M raw'],vals['5M raw']) and np.array_equal(vals['1M mesh'],vals['5M mesh'])
report['limitations']=['Point pixel occupancy is not a quality score or physical area.','Point z-buffer common pixel may compare different 3D samples, not a tracked surface.','Sections are angular camera wedges that widen with depth, not constant-thickness Cartesian cuts.','Raw includes ALL projecting points, including real occluded background; mesh includes first intersections only. Counts and densities are unequal.','Units and metric accuracy are unknown. More points or closed mesh do not prove improvement.','Only actual supplied files are compared; source filtered-depth identity and fusion settings must be accepted separately by the owner.']
if A.null_rehearsal:report['null_comparison']='PASS: zero changed occupied pixels, zero common depth changes, exactly equal raw/mesh wedge samples'
report['analysis_script_sha256']=sha(__file__)
(O/'comparison.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8');print(report['status'],report.get('null_comparison','metrics saved; qualitative inspection still required'),flush=True)
