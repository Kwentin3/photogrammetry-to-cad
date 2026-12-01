"""Adapter contract tests; these do not validate Point-SAM prediction quality."""
import contextlib
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from cloud_surfaces_predict import predict_target, prompt_steps


class Array(np.ndarray):
    """Small tensor boundary double, preserving values passed to the model."""
    device = 'cpu'

    def float(self):
        return self

    def cpu(self):
        return self

    def detach(self):
        return self


def tensor(values, **kwargs):
    return np.asarray(values).view(Array)


class RecordingModel:
    def __init__(self):
        self.calls = []

    def predict_masks(self, coords, features, pc, labels, **kwargs):
        self.calls.append((pc.copy(), labels.copy(), kwargs))
        count = 3 if kwargs['multimask_output'] else 1
        # The highest score selects a non-binary mask with negative logits.
        masks = tensor(np.arange(count * coords.shape[1]).reshape(1, count, -1) - 2.5)
        scores = tensor(np.arange(count).reshape(1, count) / 4)
        return masks, scores


class PromptContractTests(unittest.TestCase):
    def setUp(self):
        self.coords = tensor(np.arange(15).reshape(1, 5, 3))
        self.features = tensor(np.zeros((1, 5, 3)))
        self.target = dict(points=[dict(sample_index=1, label=1),
                                  dict(sample_index=3, label=0)])
        self.torch = SimpleNamespace(tensor=tensor, bool=bool,
                                     no_grad=contextlib.nullcontext)

    def predict(self, mode):
        model = RecordingModel()
        result = predict_target(model, self.coords, self.features, self.target, mode, self.torch)
        return model, result

    def test_demo_two_clicks_selects_single_native_token(self):
        model, (masks, scores, selected, steps) = self.predict('demo')
        self.assertEqual(masks.shape, (1, 1, 5))
        self.assertEqual(selected, 0)
        np.testing.assert_equal(model.calls[0][0], self.coords[:, [1, 3]])
        self.assertFalse(steps[0]['multimask_output'])
        self.assertIsNone(model.calls[0][2]['prompt_masks'])

    def test_legacy_preserves_three_candidates_without_refinement(self):
        model, (masks, scores, selected, steps) = self.predict('legacy-multimask')
        self.assertEqual(masks.shape, (1, 3, 5))
        self.assertEqual(selected, 2)
        self.assertEqual(len(steps), 1)
        self.assertIsNone(model.calls[0][2]['prompt_masks'])

    def test_iterative_carries_selected_raw_logits_and_accumulates_clicks(self):
        model, (_, _, _, steps) = self.predict('iterative')
        self.assertEqual([s['multimask_output'] for s in steps], [True, False])
        self.assertEqual([s['previous_mask_input'] for s in steps], [False, True])
        np.testing.assert_equal(model.calls[1][2]['prompt_masks'], [[7.5, 8.5, 9.5, 10.5, 11.5]])
        self.assertEqual(model.calls[1][2]['prompt_masks'].shape, (1, 5))
        np.testing.assert_equal(model.calls[1][1], [[1, 0]])

    def test_one_click_demo_has_three_candidates(self):
        self.target['points'] = self.target['points'][:1]
        model, (masks, _, _, _) = self.predict('demo')
        self.assertEqual(masks.shape, (1, 3, 5))

    def test_invalid_explicit_clicks_are_rejected(self):
        for points in ([], [dict(sample_index=0, label=2)],
                       [dict(sample_index=0, label=0)]):
            with self.subTest(points=points), self.assertRaises(ValueError):
                prompt_steps(dict(points=points), 'demo')
        self.target['points'][0]['sample_index'] = -1
        with self.assertRaises(ValueError):
            self.predict('demo')


if __name__ == '__main__':
    unittest.main()
