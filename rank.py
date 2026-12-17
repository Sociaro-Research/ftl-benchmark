"""AVT-VQDB-UHD-1-VSR. One ranking per objective metric on matched inputs."""
from __future__ import annotations

import argparse
import csv
from decimal import Decimal
import json
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
DATA = HERE / 'data' / 'scores.csv'
FTL = 'ftl-pro-fidelity-e40'
ARCHIVE = ('dove', 'rhea', 'scst', 'seedvr2', 'starlightmini')
BASE = (FTL, *ARCHIVE)
NAMES = {
    FTL: 'FTL Pro Fidelity E40',
    'rhea': 'Topaz Rhea',
    'starlightmini': 'Topaz Starlight Mini',
    'seedvr2': 'SeedVR2',
    'dove': 'DOVE',
    'scst': 'SCST',
    'starlight-2.7': 'Topaz Starlight 2.7',
    'starlight-fast-3': 'Topaz Starlight Fast 3',
    'pruna-standard': 'Pruna Standard',
    'pruna-turbo': 'Pruna Turbo',
}
METRICS = {
    'psnr': 'PSNR',
    'psnr-y': 'PSNR-Y',
    'psnr-hvs': 'PSNR-HVS',
    'ssim': 'SSIM',
    'ms-ssim': 'MS-SSIM',
    'vmaf': 'VMAF',
    'vmaf-neg': 'VMAF NEG',
    'lpips-alex': 'LPIPS-Alex',
}
LOWER = {'lpips-alex'}
FRAMES = {'bigbuckbunny': 600, 'daydreamer': 480, 'giftmord': 480,
          'sparks15': 480, 'vegetables': 600, 'water': 599}
SUFFIX = ('av1_1280x720_q48', 'dcvcrt_1280x720_q42', 'original_1280x720_q0',
          'av1_640x360_q54', 'dcvcrt_640x360_q34', 'original_640x360_q0')
FULL = tuple(f'{scene}_{tail}' for scene in FRAMES for tail in SUFFIX)
PILOT = ('daydreamer_av1_1280x720_q48', 'sparks15_dcvcrt_1280x720_q42',
         'giftmord_original_1280x720_q0')
SIX = PILOT + ('bigbuckbunny_original_640x360_q0', 'vegetables_av1_640x360_q54',
               'water_dcvcrt_640x360_q34')
COVERAGE = {**{method: FULL for method in BASE},
            'pruna-turbo': SIX, 'pruna-standard': SIX[:-1],
            'starlight-2.7': PILOT, 'starlight-fast-3': PILOT}
GROUPS = {
    'full': FULL,
    'x3': tuple(k for k in FULL if '_1280x720_' in k),
    'x6': tuple(k for k in FULL if '_640x360_' in k),
    'pilot': PILOT,
    'pruna5': SIX[:-1],
    'pruna6': SIX,
}
COLUMNS = ['clip', 'method', 'origin', 'frames', 'extra_frames', *METRICS,
           'source_sha256', 'reference_sha256', 'output_sha256']


def scene(clip):
    return clip.split('_', 1)[0]


def methods(clips):
    if not clips or len(set(clips)) != len(clips) or not set(clips) <= set(FULL):
        raise ValueError('Expected a non-empty set of distinct AVT input IDs')
    return tuple(m for m in NAMES if set(clips) <= set(COVERAGE[m]))


def load(path=DATA):
    """Fail closed on duplicate rows, missing results or changed pairings."""
    rows, sources, refs, outputs = {}, {}, {}, set()
    expected = {(c, m) for m in NAMES for c in COVERAGE[m]}
    with Path(path).open(encoding='utf-8', newline='') as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != COLUMNS:
            raise ValueError('Unexpected header')
        for r in reader:
            c, m = key = r['clip'], r['method']
            if None in r or key not in expected or key in rows:
                raise ValueError(f'Unexpected or duplicated record {key}')
            if r['origin'] != ('avt' if m in ARCHIVE else 'sociaro'):
                raise ValueError(f'Incorrect provenance {key}')
            if int(r['frames']) != FRAMES[scene(c)] or int(r['extra_frames']) != int(m == 'pruna-standard'):
                raise ValueError(f'Incorrect length {key}')
            for field in COLUMNS[-3:]:
                if not re.fullmatch('[a-f0-9]{64}', r[field] or ''):
                    raise ValueError(f'Invalid SHA-256 {key}')
            if (sources.setdefault(c, r['source_sha256']) != r['source_sha256']
                    or refs.setdefault(scene(c), r['reference_sha256']) != r['reference_sha256']):
                raise ValueError(f'Mismatched source or reference {key}')
            if r['output_sha256'] in outputs:
                raise ValueError(f'Duplicate output {key}')
            outputs.add(r['output_sha256'])
            for k in METRICS:
                v = Decimal(r[k])
                if not v.is_finite() or v < 0 or (k in ('ssim', 'ms-ssim') and v > 1):
                    raise ValueError(f'Invalid {k} at {key}')
                r[k] = v
            rows[key] = r
    if set(rows) != expected or len(set(sources.values())) != 36 or len(set(refs.values())) != 6:
        raise ValueError('Incomplete table or reused source/reference')
    return rows


