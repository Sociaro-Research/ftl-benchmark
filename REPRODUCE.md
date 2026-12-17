# Reproduction guide

Choose the level of verification you need. The first two levels require only Python 3.11 or newer. No media or account credentials are needed.

## 1. Rebuild the rankings offline

Run these commands from the repository root.

```sh
python3 audit.py
python3 -m unittest -v
python3 tables.py --check
python3 rank.py --group full
python3 rank.py --group x3 --metric psnr-y --compare rhea
python3 rank.py --group x6 --metric ms-ssim --leave-one-scene-out
python3 rank.py --group pilot --json
python3 rank.py --clip daydreamer_av1_1280x720_q48
```

[audit.py](audit.py) checks file hashes, the 233 expected input and method combinations, frame counts, paired source identities, provenance, all new frame values and the LPIPS samples. [rank.py](rank.py) rejects missing rows, duplicate outputs and mismatched references. It prints a separate order for each metric. The `tables.py --check` command regenerates the overview in `README.md` and the tables in `RESULTS.md` in memory and checks both against the published text.

* [scores.csv](data/scores.csv) contains means, input, reference and output file digests, and the number of frames compared. Rows marked `avt` use the authors’ scores. Rows marked `sociaro` use additional runs measured by Sociaro.
* [frames.csv](data/frames.csv) contains the video scores from libvmaf for the 53 additional outputs. Index 0 is the first paired frame. Per-plane PSNR and PSNR-HVS are in dB. A literal `null` in the HVS column preserves libvmaf’s undefined value for a frame with no error. See the [zero-error rule](METHODS.md#eight-full-reference-metrics).
* [lpips.csv](data/lpips.csv) contains every LPIPS-Alex observation from the same 53 outputs. Index 0 is the first sample emitted by the 2 fps filter.
* [SHA256SUMS](data/SHA256SUMS) pins these files. The individual per-output SHA-256 values refer to the encoded files, including their containers.

## 2. Compare to the published source records online

```sh
python3 audit.py --online --raw
```

`--online` verifies the [AVT index](https://github.com/Telecommunication-Telemedia-Assessment/AVT-VQDB-UHD-1-VSR/blob/ceb52f7717d78b8639fa0cb2b499dde57e180cba/dataset.json) and checks 222 file digests from the [Hugging Face release](https://huggingface.co/datasets/benjaminherb/AVT-VQDB-UHD-1-VSR/tree/9c4d6d2bd72cbb2004fb2dee9e40a31725e48093). That is 36 inputs, six references and 180 archived neural outputs. `--raw` also streams the GitHub data archive and compares the authors’ per-video JSON files. The audit also checks the PSNR-HVS calculation against all 216 AVT video records. This includes the 36 interpolation controls, which do not enter any rank. Neither option requests any video.

The official files in `reference/` and their counterparts named `*.source.mkv` in `upscaled/` have distinct container hashes. The reference column uses the former. For all six scenes we checked the latter against the official SHA-256 after substituting its container header and tail. We also checked the byte positions of all video packets. The differences occur before the first packet and after the last packet.

## 3. Re-measure from decoded pixels

This level needs local video files. The example uses a publicly available control so anyone can check the pipeline. Obtain only the following two files from the original dataset, about 3.2 GB combined.

* [Daydreamer reference](https://huggingface.co/datasets/benjaminherb/AVT-VQDB-UHD-1-VSR/resolve/9c4d6d2bd72cbb2004fb2dee9e40a31725e48093/reference/daydreamer_original_3840x2160_q0.mkv)
* [Topaz Starlight Mini output](https://huggingface.co/datasets/benjaminherb/AVT-VQDB-UHD-1-VSR/resolve/9c4d6d2bd72cbb2004fb2dee9e40a31725e48093/upscaled/daydreamer_av1_1280x720_q48.starlightmini.mkv)

For an optional third check, pass the [720p AV1 input](https://huggingface.co/datasets/benjaminherb/AVT-VQDB-UHD-1-VSR/resolve/9c4d6d2bd72cbb2004fb2dee9e40a31725e48093/degraded/daydreamer_av1_1280x720_q48.decoded.mkv) using `--source`. The two-file example checks both supplied SHA-256 values against the ledger before measurement.

To use the second control, substitute `water_dcvcrt_640x360_q34` for the clip ID, `dove` for the method and these two files for the paths.

* [Water reference](https://huggingface.co/datasets/benjaminherb/AVT-VQDB-UHD-1-VSR/resolve/9c4d6d2bd72cbb2004fb2dee9e40a31725e48093/reference/water_original_3840x2160_q0.mkv)
* [DOVE output](https://huggingface.co/datasets/benjaminherb/AVT-VQDB-UHD-1-VSR/resolve/9c4d6d2bd72cbb2004fb2dee9e40a31725e48093/upscaled/water_dcvcrt_640x360_q34.dove.mkv)

### Video pass

Use a Unix environment with `/dev/fd`, FFmpeg, ffprobe and the [pinned Netflix libvmaf CLI](https://github.com/Netflix/vmaf/tree/2b2cf9c175a818ad4fdf8faf74463e2b72eb9335/libvmaf) with floating-point features enabled. The measured environment used FFmpeg and ffprobe 8.1.2 on arm64, Meson 1.8.4 and Ninja 1.13.0. The archive's exact libvmaf commit identifies itself as 3.0.0 when built without Git metadata.

One way to build the command-line tool in a separate directory, with the [build prerequisites](https://github.com/Netflix/vmaf/blob/2b2cf9c175a818ad4fdf8faf74463e2b72eb9335/libvmaf/README.md) installed, is shown below.

```sh
git clone https://github.com/Netflix/vmaf.git vmaf-source
git -C vmaf-source checkout --detach 2b2cf9c175a818ad4fdf8faf74463e2b72eb9335
meson setup vmaf-build vmaf-source/libvmaf --buildtype=release \
  -Denable_tests=false -Denable_docs=false -Denable_float=true -Ddefault_library=static
meson compile -C vmaf-build
python3 measure.py --clip daydreamer_av1_1280x720_q48 --method starlightmini \
  --reference daydreamer_original_3840x2160_q0.mkv \
  --video daydreamer_av1_1280x720_q48.starlightmini.mkv \
  --part video --vmaf ./vmaf-build/tools/vmaf
```

### LPIPS-Alex pass

Use a dedicated Python environment with [requirements.txt](requirements.txt). The run used Python 3.12.11 on CPU. [LPIPS](https://github.com/richzhang/PerceptualSimilarity) uses pretrained AlexNet and its v0.1 calibration file. The backbone may be downloaded automatically on first use.

Set `FFMPEG_RGB` to an FFmpeg 7.1 x86-64 executable for the color conversion step. The measured run used the Intel macOS build in [imageio-ffmpeg 0.6.0](https://pypi.org/project/imageio-ffmpeg/0.6.0/#files) under Rosetta. The program on your PATH handles the HEVC or H.264 decode. On other platforms start with the supplied public control. Different RGB conversion paths can have a measurable effect even if the YUV values agree.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
export FFMPEG_RGB=/path/to/ffmpeg-7.1-x86_64
python measure.py --clip daydreamer_av1_1280x720_q48 --method starlightmini \
  --reference daydreamer_original_3840x2160_q0.mkv \
  --video daydreamer_av1_1280x720_q48.starlightmini.mkv --part alex
```

| Dependency used for the published LPIPS measurements | SHA-256 |
| --- | --- |
| FFmpeg 7.1 Intel macOS binary | `4a4a968b98859588e98500ae25973d80a5ca5eed0724222b9f76360dcb72a001` |
| AlexNet backbone, `alexnet-owt-7be5be79.pth` | `7be5be791159472b1fbf3c69796f7cb30dca7ad8466c2df70058c37116cdee02` |
| LPIPS v0.1, `alex.pth` | `df73285e35b22355a2df87cdb6b70b343713b667eddbda73e1977e0c860835c0` |

Omit `--part` to perform both passes. To measure a new candidate on one of the inputs, omit `--method` and supply the candidate as `--video`. It must have the complete reference frame count, 4K geometry and matching 60 fps timestamps. The tool reports its values without changing the tables.

**Limits of verification.** The 53 additional outputs are identified by their hashes. The repository does not redistribute videos, model weights, proprietary engines or API credentials. Checking those results from pixels requires the matching files. A hash can verify that you have the same encoded file. It cannot demonstrate how the file was generated. Re-running a provider today may produce a different file.
