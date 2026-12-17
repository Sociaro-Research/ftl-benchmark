"""Regression and data-integrity checks. No network or third-party packages."""
import csv
from decimal import Decimal
import itertools
from pathlib import Path
import tempfile
import unittest

import audit
from avt_video import hvs_frame, hvs_mean
from measure import deviations, within_tolerance
from rank import (ARCHIVE, BASE, COLUMNS, DATA, FRAMES, FTL, FULL, GROUPS, METRICS,
                  NAMES, PILOT, board, load, methods, omit_scenes, paired, scene)


class Rules(unittest.TestCase):
    def test_matched_cohorts(self):
        for group, n, m in [('full', 36, 6), ('x3', 18, 6), ('x6', 18, 6),
                            ('pilot', 3, 10), ('pruna5', 5, 8), ('pruna6', 6, 7)]:
            clips = GROUPS[group]
            self.assertEqual((len(clips), len(methods(clips))), (n, m))
        self.assertEqual(set(methods(FULL)), set(BASE))
        self.assertEqual(set(methods(PILOT)), set(NAMES))
        self.assertEqual(set(GROUPS['x3']) | set(GROUPS['x6']), set(FULL))
        self.assertRaises(ValueError, methods, [])
        self.assertRaises(ValueError, methods, [FULL[0]] * 2)
        self.assertRaises(ValueError, methods, ['unknown'])
        self.assertRaises(ValueError, board, {}, FULL, [FTL, 'pruna-turbo'])
        self.assertRaises(ValueError, paired, {}, FULL, 'pruna-standard', 'psnr')

    def test_ties_and_metric_direction(self):
        # A controlled fixture tests exact ties, opposite directions and pre-rounding.
        scores = {FTL: '0.50000001', 'dove': '0.5', 'rhea': '0.5'}
        rows = {(FULL[0], m): dict.fromkeys(METRICS, Decimal(v)) for m, v in scores.items()}
        b = board(rows, [FULL[0]], scores)
        self.assertEqual([b[m]['psnr-y']['rank'] for m in scores], [1, 2, 2])
        self.assertEqual([b[m]['lpips-alex']['rank'] for m in scores], [3, 1, 1])

    def test_mean_before_rank(self):
        rows = {}
        for m, values in ((FTL, [8, 8, 1]), ('rhea', [7, 7, 7])):
            for c, v in zip(PILOT, values):
                rows[c, m] = dict.fromkeys(METRICS, Decimal(v))
        b = board(rows, PILOT, [FTL, 'rhea'])
        self.assertEqual(b[FTL]['psnr']['rank'], 2)
        self.assertEqual(paired(rows, PILOT, 'rhea', 'psnr')['wins'], 2)
        self.assertEqual(paired(rows, PILOT, 'rhea', 'lpips-alex')['wins'], 1)

    def test_hvs_zero_error(self):
        same = dict(psnr_hvs=None, psnr_y=60, psnr_cb=60, psnr_cr=60,
                    float_ssim=1, float_ms_ssim=1)
        self.assertEqual(hvs_frame(same), 60)
        self.assertEqual(hvs_mean({'frames': [{'metrics': same},
                                              {'metrics': {'psnr_hvs': 38}}]}), 49)
        self.assertRaises(ValueError, hvs_frame, dict(same, psnr_y=59.9))
        self.assertRaises(ValueError, hvs_frame, dict(same, float_ms_ssim=0.99999))
        self.assertRaises(ValueError, hvs_frame, dict(same, psnr_hvs_y=58))
        self.assertRaises(ValueError, hvs_frame, dict(same, psnr_hvs=float('nan')))
        self.assertEqual(hvs_frame({'psnr_hvs': 61}), 61)

    def test_control_tolerance(self):
        self.assertTrue(within_tolerance(deviations({'ssim': .949703}, {'ssim': .949703})))
        self.assertFalse(within_tolerance({'lpips-alex': .001}))
        self.assertFalse(within_tolerance({'psnr-y': float('nan')}))


class Evidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = load()

    def test_files(self):
        audit.verify_files()
        counts = audit.check_samples(self.rows)
        self.assertEqual(len(self.rows), 233)
        self.assertEqual(sum(m in ARCHIVE for _, m in self.rows), 180)
        self.assertEqual(counts['frames.csv'], 28193)
        self.assertEqual(counts['lpips.csv'], sum(
            round(FRAMES[scene(c)] / 30) for c, m in self.rows if m not in ARCHIVE))

    def test_invalid_cohorts_fail(self):
        with DATA.open(encoding='utf-8', newline='') as f:
            original = list(csv.DictReader(f))

        def reject(records):
            with tempfile.TemporaryDirectory() as root:
                file = Path(root) / 'test.csv'
                with file.open('w', encoding='utf-8', newline='') as f:
                    writer = csv.DictWriter(f, fieldnames=COLUMNS)
                    writer.writeheader()
                    writer.writerows(records)
                self.assertRaises(ValueError, load, file)

        reject(original[:-1])
        reject([*original, original[0]])
        for key, value in [('source_sha256', 'a' * 64), ('reference_sha256', 'b' * 64),
                           ('output_sha256', original[1]['output_sha256']),
                           ('ssim', 'NaN'), ('frames', '279'), ('lpips-alex', '-1')]:
            reject([dict(original[0], **{key: value}), *original[1:]])

    def test_full_rankings_and_scales(self):
        for g, neg in (('full', 1), ('x3', 2), ('x6', 3)):
            b = board(self.rows, GROUPS[g])
            self.assertEqual([b[FTL][k]['rank'] for k in METRICS], [1, 1, 1, 1, 1, 4, neg, 5])
        b = board(self.rows, FULL)
        self.assertEqual(f"{b[FTL]['psnr-y']['value']:.6f}", '34.730518')
        self.assertEqual(f"{b[FTL]['lpips-alex']['value']:.6f}", '0.360185')
        for result in omit_scenes(self.rows, FULL).values():
            for k in METRICS:
                if b[FTL][k]['rank'] == 1:
                    self.assertEqual(result[k]['rank'], 1)
        p = paired(self.rows, FULL, 'dove', 'vmaf-neg')
        self.assertEqual((p['wins'], p['ties'], p['losses']), (18, 0, 18))

    def test_pilot_record(self):
        b = board(self.rows, PILOT)
        for k, expected in [('psnr-y', '34.508831'), ('ssim', '0.960686'),
                            ('vmaf', '73.307034'), ('lpips-alex', '0.433766')]:
            self.assertEqual(f"{b[FTL][k]['value']:.6f}", expected)
        self.assertEqual([b[FTL][k]['rank'] for k in METRICS], [1, 1, 1, 1, 1, 5, 1, 7])
        self.assertEqual(b['seedvr2']['lpips-alex']['rank'], 1)

    def test_reference_control(self):
        row = self.rows[PILOT[0], 'starlightmini']
        self.assertEqual(row['psnr-y'], Decimal('33.276526'))
        self.assertEqual(row['vmaf'], Decimal('53.013535'))
        self.assertEqual(row['lpips-alex'], Decimal('0.4864396332'))

    def test_second_reference_control(self):
        row = self.rows['water_dcvcrt_640x360_q34', 'dove']
        self.assertEqual(row['frames'], '599')
        self.assertEqual(row['psnr-y'], Decimal('27.217876'))
        self.assertEqual(row['vmaf'], Decimal('47.114437'))
        self.assertEqual(row['lpips-alex'], Decimal('0.5463093296'))
        observed = {'psnr': 30.684182875, 'psnr-y': 27.217876, 'psnr-hvs': 23.147720,
                    'ssim': .804666, 'ms-ssim': .761404, 'vmaf': 47.114437,
                    'vmaf-neg': 44.832729, 'lpips-alex': .5463093250989914}
        self.assertTrue(within_tolerance(deviations(observed, row)))

    def test_frame_coverage(self):
        self.assertEqual(sum(int(r['frames']) for (c, m), r in self.rows.items()
                             if m == FTL), 19434)
        self.assertEqual(sum(int(r['extra_frames']) for r in self.rows.values()), 5)
        for group in ('full', 'x3', 'x6'):
            inputs = GROUPS[group]
            self.assertEqual({sum(scene(c) == s for c in inputs) for s in FRAMES},
                             {len(inputs) // len(FRAMES)})

    def test_order_does_not_change_results(self):
        for clips in GROUPS.values():
            self.assertEqual(board(self.rows, clips), board(self.rows, clips[::-1]))

    def test_scene_sensitivity(self):
        self.assertEqual(len(omit_scenes(self.rows, FULL)), 6)
        self.assertEqual(len(omit_scenes(self.rows, PILOT)), 3)
        self.assertRaises(ValueError, omit_scenes, self.rows, [FULL[0]])
        for clips in GROUPS.values():
            ranks = board(self.rows, clips)
            for x, y, metric in itertools.product(methods(clips), methods(clips), METRICS):
                if x == y:
                    continue
                a, b = ranks[x][metric], ranks[y][metric]
                better = a['value'] < b['value'] if metric == 'lpips-alex' else a['value'] > b['value']
                self.assertEqual(better, a['rank'] < b['rank'])


if __name__ == '__main__':
    unittest.main()
