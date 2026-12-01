"""Explicit point prompts -> native Point-SAM masks (no GT-derived prompts)."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import time

from cloud_cad_prepare import sha


def prompt_steps(target, mode):
    """Explicit ordered clicks; never sample corrections from ground truth."""
    points = target['points']
    if not points or not any(p['label'] == 1 for p in points):
        raise ValueError('Expected at least one explicit positive point prompt')
    if any(p['label'] not in (0, 1) for p in points):
        raise ValueError('Point prompt labels must be 0 or 1')
    if mode == 'iterative' and points[0]['label'] != 1:
        raise ValueError('Iterative refinement must start with a positive click')
    if mode == 'iterative':
        return [points[:i] for i in range(1, len(points) + 1)]
    return [points]


def predict_target(model, coords, features, target, mode, torch):
    """Use the public native API, carrying selected raw logits between clicks."""
    previous = None
    history = []
    for points in prompt_steps(target, mode):
        ids = [p['sample_index'] for p in points]
        labels = [p['label'] for p in points]
        if any(not isinstance(i, int) or i < 0 or i >= coords.shape[1] for i in ids):
            raise ValueError('Point prompt index is outside the frozen input')
        multimask = mode == 'legacy-multimask' or len(ids) == 1
        pl = torch.tensor(labels, dtype=torch.bool, device=coords.device)[None]
        with torch.no_grad():
            masks, scores = model.predict_masks(
                coords, features, coords[:, ids], pl,
                prompt_masks=previous, multimask_output=multimask)
        selected = int(scores[0].argmax().item())
        history.append(dict(prompt_indices=ids, prompt_labels=labels,
                            multimask_output=multimask,
                            previous_mask_input=previous is not None,
                            selected_candidate=selected,
                            predicted_iou_scores=scores[0].float().cpu().tolist(),
                            selected_count=int((masks[0, selected] > 0).sum().item())))
        # Native forward/demo use logits [B,N], not thresholded binary masks.
        previous = masks[:, selected].detach()
    return masks, scores, selected, history


def run(args):
    if args.out.exists():
        raise FileExistsError(f'Refusing to replace an existing prediction: {args.out}')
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
    rgb = data['rgb'].astype('float32')
    if not np.isfinite(rgb).all() or rgb.min() < 0 or rgb.max() > 1:
        raise ValueError('Frozen input RGB must be finite and in [0,1]')
    if args.color_mode == 'native-centered':
        rgb = (rgb - .5) * 2
    elif args.color_mode == 'neutral':
        rgb = np.zeros_like(rgb)
    rgb = torch.from_numpy(rgb)[None].cuda()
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
        masks, scores, selected, history = predict_target(
            model, coords, rgb, target, args.prompt_mode, torch)
        logits = masks[0].float().cpu().numpy()
        scores = scores[0].float().cpu().numpy()
        all_masks.append(logits)
        all_scores.append(scores)
        records.append(dict(id=target['id'], prompt_indices=ids, prompt_labels=labels,
                            scene_indices=data['scene_indices'][ids].tolist(),
                            selected_candidate=selected, selected_count=int((logits[selected] > 0).sum()),
                            predicted_iou_scores=scores.tolist(), candidate_count=len(scores), steps=history))
    args.out.mkdir(parents=True, exist_ok=False)
    # One-click targets have three native outputs, refined targets one. Keep the
    # existing [target,candidate,point] consumer contract with ineligible padding.
    count = max(len(scores) for scores in all_scores)
    padded_masks = np.full((len(all_masks), count, coords.shape[1]), -np.inf, dtype='float32')
    padded_scores = np.full((len(all_scores), count), -np.inf, dtype='float32')
    for i, (logits, scores) in enumerate(zip(all_masks, all_scores)):
        padded_masks[i, :len(scores)] = logits
        padded_scores[i, :len(scores)] = scores
    np.savez_compressed(args.out / 'native-masks.npz', logits=padded_masks,
                        scores=padded_scores)
    (args.out / 'prompts.json').write_bytes(prompts_raw)
    report = dict(input_sha256=prompts['input_sha256'],
                  prompts_sha256=hashlib.sha256(prompts_raw).hexdigest(),
                  weights_sha256=sha(args.weights),
                  records=records, elapsed_seconds=time.time() - started,
                  max_gpu_allocated_bytes=torch.cuda.max_memory_allocated(),
                  fused_layernorm=args.fused_layernorm,
                  prompt_mode=args.prompt_mode, color_mode=args.color_mode,
                  color_range=[float(rgb.min().item()), float(rgb.max().item())],
                  adapter_sha256=sha(Path(__file__)),
                  native_sources_sha256={name: sha(args.author / name) for name in (
                      'pc_sam/model/pc_sam.py', 'pc_sam/model/mask_decoder.py',
                      'configs/large.yaml', 'configs/model/default.yaml')},
                  model_input_sha256=dict(
                      coords=hashlib.sha256(coords.cpu().numpy().tobytes()).hexdigest(),
                      features=hashlib.sha256(rgb.cpu().numpy().tobytes()).hexdigest(),
                      source_ids=hashlib.sha256(data['scene_indices'].tobytes()).hexdigest()),
                  refinement='Explicit ordered clicks; previous selected raw logits through native prompt_masks',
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
    parser.add_argument('--prompt-mode', choices=('demo', 'iterative', 'legacy-multimask'),
                        default='demo', help='demo: multi only for one click; iterative: ordered clicks plus prior logits; legacy: frozen Goal54 replay')
    parser.add_argument('--color-mode', choices=('native-centered', 'legacy-unit', 'neutral'),
                        default='native-centered', help='Native eval/demo centers RGB to [-1,1]; legacy-unit reproduces Goal54; neutral keeps XYZ and prompts fixed')
    parser.add_argument('--out', type=Path, required=True)
    run(parser.parse_args())
