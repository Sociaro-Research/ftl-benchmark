"""Audit scores locally and optionally cross-check AVT's own repositories."""
from __future__ import annotations

import argparse
import csv
from collections import defaultdict
import hashlib
import json
import math
import statistics
import tarfile
from urllib.request import urlopen

from avt_video import hvs_frame, hvs_mean
from rank import ARCHIVE, DATA, METRICS, load, scene

AVT_REPO = 'Telecommunication-Telemedia-Assessment/AVT-VQDB-UHD-1-VSR'
REF = 'ceb52f7717d78b8639fa0cb2b499dde57e180cba'
INDEX_SHA = '06393814d3fab495b0f23965adad5535cc1e94ea4cbef09873e90a8e97088223'
MEDIA_REF = '9c4d6d2bd72cbb2004fb2dee9e40a31725e48093'
HUB = 'benjaminherb/AVT-VQDB-UHD-1-VSR'
FIELDS = ['psnr_y', 'psnr_cb', 'psnr_cr', 'psnr_hvs', 'float_ssim', 'float_ms_ssim',
          'vmaf', 'vmaf_neg']
NAMES = {'psnr-y': 'psnr_y', 'psnr-hvs': 'psnr_hvs', 'ssim': 'float_ssim',
         'ms-ssim': 'float_ms_ssim', 'vmaf': 'vmaf', 'vmaf-neg': 'vmaf_neg'}


def require(test, message):
    if not test:
        raise ValueError(message)


def verify_files(root=DATA.parent):
    checked = set()
    for line in (root / 'SHA256SUMS').read_text().splitlines():
        expected, name = line.split('  ')
        require(name in {'scores.csv', 'frames.csv', 'lpips.csv'} and name not in checked,
                f'Unexpected file {name}')
        with (root / name).open('rb') as f:
            require(hashlib.file_digest(f, 'sha256').hexdigest() == expected, f'Hash error {name}')
        checked.add(name)
    require(len(checked) == 3, 'Incomplete manifest')


def check_samples(rows, root=DATA.parent):
    keys = {key for key, row in rows.items() if row['origin'] == 'sociaro'}
    counts = {}
    for filename, fields in [('frames.csv', FIELDS), ('lpips.csv', ['lpips-alex'])]:
        grouped = defaultdict(list)
        with (root / filename).open(encoding='utf-8', newline='') as f:
            reader = csv.DictReader(f)
            require(reader.fieldnames == ['clip', 'method', 'index', *fields], 'Unexpected columns')
            for item in reader:
                key = item['clip'], item['method']
                require(key in keys and None not in item and int(item['index']) == len(grouped[key]),
                        f'Unexpected or unordered observation {key}')
                if filename == 'frames.csv' and item['psnr_hvs'] == 'null':
                    frame = {k: float(item[k]) for k in fields if k != 'psnr_hvs'}
                    item['psnr_hvs'] = hvs_frame(dict(frame, psnr_hvs=None))
                values = [float(item[k]) for k in fields]
                require(all(math.isfinite(x) for x in values), f'Non-finite score {key}')
                grouped[key].append(values)
        require(set(grouped) == keys, f'Missing or extra outputs in {filename}')
        counts[filename] = sum(map(len, grouped.values()))
        for key, series in grouped.items():
            n = int(rows[key]['frames'])
            means = dict(zip(fields, map(statistics.fmean, zip(*series)), strict=True))
            if filename == 'frames.csv':
                require(len(series) == n, f'Incorrect frame count {key}')
                scores = {k: means[v] for k, v in NAMES.items()}
                scores['psnr'] = (6 * means['psnr_y'] + means['psnr_cb'] + means['psnr_cr']) / 8
                # libvmaf rounds both the frame and pooled JSON fields to six decimals.
                tol = 1.01e-6
            else:
                require(len(series) == round(n / 30), f'Incorrect sample count {key}')
                scores = means
                tol = 1e-12
            for k, value in scores.items():
                limit = 1e-10 if k == 'psnr-hvs' else tol
                require(abs(value - float(rows[key][k])) <= limit, f'Pooling error {key} {k}')
    return counts


def source_index():
    url = f'https://raw.githubusercontent.com/{AVT_REPO}/{REF}/dataset.json'
    with urlopen(url, timeout=60) as r:
        content = r.read()
    require(hashlib.sha256(content).hexdigest() == INDEX_SHA, 'AVT index digest mismatch')
    return {x['name']: x for x in json.loads(content)}


