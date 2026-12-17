"""Measure AVT's full-reference video columns through the libvmaf CLI on Unix."""
from __future__ import annotations

import json
import math
from pathlib import Path
import statistics
import subprocess as sp
import tempfile

KEYS = {'psnr-y': 'psnr_y', 'psnr-hvs': 'psnr_hvs', 'ssim': 'float_ssim',
        'ms-ssim': 'float_ms_ssim', 'vmaf': 'vmaf', 'vmaf-neg': 'vmaf_neg'}


def y4m(path, n):
    return sp.Popen(['ffmpeg', '-xerror', '-nostdin', '-v', 'error', '-threads', '3',
                     '-i', str(Path(path).resolve()), '-map', '0:v:0', '-frames:v', str(n),
                     '-fps_mode', 'passthrough', '-pix_fmt', 'yuv420p', '-threads', '1',
                     '-f', 'yuv4mpegpipe', '-'], stdout=sp.PIPE)


def matching_frames(reference, output, indices):
    """Require a byte-for-byte match before interpreting undefined PSNR-HVS."""
    if not indices:
        return
    selected = set(indices)
    end = max(selected) + 1
    with y4m(reference, end) as a, y4m(output, end) as b:
        for pipe in (a.stdout, b.stdout):
            if not pipe.readline().startswith(b'YUV4MPEG2 '):
                raise ValueError('Missing Y4M header')
        length = 3840 * 2160 * 3 // 2
        for index in range(end):
            for pipe in (a.stdout, b.stdout):
                if not pipe.readline().startswith(b'FRAME'):
                    raise ValueError('Missing Y4M frame')
            x, y = a.stdout.read(length), b.stdout.read(length)
            if len(x) != length or len(y) != length:
                raise ValueError('Incomplete Y4M image')
            if index in selected and x != y:
                raise ValueError(f'PSNR-HVS missing on a non-identical frame at {index}')
        if a.wait() or b.wait():
            raise RuntimeError('FFmpeg failed during PSNR-HVS check')


def compute(reference, output, frames, threads=6, vmaf='vmaf'):
    # No subsampling. Feed paired decoded frames in order, without writing Y4M files.
    with tempfile.TemporaryDirectory() as root, y4m(reference, frames) as a, y4m(output, frames) as b:
        target = Path(root) / 'metrics.json'
        readers = (a.stdout.fileno(), b.stdout.fileno())
        cmd = [vmaf, '--reference', f'/dev/fd/{readers[0]}',
               '--distorted', f'/dev/fd/{readers[1]}', '--output', str(target), '--json',
               '--model', 'version=vmaf_4k_v0.6.1:name=vmaf',
               '--model', 'version=vmaf_4k_v0.6.1neg:name=vmaf_neg',
               '--feature', 'psnr', '--feature', 'psnr_hvs', '--feature', 'float_ssim',
               '--feature', 'float_ms_ssim', '--threads', str(threads)]
        with sp.Popen(cmd, pass_fds=readers, stdout=sp.DEVNULL) as metric:
            a.stdout.close()
            b.stdout.close()
            if metric.wait() != 0:
                raise RuntimeError('libvmaf failed')
        if a.wait() or b.wait():
            raise RuntimeError('FFmpeg failed')
        result = json.loads(target.read_text())
    if [f['frameNum'] for f in result['frames']] != list(range(frames)):
        raise ValueError('Missing or unordered frames')
    missing = [f['frameNum'] for f in result['frames'] if f['metrics']['psnr_hvs'] is None]
    matching_frames(reference, output, missing)
    return result


def hvs_frame(metrics):
    """Match the AVT index on zero-error frames. Do not mask arbitrary gaps."""
    value = metrics['psnr_hvs']
    if value is not None and math.isfinite(value):
        return value
    if (value is None and
            all(metrics[k] == 60.0 for k in ('psnr_y', 'psnr_cb', 'psnr_cr')) and
            metrics['float_ssim'] == metrics['float_ms_ssim'] == 1.0 and
            all(metrics.get('psnr_hvs_' + plane) is None for plane in ('y', 'cb', 'cr'))):
        return 60.0
    raise ValueError('Undefined PSNR-HVS without the AVT zero-error signature')


def hvs_mean(data):
    return statistics.fmean(hvs_frame(frame['metrics']) for frame in data['frames'])


def pooled(data):
    means = {k: v['mean'] for k, v in data['pooled_metrics'].items()}
    # AVT's PSNR column combines three pooled dB values.
    values = {k: means[v] for k, v in KEYS.items() if k != 'psnr-hvs'}
    values['psnr-hvs'] = hvs_mean(data)
    values['psnr'] = (6 * means['psnr_y'] + means['psnr_cb'] + means['psnr_cr']) / 8
    if not all(x is not None and math.isfinite(x) for x in values.values()):
        raise ValueError('Missing or non-finite score')
    return values
