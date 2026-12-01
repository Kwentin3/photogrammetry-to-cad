"""Represent frozen native AV-frame line pieces as the existing open-patch-v1.

No fitting, snapping, extension or vertex welding. Input must already be in
the original scene frame, physical scale unknown; STEP coefficient is nominal.
"""
import argparse
import hashlib
import json
from pathlib import Path


def convert(source,output):
    if output.exists():
        raise ValueError('Use a new output file')
    raw=source.read_bytes()
    candidate=json.loads(raw)
    segments=candidate.get('edges')
    if segments is None:
        segments={name:row['selected']['endpoints'] for name,row in candidate['targets'].items() if row.get('selected')}
    vertices={};edges=[]
    for label,segment in segments.items():
        for piece_index,piece in enumerate([segment,*candidate.get('additional_edges',{}).get(label,[])]):
            if len(piece)!=2:
                raise ValueError('Expected two endpoints per finite piece')
            ids=[]
            for index,point in enumerate(piece):
                identifier=f'{label}_{piece_index}_{index}'
                vertices[identifier]=point;ids.append(identifier)
            edges.append(dict(id=f'{label}_piece{piece_index}',vertices=ids))
    if not edges:
        raise ValueError('No supported source pieces; cannot create an empty CAD')
    result=dict(format='open-patch-v1',scale=dict(status='unknown',nominal_mm_per_scene_unit=1),
                scene_transform=[[int(r==c) for c in range(4)] for r in range(4)],
                vertices=vertices,faces=[],edges=edges,
                provenance=dict(candidate_sha256=hashlib.sha256(raw).hexdigest(),
                                meaning='Source finite pieces only; unshared vertex ids deliberately preserve native gaps/overlap. No automatic topology or physical scale claim.',
                                source=candidate.get('provenance',{})))
    output.parent.mkdir(parents=True,exist_ok=True)
    output.write_text(json.dumps(result,indent=2)+'\n',encoding='utf8')
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input',type=Path,required=True)
    parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args();convert(args.input,args.out)
