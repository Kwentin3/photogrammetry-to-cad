"""Inspect actual native Point-SAM masks and optional manual support controls.

Manual inset labels are evaluation-only partial supports, not full-object GT.
No label from this file is fed back into prompts or predictions.
"""
import argparse
import json
from pathlib import Path

import numpy as np

from cloud_cad_prepare import sha


def run(args):
    data = np.load(args.input)
    inference = json.loads((args.prediction / 'inference.json').read_text(encoding='utf-8'))
    if sha(args.input) != inference['input_sha256']:
        raise ValueError('Prediction belongs to another frozen input')
    native = np.load(args.prediction / 'native-masks.npz')
    logits = np.stack([native['logits'][i, row['selected_candidate']]
                       for i, row in enumerate(inference['records'])])
    if logits.shape[1] != len(data['scene_indices']):
        raise ValueError('Native masks and frozen point identity differ')
    known_labels = None
    label_names = {}
    if args.manual_control:
        control = np.load(args.manual_control / 'manual-source-ids.npz')
        preparation = json.loads((args.manual_control / 'preparation.json').read_text(encoding='utf-8'))
        lookup = dict(zip(control['source_ids'].tolist(), control['labels'].tolist()))
        known_labels = np.array([lookup.get(int(source), -1) for source in data['scene_indices']])
        label_names = {row['id']: row['native_label'] for row in preparation['surfaces']}
    masks = logits > 0
    rows = []
    for mask, row in zip(masks, inference['records']):
        if int(mask.sum()) != row['selected_count']:
            raise ValueError('Persisted mask disagrees with native inference report')
        at_clicks = mask[row['prompt_indices']]
        expected = np.array(row['prompt_labels'], dtype=bool)
        result = dict(id=row['id'], selected_points=int(mask.sum()),
                      predicted_iou_scores=row['predicted_iou_scores'],
                      click_labels=expected.astype(int).tolist(),
                      click_prediction=at_clicks.astype(int).tolist(),
                      click_satisfied=(at_clicks == expected).tolist(),
                      all_clicks_satisfied=bool((at_clicks == expected).all()))
        if known_labels is not None and row['id'] in label_names:
            known = known_labels >= 0
            target = known_labels == label_names[row['id']]
            tp = int((mask & target).sum())
            fp = int((mask & known & ~target).sum())
            fn = int((~mask & target).sum())
            result['manual_inset_evaluation_only'] = dict(
                known_points=int(known.sum()), target_points=int(target.sum()),
                true_positive=tp, false_positive_on_other_known_faces=fp,
                false_negative=fn, recall=tp / max(1, tp + fn),
                precision_on_known_faces=tp / max(1, tp + fp),
                iou_on_known_faces=tp / max(1, tp + fp + fn),
                unknown_points_predicted=int((mask & ~known).sum()))
        rows.append(result)
    pairs = []
    for i in range(len(masks)):
        for j in range(i + 1, len(masks)):
            pairs.append(dict(ids=[rows[i]['id'], rows[j]['id']],
                              mask_iou=float((masks[i] & masks[j]).sum() / max(1, (masks[i] | masks[j]).sum()))))
    report = dict(input_sha256=sha(args.input), masks_sha256=sha(args.prediction / 'native-masks.npz'),
                  inference_sha256=sha(args.prediction / 'inference.json'),
                  prompt_mode=inference.get('prompt_mode', 'legacy54'),
                  color_mode=inference.get('color_mode', 'legacy54'),
                  records=rows, pairwise=pairs,
                  unassigned_points=int((~masks.any(0)).sum()),
                  multiply_selected_points=int((masks.sum(0) > 1).sum()),
                  manual_control_scope=('Manual photo25 inset supports only, evaluation after inference; outside inset labels unknown, no independent GT or full segmentation precision claim'
                                        if args.manual_control else None))
    args.out.write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(json.dumps(report))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, required=True)
    parser.add_argument('--prediction', type=Path, required=True)
    parser.add_argument('--manual-control', type=Path)
    parser.add_argument('--out', type=Path, required=True)
    run(parser.parse_args())
