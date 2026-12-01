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


def run(scene_path,photos,holdout_path,a_path,b_path,c_path,out):
    out.mkdir(parents=True,exist_ok=True)
    if any(out.iterdir()):
        raise ValueError('Use new output directory')
    scene=json.loads(scene_path.read_text())
    config=json.loads(holdout_path.read_text())
    a=json.loads(a_path.read_text());b=json.loads(b_path.read_text());c=json.loads(c_path.read_text())
    labels=['window_top','window_right','window_bottom','window_left','wall_corner']
    methods={'A':a['edges'],'B':{name:entry['selected']['endpoints'] for name,entry in b['targets'].items() if entry.get('selected')},'C':c['edges']}
    report=dict(frozen_inputs={name:hashlib.sha256(path.read_bytes()).hexdigest() for name,path in [('A',a_path),('B',b_path),('C',c_path),('holdout',holdout_path)]},
                units='original 4160x3120 pixels',annotation_uncertainty_original_px=config['annotation_estimated_uncertainty_original_px'],
                rule='101 samples per projected finite edge; both predicted-to-observed and observed-to-predicted finite distances; longitudinal overlap records extent separately',
                evidence_boundary=config['independence'],rows=[])
    pooled={name:[] for name in methods}
    for view in config['views']:
        cam=camera(scene,view['image'])
        corners=np.array(view['window_corners'])*4
        observed={name:corners[[i,(i+1)%4]] for i,name in enumerate(labels[:4])}
        observed['wall_corner']=None if view['corner_segment'] is None else np.array(view['corner_segment'])*4
        for method,edges in methods.items():
            im=Image.open(photos/view['image']).resize((1040,780))
            draw=ImageDraw.Draw(im)
            color={'A':'red','B':'lime','C':'cyan'}[method]
            draw.rectangle([0,0,1040,43],fill='black')
            draw.text((12,8),f'{method} frozen prediction ({color}); manual observation yellow; unknown physical scale',fill='white')
            draw.text((12,24),f"{view['image']}   B missing wall corner; C joins finite gaps by explicit assumption",fill='white')
            for label in labels:
                obs=observed[label]
                row=dict(image=view['image'],method=method,target=label)
                if obs is None:
                    row.update(status='unevaluable_outside_fov',reason=view['corner_visibility'])
                    report['rows'].append(row); continue
                draw.line([tuple(p/4) for p in obs],fill='yellow',width=5)
                if label not in edges:
                    row.update(status='missing',reason='No native detected segment; not counted as success')
                    report['rows'].append(row); continue
                xyz=np.linspace(*np.array(edges[label]),101)
                pixels,depth=project(xyz,cam)
                if not (depth>0).all() or not np.isfinite(pixels).all():
                    row.update(status='invalid_projection');report['rows'].append(row);continue
                distance,fraction=finite_distance(pixels,obs)
                obs_samples=np.linspace(*obs,101)
                # nearest of 100 segments on distorted projection, not just endpoints
                reverse=np.min(np.column_stack([finite_distance(obs_samples,pixels[i:i+2])[0] for i in range(100)]),axis=1)
                low,high=fraction.min(),fraction.max()
                overlap=max(0,min(1,high)-max(0,low))
                endpoint_cost=min(np.linalg.norm(pixels[[0,-1]]-obs,axis=1).mean(),
                                  np.linalg.norm(pixels[[0,-1]]-obs[::-1],axis=1).mean())
                endpoint_valid=label!='wall_corner'
                row.update(status='evaluated',prediction_to_observation_px=stats(distance),
                           observation_to_prediction_px=stats(reverse),
                           reference_extent_covered_fraction=float(overlap),
                           endpoint_mean_px=float(endpoint_cost) if endpoint_valid else None,
                           endpoint_note='Fixed window corners' if endpoint_valid else 'Sofa occlusion boundary differs by view; compare visible overlap, not physical endpoint',
                           positive_depth=True)
                if label!='wall_corner':
                    pooled[method].extend(distance.tolist())
                draw.line([tuple(p/4) for p in pixels],fill=color,width=2)
                for p in pixels[[0,-1]]/4:
                    draw.ellipse([p[0]-3,p[1]-3,p[0]+3,p[1]+3],fill=color)
                report['rows'].append(row)
            im.save(out/(method+'-'+view['image']))
    report['window_only_pooled_prediction_distance_px']={k:stats(v) for k,v in pooled.items()}
    report['counts']={name:{status:sum(x['method']==name and x['status']==status for x in report['rows'])
                            for status in ['evaluated','missing','unevaluable_outside_fov','invalid_projection']} for name in methods}
    (out/'metrics.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:report[k] for k in ['window_only_pooled_prediction_distance_px','counts']},indent=2))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ['scene','photos','holdout','a','b','c','out']:
        p.add_argument('--'+name,type=Path,required=True)
    a=p.parse_args();run(a.scene,a.photos,a.holdout,a.a,a.b,a.c,a.out)
