"""Author CAD-Recode v1.5 notebook class -> code only, never execute prediction.

Use retained raw cloud input with the author's native PyTorch3D FPS order. No reference mesh,
GT segmentation or reference dimension is used. The trusted author notebook is
loaded at the exact recorded SHA; class bodies are used unchanged.
"""
import argparse
import ast
import hashlib
import json
from pathlib import Path
import time


def native_fps_indices(points, reference, torch):
    """Use unchanged public PyTorch3D reference functions, without its C++ build."""
    from random import randint
    from typing import List, Optional, Tuple, Union
    namespace = dict(torch=torch, randint=randint, List=List, Optional=Optional,
                     Tuple=Tuple, Union=Union)
    sources = {}
    for filename, name, expected in [
        ('ops_utils.py', 'masked_gather', '142d73dc689b4b0b4938dc8e4a48daaa43d46457b78e7dbe6aaad9007e839b72'),
        ('sample_farthest_points.py', 'sample_farthest_points_naive', 'c2eea5368475e0b948edb766a3bdce4369ccc96b9fcd8457f6a7db14cff5a953'),
    ]:
        path = reference / filename
        raw = path.read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        if digest != expected:
            raise ValueError(f'Native FPS source differs: {filename}')
        sources[filename] = digest
        functions = [node for node in ast.parse(raw).body
                     if isinstance(node, ast.FunctionDef) and node.name == name]
        if len(functions) != 1:
            raise ValueError(f'Native FPS function changed: {name}')
        exec(compile(ast.Module(body=functions, type_ignores=[]), str(path), 'exec'), namespace)
    with torch.no_grad():
        _, indices = namespace['sample_farthest_points_naive'](
            torch.from_numpy(points.astype('float32'))[None], K=256,
            random_start_point=False)
    return indices[0].numpy(), sources


