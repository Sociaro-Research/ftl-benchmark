# FTL Pro Fidelity mode on AVT video

Sociaro measured **eight objective metrics** for video upscaling to 3840 × 2160 at 60 fps. This is a vendor-run comparison using the [AVT dataset](https://github.com/Telecommunication-Telemedia-Assessment/AVT-VQDB-UHD-1-VSR) and selected metrics from its [QoMEX 2026 study](https://doi.org/10.1109/QoMEX69967.2026.11618341). Sociaro computed the places below. The study did not evaluate FTL.

[All result tables](RESULTS.md) · [Methodology](METHODS.md) · [Reproduce the scores](REPRODUCE.md) · [Per-video CSV](data/scores.csv) · [Official AVT files](https://huggingface.co/datasets/benjaminherb/AVT-VQDB-UHD-1-VSR)

## Two comparison groups

**36 inputs, six methods.** Every combination of six scenes, two resolutions and three degradations. FTL is compared with DOVE, Topaz Rhea, SCST, SeedVR2 and Topaz Starlight Mini. FTL had the highest mean for PSNR, PSNR-Y, PSNR-HVS, SSIM, MS-SSIM, and VMAF NEG. FTL placed fourth on VMAF and fifth on LPIPS-Alex.

**Three 720p inputs, ten methods.** This smaller, overlapping set also includes Pruna Standard, Pruna Turbo, Topaz Starlight 2.7 and Topaz Starlight Fast 3. These four additional methods do not have full coverage of the 36 inputs.

| Metric | FTL · 36 inputs | Place | Best other method · 36 | FTL · 3 inputs | Place | Best other method · 3 |
| --- | ---: | ---: | --- | ---: | ---: | --- |
| PSNR ↑ | 36.3994 | **1/6** | Topaz Rhea · 35.8032 | 35.9487 | **1/10** | Topaz Rhea · 35.7973 |
| PSNR-Y ↑ | 34.7305 | **1/6** | Topaz Rhea · 34.1041 | 34.5088 | **1/10** | Topaz Rhea · 34.2932 |
| PSNR-HVS ↑ | 30.8981 | **1/6** | Topaz Rhea · 30.3599 | 30.6800 | **1/10** | Topaz Rhea · 30.6626 |
| SSIM ↑ | 0.951937 | **1/6** | Topaz Rhea · 0.948550 | 0.960686 | **1/10** | Topaz Rhea · 0.960187 |
| MS-SSIM ↑ | 0.925997 | **1/6** | Topaz Rhea · 0.921708 | 0.933470 | **1/10** | Topaz Rhea · 0.933146 |
| VMAF ↑ | 71.8096 | 4/6 | SCST · 76.5814 | 73.3070 | 5/10 | SCST · 80.2225 |
| VMAF NEG ↑ | 66.7771 | **1/6** | DOVE · 66.2163 | 67.9403 | **1/10** | Pruna Turbo · 67.8930 |
| LPIPS-Alex ↓ | 0.360185 | 5/6 | SeedVR2 · 0.303344 | 0.433766 | 7/10 | SeedVR2 · 0.364500 |

↑ Higher is better. ↓ Lower is better. All three PSNR columns use dB. The best other method is the strongest comparator in that column. The 36-input and three-input columns have different competitors. We tested **FTL Pro Fidelity mode** on every input. Each input has equal weight. The [complete results](RESULTS.md) include 3× and 6× separately, a breakdown by scene, individual pilot clips, paired wins and losses, and the effect of removing one scene.

### How stable are the results?

* **One scene at a time.** On the full set, each of FTL’s six first places held after dropping any one scene, including all its encodes and scales. In the smaller ten-method comparison, only PSNR-Y kept first place for FTL every time we removed one scene.
* **By scale.** FTL led all three PSNR columns and both SSIM columns at 3× and at 6×. VMAF NEG had different leaders at each scale. FTL placed second to Topaz Rhea at 3× and third at 6×, where SeedVR2 led. FTL had the highest mean across both scales. Against DOVE, the runner-up on that combined set, FTL won 18 inputs and lost 18.

These ranks describe file-level similarities to a reference. They do not measure viewer preference. The three PSNR variants are related, as are both SSIM measures. A first place on one column does not imply an equally strong result on another. We publish no combined score. These eight numbers do not provide a dedicated test of motion or flicker. The 36 inputs come from six scenes also used during product development. This is a retrospective benchmark.

## Verify the numbers

Python 3.11 or later is sufficient for the commands below. They run offline using the published measurements.

```sh
python3 audit.py
python3 rank.py --group full --metric psnr-y --compare rhea
python3 rank.py --group pilot --leave-one-scene-out
python3 tables.py --check
python3 -m unittest -v
```

For an online check, run `python3 audit.py --online --raw` to verify the 180 archive rows, 360 published measurement records and 222 public media digests. The [reproduction guide](REPRODUCE.md) includes the pixel-level measurement commands and a public control.

The [ledger](data/scores.csv) has 233 rows. It combines the authors’ original scores for five neural methods with 53 additional outputs measured by Sociaro. The [full-frame scores](data/frames.csv), [LPIPS samples](data/lpips.csv) and [file digests](data/SHA256SUMS) support independent arithmetic checks. Recomputing values from pixels for the added outputs requires those exact videos. No video, model weights, provider credentials or FTL engine code are distributed here.

## Dataset credit

Benjamin Herb, Steve Göring, Alexander Raake and Rakesh Rao Ramachandra Rao. [How Accurate are Video Quality Models for Diffusion-Based Video Super-Resolution?](https://doi.org/10.1109/QoMEX69967.2026.11618341) IEEE QoMEX 2026, pp. 1–7. [Preprint](https://arxiv.org/abs/2605.25940) · [Dataset](https://github.com/Telecommunication-Telemedia-Assessment/AVT-VQDB-UHD-1-VSR) · [VQTools](https://github.com/benjaminherb/VQTools).
