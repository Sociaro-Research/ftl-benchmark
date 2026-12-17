"""Re-measure a single 4K60 video against its paired AVT reference."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path
import statistics
import subprocess as sp

from rank import FTL, FULL, NAMES, load

TOLERANCE = {'psnr': 1e-5, 'psnr-y': 1e-5, 'psnr-hvs': 1e-5, 'ssim': 3e-6,
             'ms-ssim': 3e-6, 'vmaf': 1e-4, 'vmaf-neg': 1e-4, 'lpips-alex': 2e-6}


def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def verify_geometry(path, count):
    """Check every presentation timestamp and packet before measuring by index."""
    args = ['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries',
            'stream=width,height,pix_fmt,avg_frame_rate,color_range:packet=pts_time',
            '-of', 'json', str(path.resolve())]
    data = json.loads(sp.check_output(args))
    s = data['streams'][0]
    if (s['width'], s['height'], s['pix_fmt'], s['avg_frame_rate']) != (
            3840, 2160, 'yuv420p', '60/1'):
        raise ValueError(f'Expected a 4K60 8-bit 4:2:0 video in {path.name}')
    if s.get('color_range', 'tv') != 'tv':
        raise ValueError('Expected limited range')
    pts = sorted(float(p['pts_time']) for p in data['packets'])
    if len(pts) != count or any(abs(t - i / 60) > 0.001 for i, t in enumerate(pts)):
        raise ValueError(f'Unexpected length or time stamps in {path.name}')


def deviations(values, target):
    return {k: v - float(target[k]) for k, v in values.items()}


def within_tolerance(errors):
    return all(math.isfinite(e) and abs(e) <= TOLERANCE[k] for k, e in errors.items())


def measure(reference, video, n, threads, vmaf, subset):
    values = {}
    if subset != 'alex':
        from avt_video import compute, pooled
        values.update(pooled(compute(reference, video, n, threads, vmaf)))
    if subset != 'video':
        from avt_alex import Alex
        frame_scores = Alex(threads).score(reference, video, n)
        values['lpips-alex'] = statistics.fmean(frame_scores)
    return values


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--clip', choices=FULL, required=True)
    parser.add_argument('--reference', type=Path, required=True)
    parser.add_argument('--video', type=Path, required=True, help='Output to measure')
    parser.add_argument('--source', type=Path, help='Also check the input file digest')
    parser.add_argument('--method', choices=NAMES,
                        help='Check a specific registered output and its measured scores')
    parser.add_argument('--part', choices=['both', 'video', 'alex'], default='both')
    parser.add_argument('--threads', type=int, default=4)
    parser.add_argument('--vmaf', default='vmaf', help='Path to libvmaf CLI')
    args = parser.parse_args()
    if args.threads <= 0:
        parser.error('A positive thread count is required')
    rows = load()
    base = rows[args.clip, FTL]
    actual = rows.get((args.clip, args.method)) if args.method else None
    if args.method and not actual:
        parser.error('This method has no result for that clip')
    if digest(args.reference) != base['reference_sha256']:
        parser.error('Reference SHA-256 mismatch')
    if args.source and digest(args.source) != base['source_sha256']:
        parser.error('Input SHA-256 mismatch')
    output_hash = digest(args.video)
    if actual and output_hash != actual['output_sha256']:
        parser.error('Output digest differs. Omit --method to measure a new candidate.')
    n = int(base['frames'])
    extra = int(actual['extra_frames']) if actual else 0
    verify_geometry(args.reference, n)
    verify_geometry(args.video, n + extra)
    values = measure(args.reference, args.video, n, args.threads, args.vmaf, args.part)
    errors = deviations(values, actual) if actual else {}
    result = dict(clip=args.clip, method=args.method or 'candidate', frames=n,
                  excluded_tail=extra, source_verified=bool(args.source),
                  output_sha256=output_hash, scores=values, differences=errors)
    print(json.dumps(result, indent=2, allow_nan=False))
    if actual and not within_tolerance(errors):
        raise SystemExit('Mismatch. Check the FFmpeg/RGB, model and library versions.')


if __name__ == '__main__':
    main()
