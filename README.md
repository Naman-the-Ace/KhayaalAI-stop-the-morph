# Stop the Morph — reference-guided cel-animation repair

A CPU-only, shot-specific prototype for the Khayaal SLI challenge. It restores
Kiro's frontal face using the supplied character sheet and clean in-shot
expressions, then renders a 2× video. A conservative bonus experiment stabilizes
two gloved hands and one boot during the airborne section of clip 2.

**Confidential:** Keep the supplied clips, character sheet, comparison videos,
fixed videos and debug images private. They are deliberately not included in
this source repository. Share the media privately with the evaluation team.
No footage or reference artwork was sent to any third-party model or service.

## Results (actual encoded videos)

Both inputs decode to 97 frames, 854×480, 24 fps (4.0417 s of video). Both
fixed videos have 97 frames, 1708×960, 24 fps, H.264 MP4 and the input audio.
Side-by-side exports have the original on the left and fixed on the right;
the original is Lanczos-resized to the same display dimensions for a fair
visual comparison (3416×960).

| Evaluation | Original | 2× upscale only | Reference-guided repair | Reduction vs original |
|---|---:|---:|---:|---:|
| Same-expression aligned luma MAE (49 pairs) | 0.08268 | 0.08774 | 0.02089 | **74.74%** |
| Same-expression aligned edge MAE (49 pairs) | 0.00851 | 0.00903 | 0.00458 | **46.13%** |
| All frontal aligned luma MAE (52 pairs) | 0.08171 | 0.08661 | 0.02434 | **70.21%** |
| All frontal aligned edge MAE (52 pairs) | 0.00863 | 0.00914 | 0.00514 | **40.44%** |

Lower is better. These are motion-compensated **appearance-consistency**
proxies, not ground-truth landmark accuracy, identity recognition accuracy or
a claim that every frame has been solved. The upscale-only control actually
increases the measured variation, showing why sharpness alone is insufficient.

Robustness (detail in `MEASUREMENT.md`): the reduction is essentially unchanged
without per-frame exposure normalization (74.82% same-expression / 70.33%
all-frontal), and the aligned-face Laplacian variance ratio is 1.122 (the fixed
face is *sharper*), so the gain is active reconstruction, not blur.

| Bonus (frames 66–72, six adjacent pairs per region) | Before | After | Reduction |
|---|---:|---:|---:|
| Screen-left glove | 0.07246 | 0.03807 | 47.46% |
| Screen-right glove | 0.08123 | 0.04875 | 39.99% |
| Leading boot | 0.08513 | 0.05665 | 33.46% |

Bonus results represent local appearance stabilization, **not** recovered
finger topology or correct anatomy throughout the clip. See `results/` for
the machine-generated JSON and `MEASUREMENT.md` for details.

## Install and run

Python 3.10+ (tested on 3.12.16). Install FFmpeg including FFprobe and libx264;
verify `ffmpeg -version` and `ffprobe -version` work in your terminal.
No GPU, API keys, commercial app, network during processing, or downloaded model
weights are required.

```bash
python -m venv .venv
# Windows PowerShell: .\.venv\Scripts\Activate.ps1
# Linux/macOS: source .venv/bin/activate
python -m pip install -r requirements.txt
```

Extract the original confidential challenge zip next to this repository:

```text
parent/
  StopTheMorph/
    fix.py
    bonus.py
    tracks/
    results/
  Khayaal_Stop_the_Morph/
    clips/morph_test_1.mp4
    clips/morph_test_2.mp4
    character_sheet/kiro_character_sheet.png
```

From inside `StopTheMorph/`, the required one-command run is:

```bash
python fix.py ../Khayaal_Stop_the_Morph/clips/morph_test_1.mp4 outputs/clip1_fixed.mp4
```

The reference is discovered beside the supplied clip automatically. To use a
different location, add `--reference path/to/kiro_character_sheet.png`.

Generate the complete required face deliverables (one command):

```bash
python fix.py ../Khayaal_Stop_the_Morph/clips/morph_test_1.mp4 outputs/clip1_fixed.mp4 --compare outputs/clip1_comparison.mp4 --report outputs/face_metrics.json
```

Generate the bonus clip, comparison and metrics:

```bash
python bonus.py ../Khayaal_Stop_the_Morph/clips/morph_test_2.mp4 outputs/clip2_fixed.mp4 --compare outputs/clip2_comparison.mp4 --report outputs/limb_metrics.json
```

Run the upscale-only ablation (confidential intermediate output):

```bash
python fix.py ../Khayaal_Stop_the_Morph/clips/morph_test_1.mp4 outputs/upscale_only.mp4 --strength 0 --report outputs/upscale_baseline_metrics.json
```

Run unit tests and optionally visualize the annotations:

