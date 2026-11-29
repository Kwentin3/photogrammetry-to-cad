"""Pinned DA3 public API only; no geometry fusion, model or exporter patches."""
import argparse,functools,hashlib,json,os,time
from pathlib import Path
import numpy as np
from PIL import Image
p=argparse.ArgumentParser()
p.add_argument('--inputs',type=Path,required=True)
p.add_argument('--images',type=Path,required=True)
p.add_argument('--model',type=Path,required=True)
p.add_argument('--output',type=Path,required=True)
p.add_argument('--preflight-only',action='store_true')
a=p.parse_args();a.output.mkdir(parents=True,exist_ok=False)
def sha(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
meta=json.loads(a.inputs.read_text());rows=[r for r in meta['files'] if r['role']=='inference']
assert len(rows)==8 and rows[0]['name']==meta['source']
paths=[str(a.images/r['name']) for r in rows]
for r,path in zip(rows,paths):
    assert sha(Path(path))==r['sha256']
    assert Image.open(path).size==(2080,1542)
K=np.array([r['K'] for r in rows],dtype=np.float32)
E=np.array([r['E_world_to_camera'] for r in rows],dtype=np.float32)
assert K.shape==(8,3,3) and E.shape==(8,4,4)
assert np.isfinite(K).all() and np.isfinite(E).all()
import torch
torch.set_num_threads(4);torch.set_num_interop_threads(1)
from depth_anything_3.utils.io.input_processor import InputProcessor
processor=InputProcessor()
batch,ep,kp=processor(paths,extrinsics=E.copy(),intrinsics=K.copy(),process_res=1008,
                       process_res_method='upper_bound_resize',num_workers=4)
assert list(batch.shape)==[8,3,742,1008],list(batch.shape)
expected=K.copy();expected[:,0,:]*=1008/2080;expected[:,1,:]*=742/1542
assert np.allclose(kp.numpy(),expected,rtol=1e-6,atol=1e-5)
assert np.array_equal(ep.numpy(),E)
np.savez_compressed(a.output/'preflight.npz',intrinsics=kp.numpy(),extrinsics=ep.numpy(),shape=np.array(batch.shape))
Image.fromarray(np.array(Image.open(paths[0]).resize((1008,742)))).save(a.output/'source-preview.png')
del batch
if a.preflight_only:
    print('NATIVE_INPUT_PREFLIGHT_PASS');raise SystemExit(0)
assert sha(a.model/'model.safetensors')=='e01067dc1659613083d9145a9a2547ccdbe6ccbbf83c4fe7b3e8a4e2bdae78b5'
assert torch.cuda.is_available()
torch.cuda.set_per_process_memory_fraction(0.90,0)
torch.cuda.reset_peak_memory_stats()
from depth_anything_3.api import DepthAnything3
model=DepthAnything3.from_pretrained(str(a.model)).to('cuda').eval()
assert model.model_name=='da3-base',model.model_name
# Public input processor accepts num_workers; inference delegates to this callable.
model.input_processor=functools.partial(model.input_processor,num_workers=4)
started=time.time()
prediction=model.inference(image=paths,intrinsics=K,extrinsics=E,
    align_to_input_ext_scale=True,process_res=1008,process_res_method='upper_bound_resize',
    infer_gs=False,use_ray_pose=False,ref_view_strategy='first',
    export_dir=str(a.output),export_format='npz')
assert prediction.depth.shape==(8,742,1008)
assert prediction.conf is not None and prediction.conf.shape==prediction.depth.shape
assert np.allclose(prediction.extrinsics,E[:,:3,:],rtol=0,atol=1e-6)
assert np.allclose(prediction.intrinsics,expected,rtol=1e-6,atol=1e-5)
assert np.isfinite(prediction.depth).all() and (prediction.depth>0).all()
assert np.isfinite(prediction.conf).all()
# Supplemental precision-preserving receipt; official full NPZ remains primary export.
np.savez_compressed(a.output/'prediction-raw.npz',depth=prediction.depth,conf=prediction.conf,
    intrinsics=prediction.intrinsics,extrinsics=prediction.extrinsics,
    image=prediction.processed_images,names=np.array([r['name'] for r in rows]))
(a.output/'run.json').write_text(json.dumps(dict(torch=torch.__version__,cuda=torch.version.cuda,
    gpu=torch.cuda.get_device_name(0),elapsed_seconds=time.time()-started,
    max_allocated_bytes=torch.cuda.max_memory_allocated(),max_reserved_bytes=torch.cuda.max_memory_reserved(),
    native_export='exports/npz/results.npz',native_export_async=True,
    source_units='arbitrary AV/COLMAP SfM scale, not metres',geometry_fusion=False),indent=2))
# Native export uses a non-daemon thread. Python shutdown waits; operator validates
# completed NPZ only AFTER process exit, not merely after inference() returns.
print('INFERENCE_RETURNED; NATIVE_EXPORT_REQUIRES_POST_EXIT_VALIDATION')
