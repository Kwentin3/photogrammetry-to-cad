"""Three fresh-process repeats on frozen learned training pools; never pick a winner."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

os.environ['OMP_NUM_THREADS']='1'
os.environ['OPENBLAS_NUM_THREADS']='1'
import numpy as np


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--worker',type=Path)
    parser.add_argument('--worker-out',type=Path)
    parser.add_argument('--cloud',type=Path)
    parser.add_argument('--fit',type=Path)
    parser.add_argument('--out',type=Path)
    args=parser.parse_args()
    from fit_architectural_patch import fit_plane, read_ascii_xyz, intersect_planes, sha
    if args.worker:
        result={}
        for path in sorted(args.worker.glob('*-train.npy')):
            points=np.load(path)
            plane,inliers,*_=fit_plane(points,.012,2000)
            result[path.name.removesuffix('-train.npy')]=dict(plane=plane.tolist(),support=len(inliers))
        args.worker_out.write_text(json.dumps(result,indent=2)+'\n',encoding='utf8')
        return
    if args.out.exists():
        raise ValueError('Use fresh repeatability output')
    accepted=json.loads((args.fit/'geometry.json').read_text(encoding='utf8'))
    if sha(args.cloud)!=accepted['cloud_sha256']:
        raise ValueError('Frozen pool belongs to another source cloud')
    args.out.mkdir(parents=True)
    xyz,_=read_ascii_xyz(args.cloud)
    keys=['wall_rois','side_rois']
    references={row['id']:np.array(row['plane']) for row in accepted['surfaces']}
    centroids={}
    for key in keys:
        indices=np.load(args.fit/(key+'-indices.npz'))['train']
        points=xyz[indices]
        np.save(args.out/(key+'-train.npy'),points)
        centroids[key]=points.mean(0)
    reference_joint=np.mean(accepted['edges']['wall_corner'],axis=0)
    trials=[]
    for trial in range(3):
        output=args.out/f'repeat-{trial+1}.json'
        subprocess.run([sys.executable,__file__,'--worker',str(args.out),'--worker-out',str(output)],check=True)
        values=json.loads(output.read_text(encoding='utf8'))
        comparisons={}
        for key in keys:
            plane=np.array(values[key]['plane']);ref=references[key]
            if plane[:3]@ref[:3]<0:
                plane=-plane
            comparisons[key]=dict(normal_difference_degrees=float(np.degrees(np.arccos(np.clip(plane[:3]@ref[:3],-1,1)))),
                                  signed_distance_delta_at_pool_centroid_scene=float(centroids[key]@(plane[:3]-ref[:3])+plane[3]-ref[3]),
                                  support=values[key]['support'])
        origin,direction=intersect_planes(*[np.array(values[k]['plane']) for k in keys])
        nearest=origin+((reference_joint-origin)@direction)*direction
        trials.append(dict(repeat=trial+1,surfaces=comparisons,
                           joint_shift_at_accepted_segment_center_scene=float(np.linalg.norm(nearest-reference_joint))))
    result=dict(cloud_sha256=accepted['cloud_sha256'],accepted_fit_sha256=sha(args.fit/'geometry.json'),
                fixed_parameters=dict(seed=42,threshold_scene=.012,iterations=2000,threads=1),
                repetitions='Three new processes, same exact frozen training pools; accepted fit not replaced',
                limitation='Estimator repeatability on these points only; no new data, metric accuracy or general robustness claim',trials=trials)
    (args.out/'repeatability.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf8')
    print(json.dumps(result,indent=2))


if __name__=='__main__':
    main()