```bash
python -m unittest -v test_fix.py
python inspect_tracks.py ../Khayaal_Stop_the_Morph/clips/morph_test_1.mp4 outputs/track_debug.jpg
```

Flags: `--strength 0.0..1.0` changes local repair strength (0 = 2× upscale
only); `--scale 2` or higher controls output resolution; `--track` accepts
a compatible annotation JSON. The provided tracks are explicitly tied to the
provided videos by SHA-256. This is not a generic automatic face detector.

## Why this approach

The main issue is **temporal structural inconsistency**, not simply missing
high-frequency content. Photo restoration models may change the linework,
skin texture and eye style. Anime faces are particularly difficult for
photographic face detectors; the face starts extremely small, then rotates,
is intermittently occluded by gloves, and is smeared in a rapid head turn.

A studio can reasonably use a brief human-guided rotoscoping pass to establish
a reliable track for a four-second shot. Keeping a canonical 2D face plate
avoids generating a new identity every frame. We use the supplied character's
high-resolution artwork as the identity prior (purple eyes, eyebrow shape,
cheek mark, nose, smile and jaw design) rather than a generic person's face.

### Pipeline

```text
Input video -> decode frames / validate track
                  |
     character sheet + clean frames 44,50
                  |
       normalize reference face plates
                  |
        choose expression per frame
                  |
   adapt flat skin color + antialias plate
                  |
  inverse-affine warp to tracked face geometry
                  |
 feathered face mask × visibility/occlusion mask
                  |
         composite on 2× Lanczos frame
                  |
       encode MP4 + compare + evaluate
```

1. **Shot analysis and tracking.** `tracks/face1.json` contains per-frame
   landmarks for each frontal face (zero-based frames 0–54). I used enlarged
   contact sheets to annotate left/right eye-level face boundaries and chin.
   In frames 41–54, visible violet-iris centroids are used to improve alignment
   of the temple and chin coordinate system; a few tilted frames have manually
   drawn visibility polygons. The track is an offline, human-assisted stage,
   not an automatic learned tracker. No evaluation annotations are hidden.
2. **Canonical character plates.** Affine normalization maps a three-point
   triangle from the supplied face close-up to a 256×336 canvas. The closed
   smiling plate retains the supplied high-resolution linework. The open
   smile combines the sheet's frontal eye expression and close-up grin.
   The scene's clean frames 44 and 50 provide surprised and calmer mouth
   variants, with the same violet-eye upper-face plate reused.
3. **Expression-aware identity locking.** Select closed grin (0–33), open grin
   (34–40), surprised mouth (41–47), and small mouth (48–54).
   These are separate expression states, so an expression is allowed to
   change while its design remains stable. Early experiments crossfading
   different plates produced double eyes and mouths; the discrete state
   transitions avoid that ghosting.
4. **Geometry and antialiasing.** Solve a 3×3 linear system for affine
   coefficients. Warp the canonical plate into the tracked local face ROI
   at the final resolution. Before shrinking a high-resolution plate to a
   distant face, prefilter it with a scale-dependent Gaussian to reduce alias
   breakup of thin ink lines.
5. **Color and compositing.** Estimate a robust median RGB skin color from
   warm, moderately bright pixels, excluding most dark lines and irises.
   Smooth the estimates temporally, shift the source plate with a bounded
   color correction, and feather a face-shaped polygon rather than a box.
   The visible-skin polygons on 53–54 clip the overlay behind the gloves.
   Lower confidence regions receive weaker repair.
6. **Visibility policy.** After frame 55 the character turns away and shields
   his face. Do not hallucinate eyes through gloves. Profile iris color is
   gently corrected on visible frames 90, 94, 95; rapid smear frames and
   difficult occluded profile geometry are otherwise retained. The original
   jaw boundary, hair, goggles and scene are preserved wherever possible.
7. **Upscaling.** Resize all frames to 1708×960 with Lanczos and mild unsharp
   masking. This intentionally avoids realistic texture synthesis. The
   reference-patch warping is done directly at output resolution.
8. **Encode and measure.** Preserve frame count, FPS and audio. FFmpeg exports
   H.264/AAC MP4. Evaluation decodes the actual written videos at the same
   original spatial resolution, applies identical face tracks/masks, and
   computes luma and Sobel-edge temporal differences.

### Bonus: hands and feet

Hands are gloved, making a pose-aware local appearance method reasonable.
In the airborne segment (66–72) we annotate both gloved hands and the leading
boot. The oriented ROI is normalized into a 96×96 patch using the center,
half-size and angle. A median over three adjacent aligned crops reduces
unstable texture; a softly feathered ellipse and warm-brown foreground
gate reject large or background differences. The corrected patch is warped
back into the 2× frame. Boundary frames receive less weight to fade into/out
of the repair. The rest of the clip is upscaled only.