def board(rows, clips, cohort=None):
    """Compute ranks from unrounded arithmetic means. Never combine columns."""
    cohort = tuple(cohort or methods(clips))
    if not set(cohort) <= set(methods(clips)) or len(set(cohort)) != len(cohort):
        raise ValueError('All methods must cover every selected input exactly once')
    answer = {m: {} for m in cohort}
    for k in METRICS:
        means = {m: sum(rows[c, m][k] for c in clips) / len(clips) for m in cohort}
        sign = -1 if k in LOWER else 1
        for m, score in means.items():
            rank = 1 + sum(sign * other > sign * score for other in means.values())
            answer[m][k] = {'value': score, 'rank': rank}
    return answer


def paired(rows, clips, rival, metric):
    """FTL's per-input wins/ties/losses. The delta is FTL minus rival."""
    if rival not in methods(clips) or rival == FTL:
        raise ValueError('Choose a different method with full coverage of this group')
    diffs = [rows[c, FTL][metric] - rows[c, rival][metric] for c in clips]
    sign = -1 if metric in LOWER else 1
    return {'wins': sum(sign * x > 0 for x in diffs), 'ties': diffs.count(0),
            'losses': sum(sign * x < 0 for x in diffs),
            'delta': sum(diffs) / len(clips)}


def omit_scenes(rows, clips):
    """Leave one source scene out, keeping the original set of methods fixed."""
    if len(set(map(scene, clips))) < 2:
        raise ValueError('At least two scenes are required')
    cohort = methods(clips)
    return {s: board(rows, [c for c in clips if scene(c) != s], cohort)[FTL]
            for s in sorted(set(map(scene, clips)))}


def order(b, metric):
    return sorted(b, key=lambda m: (b[m][metric]['rank'], NAMES[m]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subset = parser.add_mutually_exclusive_group()
    subset.add_argument('--group', choices=GROUPS, default='full')
    subset.add_argument('--clip', choices=FULL, metavar='ID', help='One clip ID from data/scores.csv')
    parser.add_argument('--metric', choices=METRICS, help='Show a single metric in rank order')
    parser.add_argument('--compare', choices=sorted(set(NAMES) - {FTL}))
    parser.add_argument('--leave-one-scene-out', action='store_true')
    parser.add_argument('--json', action='store_true', help='Machine-readable output')
    a = parser.parse_args()
    clips = (a.clip,) if a.clip else GROUPS[a.group]
    rows = load()
    b = board(rows, clips)
    metrics = [a.metric] if a.metric else list(METRICS)
    if a.compare and a.compare not in b:
        parser.error('This method is missing at least one requested input')
    if a.leave_one_scene_out and a.clip:
        parser.error('Cannot omit the only input')
    result = {'clips': clips, 'methods': list(b), 'metrics': {}}
    for k in metrics:
        result['metrics'][k] = {'best': 'low' if k in LOWER else 'high',
                                'scores': {m: b[m][k] for m in order(b, k)}}
        if a.compare:
            result['metrics'][k]['paired_ftl_vs_' + a.compare] = paired(rows, clips, a.compare, k)
    if a.leave_one_scene_out:
        result['ftl_omitting_each_scene'] = omit_scenes(rows, clips)
    if a.json:
        print(json.dumps(result, indent=2, default=float, allow_nan=False))
        return
    print(f'{len(clips)} inputs | {len(b)} methods | equal weight per input')
    for k in metrics:
        print(f'\n{METRICS[k]} ({"lower" if k in LOWER else "higher"} is better)')
        for m in order(b, k):
            print(f"  {b[m][k]['rank']:>2}  {NAMES[m]:<25} {b[m][k]['value']:.6f}")
        if a.compare:
            q = paired(rows, clips, a.compare, k)
            print(f"  FTL vs {NAMES[a.compare]}: {q['wins']} W, {q['ties']} T, "
                  f"{q['losses']} L, delta {q['delta']:+.6f}")
        if a.leave_one_scene_out:
            print('  FTL rank without each scene')
            for s, ranks in result['ftl_omitting_each_scene'].items():
                print(f"    {s:<18} {ranks[k]['rank']}")


if __name__ == '__main__':
    main()
