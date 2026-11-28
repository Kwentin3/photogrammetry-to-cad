"""Fixed-camera AV5M vs native OpenMVS cloud only. No current OpenMVS mesh exists.
Projection implementation is copied unchanged from the accepted actual analyzer;
only its input filename argument is adapted. No private Python code imports.
"""
import os
os.environ['OMP_NUM_THREADS']='2';os.environ['OPENBLAS_NUM_THREADS']='2'
from pathlib import Path
import argparse,json,hashlib,gc
import numpy as np
from PIL import Image,ImageDraw
P=argparse.ArgumentParser();P.add_argument('--baseline',default='D:/Share/Room-native-improvement-20261128/fusion/actual/fusion/5M/raw-fused-native.ply');P.add_argument('--candidate',required=True);P.add_argument('--candidate-native',required=True);P.add_argument('--candidate-identity',required=True);P.add_argument('--views-source',default='D:/Share/Room-meshing-50M/views');P.add_argument('--out',required=True);A=P.parse_args()
O=Path(A.out);V=Path(A.views_source);assert not O.exists(),'Refusing overwrite of previous/partial result'
def sha(p):
 h=hashlib.sha256()
 with Path(p).open('rb') as f:
  for b in iter(lambda:f.read(4*1024*1024),b''):h.update(b)
 return h.hexdigest()
camera_sha=sha(V/'cameras.json');assert camera_sha=='8b9bdfd291368b23f44e052a3a0910697cd1ee08564658cafd2d506f54b32a14'
baseline_sha=sha(A.baseline);assert baseline_sha=='031b5ad476468b8dbc3fa48d2ff369eff178556f9b0fa803b9db14322c896902','Wrong accepted AV5M raw'
identity=json.loads(Path(A.candidate_identity).read_text(encoding='utf-8-sig'))
assert identity['status']=='NATIVE_OPEN3D_XYZ_IDENTITY_PASS' and identity['count_equal'] and identity['order_preserved'] and identity['coordinate_array_equal'] and identity['maximum_absolute_coordinate_difference']==0
candidate_sha=sha(A.candidate);native_sha=sha(A.candidate_native)
assert candidate_sha==identity['xyz_sha256'] and native_sha==identity['native_sha256'],'Native/derived source identity mismatch'
manifest=json.loads((V/'cameras.json').read_text());cams=manifest['cameras']
for c in cams:assert sha(V/'rays'/(Path(c['camera']).stem[-6:]+'.npz'))==c['ray_sha256']
def load_points(path):
 if Path(path).suffix.lower()=='.xyz':
  points=np.loadtxt(path,dtype=np.float64);assert points.shape==(identity['points'],3) and np.isfinite(points).all();return points
 with Path(path).open('rb') as f:
  header=[]
  while True:
   line=f.readline().decode('ascii').strip();header.append(line)
   if line=='end_header':break
   assert len(header)<100
  assert header[0]=='ply' and header[1].startswith('format ascii 1.0') and header[3:6]==['property float x','property float y','property float z']
  n=int(next(x.split()[-1] for x in header if x.startswith('element vertex ')));points=np.loadtxt(f,usecols=(0,1,2),dtype=np.float64)
 assert points.shape==(n,3) and np.isfinite(points).all();return points
PROJECTION_SOURCE_SHA256='95b88bd6d422c4c27b792327b771a7e3bec6acfcca01c8d88e3ff419e1777364'
regions=[('window','093748',(155,200,470,410)),('sofa','093748',(35,420,540,650)),('kitchen','093830',(160,350,610,640)),('doorway','093851',(420,210,850,640)),('floor','093907',(300,600,830,760)),('ceiling','093808',(80,20,590,190))]
cuts=[('window-horizontal','093748',(155,290,470,310),'x'),('sofa-horizontal','093748',(35,520,540,540),'x'),('floor-vertical','093907',(510,530,530,760),'y'),('ceiling-vertical','093808',(300,20,320,190),'y')]
W,H=1040,780
def raw_views(tag,path):
 points=load_points(path);stats=[];dest=O/tag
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
O.mkdir(parents=True)
report=dict(status='ACTUAL_CLOUD_ONLY_COMPARISON',baseline=dict(path=A.baseline,sha256=baseline_sha),candidate=dict(native=A.candidate_native,native_sha256=native_sha,xyz=A.candidate,xyz_sha256=candidate_sha,identity_sha256=sha(A.candidate_identity),identity=identity),camera_manifest_sha256=camera_sha,regions={},paired=[],sections=[])
for tag,path in [('AV5M',A.baseline),('OpenMVS',A.candidate)]:
 (O/tag).mkdir();report['regions'][tag]=raw_views(tag,path)
