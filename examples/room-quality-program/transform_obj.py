"""Exact AV5M-only coordinate frame copy. No geometry reconstruction/import."""
import argparse,hashlib,json,math,re
from pathlib import Path
SOURCE_SHA='7c0a875b8413ba848bd7abadd41b5a4dc5c3a98b51717f536c33a1bc9dbbb1af'
PATTERN=re.compile(rb'^(v[ \t]+)(\S+)([ \t]+)(\S+)([ \t]+)(\S+)(\r?\n)?$')
def sha(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def negate(token):
    assert not token.startswith(b'+'),'Unexpected explicit plus; preserve exact lexeme contract'
    return token[1:] if token.startswith(b'-') else b'-'+token
def transform(line):
    m=PATTERN.fullmatch(line);assert m,'Expected exactly v x y z'
    p,x,s1,y,s2,z,end=m.groups();xyz=[float(t) for t in [x,y,z]]
    assert all(math.isfinite(t) for t in xyz)
    result=p+x+s1+negate(y)+s2+negate(z)+(end or b'')
    after=PATTERN.fullmatch(result);assert after
    xyz2=[float(after.group(i)) for i in [2,4,6]]
    assert xyz2==[xyz[0],-xyz[1],-xyz[2]]
    return result
def main():
    p=argparse.ArgumentParser();p.add_argument('source',type=Path);p.add_argument('target',type=Path);p.add_argument('--report',type=Path,required=True)
    a=p.parse_args();assert sha(a.source)==SOURCE_SHA;assert not a.target.exists()
    v=f=0;nonv=hashlib.sha256()
    with a.source.open('rb') as src,a.target.open('xb') as dst:
        for line in src:
            if line.startswith(b'v '):
                dst.write(transform(line));v+=1
            else:
                assert not line.startswith((b'vn ',b'vt ')),'Source contract excludes normals/UV'
                nonv.update(line);dst.write(line)
                if line.startswith(b'f '):f+=1
    assert v==1190575 and f==2370066,(v,f)
    # Independent exact roundtrip readback: all non-v bytes and every original
    # vertex lexeme restored; face order/indices/adjacency cannot change.
    out_nonv=hashlib.sha256();verified_v=verified_f=0
    with a.source.open('rb') as src,a.target.open('rb') as dst:
        for before in src:
            after=dst.readline();assert after
            if before.startswith(b'v '):
                assert transform(after)==before;verified_v+=1
            else:
                assert after==before;out_nonv.update(after)
                if before.startswith(b'f '):verified_f+=1
        assert not dst.read(1)
    assert (verified_v,verified_f)==(v,f)
    assert nonv.hexdigest()==out_nonv.hexdigest()
    assert sha(a.source)==SOURCE_SHA
    result=dict(status='EXACT_TEXT_COORDINATE_COPY_AND_ROUNDTRIP_PASS',source=str(a.source),target=str(a.target),
        source_sha256=SOURCE_SHA,target_sha256=sha(a.target),source_vertices=v,target_vertices=verified_v,
        source_faces=f,target_faces=verified_f,source_nonvertex_bytes_sha256=nonv.hexdigest(),
        target_nonvertex_bytes_sha256=out_nonv.hexdigest(),transform=[1,-1,-1],
        vertex_lexemes_exact_inverse_readback=True,all_face_bytes_order_indices_adjacency_unchanged=True,
        source_unchanged=True,native_OpenMVS_readback='Not executed by this copy; operator must confirm native mesh counts before accepting Refine.')
    a.report.write_text(json.dumps(result,indent=2),encoding='utf-8');print(json.dumps(result,indent=2))
if __name__=='__main__':main()