def run(args):
    import numpy as np
    import torch
    from torch import nn
    from transformers import AutoTokenizer, Qwen2ForCausalLM, Qwen2Model, PreTrainedModel
    from transformers.modeling_outputs import CausalLMOutputWithPast
    if not torch.cuda.is_available():
        raise RuntimeError('This actual inference contract requires the approved CUDA runtime')
    raw = args.notebook.read_bytes()
    if hashlib.sha256(raw).hexdigest() != args.notebook_sha256:
        raise ValueError('Author notebook SHA differs')
    notebook = json.loads(raw)
    first = next(c for c in notebook['cells'] if c['cell_type'] == 'code')
    first_source = ''.join(first['source'])
    tree = ast.parse(first_source)
    classes = [n for n in tree.body if isinstance(n, ast.ClassDef)
               and n.name in ('FourierPointEncoder', 'CADRecode')]
    if [c.name for c in classes] != ['FourierPointEncoder', 'CADRecode']:
        raise ValueError('Author class layout changed')
    namespace = dict(torch=torch, nn=nn, Qwen2ForCausalLM=Qwen2ForCausalLM,
                     Qwen2Model=Qwen2Model, PreTrainedModel=PreTrainedModel,
                     CausalLMOutputWithPast=CausalLMOutputWithPast)
    exec(compile(ast.Module(body=classes, type_ignores=[]), str(args.notebook), 'exec'), namespace)
    data = np.load(args.input)
    transform = json.loads((args.input.parent / 'transform.json').read_text(encoding='utf-8'))
    original_pool_ids = data['cad_pre_fps_scene_indices']
    candidate_ids = original_pool_ids.copy()
    if args.sampling_seed:
        candidate_ids = candidate_ids[np.random.RandomState(args.sampling_seed).permutation(len(candidate_ids))]
    lookup = {int(index): i for i, index in enumerate(data['scene_indices'])}
    candidates_scene = data['scene_xyz'][[lookup[int(index)] for index in candidate_ids]]
    candidates = (candidates_scene - transform['center']) / transform['inverse_scene_scale']
    reference = args.notebook.parent.parent / 'pytorch3d-ref'
    match, fps_sources = native_fps_indices(candidates, reference, torch)
    points = candidates[match].astype(np.float32)
    if points.shape != (256, 3) or not np.isfinite(points).all() or np.abs(points).max() > 1.00001:
        raise ValueError('Expected 256 normalized raw-cloud FPS points')
    started = time.time()
    tokenizer = AutoTokenizer.from_pretrained(args.tokenizer, local_files_only=True,
                                              pad_token='<|im_end|>', padding_side='left')
    model = namespace['CADRecode'].from_pretrained(
        args.weights, local_files_only=True, torch_dtype='auto',
        attn_implementation=args.attention).eval().to('cuda')
    ids = [tokenizer.pad_token_id] * len(points) + [tokenizer('<|im_start|>')['input_ids'][0]]
    mask = [-1] * len(points) + [1]
    ids_tensor = torch.tensor(ids)[None].cuda()
    mask_tensor = torch.tensor(mask)[None].cuda()
    error = max(float(np.linalg.norm(candidates[index] - point)) for index, point in zip(match, points))
    if error > 2e-7:
        raise ValueError('FPS points cannot be traced to the retained raw scene points')
    source_ids = candidate_ids[match]
    args.out.mkdir(parents=True, exist_ok=False)
    np.savez_compressed(args.out / 'model-context-before.npz',
                        input_ids=np.asarray(ids), attention_mask=np.asarray(mask),
                        point_cloud=points, source_point_indices=source_ids,
                        matched_scene_xyz=candidates_scene[match],
                        original_frozen_pool_source_indices=original_pool_ids,
                        fps_ordered_pool_source_indices=candidate_ids,
                        fps_selected_order_indices=match, sampling_seed=args.sampling_seed)
    boundary = {}

    def point_boundary(module, actual_args, result):
        if 'point_embeddings' not in boundary:
            boundary['point_embeddings'] = result.detach().bfloat16()
            boundary['actual_points'] = actual_args[0].detach()

    def decoder_boundary(module, actual_args, actual_kwargs):
        if boundary.get('saved'):
            return
        embeddings = actual_kwargs['inputs_embeds']
        inserted = embeddings[:, :len(points)]
        boundary['point_input_equal'] = bool(torch.equal(boundary['actual_points'], torch.from_numpy(points)[None].cuda()))
        boundary['embedding_slots_equal'] = bool(torch.equal(inserted, boundary['point_embeddings']))
        boundary['decoder_sequence_length'] = int(embeddings.shape[1])
        boundary['saved'] = True
        np.savez_compressed(args.out / 'model-native-boundary.npz',
                            actual_point_encoder_xyz=boundary['actual_points'].cpu().numpy(),
                            actual_decoder_embeddings=embeddings.detach().float().cpu().numpy(),
                            actual_decoder_attention_mask=actual_kwargs['attention_mask'].cpu().numpy())

    point_hook = model.point_encoder.register_forward_hook(point_boundary)
    decoder_hook = model.model.register_forward_pre_hook(decoder_boundary, with_kwargs=True)
    torch.manual_seed(0)
    with torch.no_grad():
        tokens = model.generate(input_ids=ids_tensor, attention_mask=mask_tensor,
                                point_cloud=torch.from_numpy(points)[None].cuda(),
                                max_new_tokens=768, do_sample=False,
                                pad_token_id=tokenizer.pad_token_id)
    point_hook.remove()
    decoder_hook.remove()
    if not boundary.get('point_input_equal') or not boundary.get('embedding_slots_equal') or boundary.get('decoder_sequence_length') != 257:
        raise ValueError('Native point prefix differs at the actual decoder boundary')
    decoded = tokenizer.batch_decode(tokens)[0]
    np.savez_compressed(args.out / 'model-context-after.npz',
                        generated_ids=tokens.cpu().numpy(),
                        caller_input_ids_after=ids_tensor.cpu().numpy(),
                        caller_attention_mask_after=mask_tensor.cpu().numpy())
    (args.out / 'raw-decoded.txt').write_text(decoded, encoding='utf-8')
    start = decoded.find('<|im_start|>')
    end = decoded.find('<|endoftext|>')
    generated_count = int(tokens.shape[1] - len(ids))
    report = dict(input_sha256=hashlib.sha256(args.input.read_bytes()).hexdigest(),
                  inference_script_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                  author_notebook_sha256=args.notebook_sha256,
                  class_source_sha256=hashlib.sha256('\n\n'.join(ast.get_source_segment(first_source, item) for item in classes).encode()).hexdigest(),
                  torch=torch.__version__, attention=args.attention,
                  config=model.config.to_dict(), tokenizer_path=str(args.tokenizer),
                  model_weights_path=str(args.weights),
                  max_new_tokens=768, generated_token_count=generated_count,
                  has_expected_end_marker=end > start >= 0, reached_token_budget=generated_count >= 768,
                  do_sample=False, elapsed_seconds=time.time() - started,
                  max_gpu_allocated_bytes=torch.cuda.max_memory_allocated(),
                  native_context=dict(system=False, history=False, tools=False, source='Native no-chat point embedding prefix plus im_start only',
                                      point_slots=int(np.sum(np.asarray(mask) == -1)), text_slots=1,
                                      total_input_ids=len(ids), normalized_point_count=len(points),
                                      point_to_raw_match_max_error=error,
                                      actual_point_encoder_input_equal=boundary['point_input_equal'],
                                      actual_embedding_slots_equal=boundary['embedding_slots_equal'],
                                      actual_decoder_sequence_length=boundary['decoder_sequence_length'],
                                      class_boundary='Native first forward embeds raw float32 XYZ using FourierPointEncoder, inserts BF16 point_embeds at attention_mask==-1, then changes mask to1; no adapter-side truncation'),
                  native_fps_sources_sha256=fps_sources,
                  sampling_seed=args.sampling_seed,
                  sampling_policy='Seed0 retains original raw8192 order. Seeds1/2 permute exactly that same raw8192 point-ID set before unchanged native FPSstart0; no new points, GT or held-out data.',
                  frozen_pool_source_ids_sha256=hashlib.sha256(np.asarray(original_pool_ids,dtype='<i8').tobytes()).hexdigest(),
                  ordered_pool_source_ids_sha256=hashlib.sha256(np.asarray(candidate_ids,dtype='<i8').tobytes()).hexdigest(),
                  native_fps_backend='PyTorch3D06a76ef8 public sample_farthest_points_naive, float32 CPU, start0, K256; exact author functions unchanged',
                  prepared_open3d_cad_points_used=False,
                  executed=False, preprocessing='Native author FPS256 ordered prefix from retained random raw8192; not mesh/GT sampling')
    tokenizer_files = {}
    for file in Path(args.tokenizer).iterdir():
        if file.is_file():
            tokenizer_files[file.name] = hashlib.sha256(file.read_bytes()).hexdigest()
    report['tokenizer_files_sha256'] = tokenizer_files
    (args.out / 'inference.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    if start < 0 or end < start:
        raise ValueError('Native generation has no expected begin/end markers')
    source = decoded[start + len('<|im_start|>'):end].strip() + '\n'
    ast.parse(source)  # Syntax check only: generated source remains untrusted.
    (args.out / 'model.py').write_text(source, encoding='utf-8')
    report['source_sha256'] = hashlib.sha256(source.encode()).hexdigest()
    (args.out / 'inference.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(json.dumps(report))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, required=True)
    parser.add_argument('--notebook', type=Path, required=True)
    parser.add_argument('--notebook-sha256', required=True)
    parser.add_argument('--weights', required=True)
    parser.add_argument('--tokenizer', required=True)
    parser.add_argument('--attention', choices=['eager', 'sdpa', 'flash_attention_2'], default='eager')
    parser.add_argument('--sampling-seed', type=int, choices=[0, 1, 2], default=0)
    parser.add_argument('--out', type=Path, required=True)
    run(parser.parse_args())