def check_index(rows, archive=None):
    if archive is None:
        archive = source_index()
    seen = 0
    for (clip, method), row in rows.items():
        if method not in ARCHIVE:
            continue
        src = archive[f'{clip}.{method}']
        require(src['degraded'].removesuffix('.decoded') == clip, f'Wrong input {clip}')
        for k in METRICS:
            require(abs(src[k] - float(row[k])) < 1e-10, f'Index mismatch {clip} {method} {k}')
        seen += 1
    require(seen == 180, 'Missing AVT controls')
    return seen


def check_media(rows):
    url = f'https://huggingface.co/api/datasets/{HUB}/revision/{MEDIA_REF}?blobs=true'
    with urlopen(url, timeout=60) as r:
        data = json.load(r)
    require(data['sha'] == MEDIA_REF, 'Hugging Face returned a different revision')
    files = {f['rfilename']: f['lfs']['sha256'] for f in data['siblings'] if f.get('lfs')}
    used = set()
    for (clip, method), r in rows.items():
        pairs = [(f'degraded/{clip}.decoded.mkv', 'source_sha256'),
                 (f'reference/{scene(clip)}_original_3840x2160_q0.mkv', 'reference_sha256')]
        if method in ARCHIVE:
            pairs.append((f'upscaled/{clip}.{method}.mkv', 'output_sha256'))
        for path, key in pairs:
            require(files.get(path) == r[key], f'Media hash mismatch {path}')
            used.add(path)
    require(len(used) == 222, 'Expected 36 sources, 6 references and 180 archived outputs')
    return len(used)


def check_raw(rows, archive_index=None):
    # Read JSON directly from the pinned public archive. Never extract files to disk.
    if archive_index is None:
        archive_index = source_index()
    # The complete archive includes a non-neural baseline. Use it only to
    # validate the PSNR-HVS rule, including the three matching black frames.
    hvs_checks = {f'metrics/vmaf/{name}.vmaf.json': r['psnr-hvs']
                  for name, r in archive_index.items()}
    require(len(hvs_checks) == 216, 'Unexpected number of AVT video records')
    zero_frames = 0
    expected = {}
    for (clip, method), r in rows.items():
        if method in ARCHIVE:
            for k in ('vmaf', 'lpips-alex'):
                expected[f'metrics/{k}/{clip}.{method}.{k}.json'] = (k, r)
    count = 0
    url = f'https://codeload.github.com/{AVT_REPO}/tar.gz/{REF}'
    with urlopen(url, timeout=180) as stream, tarfile.open(fileobj=stream, mode='r|gz') as archive:
        for member in archive:
            path = member.name.partition('/')[2]
            if path not in expected and path not in hvs_checks:
                continue
            require(member.isfile() and member.size < 10_000_000, 'Unexpected archive entry')
            j = json.load(archive.extractfile(member))
            if path in hvs_checks:
                zero_frames += sum(f['metrics']['psnr_hvs'] is None for f in j['frames'])
                require(abs(hvs_mean(j) - hvs_checks.pop(path)) < 1e-10, f'PSNR-HVS {path}')
            if path not in expected:
                continue
            k, row = expected.pop(path)
            n = int(row['frames'])
            if k == 'lpips-alex':
                require(j['lpips_version'] == '0.1' and j['net'] == 'alex' and j['fps'] == 2, path)
                require(len(j['frame_distances']) == j['num_frames'] == round(n / 30), path)
                require(abs(statistics.fmean(j['frame_distances']) - float(row[k])) < 1e-9, path)
            else:
                require(j['version'] == '2b2cf9c', path)
                require([f['frameNum'] for f in j['frames']] == list(range(n)), path)
                means = {k: w['mean'] for k, w in j['pooled_metrics'].items()}
                for key, field in NAMES.items():
                    measured = hvs_mean(j) if key == 'psnr-hvs' else means[field]
                    require(abs(measured - float(row[key])) < 1e-9, f'{path} {field}')
                total = (6 * means['psnr_y'] + means['psnr_cb'] + means['psnr_cr']) / 8
                require(abs(total - float(row['psnr'])) < 1e-6, path)
            count += 1
    require(not expected and count == 360, 'Missing measurement files')
    require(not hvs_checks and zero_frames == 3, 'Unexpected PSNR-HVS coverage')
    print('Verified 216 AVT PSNR-HVS means including', zero_frames, 'zero-error frames')
    return count


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--online', action='store_true', help='Check GitHub and Hugging Face metadata')
    parser.add_argument('--raw', action='store_true', help='Check the 360 AVT result JSON files online')
    args = parser.parse_args()
    verify_files()
    rows = load()
    print('Verified locally', len(rows), 'rows and', check_samples(rows))
    index = source_index() if args.online or args.raw else None
    if args.online:
        print('Verified AVT controls', check_index(rows, index), 'and media digests', check_media(rows))
    if args.raw:
        print('Verified AVT raw neural result files', check_raw(rows, index))


if __name__ == '__main__':
    main()
