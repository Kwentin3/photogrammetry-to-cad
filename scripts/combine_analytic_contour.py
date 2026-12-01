"""One explicit hybrid experiment: project B lines onto A wall and join adjacent lines.

Projection is an assumption of coplanar frame/wall join, not measured thickness.
No holdout photographs are inputs. Raw B finite segments are preserved separately.
"""
import argparse
import json
from pathlib import Path

import numpy as np

from fit_architectural_patch import sha


def run(a_dir,b_path,out):
    if out.exists() and any(out.iterdir()):
        raise ValueError('Use empty output')
    out.mkdir(parents=True,exist_ok=True)
    a=json.loads((a_dir/'result.json').read_text())
    model=json.loads((a_dir/'model.json').read_text())
    b=json.loads(b_path.read_text())
    plane=np.array(a['surfaces'][0]['plane']); n=plane[:3]
    labels=['window_top','window_right','window_bottom','window_left']
    lines=[]; adjustments=[]
    for name in labels:
        pts=np.array(b['targets'][name]['selected']['endpoints'])
        signed=pts@n+plane[3]
        lines.append(pts-np.outer(signed,n))
        adjustments.extend(abs(signed).tolist())
    origin=lines[0][0]
    u=lines[0][1]-origin;u/=np.linalg.norm(u)
    v=np.cross(n,u)
    corners=[]; extensions=[]
    for index in range(4):
        p,q=lines[index-1],lines[index]
        p2=(p-origin)@np.column_stack((u,v)); q2=(q-origin)@np.column_stack((u,v))
        dp=p2[1]-p2[0]; dq=q2[1]-q2[0]
        t,s=np.linalg.solve(np.column_stack((dp,-dq)),q2[0]-p2[0])
        corners.append(origin+(p2[0]+t*dp)[0]*u+(p2[0]+t*dp)[1]*v)
        extensions.append(dict(corner=index,previous_line_fraction=float(t),next_line_fraction=float(s),
                               previous_extension_scene=float(max(0,-t,t-1)*np.linalg.norm(dp)),
                               next_extension_scene=float(max(0,-s,s-1)*np.linalg.norm(dq))))
    corners=np.array(corners)
    for i in range(4):
        model['vertices'][f'h{i}']=corners[i].tolist()
    model['provenance']['window']='C: selected B native lines orthogonally projected onto A wall plane; adjacent infinite lines joined by agent; finite extensions separately recorded'
    edges={name:corners[[i,(i+1)%4]].tolist() for i,name in enumerate(labels)}
    edges['wall_corner']=a['edges']['wall_corner']
    result=dict(method='C: A planes + B projected joined contour',
                source_a_sha256=sha(a_dir/'result.json'),source_b_sha256=sha(b_path),
                assumption='Outer frame/wall boundary coplanar with A wall; possible real relief not measured',
                plane_projection_offsets_scene=adjustments,
                finite_segment_extensions=extensions,edges=edges,
                limitations=['Projected contour is not independent B','Infinite-line joins are explicit manual topology, not recovered finite connectivity','No tuning on holdout'])
    (out/'result.json').write_text(json.dumps(result,indent=2)+'\n')
    (out/'model.json').write_text(json.dumps(model,indent=2)+'\n')
    print(json.dumps({k:result[k] for k in ['plane_projection_offsets_scene','finite_segment_extensions']},indent=2))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--a-dir',type=Path,required=True)
    p.add_argument('--photo-lines',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True)
    args=p.parse_args();run(args.a_dir,args.photo_lines,args.out)
