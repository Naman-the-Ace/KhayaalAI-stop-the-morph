# Stop the Morph — reference-guided cel-animation repair

A CPU-only, shot-specific prototype for the **Khayaal SLI** challenge. It stops Kiro's
face from morphing between frames by locking a single canonical identity plate — built
from the supplied character sheet and clean in-shot expressions — and compositing it,
pose-aware and seam-free, onto a 2× Lanczos upscale. A conservative bonus experiment
stabilizes two gloved hands and one boot during the airborne section of clip 2.

The whole pipeline is conventional image processing: **no learned face models, no
pretrained weights, no GPU, no network during processing.** It runs in ~26 s on a
single CPU and preserves the 2D cel-shaded art style by construction.

**Confidential:** Keep the supplied clips, character sheet, comparison videos, fixed
videos and debug images private. They are deliberately not included in this source
repository. Share the media privately with the evaluation team. No footage or reference
artwork was sent to any third-party model or service.

---

## At a glance

| | |
|---|---|
| **Core thesis** | The defect is *temporal structural inconsistency*, not missing detail. Sharpening makes it worse; stabilizing geometry against a fixed identity plate fixes it. |
| **Identity source** | The supplied 1344×756 character sheet (purple eyes, brow shape, cheek mark, nose, smile, jaw) — not a generic face. |
| **Face result** | **74.74%** aligned-luma temporal-variance reduction (same-expression), **70.21%** (all frontal); **46.13% / 40.44%** edge. |
| **Bonus result** | Glove/boot appearance stabilization: **47.46% / 39.99% / 33.46%**. |
| **Anti-cheat guards** | Unnormalized metric matches normalized (74.82% / 70.33%); aligned-face Laplacian ratio **1.122** (fixed is *sharper*, not blur). |
| **Cost** | ~26.3 s face / ~30.0 s bonus on CPU. No GPU, no API keys, no downloaded weights. |
| **Honest scope** | Shot-specific, human-guided prototype. Turns, glove occlusions and whip-pan smears are intentionally bypassed, never hallucinated. |

---

## The problem, precisely

Low-resolution AI-generated cel animation fails in a way that is easy to misdiagnose.
Kiro's face does not lack resolution — it **changes shape**: eyes drift, the mouth
re-forms, the jaw wobbles, and the whole face re-morphs every few frames. The challenge
is therefore a *temporal consistency* problem, not a super-resolution problem.

| Naive approach | What it does | Why it fails here |
|---|---|---|
| Bicubic / Lanczos upscale | Sharpens every pixel | Amplifies the *broken* shapes; our ablation shows temporal variance **increases** (~+6%). |
| Photo face restoration (GFPGAN / CodeFormer) | Re-synthesizes a photoreal face | Replaces anime linework, skin and eye style → instant art-style failure; photographic priors fight cel shading. |
| Per-frame anime face detector | Detects + redraws each frame | Re-detecting a *new* face each frame re-introduces the morph; tiny, rotating, occluded faces defeat photo detectors. |
| **This pipeline** | Lock one canonical identity plate, warp it to a stable track, composite with visibility gating | Identity and design come from the supplied art; geometry is stabilized; occlusions are masked out instead of hallucinated. |

Anime adds three extra difficulties that shape every design choice below: the face starts
**extremely small** (a dozen pixels wide), it **rotates and is intermittently occluded** by
gloves, and the head-turn produces **motion smear**. A photographic detector cannot be
trusted on any of these, which is why the track is human-assisted and the visibility policy
is explicit.

---

## Results (actual encoded videos)

Both inputs decode to 97 frames, 854×480, 24 fps (4.0417 s). Both fixed videos have 97
frames, 1708×960, 24 fps, H.264 MP4 and the input audio. Side-by-side exports put the
original on the left and fixed on the right; the original is Lanczos-resized to the same
display dimensions for a fair visual comparison (3416×960).

| Evaluation | Original | 2× upscale only | Reference-guided repair | Reduction vs original |
|---|---:|---:|---:|---:|
| Same-expression aligned luma MAE (49 pairs) | 0.08268 | 0.08774 | 0.02089 | **74.74%** |
| Same-expression aligned edge MAE (49 pairs) | 0.00851 | 0.00903 | 0.00458 | **46.13%** |
| All frontal aligned luma MAE (52 pairs) | 0.08171 | 0.08661 | 0.02434 | **70.21%** |
| All frontal aligned edge MAE (52 pairs) | 0.00863 | 0.00914 | 0.00514 | **40.44%** |

