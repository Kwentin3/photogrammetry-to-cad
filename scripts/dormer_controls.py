"""Read-only source-control assessment of an existing STEP; no geometry tuning."""
import argparse
import json
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
from scipy.spatial import cKDTree
from build123d import import_step
from assess_surface_observations import sha
from connected_dormer import camera_for
from visible_patch_camera import project


def run(args):
    if args.out.exists():
        raise FileExistsError('Preserve earlier controls/evidence')
    controls=json.loads(args.controls.read_text(encoding='utf8'))
    parameters=json.loads((args.model/'parameters.json').read_text(encoding='utf8'))
    shape=import_step(args.model/'cad'/'model.step')
    names=list(parameters['vertices'])
    expected=np.array([parameters['vertices'][key] for key in names])
    actual=np.array([list(vertex.center()) for vertex in shape.vertices()])
    difference,indices=cKDTree(actual).query(expected,workers=1)
    if len(actual)!=len(expected) or difference.max()>1e-6:
        raise ValueError('STEP vertices no longer match model parameters')
    actual=actual[indices]
    args.out.mkdir(parents=True)
    (args.out/'observed-controls.json').write_bytes(args.controls.read_bytes())
    rows=[]
    for key,annotation in controls['controls'].items():
        view=int(key)
        pixels,depth=project(actual,camera_for(args.inputs,view))
        photo=args.inputs/'photos'/f'rect_{view:03d}_3_r5000.png'
        im=Image.open(photo).convert('RGB');draw=ImageDraw.Draw(im)
        for spec in parameters['faces']:
            ids=[names.index(name) for name in spec['outer']]
            draw.line([tuple(p) for p in pixels[ids+ids[:1]]],fill='#00edb2',width=3)
        points=[]
        for name,item in annotation.items():
            predicted=pixels[names.index(name)]
            point=dict(vertex=name,projected_xy=predicted.tolist(),**item)
            if item['xy'] is not None:
                observed=np.asarray(item['xy'],float)
                error=float(np.linalg.norm(predicted-observed))
                radius=float(item['uncertainty_px'])
                point.update(residual_px=error,distance_outside_visual_radius_px=max(0.,error-radius))
                draw.ellipse((observed[0]-radius,observed[1]-radius,observed[0]+radius,observed[1]+radius),outline='#ff443b',width=2)
            points.append(point)
            draw.text(tuple(predicted+[4,-10]),name,fill='#ee22e2')
        values=[p['residual_px'] for p in points if 'residual_px' in p]
        outside=[p['distance_outside_visual_radius_px'] for p in points if 'residual_px' in p]
        row=dict(view=view,points=points,evaluated=len(values),omitted=len(points)-len(values),
                 p95_px=float(np.quantile(values,.95)),max_px=max(values),
                 outside_visual_radius_p95_px=float(np.quantile(outside,.95)),
                 source_photo_sha256=sha(photo),all_in_front=bool((depth>0).all()))
        rows.append(row)
        draw.rectangle((0,0,1600,28),fill='black')
        draw.text((8,8),'Actual STEP / cold observed controls. Green CAD; red visual uncertainty; excluded corners remain explicit.',fill='white')
        im.save(args.out/f'photo-{view:03d}.png')
    report=dict(step_sha256=sha(args.model/'cad'/'model.step'),
        parameters_sha256=sha(args.model/'parameters.json'),controls_sha256=sha(args.controls),
        readback_vertex_max_difference_scene=float(difference.max()),rows=rows,
        interpretation='Visual annotation radius is not a calibrated confidence interval or manufactured tolerance. Raw errors and omitted corners remain explicit; no fit/ICP/parameter changes.')
    (args.out/'control-check.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf8')
    print(json.dumps(report,indent=2))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ['inputs','model','controls','out']:
        parser.add_argument('--'+name,type=Path,required=True)
    run(parser.parse_args())
