"""Evaluate frozen A/B/C finite edges on annotated holdout original photographs."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from visible_patch_camera import camera, project


def finite_distance(points, segment):
    start,end=np.array(segment,float)
    direction=end-start
    fraction=(points-start)@direction/(direction@direction)
    nearest=start+np.clip(fraction,0,1)[:,None]*direction
    return np.linalg.norm(points-nearest,axis=1),fraction


def stats(values):
    return dict(median=float(np.median(values)),p95=float(np.quantile(values,.95)),max=float(np.max(values)))


def run(scene_path,photos,holdout_path,a_path,b_path,c_path,out,candidates=None):
    out.mkdir(parents=True,exist_ok=True)
    if any(out.iterdir()):
        raise ValueError('Use new output directory')
    scene=json.loads(scene_path.read_text(encoding='utf8'))
    config=json.loads(holdout_path.read_text(encoding='utf8'))
    paths=candidates or {'A':a_path,'B':b_path,'C':c_path}
    methods={}
    additional={}
    for name,path in paths.items():
        result=json.loads(path.read_text(encoding='utf8'))
        methods[name]=result['edges'] if 'edges' in result else {
            label:entry['selected']['endpoints'] for label,entry in result['targets'].items() if entry.get('selected')}
        additional[name]=result.get('additional_edges',{})
    labels=list(config['views'][0]['target_segments']) if 'target_segments' in config['views'][0] else [
        'window_top','window_right','window_bottom','window_left','wall_corner']
    report=dict(frozen_inputs={name:hashlib.sha256(path.read_bytes()).hexdigest() for name,path in [*paths.items(),('holdout',holdout_path)]},
                units='original 4160x3120 pixels',annotation_uncertainty_original_px=config['annotation_estimated_uncertainty_original_px'],
                rule='101 samples per projected finite edge; both predicted-to-observed and observed-to-predicted finite distances; longitudinal overlap records extent separately',
                evidence_boundary=config['independence'],rows=[])
    pooled={name:[] for name in methods}
    for view in config['views']:
        cam=camera(scene,view['image'])
        if 'target_segments' in view:
            observed={name:None if view['target_segments'].get(name) is None else np.array(view['target_segments'][name])*4 for name in labels}
        else:
            corners=np.array(view['window_corners'])*4
            observed={name:corners[[i,(i+1)%4]] for i,name in enumerate(labels[:4])}
            observed['wall_corner']=None if view['corner_segment'] is None else np.array(view['corner_segment'])*4
        for method,edges in methods.items():
            im=Image.open(photos/view['image']).resize((1040,780))
            draw=ImageDraw.Draw(im)
            color={'A':'red','B':'lime','C':'cyan'}.get(method,'lime')
            draw.rectangle([0,0,1040,43],fill='black')
            draw.text((12,8),f'{method} frozen prediction ({color}); manual observation yellow; unknown physical scale',fill='white')
            legend='B missing wall corner; C joins finite gaps by explicit assumption' if candidates is None else 'Finite support only; unknown scale; annotations are an uncertain observation proxy'
            draw.text((12,24),f"{view['image']}   {legend}",fill='white')
            for label in labels:
                obs=observed[label]
                row=dict(image=view['image'],method=method,target=label)
                if obs is None:
                    row.update(status='unevaluable_outside_fov',reason=view.get('corner_visibility',view.get('visibility','Unobserved target')))
                    report['rows'].append(row); continue
                draw.line([tuple(p/4) for p in obs],fill='yellow',width=5)
                if label not in edges:
                    row.update(status='missing',reason='No native detected segment; not counted as success')
                    report['rows'].append(row); continue
                pieces=[np.array(edges[label]),*[np.array(p) for p in additional[method].get(label,[])]]
                lengths=np.array([np.linalg.norm(p[1]-p[0]) for p in pieces])
                if not np.isfinite(lengths).all() or (lengths<=0).any():
                    raise ValueError('Expected nondegenerate finite observed support pieces')
                curves=[]; depths=[]
                for piece,length in zip(pieces,lengths):
                    count=101 if len(pieces)==1 else max(2,round(101*length/lengths.sum()))
                    xy,z=project(np.linspace(*piece,count),cam)
                    curves.append(xy);depths.append(z)
                pixels=np.concatenate(curves);depth=np.concatenate(depths)
                if not (depth>0).all() or not np.isfinite(pixels).all():
                    row.update(status='invalid_projection');report['rows'].append(row);continue
                distance,fraction=finite_distance(pixels,obs)
                partial_reference=label in view.get('nonphysical_endpoints',[])
                scored_distance=distance[(fraction>=0)&(fraction<=1)] if partial_reference else distance
                if not len(scored_distance):
                    scored_distance=distance
                obs_samples=np.linspace(*obs,101)
                # nearest of 100 segments on distorted projection, not just endpoints
                reverse=np.min(np.column_stack([finite_distance(obs_samples,curve[i:i+2])[0] for curve in curves for i in range(len(curve)-1)]),axis=1)
                intervals=[]
                for curve in curves:
                    _,along=finite_distance(curve,obs)
                    low,high=max(0,along.min()),min(1,along.max())
                    if high>low:
                        intervals.append((low,high))
                overlap=0.; previous=None
                for low,high in sorted(intervals):
                    if previous is None or low>previous:
                        overlap+=high-low
                    elif high>previous:
                        overlap+=high-previous
                    previous=max(previous if previous is not None else high,high)
                if len(curves)==1:
                    endpoint_cost=min(np.linalg.norm(pixels[[0,-1]]-obs,axis=1).mean(),
                                      np.linalg.norm(pixels[[0,-1]]-obs[::-1],axis=1).mean())
                else:
                    ends=np.concatenate([curve[[0,-1]] for curve in curves])
                    endpoint_cost=np.min(np.linalg.norm(obs[:,None,:]-ends[None,:,:],axis=2),axis=1).mean()
                endpoint_valid=label!='wall_corner' and label not in view.get('nonphysical_endpoints',[])
                row.update(status='evaluated',prediction_to_observation_px=stats(scored_distance),
                           observation_to_prediction_px=stats(reverse),
                           reference_extent_covered_fraction=float(overlap),
                           endpoint_mean_px=float(endpoint_cost) if endpoint_valid else None,
                           endpoint_note=('Fixed window corners' if labels[0]=='window_top' else 'Fixed visible contour vertices') if endpoint_valid else (
                               'Visible support bounded by occlusion/crop; not a shared physical vertex' if partial_reference else 'Sofa occlusion boundary differs by view; compare visible overlap, not physical endpoint'),
                           positive_depth=True)
                if partial_reference:
                    row['partial_reference_rule']='Forward distance scored inside observed longitudinal interval only; predictions beyond it are unverified, not declared false'
                    row['prediction_fraction_outside_observed_interval']=float(np.mean((fraction<0)|(fraction>1)))
                if len(curves)>1:
                    row['observed_support_pieces']=len(curves)
                    row['support_rule']='Independent finite pieces; distance to their union, longitudinal interval union; no joining segment or gap filling'
                if label!='wall_corner':
                    pooled[method].extend(scored_distance.tolist())
                for curve in curves:
                    draw.line([tuple(p/4) for p in curve],fill=color,width=2)
                    for p in curve[[0,-1]]/4:
                        draw.ellipse([p[0]-3,p[1]-3,p[0]+3,p[1]+3],fill=color)
                report['rows'].append(row)
            im.save(out/(method+'-'+view['image']))
    report['window_only_pooled_prediction_distance_px' if labels[0]=='window_top' else 'target_pooled_prediction_distance_px']={k:stats(v) if v else None for k,v in pooled.items()}
    report['counts']={name:{status:sum(x['method']==name and x['status']==status for x in report['rows'])
                            for status in ['evaluated','missing','unevaluable_outside_fov','invalid_projection']} for name in methods}
    (out/'metrics.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf8')
    print(json.dumps({k:v for k,v in report.items() if k.endswith('pooled_prediction_distance_px') or k=='counts'},indent=2))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ['scene','photos','holdout','out']:
        p.add_argument('--'+name,type=Path,required=True)
    for name in ['a','b','c']:
        p.add_argument('--'+name,type=Path)
    p.add_argument('--candidate',action='append',default=[],metavar='NAME=JSON',help='Named frozen detector/mapping output with edges or targets.selected.endpoints; repeat for multiple arms')
    a=p.parse_args()
    candidates=None
    if a.candidate:
        candidates={}
        for item in a.candidate:
            name,raw=item.split('=',1)
            if not name or name in candidates or name=='holdout':
                p.error('Candidate names must be distinct, nonempty and not holdout')
            candidates[name]=Path(raw)
    elif not all([a.a,a.b,a.c]):
        p.error('Supply legacy --a/--b/--c, or one or more --candidate NAME=JSON')
    run(a.scene,a.photos,a.holdout,a.a,a.b,a.c,a.out,candidates)