Lower is better. These are motion-compensated **appearance-consistency** proxies, not
ground-truth landmark accuracy, identity-recognition accuracy, or a claim that every frame
has been solved. The upscale-only control actually *increases* the measured variation,
which is the clearest evidence that sharpness alone is insufficient.

### Robustness (why the number is trustworthy)

Three independent guards, detailed in `MEASUREMENT.md`, defend against the obvious
suspicion that the metric was gamed:

1. **Not blur-to-win.** Aligned-face Laplacian variance ratio fixed/original = **1.122** —
   the repaired face is slightly *sharper*, so variance was not lowered by smoothing.
2. **Not normalization-to-win.** Re-running the exact protocol *without* per-frame exposure
   subtraction gives **74.82%** (same-expression) / **70.33%** (all-frontal), matching the
   normalized headline. The conclusion does not depend on the normalization.
3. **Not cherry-picked.** The identical track, mask, luma space and adjacent-pair set are
   applied to both videos, and both the all-frontal (52 pairs) and same-expression (49
   pairs) numbers are reported; they differ by ~4 points.

| Bonus (frames 66–72, six adjacent pairs per region) | Before | After | Reduction |
|---|---:|---:|---:|
| Screen-left glove | 0.07246 | 0.03807 | 47.46% |
| Screen-right glove | 0.08123 | 0.04875 | 39.99% |
| Leading boot | 0.08513 | 0.05665 | 33.46% |

Bonus results represent local appearance stabilization, **not** recovered finger topology
or correct anatomy throughout the clip. See `results/` for the machine-generated JSON and
`MEASUREMENT.md` for the protocol.

---

## Install and run

Python 3.10+ (tested on 3.12.16). Install FFmpeg including FFprobe and libx264; verify
`ffmpeg -version` and `ffprobe -version` work in your terminal. No GPU, API keys,
commercial app, network during processing, or downloaded model weights are required.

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

The reference is discovered beside the supplied clip automatically. To use a different
location, add `--reference path/to/kiro_character_sheet.png`.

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

**Flags.** `--strength 0.0..1.0` scales the local repair (0 = 2× upscale only);
`--scale 2` or higher controls output resolution; `--track` accepts a compatible
annotation JSON; `--reference` overrides the character-sheet path; `--compare` /
`--report` emit the side-by-side video and the metrics JSON. The provided tracks are tied
to the provided videos by SHA-256 (`validate_track`), so a mismatched clip is rejected
rather than silently mis-annotated. This is not a generic automatic face detector.

---

## Approach

### Pipeline

```text
 input video ──────────────► decode frames / validate track (SHA-256)
                                   │
        character sheet + clean frames 44, 50
                                   │
                     normalize reference face plates (affine → 256×336)
                                   │
                       choose discrete expression state per frame
                                   │
              adapt flat skin color + scale-aware antialias prefilter
                                   │
            inverse-affine warp plate into tracked face ROI @ output res
                                   │
        feathered face polygon × per-frame visibility/occlusion polygon
                                   │
                 composite onto 2× Lanczos + unsharp frame
                                   │
            encode H.264/AAC  +  side-by-side  +  evaluate
```

### 1 · Shot analysis and tracking (human-assisted, offline)

`tracks/face1.json` stores per-frame landmarks for each frontal face (zero-based frames
0–54): left/right eye-level face boundaries and the chin tip. The track was built from
enlarged contact sheets (`inspect_tracks.py`); in frames 41–54 the visible violet-iris
centroids refine the temple/chin coordinate system, and a few tilted frames carry manually
drawn visibility polygons. This is an offline, human-guided stage — a studio would reasonably
spend a short rotoscoping pass on a four-second shot — not a learned tracker, and no
evaluation annotations are hidden.

### 2 · Canonical identity plates

