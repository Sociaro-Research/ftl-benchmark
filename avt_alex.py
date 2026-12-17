"""Reproduce the 2 fps LPIPS-Alex column of the AVT comparison on CPU."""
from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess as sp

import numpy as np
import torch
import lpips


def sample(video: Path, count: int):
    # Split the VQCheck pipeline before RGB conversion. The decoder selects
    # frames with FFmpeg's fps filter, the second binary performs swscale.
    # This permits native HEVC decoding and a pinned x86-64 RGB conversion.
    video = str(video.resolve())
    meta = json.loads(sp.check_output([
        'ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries',
        'stream=width,height,pix_fmt,color_space,color_range', '-of', 'json',
        video]))['streams'][0]
    if (meta['width'], meta['height'], meta['pix_fmt']) != (3840, 2160, 'yuv420p'):
        raise ValueError('Expected UHD, 8-bit, 4:2:0')
    if meta.get('color_range', 'tv') != 'tv':
        raise ValueError('Expected limited range')
    matrix = meta.get('color_space', 'unknown')
    if matrix not in ('bt709', 'unknown', 'bt470bg', 'smpte170m'):
        raise ValueError(f'Unsupported color matrix {matrix}')
    color = [] if matrix == 'unknown' else ['-colorspace', matrix]
    decode = ['ffmpeg', '-v', 'error', '-xerror', '-nostdin', '-threads', '3',
              '-i', video, '-map', '0:v:0', '-filter_threads', '1',
              '-vf', f'trim=end_frame={count},fps=2', '-threads', '1',
              '-pix_fmt', 'yuv420p', '-f', 'rawvideo', '-']
    convert = [os.getenv('FFMPEG_RGB', 'ffmpeg'), '-v', 'error', '-xerror', '-nostdin',
               '-f', 'rawvideo', '-pixel_format', 'yuv420p', '-video_size', '3840x2160',
               '-framerate', '2', '-color_range', 'tv', *color, '-i', '-',
               '-filter_threads', '1', '-pix_fmt', 'rgb24', '-threads', '1',
               '-f', 'rawvideo', '-']
    with sp.Popen(decode, stdout=sp.PIPE) as src, \
            sp.Popen(convert, stdin=src.stdout, stdout=sp.PIPE) as rgb:
        src.stdout.close()
        size = 3840 * 2160 * 3
        for _ in range(round(count / 30)):
            frame = rgb.stdout.read(size)
            if len(frame) != size:
                raise ValueError('Short RGB frame')
            yield np.frombuffer(frame, dtype=np.uint8).reshape(2160, 3840, 3)
        if rgb.stdout.read(1):
            raise ValueError('Additional samples')
        if rgb.wait() or src.wait():
            raise RuntimeError('FFmpeg could not decode or convert input')


class Alex:
    def __init__(self, threads=3):
        torch.set_num_threads(threads)
        self.model = lpips.LPIPS(net='alex', version='0.1', verbose=False).cpu().eval()

    @staticmethod
    def tensor(frame):
        # LPIPS im2tensor uses a float64 division then casts to float32.
        # A 256-entry lookup table avoids creating a double-precision UHD copy.
        lookup = (np.arange(256, dtype=np.float64) / 127.5 - 1).astype(np.float32)
        return torch.from_numpy(lookup[frame]).permute(2, 0, 1).unsqueeze(0)

    @torch.inference_mode()
    def score(self, reference, output, frames):
        values = []
        for a, b in zip(sample(reference, frames), sample(output, frames), strict=True):
            values.append(float(self.model(self.tensor(a), self.tensor(b)).item()))
        if len(values) != round(frames / 30) or not np.isfinite(values).all():
            raise ValueError('Invalid LPIPS samples')
        return values
