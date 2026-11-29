"""Compare two exact pre-rendered mesh caches. No mesh/cloud load or raycaster."""
import os
os.environ['OMP_NUM_THREADS']='2';os.environ['OPENBLAS_NUM_THREADS']='2'
import argparse,json,hashlib,time,sys
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw
P=argparse.ArgumentParser()
for flag in ('baseline-cache','candidate-cache','baseline-mesh-sha256','candidate-mesh-sha256','views-source','out','execution-owner'):P.add_argument('--'+flag,required=True)
P.add_argument('--source-images',required=True,help='Original JPEGs named in cameras.json; its photo_sha256 hashes originals, not resized PNGs')
P.add_argument('--legacy-baseline-cache',help='Optional old AV OBJ cache for numeric conversion parity only')
P.add_argument('--null-rehearsal',action='store_true')
P.add_argument('--baseline-frame',choices=['sfm','av-obj'],default='sfm')
P.add_argument('--candidate-frame',choices=['sfm','av-obj'],default='sfm')
P.add_argument('--baseline-label',default='Baseline');P.add_argument('--candidate-label',default='Refined')
A=P.parse_args();start=time.monotonic();O=Path(A.out);assert not O.exists();V=Path(A.views_source)
frames={'sfm':'SfM identity','av-obj':'native OBJ -> SfM diag(+1,-1,-1)'}
labels={'baseline':A.baseline_label,'candidate':A.candidate_label}
def sha(p):
 with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def quant(v):return np.quantile(v,[0,.05,.5,.95,1]).tolist() if len(v) else []
camera_sha=sha(V/'cameras.json');assert camera_sha=='8b9bdfd291368b23f44e052a3a0910697cd1ee08564658cafd2d506f54b32a14'
cams=json.loads((V/'cameras.json').read_text())['cameras'];assert len(cams)==6
W,H=1040,780
cuts=[('window-horizontal','093748',(155,290,470,310),'x'),('sofa-horizontal','093748',(35,520,540,540),'x'),('floor-vertical','093907',(510,530,530,760),'y'),('ceiling-vertical','093808',(300,20,320,190),'y')]
regions=[('window','093748',(155,200,470,410)),('sofa','093748',(35,420,540,650)),('kitchen','093830',(160,350,610,640)),('doorway','093851',(420,210,850,640)),('floor','093907',(300,600,830,760)),('ceiling','093808',(80,20,590,190))]
def validate(root,expected,axes):
 root=Path(root);r=json.loads((root/'run.json').read_text());assert r['mesh_sha256']==expected.lower() and r['camera_manifest_sha256']==camera_sha
 assert r['axes']==axes,('Wrong mesh frame',r['axes']);files={f['path']:f for f in r['files']};assert len(files)==12
 for c in cams:
  code=Path(c['camera']).stem[-6:];assert sha(V/'rays'/(code+'.npz'))==c['ray_sha256'];assert next(s['ray_sha256'] for s in r['stats'] if s['camera']==code)==c['ray_sha256']
  for ext in ('.npz','.png'):assert sha(root/(code+ext))==files[code+ext]['sha256'],('Cache SHA mismatch',root,code,ext)
 return dict(path=str(root),run_sha256=sha(root/'run.json'),manifest=r)
identities={tag:validate(root,meshsha,frames[frame]) for tag,root,meshsha,frame in [('baseline',A.baseline_cache,A.baseline_mesh_sha256,A.baseline_frame),('candidate',A.candidate_cache,A.candidate_mesh_sha256,A.candidate_frame)]}
legacy=None
if A.legacy_baseline_cache:
 legacyroot=Path(A.legacy_baseline_cache);lr=json.loads((legacyroot/'run.json').read_text());assert lr['mesh_sha256']=='7c0a875b8413ba848bd7abadd41b5a4dc5c3a98b51717f536c33a1bc9dbbb1af'
 legacy=validate(legacyroot,lr['mesh_sha256'],'native OBJ -> SfM diag(+1,-1,-1)')