Affine normalization maps a three-point triangle from the supplied artwork onto a fixed
256×336 canvas (eye-line `L(30,100)–R(226,100)`, chin `C(128,300)`). The **closed-smile**
plate keeps the high-resolution close-up linework; the **open-grin** plate combines the
sheet's frontal eye expression with the close-up grin; the **surprised** and **calm** plates
are seeded from clean in-shot anchors (frames 44 and 50) while reusing the same violet-eye
upper-face plate. Keeping a single canonical plate per expression is what prevents the
identity from being re-generated — and therefore re-morphed — every frame.

### 3 · Expression-aware identity locking (discrete state machine)

Expression is selected, never blended: closed grin (0–33) → open grin (34–40) → surprised
mouth (41–47) → small mouth (48–54). Treating these as *discrete states* lets the acting
change while the design stays stable. Early experiments that crossfaded differently-aligned
plates produced double eyes and mouths; discrete transitions eliminate that ghosting.

### 4 · Geometry and antialiasing

For each frame a 3×3 linear system solves the affine coefficients that map the canonical
plate onto the tracked triangle, and the plate is inverse-warped directly into a small
destination ROI at final resolution. Because the early faces are only ~13 px wide, shrinking
the high-res plate with plain bicubic sampling breaks thin ink lines into pixels; a
**scale-dependent Gaussian prefilter** (`0.60·(196/face_width − 1)`) is applied before the
shrink to keep linework intact.

### 5 · Color and compositing

A robust median RGB skin color is estimated from warm, moderately bright pixels (excluding
ink, irises and teeth), smoothed temporally to kill frame-to-frame color flicker, and applied
to the plate with a bounded correction. The composite is masked with a **feathered
face-shaped polygon** (not a box), multiplied by the per-frame visibility polygon on frames
53–54 so the repair is clipped behind the gloves, and scaled by a per-frame confidence so
lower-confidence regions receive weaker repair.

### 6 · Visibility policy (do not hallucinate)

After frame 55 the character turns away and shields his face. A frontal plate pasted over a
glove or the back of a head is worse than the original, so those frames are bypassed. The
only exception is a gentle profile-iris color correction on the three visible profile frames
(90, 94, 95). Rapid smear frames and difficult occluded geometry are retained as-is; the
original jaw boundary, hair, goggles and scene are preserved wherever possible.

### 7 · Upscaling (deliberately classical)

All frames are resized to 1708×960 with Lanczos plus a mild unsharp mask. This intentionally
avoids realistic texture synthesis that would break the cel-shaded style. Reference-patch
warping is done directly at output resolution so the repair is not lost to a second resample.

### 8 · Encode and measure

Frame count, FPS and audio are preserved; FFmpeg exports H.264/AAC MP4. Evaluation decodes the
*actual written* videos at the original spatial resolution, applies the identical track and
interior mask, and computes luma and Sobel-edge temporal differences (see `MEASUREMENT.md`).

### Bonus · hands and feet

Gloved hands make a pose-aware local appearance method reasonable. In the airborne segment
(66–72) both gloves and the leading boot are annotated; each oriented ROI is normalized into a
96×96 patch (center, half-size, angle). A temporal median over three adjacent aligned crops
suppresses unstable texture, and a softly feathered ellipse plus a warm-brown foreground gate
reject background and large disagreements before warping back into the 2× frame. Boundary
frames are down-weighted so the repair fades in and out. The rest of the clip is upscaled only.
A temporal median cannot recover fully missing fingers, separate fused fingers, or correct a
boot whose topology changes rapidly — this is a partial, honest result by design.

---

## Design decisions & tradeoffs

| Decision | Alternative considered | Why this one |
|---|---|---|
| Lock one canonical plate per expression | Per-frame detection/redraw | Per-frame redraw re-morphs the identity; locking stabilizes it. |
| Discrete expression states | Crossfade plates | Crossfading mis-aligned plates ghosts eyes/mouths. |
| Human-assisted track | Automatic detector | Anime faces are tiny/rotating/occluded; a wrong auto-track is worse than a careful manual one. |
| Lanczos + mild unsharp | Anime super-resolution (Real-ESRGAN) | SR risks photoreal texture (style failure) and adds GPU/runtime cost; the task is stabilization, not detail. |
| Reference plate from character sheet | Photo face prior | Preserves the supplied identity and cel style by construction. |
| Explicit visibility bypass | Always composite | Painting eyes over a glove/back-of-head is a visible artifact. |
| SHA-256 clip lock | Trust any input | Prevents silently applying one shot's geometry to a different clip. |