This is intentionally limited: a temporal median cannot recover fingers that
are fully missing, separate fused fingers, infer occluded finger count, or
correct a boot's topology when it changes orientation rapidly.

## What did not work / limitations

- Upscaling only sharpened damaged outlines and slightly **increased** both
  motion-aligned consistency metrics (see the ablation).
- Directly shrinking the artwork with bicubic affine sampling created
  broken pixelated lines on the very small early faces; scale-dependent
  prefiltering improved the visual result.
- Crossfading entire differently aligned expression plates produced ghosted
  eyes/mouths; discrete states and pupil-based alignment were preferable.
- A fixed frontal plate on a turning/occluded head could paint eyes over a
  glove or change silhouette. Visibility masking and fallback are safer.
- This is a shot-specific, human-guided proof of concept. Per-frame annotations,
  expression boundaries, sheet crop coordinates and clean anchors depend
  on these inputs. It does not learn arbitrary characters or unseen poses.
- Distant faces have limited source evidence; the reference adds plausible
  design detail rather than recovering unknown ground truth. Some proportions
  and mouth changes can still look stylized or abrupt. The original head
  outline is mostly retained, so residual silhouette drift is possible.
- Some partially visible/profile faces after the spin and the severe motion
  smears remain unfixed geometrically. The profile palette adjustment is
  intentionally conservative. No claim of complete coverage/no flicker.
- The metric favors consistent imagery, so a frozen face could score well.
  We separate expression segments, disclose excluded frames, and recommend
  reviewing the side-by-side videos for expression, occlusions and seams.

## Two more weeks

1. Build an anime-specific landmark/visibility estimator with optical-flow
   propagation, bidirectional consistency and manual keyframe correction.
2. Create multi-view identity references (front, 3/4, left/right profile)
   and fit an articulated 2D mesh with independent eye, mouth and jaw controls.
3. Learn or hand-label semantic masks for visible skin, hair, goggles,
   gloves and foreground objects, then perform visibility-aware compositing.
4. Optimize a temporal objective in canonical space with landmark stability,
   edge consistency, identity constraints, expression preservation and
   motion/occlusion-aware regularization; perform a multi-clip holdout test.
5. Extend to hand articulation using skeletal landmarks, finger topology
   and glove segmentation, and to boots with a foot/ankle pose template.
6. Evaluate on held-out clips and annotations: landmark reprojection error,
   segmentation IoU, independent human identity/style ratings and a wider
   temporal consistency benchmark. Compare to a non-generative baseline.

## Hardware, software, licenses

Tested on a Linux CPU environment with 9 logical CPUs visible, AMD EPYC 7763,
about 9.7 GiB RAM. No GPU. Approximate measured fixed-video runtime:
26.3 s face, 30.0 s bonus (including decoding and fixed-video encoding,
excluding comparison encoding, metric decoding and annotation time).
Runtime will differ on a local machine.

| Component | Tested version | License / role |
|---|---|---|
| Python | 3.12.16 | PSF License; orchestration and standard library |
| NumPy | 2.3.5 | BSD-3-Clause; matrix solve, pixel operations |
| Pillow | 13.0.0 | MIT-CMU (installed package license metadata); image warping, masks, compositing |
| SciPy | 1.17.0 | BSD-3-Clause; temporal smoothing, Sobel gradients |
| FFmpeg / FFprobe | 7.1.6 | GPL-2.0-or-later build with libx264; decoding, encoding, probing |
| x264 (via FFmpeg) | system build | GPL-2.0-or-later; H.264 encoding |
| Supplied character sheet / clips | challenge assets | Khayaal-provided, confidential; not redistributed |
| External learned models | none | No model weights used |

Project links: [Python](https://www.python.org/),
[NumPy](https://numpy.org/), [Pillow](https://python-pillow.org/),
[SciPy](https://scipy.org/), [FFmpeg](https://ffmpeg.org/),
[x264](https://www.videolan.org/developers/x264.html).
FFmpeg/x264 are invoked as external executables and not redistributed.

## Files

- `fix.py`: face restoration, encoding, comparisons and face metrics.
- `bonus.py`: local motion-aligned limb restoration and metrics.
- `tracks/face1.json`: original-frame geometry, strengths and visibility.
- `tracks/limbs2.json`: bonus oriented local limb ROIs.
- `inspect_tracks.py`: private debugging contact sheet generator.
- `test_fix.py`: eight unit tests for affine geometry, masks and resolution.
- `results/`: measured JSON reports.
- `MEASUREMENT.md`: definitions, fairness, sample count and results.
- `LIVE_ROUND.md`: walkthrough and suggested small code changes.
