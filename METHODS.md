# Measurement protocol

This is a retrospective, vendor-run comparison by Sociaro on [AVT-VQDB-UHD-1-VSR](https://github.com/Telecommunication-Telemedia-Assessment/AVT-VQDB-UHD-1-VSR). The file hashes in the [score ledger](data/scores.csv) identify the exact outputs we tested. The AVT authors did not test or endorse FTL. Their [QoMEX paper](https://doi.org/10.1109/QoMEX69967.2026.11618341) evaluates quality metrics using a separate human study. These tables contain objective scores only. They do not predict audience preferences.

## Matched inputs

The source collection contains six distinct 4K60 scenes. Each has two input sizes and three degradations. Every row points to one of **36 inputs** and its own pristine 3840 × 2160 reference. Frames are 8-bit 4:2:0 at 60 fps. All scores refer to reconstructed 4K video. The source of each input is the decoded file from the [official AVT release](https://huggingface.co/datasets/benjaminherb/AVT-VQDB-UHD-1-VSR/tree/9c4d6d2bd72cbb2004fb2dee9e40a31725e48093).

| Input | Scale | Uncompressed | AV1 | DCVC-RT |
| --- | ---: | --- | --- | --- |
| 1280 × 720 | 3× | q0 | q48 | q42 |
| 640 × 360 | 6× | q0 | q54 | q34 |

| Scene | Paired frames | LPIPS samples |
| --- | ---: | ---: |
| Big Buck Bunny | 600 | 20 |
| Daydreamer | 480 | 16 |
| Giftmord | 480 | 16 |
| Sparks15 | 480 | 16 |
| Vegetables | 600 | 20 |
| Water | 599 | 20 |

The comparison includes neural methods. The standalone interpolation baseline is outside this scope. The study's Starlight Mini 6× path includes a preliminary resize to 540p, as described in the [original methods section](https://arxiv.org/abs/2605.25940#S2). The three additional 3× tests of the newer Topaz models used direct 720p inputs.

## Provenance

| Source | Coverage | Method |
| --- | ---: | --- |
| AVT | 5 × 36 | Published scores for DOVE, Topaz Rhea, SCST, SeedVR2 and Topaz Starlight Mini. [Pinned index](https://github.com/Telecommunication-Telemedia-Assessment/AVT-VQDB-UHD-1-VSR/blob/ceb52f7717d78b8639fa0cb2b499dde57e180cba/dataset.json) and [raw measurements](https://github.com/Telecommunication-Telemedia-Assessment/AVT-VQDB-UHD-1-VSR/tree/ceb52f7717d78b8639fa0cb2b499dde57e180cba/metrics). |
| Sociaro | 36 | FTL Pro Fidelity mode, 2160p, native 60 fps, 8-bit HEVC, CQ 15. All 36 inputs used the same settings. |
| Sociaro | 3 + 3 | Topaz Starlight 2.7 and Starlight Fast 3 via [fal](https://fal.ai/models/topaz/upscale/video/generative/api), factor 3, 60 fps. All six delivered files are 8-bit HEVC. |
| Sociaro | 6 + 5 | Pruna P-Video-Upscale with target 4K, 60 fps, Turbo enabled or disabled. All 11 delivered files are 8-bit H.264. Standard has no successful result for Water. |

The five archive methods and the newer API tests have different version dates and delivery codecs. We measure the files as delivered, so codec and preprocessing choices can affect results. No second encode, manual alignment, brightness corrections, sharpening or crop selection is applied in the scoring scripts. Audio is ignored.

We did not generate 36 new outputs from every vendor. A method participates in a table only if it has every selected input. Missing runs never become zeros. The four additional API configurations have these overlapping samples.

| Group | Input IDs |
| --- | --- |
| `pilot` | `daydreamer_av1_1280x720_q48`, `sparks15_dcvcrt_1280x720_q42`, `giftmord_original_1280x720_q0` |
| `pruna5` | Pilot plus `bigbuckbunny_original_640x360_q0`, `vegetables_av1_640x360_q54` |
| `pruna6` | The five above plus `water_dcvcrt_640x360_q34` |

The pilot comprises three different scenes, each with a different degradation. Its sample size and composition prohibit generalizing the observed ranks to all clips or isolating a codec effect.

## Eight full-reference metrics

This is a subset of the study's metrics. See the [historical VQCheck video settings](https://github.com/benjaminherb/VQTools/blob/1dfd5862a7e2425f3a44e02ed3739a60f0e6a685/metrics/ffmpeg.py), [LPIPS routine](https://github.com/benjaminherb/VQTools/blob/1dfd5862a7e2425f3a44e02ed3739a60f0e6a685/metrics/lpips.py) and [frame extraction](https://github.com/benjaminherb/VQTools/blob/1dfd5862a7e2425f3a44e02ed3739a60f0e6a685/metrics/utils.py). The study reports many other measures. We used the full-frame 4K libvmaf pass plus LPIPS-Alex because both have public per-video records against which to validate our implementation. Each column has a counterpart in the authors’ index. Measures such as DISTS, CVQA-FR and subjective mean opinion scores are outside this comparison. The table does not measure flicker or motion stability separately.

| Column | Direction | Meaning and computation |
| --- | :---: | --- |
| PSNR | ↑ | Weighted mean of the three per-plane dB scores. Use `(6 × Y + Cb + Cr) / 8` on pooled dB values. |
| PSNR-Y | ↑ | Peak signal-to-noise ratio on luma, measured in dB over the full frame. |
| PSNR-HVS | ↑ | libvmaf's perceptually weighted PSNR. Arithmetic mean of the per-frame dB values, with the zero-error rule below. |
| SSIM | ↑ | Structural similarity from `float_ssim`. |
| MS-SSIM | ↑ | Multiscale structural similarity from `float_ms_ssim`. |
| VMAF | ↑ | 4K model `vmaf_4k_v0.6.1`. |
| VMAF NEG | ↑ | 4K model `vmaf_4k_v0.6.1neg`, with enhancement gain suppressed. |
| LPIPS-Alex | ↓ | LPIPS v0.1 with the AlexNet backbone. A smaller feature distance indicates greater similarity. |

**Video pass.** Pair full frames in presentation order, beginning at frame zero. [measure.py](measure.py) checks resolution, rate, count and timestamps. For each of the five Pruna Standard results we use the first N frames and exclude its one extra trailing frame. No per-method offset search is performed. Decode into limited-range YUV420p and feed both streams to [libvmaf 2b2cf9c](https://github.com/Netflix/vmaf/tree/2b2cf9c175a818ad4fdf8faf74463e2b72eb9335) through pipes. [avt_video.py](avt_video.py) uses the pooled arithmetic means for PSNR, PSNR-Y, SSIM, MS-SSIM and both VMAFs. These pooled values and the means of individually rounded JSON frame values can differ by about one unit in the sixth decimal place.

**PSNR-HVS and identical frames.** We reproduced all 216 PSNR-HVS values in the authors’ index to within 0.0000000001 dB using the arithmetic mean of the individual JSON frame values. On three Vegetables outputs of the interpolation baseline, the first frame has zero error. In the [AV1 record](https://github.com/Telecommunication-Telemedia-Assessment/AVT-VQDB-UHD-1-VSR/blob/ceb52f7717d78b8639fa0cb2b499dde57e180cba/metrics/vmaf/vegetables_av1_1280x720_q48.lanczos.vmaf.json), the PSNR-HVS frame value and pooled mean are `null`. For this output, the other 599 frame values average 39.5835508280 dB. The [published mean](https://github.com/Telecommunication-Telemedia-Assessment/AVT-VQDB-UHD-1-VSR/blob/ceb52f7717d78b8639fa0cb2b499dde57e180cba/dataset.json) across 600 frames is 39.6175782433 dB. Solving for the first frame gives 60 dB to within rounding. The other two cases give the same value. This is an empirical reconstruction of the authors’ aggregation. The interpolation baseline serves only as a control and is excluded from all rankings.

For any method we retain `null` in the frame CSV. The calculation uses 60 dB only when all three conventional PSNR channels give 60 dB, both structural similarity scores equal 1 and the per-plane HVS measurements are undefined. Other undefined values cause the measurement to fail. We compared the decoded YUV bytes of the reference and the output for every such frame in our 53 files. The pixel-level measurement tool repeats this byte comparison for any such frame. We keep every paired frame and retain all finite HVS values.

**Perceptual pass.** [avt_alex.py](avt_alex.py) applies FFmpeg's `fps=2` filter at full resolution, following VQCheck. Selecting frame zero and then every 30th frame gives a different result. Preserve the signaled input color matrix for each video. Untagged video follows FFmpeg's default conversion. The reference and some archived videos are untagged. This behavior is part of the measurement protocol and can affect LPIPS. The test used FFmpeg 7.1 x86-64 for YUV-to-RGB conversion. Different swscale implementations can change the answer. We confirmed the RGB pipe and VQCheck-style PNG decoding were byte-identical on the first Daydreamer sample for the reference, one archive control, FTL and all four additional configurations. Scale RGB to [−1, 1], then take the arithmetic mean of the per-frame LPIPS distances.

## Validation

The reproduction control is [Daydreamer AV1 720p, Starlight Mini](https://github.com/Telecommunication-Telemedia-Assessment/AVT-VQDB-UHD-1-VSR/blob/ceb52f7717d78b8639fa0cb2b499dde57e180cba/metrics/vmaf/daydreamer_av1_1280x720_q48.starlightmini.vmaf.json). The [LPIPS record](https://github.com/Telecommunication-Telemedia-Assessment/AVT-VQDB-UHD-1-VSR/blob/ceb52f7717d78b8639fa0cb2b499dde57e180cba/metrics/lpips-alex/daydreamer_av1_1280x720_q48.starlightmini.lpips-alex.json) contains 16 samples. The video pass used all 480 frames. This control was used to verify the implementation, including the 4K VMAF model and RGB conversion.

| Metric | AVT | Local CPU |
| --- | ---: | ---: |
| PSNR | 34.7345845 | 34.7345845 |
| PSNR-Y | 33.276526 | 33.276526 |
| PSNR-HVS | 29.18656277 | 29.18656269 |
| SSIM | 0.949703 | 0.949703 |
| MS-SSIM | 0.916952 | 0.916951 |
| VMAF | 53.013535 | 53.013535 |
| VMAF NEG | 50.558085 | 50.558085 |
| LPIPS-Alex | 0.48643963 | 0.48643969 |

A second control **used the same settings without recalibration**. We checked [DOVE on Water at 6×](https://github.com/Telecommunication-Telemedia-Assessment/AVT-VQDB-UHD-1-VSR/blob/ceb52f7717d78b8639fa0cb2b499dde57e180cba/metrics/vmaf/water_dcvcrt_640x360_q34.dove.vmaf.json), covering a different method, codec, scale, duration and scene. The pass measured 599 frames and [20 LPIPS samples](https://github.com/Telecommunication-Telemedia-Assessment/AVT-VQDB-UHD-1-VSR/blob/ceb52f7717d78b8639fa0cb2b499dde57e180cba/metrics/lpips-alex/water_dcvcrt_640x360_q34.dove.lpips-alex.json).

| Metric | AVT | Local CPU |
| --- | ---: | ---: |
| PSNR | 30.684182875 | 30.684182875 |
| PSNR-Y | 27.217876 | 27.217876 |
| PSNR-HVS | 23.14772011 | 23.14772008 |
| SSIM | 0.804666 | 0.804666 |
| MS-SSIM | 0.761407 | 0.761404 |
| VMAF | 47.114437 | 47.114437 |
| VMAF NEG | 44.832729 | 44.832729 |
| LPIPS-Alex | 0.546309330 | 0.546309325 |

These controls validate the measurement implementation on public examples. They do not authenticate the additional providers’ video files. Small differences in floating-point calculations can matter when scores are close.

The archive index has a frame-count inconsistency for ten neural Sparks15 rows. It reports 279 frames, while the paired [video](https://github.com/Telecommunication-Telemedia-Assessment/AVT-VQDB-UHD-1-VSR/blob/ceb52f7717d78b8639fa0cb2b499dde57e180cba/metrics/vmaf/sparks15_dcvcrt_1280x720_q42.rhea.vmaf.json) and [LPIPS](https://github.com/Telecommunication-Telemedia-Assessment/AVT-VQDB-UHD-1-VSR/blob/ceb52f7717d78b8639fa0cb2b499dde57e180cba/metrics/lpips-alex/sparks15_dcvcrt_1280x720_q42.rhea.lpips-alex.json) records contain 480 frames and 16 samples. We keep the original metric values and report the number of frames actually evaluated. All 180 neural archive rows were checked against both of their measurement files.

## Interpreting places

1. Average each metric separately over the same list of inputs for each method. Every input has equal weight regardless of duration.
2. Sort the **unrounded** means in the specified direction. The best value has place 1. Exact ties share a place. A rank of 1 in a column does not imply a win on every input.
3. For paired counts, compare unrounded individual clip values. For scene sensitivity, leave each scene out in turn while holding the set of methods fixed.
4. Multiple PSNR columns share information. The two SSIM columns and both VMAFs are also related. Counting wins is descriptive. There is no overall score, statistical significance claim, or human preference ranking.

A difference of a few thousandths may vanish with new scenes or different encodes. The 36 inputs are variants of six scenes. These data were also consulted during FTL development. This retrospective comparison applies to these files and this FTL profile. See the [paper's analysis of metric limitations](https://arxiv.org/abs/2605.25940) for sensitivity to small spatial shifts and sharpening.
