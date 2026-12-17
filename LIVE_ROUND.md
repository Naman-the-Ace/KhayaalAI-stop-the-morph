# Live round preparation

## 10-minute walkthrough
- Minute 0–1: Show original clip, especially frames 12–40 and 41–54.
  Explain: super-resolution cannot restore temporally inconsistent geometry.
- Minute 1–3: Show character sheet and canonical plates; identity and art style
  come from Khayaal's supplied art, not a photorealistic model.
- Minute 3–5: Explain annotated face triangles, inverse affine transform,
  pupil-aligned frontal track, expression-state selection, visible polygons,
  scale-aware prefiltering and skin color adaptation.
- Minute 5–7: Explain local matte compositing and fallback on occlusion.
  Show output; honestly point out profile/motion-smear limitations.
- Minute 7–9: Compare original, upscale-only baseline and face repair using
  measured luma/edge MAE; clarify what the metric can and cannot prove.
- Minute 9–10: Bonus glove/boot median, limitations, future improvements.

## Know the code
- `affine(src,dst)`: solve a 3×3 system with rows [x,y,1] to get the
  output-to-input coordinate map required by Pillow.
- `warp()`: sample the source image using that map (bicubic).
- `canonical_mask()`: polygon in a canonical coordinate system with feathered
  edges, limiting the composite to the face instead of a pasted rectangle.
- `skin_median()`, `match_skin()`: robust color estimate and bounded
  warm-pixel adjustment. Temporal smoothing reduces frame color flicker.
- `plates()`, `expression()`: four hand-designed expression states using
  reference art plus clean video anchors. No neural model inference.
- `paste_plate()`: choose local destination ROI, prefilter for shrinkage,
  inverse warp image and matte, apply visible polygon, composite.
- `face_pipeline()`: decode -> upscale -> selective, confidence-weighted face
  repair -> encode. Back-of-head and occluded regions bypass reconstruction.
- `evaluate_face()`: equal resolution, same face alignment and interior mask,
  temporal luma and edge MAE, with expression-aware and all-frontal reports.
- `bonus.py`: normalize limb orientation, median of local time window,
  color/disagreement gate, feathered paste.

## Likely live changes (practice each)
1. Make restoration subtler:
   `python fix.py ../Khayaal_Stop_the_Morph/clips/morph_test_1.mp4 outputs/test.mp4 --strength 0.7`.
2. Change output size to 3×: add `--scale 3` (2562×1440).
3. Disable correction and compare upscaling only: `--strength 0`.
4. Make matte feather softer: in `canonical_mask()`, change radius 5 to 8;
   discuss the tradeoff between seams and leaking underlying features.
5. Change expression boundary: modify `expression()` and evaluate; clarify
   that if boundaries change, same-expression metric groups must match.
6. Change bonus temporal window or strength; explain motion/over-smoothing.
7. Test affine mapping: `python -m unittest -v test_fix.py`.

## Exact code points for the 10-minute live change (fix.py line numbers)
- **Repair strength / blend alpha:** CLI `--strength` default at line 275; applied to the
  matte at line 159 (`m.point(lambda v: int(v*strength))`); combined with the per-frame
  confidence `a['strength']` at line 210. Lower = subtler repair.
- **Matte feathering (seam softness):** `canonical_mask()` Gaussian radius at line 76
  (raise 5→8 for a softer edge; discuss seam vs. leak tradeoff).
- **Expression gating:** `expression()` state boundaries at lines 127-132. Changing a
  boundary requires the same-expression metric groups (line 236) to match.
- **Sharpness / upscale:** `upscale()` UnsharpMask at line 168 (radius/percent/threshold).
- **Destination ROI margins:** `paste_plate()` at lines 138-141.
- **Skin-match bound:** `match_skin()` clip at line 94 (`np.clip(...,-45,45)`).
- **Occlusion matte:** `visible_polygon` handling at lines 152-158.
- **Profile iris restore:** `profile_palette()` at lines 171-186.

## Intentionally bypassed ranges (be explicit, don't over-claim)
Clip 1 (`face1.json`): frames 0-52 full repair; 53-54 repaired but clipped behind the
gloves with `visible_polygon` and excluded from the metric; 55-96 (back-of-head turn,
glove occlusion ~00:02.75-00:03.6, whip-pan smear ~00:03.75) are bypassed on purpose —
only a gentle profile-iris color tweak on 90/94/95. No face is ever hallucinated over a
glove, hair or smear.
Clip 2 (`limbs2.json`): only frames 66-72 (both gloved hands + leading boot) are
stabilized. Outside that window — e.g. ~00:02.500 hurdle face/limb motion and ~00:03.000+
horizontal arm smear / boot-ground blur — the motion and occlusion exceed what a temporal
median can recover, so those frames stay upscale-only. This is a partial result by design.

## Likely questions and honest answers

**Why no GFPGAN/CodeFormer?** The task is structural, and photographic facial
priors may replace anime style. A reference plate is better constrained
for this short supplied shot; a larger evaluation would compare models.

**Is this automatic?** The rendering and measurement are automatic once
the shot is annotated. Landmarks, visibility and expression states are manual
shot-specific data. This is a human-guided prototype, not universal detection.

**How would you run this on an unseen clip?** The tracking JSON is a pluggable input:
`--track` accepts any annotation with the same schema (per-frame left/right-eye + chin
points, optional per-frame strength and visible_polygon). To run on a new clip you produce
that track — manual keyframes, or (the production step) swap in an anime landmark detector
or a studio rig export — and pass it with `--track`; the canonical stabilization,
expression plates, compositing and metrics are clip-agnostic and unchanged. The shipped
`face1.json` is SHA-256-locked to `morph_test_1.mp4` and `validate_track` refuses a
mismatched clip on purpose: that is a safety feature (it prevents silently applying one
shot's geometry to another), not a limitation. So the honest answer is "the tracker is the
only shot-specific part; replace it and everything else runs as-is."

**Why use a temporal median for hands?** After geometric alignment, an
outlier pixel occurring in one frame is suppressed by neighboring evidence.
It cannot infer finger topology; conservatively use only tracked close poses.

**Why do you not fix the spin?** Visibility matters: a front face pasted over
a glove or back-of-head is worse than leaving the original. Profile/smear
geometry needs separate pose references and reliable occlusion segmentation.

**Does 74.74% mean identity accuracy?** No. It is the reduction in aligned
luminance disagreement between adjacent same-expression face crops, not
identity classification or landmark accuracy. Edge MAE and visuals complement it.

**How are seams prevented?** Pose alignment, bounded skin matching, a
face-shaped feathered mask, selective occlusion polygons, and confidence
strength. There can still be small residual differences.

**Where was AI used?** AI coding assistance was used to construct and test
the pipeline, generate shot annotations from inspection and organize the
submission materials. The submitted program uses conventional image
processing; no external AI inference or pretrained model runs on the clips.
Review every function before claiming independent understanding.
