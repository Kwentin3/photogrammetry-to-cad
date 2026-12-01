"""Native STEP -> tessellated inspection artifact, with no fitting or alignment."""
import argparse
import hashlib
import json
from pathlib import Path

from build123d import export_stl,import_step


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--step',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True)
    p.add_argument('--tolerance',type=float,required=True)
    a=p.parse_args()
    if a.out.exists() or not 0<a.tolerance<1:
        p.error('Use a fresh output and explicit finite positive tessellation tolerance below1scene unit')
    shape=import_step(a.step)
    if not shape.is_valid or not shape.faces():
        raise ValueError('Expected an actual valid native surface/solid STEP')
    a.out.parent.mkdir(parents=True,exist_ok=True)
    if not export_stl(shape,a.out,tolerance=a.tolerance,angular_tolerance=.1):
        raise ValueError('Native STL export failed')
    receipt=dict(step_sha256=hashlib.sha256(a.step.read_bytes()).hexdigest(),
                 mesh_sha256=hashlib.sha256(a.out.read_bytes()).hexdigest(),
                 tolerance_scene_units=a.tolerance,angular_tolerance_radians=.1,
                 faces=len(shape.faces()),solids=len(shape.solids()),
                 claim='Native tessellation only; original coordinates preserved. Physical scale unknown; not geometric accuracy proof.')
    a.out.with_suffix('.json').write_text(json.dumps(receipt,indent=2)+'\n',encoding='utf8')
    print(json.dumps(receipt))
