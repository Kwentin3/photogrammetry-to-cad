"""Explicit point prompts -> native Point-SAM masks (no GT-derived prompts)."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import time

from cloud_cad_prepare import sha


def run(args):
    import numpy as np
    import torch
    import hydra
    from omegaconf import OmegaConf
    from safetensors.torch import load_model
    sys.path.insert(0, str(args.author.resolve()))
    from pc_sam.utils.torch_utils import replace_with_fused_layernorm
    config_dir = str((args.author / 'configs').resolve())
    with hydra.initialize_config_dir(config_dir=config_dir, version_base=None):
        config = hydra.compose(config_name='large')
        OmegaConf.resolve(config)
    model = hydra.utils.instantiate(config.model)
    if args.fused_layernorm:
        model.apply(replace_with_fused_layernorm)
    load_model(model, str(args.weights), strict=True)
    model.eval().cuda()
    data = np.load(args.input)
    coords = torch.from_numpy(data['sam_xyz']).float()[None].cuda()
    rgb = torch.from_numpy(data['rgb']).float()[None].cuda()
    prompts_raw = args.prompts.read_bytes()
    prompts = json.loads(prompts_raw)
    if prompts['input_sha256'] != hashlib.sha256(args.input.read_bytes()).hexdigest():
        raise ValueError('Frozen prompts belong to another input')
    torch.manual_seed(54)
    all_masks, all_scores, records = [], [], []
    started = time.time()
    for target in prompts['targets']:
        ids = [p['sample_index'] for p in target['points']]
        labels = [p['label'] for p in target['points']]
        if not ids or not any(labels) or any(i < 0 or i >= coords.shape[1] for i in ids):
            raise ValueError('Expected explicit in-cloud positive/negative point prompts')
        pc = coords[:, ids]
        pl = torch.tensor(labels, dtype=torch.bool, device='cuda')[None]
        with torch.no_grad():
            masks, scores = model.predict_masks(coords, rgb, pc, pl, multimask_output=True)
        logits = masks[0].float().cpu().numpy()
        scores = scores[0].float().cpu().numpy()
        selected = int(np.argmax(scores))
        all_masks.append(logits)
        all_scores.append(scores)
        records.append(dict(id=target['id'], prompt_indices=ids, prompt_labels=labels,
                            scene_indices=data['scene_indices'][ids].tolist(),
                            selected_candidate=selected, selected_count=int((logits[selected] > 0).sum()),
                            predicted_iou_scores=scores.tolist()))
    args.out.mkdir(parents=True, exist_ok=False)
    np.savez_compressed(args.out / 'native-masks.npz', logits=np.stack(all_masks),
                        scores=np.stack(all_scores))
    (args.out / 'prompts.json').write_bytes(prompts_raw)
    report = dict(input_sha256=prompts['input_sha256'],
                  prompts_sha256=hashlib.sha256(prompts_raw).hexdigest(),
                  weights_sha256=sha(args.weights),
                  records=records, elapsed_seconds=time.time() - started,
                  max_gpu_allocated_bytes=torch.cuda.max_memory_allocated(),
                  fused_layernorm=args.fused_layernorm,
                  model_config=OmegaConf.to_container(config.model, resolve=True),
                  inference_api='current PointCloudSAM.predict_masks(coords,rgb,prompt_coords,prompt_labels)',
                  no_gt_prompts=True, seed=54, torch=torch.__version__)
    (args.out / 'inference.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(json.dumps(report))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, required=True)
    parser.add_argument('--author', type=Path, required=True)
    parser.add_argument('--weights', type=Path, required=True)
    parser.add_argument('--prompts', type=Path, required=True)
    parser.add_argument('--fused-layernorm', action='store_true')
    parser.add_argument('--out', type=Path, required=True)
    run(parser.parse_args())