---

## What did not work / limitations

- Upscaling only sharpened damaged outlines and slightly **increased** both motion-aligned
  consistency metrics (the ablation above).
- Directly shrinking the artwork with bicubic affine sampling created broken pixelated lines
  on the very small early faces; scale-dependent prefiltering fixed the visual result.
- Crossfading entire differently-aligned expression plates produced ghosted eyes/mouths;
  discrete states plus pupil-based alignment were preferable.
- A fixed frontal plate on a turning/occluded head could paint eyes over a glove or change the
  silhouette; visibility masking and fallback are safer.
- This is a shot-specific, human-guided proof of concept. Per-frame annotations, expression
  boundaries, sheet crop coordinates and clean anchors depend on these inputs. It does not
  learn arbitrary characters or unseen poses.
- Distant faces have limited source evidence; the reference adds plausible design detail
  rather than recovering unknown ground truth. Some proportions and mouth changes can still
  look stylized or abrupt, and residual silhouette drift is possible.
- Partially visible/profile faces after the spin and the severe motion smears remain unfixed
  geometrically; the profile palette adjustment is intentionally conservative. No claim of
  complete coverage or zero flicker.
- The metric favors consistent imagery, so a frozen face could score well. We separate
  expression segments, disclose excluded frames, add the sharpness/normalization guards, and
  recommend reviewing the side-by-side videos for expression, occlusions and seams.

---

## Two more weeks

1. Build an anime-specific landmark/visibility estimator with optical-flow propagation,
   bidirectional consistency and manual keyframe correction.
2. Create multi-view identity references (front, 3/4, left/right profile) and fit an
   articulated 2D mesh with independent eye, mouth and jaw controls.
3. Learn or hand-label semantic masks for visible skin, hair, goggles, gloves and foreground
   objects, then perform visibility-aware compositing.
4. Optimize a temporal objective in canonical space with landmark stability, edge consistency,
   identity constraints, expression preservation and motion/occlusion-aware regularization;
   run a multi-clip holdout test.
5. Extend to hand articulation using skeletal landmarks, finger topology and glove
   segmentation, and to boots with a foot/ankle pose template.
6. Evaluate on held-out clips: landmark reprojection error, segmentation IoU, independent
   human identity/style ratings and a wider temporal-consistency benchmark, versus a
   non-generative baseline.

---

## Reproducibility & tests

- `python -m unittest -v test_fix.py` — eight unit tests covering the affine solve, warp,
  canonical mask, upscale resolution, skin-match clipping and the limb mask gate.
- `run_all.py <asset_dir>` regenerates both fixed videos, both comparisons, both metric
  reports and the upscale-only ablation in one command.
- `results/*.json` are the machine-generated metric reports quoted above; `MEASUREMENT.md`
  defines the protocol, fairness argument and sample counts.
- Process transparency: AI coding assistance was used to construct, test and document this
  pipeline. The submitted program itself runs conventional image processing only — no external
  AI inference or pretrained model is executed on the clips.

---

## Hardware, software, licenses

Tested on a Linux CPU environment with 9 logical CPUs visible, AMD EPYC 7763, about 9.7 GiB
RAM. No GPU. Approximate measured fixed-video runtime: 26.3 s face, 30.0 s bonus (including
decoding and fixed-video encoding, excluding comparison encoding, metric decoding and
annotation time). Runtime will differ on a local machine.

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
[x264](https://www.videolan.org/developers/x264.html). FFmpeg/x264 are invoked as external
executables and not redistributed.

---

## Files

- `fix.py`: face restoration, encoding, comparisons and face metrics.
- `bonus.py`: local motion-aligned limb restoration and metrics.
- `tracks/face1.json`: original-frame geometry, strengths and visibility.
- `tracks/limbs2.json`: bonus oriented local limb ROIs.
- `inspect_tracks.py`: private debugging contact-sheet generator.
- `test_fix.py`: eight unit tests for affine geometry, masks and resolution.
- `run_all.py`: one-command regeneration of every deliverable.
- `results/`: measured JSON reports.
- `MEASUREMENT.md`: protocol, fairness, sample count and results.
- `LIVE_ROUND.md`: walkthrough, live-change code points and likely questions.