overview=Image.new('RGB',(3120,816*6),'white')
for row,c in enumerate(cams):
 code=Path(c['camera']).stem[-6:];panels=[('photo '+code,V/'photos'/(code+'.png'))]+[(tag+' raw',O/tag/(code+'-raw.png')) for tag in ('AV5M','OpenMVS')]
 sheet=Image.new('RGB',(3120,816),'white');d=ImageDraw.Draw(sheet)
 for col,(label,path) in enumerate(panels):d.text((col*1040+8,10),label,fill='black');sheet.paste(Image.open(path),(col*1040,36))
 sheet.save(O/(code+'-photo-AV5M-OpenMVS.png'));overview.paste(sheet,(0,row*816))
 b=np.load(O/'AV5M'/(code+'-raw.npz'));a=np.load(O/'OpenMVS'/(code+'-raw.npz'));common=b['valid']&a['valid'];gain=~b['valid']&a['valid'];loss=b['valid']&~a['valid'];diff=a['depth'][common]-b['depth'][common]
 rgb=np.full((780,1040,3),[238,241,244],np.uint8);rgb[gain]=[0,180,200];rgb[loss]=[220,30,100];val=np.clip(diff/.25,-1,1);colors=np.full((len(diff),3),255.);colors[:,1]*=1-abs(val);colors[val>0,2]*=1-val[val>0];colors[val<0,0]*=1+val[val<0];rgb[common]=colors.astype('uint8');Image.fromarray(rgb).save(O/(code+'-delta.png'))
 report['paired'].append(dict(camera=code,common=int(common.sum()),gain=int(gain.sum()),loss=int(loss.sum()),common_radial_shift_quantiles=np.quantile(diff,[0,.05,.5,.95,1]).tolist() if len(diff) else [],common_radial_abs_shift_quantiles=np.quantile(abs(diff),[0,.05,.5,.95,1]).tolist() if len(diff) else [],fixed_color_saturation_scene_units=.25))
 for name,cam,rect in regions:
  if cam==code:
   crop=Image.new('RGB',(1200,370),'white');cd=ImageDraw.Draw(crop)
   for col,(label,path) in enumerate(panels):
    cd.text((col*400+8,10),name+' / '+label,fill='black');tile=Image.open(path).crop(rect);tile.thumbnail((400,325));crop.paste(tile,(col*400,35))
   crop.save(O/(name+'-roi.png'))
 for name,cam,rect,axis in cuts:
  if cam!=code:continue
  vals={tag:np.load(O/tag/(name+'-raw.npy')) for tag in ('AV5M','OpenMVS')};ai=0 if axis=='x' else 1;joined=np.concatenate([v[:,[ai,2]] for v in vals.values()]);assert len(joined)>0;lo=joined.min(0);hi=joined.max(0);span=np.maximum(hi-lo,1e-9)
  im=Image.new('RGB',(1300,860),'white');d=ImageDraw.Draw(im);d.text((8,8),name+' ALL raw | blueAV5M redOpenMVS purpleoverlap | camera '+axis+'/Z, FULL shared bounds',fill='black')
  masks=[]
  for tag in ('AV5M','OpenMVS'):
   xy=(vals[tag][:,[ai,2]]-lo)/span*[1180,680]+[60,80];mask=np.zeros((820,1300),bool);pix=np.rint(xy).astype(int);mask[pix[:,1],pix[:,0]]=True;masks.append(mask)
  arr=np.asarray(im.crop((0,0,1300,820))).copy();arr[masks[0]]=[20,70,210];arr[masks[1]]=[220,80,60];arr[masks[0]&masks[1]]=[130,40,150];im.paste(Image.fromarray(arr),(0,0));d=ImageDraw.Draw(im);d.rectangle((60,80,1240,760),outline='black')
  for t in np.linspace(0,1,6):d.text((60+1180*t,765),f'{lo[0]+t*span[0]:.4f}',fill='black');d.text((5,80+680*t),f'{lo[1]+t*span[1]:.4f}',fill='black')
  d.text((8,800),'All points, no mesh clipping; angular wedge widens with depth. Counts/occupancy are not quality.',fill='black');im.save(O/(name+'-section.png'));np.savez_compressed(O/(name+'-section.npz'),**vals,roi=np.array(rect),full_plot_bounds=np.array([lo,hi]))
  photo=Image.open(V/'photos'/(code+'.png')).convert('RGB');ImageDraw.Draw(photo).rectangle(rect,outline='red',width=3);photo.save(O/(name+'-source.png'))
  report['sections'].append(dict(name=name,camera=code,rect=rect,axis=axis,counts={k:len(v) for k,v in vals.items()},full_plot_bounds=[lo.tolist(),hi.tolist()]))
overview.thumbnail((1800,5000));overview.save(O/'overview-photo-AV5M-OpenMVS.jpg',quality=94)
report.update(script_sha256=sha(__file__),projection_source_sha256=PROJECTION_SOURCE_SHA256,limitations=['Cloud only; no current OpenMVS mesh exists or is substituted.','Native OpenMVS PLY is preserved; XYZ derivative drops normals/colors/pointViews intentionally and creates no visibility.','1px occupancy and more points do not establish correctness, physical area, or metric accuracy.','Common z-buffer pixel can compare distinct surfaces/samples; shifts are not geometric ground-truth error.','Wedges contain all projecting samples including occluded background; they widen with depth. Full bounds/arrays retained.','Six selected views do not prove hidden room surfaces; scale/physical tolerance unknown.'])
(O/'comparison.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8');print('ACTUAL_CLOUD_ONLY_COMPARISON complete; visual/photo acceptance still required',flush=True)