O.mkdir(parents=True);report=dict(status='SAME_CACHE_REHEARSAL' if A.null_rehearsal else 'ACTUAL_CACHED_SURFACE_COMPARISON',camera_manifest_sha256=camera_sha,identities=identities,labels=labels,legacy_baseline=legacy,parity=[],paired=[],regions=[],sections=[],method='Same six source cameras/rays; explicit input transforms in cache metadata; first mesh hit radial distance in the shared SfM ray frame; original fixed grayscale PNGs. No raycast, mesh mutation, alignment, smoothing or new visibility inference.',limitations=['Cache hit coverage is not recovered real surface or physical area.','Vertex displacement cannot be measured from first-hit caches; equal vertex/face counts do not prove unchanged geometry.','Vertex movement requires native mesh/log evidence, separate from coverage/depth changes reported here.','Photo support is manual and is not established by rendering a mesh into a camera.','Sections contain first hits in angular source-image bands; they are not constant-thickness Cartesian sections.','Source units are unscaled; no metric accuracy or ground truth implied.'])
if A.null_rehearsal:assert A.baseline_mesh_sha256==A.candidate_mesh_sha256
for c in cams:
 code=Path(c['camera']).stem[-6:];data={}
 for tag,root in [('baseline',A.baseline_cache),('candidate',A.candidate_cache)]:
  z=np.load(Path(root)/(code+'.npz'));d=z['depth'];v=z['valid'];assert d.shape==v.shape==(H,W) and v.dtype==bool and np.array_equal(v,np.isfinite(d)&(d>0));data[tag]=(d,v)
 b,bv=data['baseline'];d,dv=data['candidate'];common=bv&dv;gain=~bv&dv;loss=bv&~dv;delta=d[common]-b[common]
 row=dict(camera=code,baseline_hits=int(bv.sum()),candidate_hits=int(dv.sum()),common=int(common.sum()),gain=int(gain.sum()),loss=int(loss.sum()),changed_common_hits=int((delta!=0).sum()),radial_shift_quantiles=quant(delta),radial_absolute_shift_quantiles=quant(abs(delta)));report['paired'].append(row)
 if A.null_rehearsal:assert row['gain']==row['loss']==row['changed_common_hits']==0
 photo=Image.open(V/'photos'/(code+'.png')).convert('RGB');assert photo.size==(W,H)
 original=Path(A.source_images)/c['camera'];assert sha(original)==c['photo_sha256'],'Wrong original JPEG'
 with Image.open(original) as source:
  assert list(source.size)==c['original_size'],'Wrong original dimensions'
  expected_preview=np.asarray(source.convert('RGB').resize((W,H),Image.Resampling.LANCZOS))
 assert np.array_equal(np.asarray(photo),expected_preview),'Preview differs from original RGB/LANCZOS producer'
 panels=[('Photo '+code,photo),(labels['baseline'],Image.open(Path(A.baseline_cache)/(code+'.png')).convert('RGB')),(labels['candidate'],Image.open(Path(A.candidate_cache)/(code+'.png')).convert('RGB'))]
 sheet=Image.new('RGB',(W*3,H+35),'white');draw=ImageDraw.Draw(sheet)
 for col,(label,im) in enumerate(panels):assert im.size==(W,H);draw.text((W*col+8,8),label,fill='black');sheet.paste(im,(W*col,35))
 sheet.save(O/(code+'-photo-baseline-refined.png'))
 rgb=np.full((H,W,3),[238,241,244],np.uint8);rgb[common]=[170,170,170];rgb[gain]=[0,180,200];rgb[loss]=[220,30,100];val=np.clip(delta/.25,-1,1);colors=np.full((len(delta),3),255.);colors[:,1]*=1-abs(val);colors[val>0,2]*=1-val[val>0];colors[val<0,0]*=1+val[val<0];rgb[common]=colors.astype('uint8');Image.fromarray(rgb).save(O/(code+'-delta.png'))
 np.savez_compressed(O/(code+'-pair.npz'),baseline_depth=b,baseline_valid=bv,candidate_depth=d,candidate_valid=dv,gain=gain,loss=loss)
 report.setdefault('source_photos',[]).append(dict(camera=code,sha256=sha(V/'photos'/(code+'.png')),original_sha256=sha(original),preview_decoded_pixels_match_native_producer=True))
 for name,cam,rect in regions:
  if cam==code:
   x0,y0,x1,y1=rect;sel=np.s_[y0:y1,x0:x1];report['regions'].append(dict(name=name,camera=code,rect=rect,baseline_hits=int(bv[sel].sum()),candidate_hits=int(dv[sel].sum()),gain=int(gain[sel].sum()),loss=int(loss[sel].sum())))
 if legacy:
  old=np.load(Path(A.legacy_baseline_cache)/(code+'.npz'));ov=old['valid'];both=ov&bv;diff=b[both]-old['depth'][both];report['parity'].append(dict(camera=code,changed_valid=int((ov!=bv).sum()),common_radial_abs_shift_quantiles=quant(abs(diff)),bit_exact_depth=bool(np.array_equal(old['depth'],b)),warning='Float conversion may move near-edge first hits; inspect numeric parity before interpreting refinement'))
 for name,cam,rect,axis in cuts:
  if cam!=code:continue
  x0,y0,x1,y1=rect;yy,xx=np.mgrid[y0:y1,x0:x1];coords=xx if axis=='x' else yy;parts={}
  for tag,(depth,valid) in data.items():
   vv=valid[y0:y1,x0:x1];parts[tag]=np.c_[coords[vv],depth[y0:y1,x0:x1][vv]]
  joint=np.concatenate(list(parts.values()));assert len(joint);lo=joint.min(0);hi=joint.max(0);span=np.maximum(hi-lo,1e-9);im=Image.new('RGB',(2400,850),'white');draw=ImageDraw.Draw(im)
  for col,tag in enumerate(('baseline','candidate')):
   draw.text((col*800+10,10),name+' '+labels[tag]+' | source '+axis+' / radial distance',fill='black');xy=(parts[tag]-lo)/span*[700,680]+[col*800+50,60]
   for x,y in np.rint(xy).astype(int):draw.point((int(x),int(y)),fill=(25,65,200) if tag=='baseline' else (220,60,35))
  draw.text((1610,10),'Overlay blue '+labels['baseline']+' / red '+labels['candidate']+' / purple common raster',fill='black');masks=[]
  for tag in ('baseline','candidate'):
   xy=np.rint((parts[tag]-lo)/span*[700,680]+[50,60]).astype(int);m=np.zeros((820,800),bool);m[xy[:,1],xy[:,0]]=True;masks.append(m)
  arr=np.full((820,800,3),255,np.uint8);arr[masks[0]]=[25,65,200];arr[masks[1]]=[220,60,35];arr[masks[0]&masks[1]]=[130,40,150];im.paste(Image.fromarray(arr),(1600,0));draw=ImageDraw.Draw(im);draw.text((1610,10),'Overlay blue '+labels['baseline']+' / red '+labels['candidate']+' / purple common raster',fill='black')
  for col in range(3):
   draw.rectangle((col*800+50,60,col*800+750,740),outline='black')
   for t in np.linspace(0,1,5):draw.text((col*800+50+700*t,750),f'{lo[0]+span[0]*t:.2f}',fill='black');draw.text((col*800+4,60+680*t),f'{lo[1]+span[1]*t:.4f}',fill='black')
  im.save(O/(name+'-sections.png'));annotated=photo.copy();ImageDraw.Draw(annotated).rectangle(rect,outline='red',width=3);annotated.save(O/(name+'-source.png'));np.savez_compressed(O/(name+'-sections.npz'),**parts,rect=rect,bounds=np.array([lo,hi]));report['sections'].append(dict(name=name,camera=cam,roi=rect,source_axis=axis,shared_full_bounds=[lo.tolist(),hi.tolist()],counts={k:len(v) for k,v in parts.items()}))
report['resources']=dict(elapsed_seconds=time.monotonic()-start,threads=2,execution_owner=A.execution_owner,python=sys.version,numpy=np.__version__,script_sha256=sha(__file__),managed_receipt='Operator must attach completed enclosing job receipt after this process exits; not yet available inside current run')
try:
 import resource
 report['resources']['peak_rss_KiB']=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
except ImportError:report['resources']['peak_rss_KiB']=None
report['outputs']=[dict(path=p.name,bytes=p.stat().st_size,sha256=sha(p)) for p in sorted(O.iterdir())]
(O/'comparison.json').write_text(json.dumps(report,indent=2)+'\n');print(report['status'],'six source panels + four full-bound source-pixel/radial sections')
