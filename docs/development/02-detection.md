# Stage 2 – Detection + Tracking: Development Record

How stage 2 was built, which decisions were made and why. The current specification is in
[`technical-setup.md`](../technical-setup.md), section 5.5; this file records the path there.
Code: `src/seatmap/detection/`, settings: `detection` in `configs/default.yaml`.

## Problem

Stage 4 has to place every desk, chair and screen in the room exactly once. For that it needs,
per frame, which pixels belong to which object (masks, to project them onto the floor with the
VGGT depth of stage 3) and a hint which detections in different frames show the same object
(track IDs). The camera moves through the room, so the same object appears at different image
positions from frame to frame.

## Timeline

| Date | Step | Commit |
|---|---|---|
| 10 Nov 2026 | First draft of stage 2 on the laptop, on a branch state from before the 3 Nov commits; unit-tested with a fake model (laptop has no PyTorch/Ultralytics) | not committed |
| 21 Nov 2026 | Draft moved onto the current `Stage-1` branch (after the code reviews and the workstation setup) and adapted to its conventions (see below); not yet run on a real video | — |
| 23 Nov 2026 | First run on the GPU workstation (`test.mp4`, 62 kept frames, 17 keyframes): `yolo26s-seg.pt` downloaded; Ultralytics was missing `lap` (needed by its trackers) and installed it automatically during the run, asking for a restart. `lap>=0.5.12` added to the `gpu` extra. Result: 2 desk detections (0 tracks), 43 chair (4 tracks), 34 screen (2 tracks). Every frame warned `GMC failed, falling back to identity: 'TrackerInput' object has no attribute 'xyxy'`, i.e. BoT-SORT ran without camera-motion compensation; the tracker input now also carries `xyxy` | — |
| 23 Nov 2026 | Re-run with the GMC fix (new run, same video): no GMC warnings; same detections (2 desk, 43 chair, 34 screen), tracks now 0 / 6 / 4 (desk / chair / screen). One `NMS time limit 2.050s exceeded` warning | — |
| 23 Nov 2026 | Overlays checked by eye: every chair and every screen but one found. Desks hardly detected; in the video they are barely ever fully in view and are covered with many items. Parts of the room were filmed more than once, so the same screens are detected again later under new track IDs (expected: tracking only links consecutive frames; merging is stage 4's job, decision 5) | — |
| 23 Nov 2026 | Same video with `confidence_threshold: 0.10` (experiment config): 15 desk (0 tracks), 56 chair (6 tracks), 48 screen (4 tracks). A desk was almost found in one frame where it was not fully in view. Desk detections stay below 0.25, so BoT-SORT never starts a desk track (its default `new_track_thresh` is 0.25); the detections are still kept with `track_id: null`. Conclusion: this video (desks cluttered and hardly ever fully in view, room not a typical office) is not suited to judge desk detection; next step is a pilot video of a real office room before deciding threshold or fine-tuning | — |
| 1 Dec 2026 | First run on a real office room (pilot run 4.02, details below): pretrained COCO classes find chairs and screens but only 1 of 8 desks. Decision 2 answered for desks: the pretrained classes do not suffice | `23b865a` |
| 1 Dec 2026 | Open-vocabulary option added: `prompts` setting for YOLOE-seg models (text prompt → target class, replaces `classes`), experiment config `configs/detection-yoloe.yaml` (`yoloe-26s-seg.pt`, prompts `desk`, `office chair`, `computer monitor`); unit-tested with a fake model, not yet run (decision 10) | `23b865a` |
| 1 Dec 2026 | First YOLOE run, same video (`runs/4.02_2026-12-01_1652`, details below): desks are now found (84 detections, 9 tracks), but chairs and screens much worse than with COCO. Ultralytics was missing its `clip` package (tokenizer for the text prompts) and installed it during the run, asking for a restart; added to the `gpu` extra like `lap`. The text encoder `mobileclip2_b.ts` (242 MB) is downloaded into the working directory (git-ignored) | `63954d4` |
| 1 Dec 2026 | NMS made class-aware for YOLOE too (decision 12); experiment config `configs/detection-yoloe-short.yaml` with the prompts `desk`, `chair`, `monitor` | `63954d4` |
| 1 Dec 2026 | Run A: `configs/detection-yoloe.yaml` again with class-aware NMS (`runs/4.02_2026-12-01_1659`): all 134 detections identical to the first YOLOE run (84 desk / 43 chair / 7 screen; 9 / 6 / 0 tracks). Cause found in the Ultralytics source (8.4, `utils/nms.py`): YOLOE-26 and YOLO26 are end-to-end models, for which NMS is skipped and only the confidence threshold and class filter are applied, so `agnostic_nms` has no effect. The NMS hypothesis is rejected; the chair and screen losses come from the model / prompts. Decision 12 corrected | — |
| 1 Dec 2026 | Run B: `configs/detection-yoloe-short.yaml`, prompts `desk`, `chair`, `monitor` (`runs/4.02_2026-12-01_1701`, details below): chairs as good as COCO, desks unchanged, screens still not found | — |
| 1 Dec 2026 | Two models per frame (decisions 13, 14): the `detection` settings now hold a list `models`, each with `model` and either `classes` or `prompts`; the top-level `model`, `classes` and `prompts` are gone. Default unchanged (COCO only); experiment config `configs/detection-two-models.yaml` (YOLOE `desk` + COCO `chair`, `tv`); the other experiment configs converted to the new form. Unit-tested with fake models, not yet run. Runs created before this change cannot re-run stage 2 (their frozen config has no `models`) | `828a3de` |
| 1 Dec 2026 | Two-model run (`runs/4.02_2026-12-01_1708`, details below): 84 desks / 107 chairs / 98 screens, every class exactly as from its own model alone. Made the default (`configs/default.yaml`, Proposed); the old COCO-only default kept as `configs/detection-coco.yaml` | — |

## Pilot run 4.02 (`runs/4.02_2026-12-01_1639`), office room, pretrained COCO classes

Video `data/raw/pilot/room1.mp4`: real office room, portrait, 720 × 1280, 24.8 s (stage 1
numbers in `01-frames.md`). The room is a pilot room, not an evaluation room, because the
stage 2 settings are chosen on it (`00-project.md`, 1 Dec). Default settings (`yolo26s-seg.pt`, 640 px, confidence 0.25,
BoT-SORT). Ground truth counted in the room by the user: 8 desks, each with 1 chair (8 chairs);
4 desks with 2 monitors and 4 with 1 (12 screens).

| Class | Real objects | Detections | Tracks | Untracked detections | Mean confidence (min–max) |
|---|---|---|---|---|---|
| desk (`dining table`) | 8 | 1 | 0 | 1 | 0.27 |
| chair | 8 | 107 | 14 | 42 | 0.63 (0.26–0.93) |
| screen (`tv`) | 12 | 98 | 18 | 34 | 0.64 (0.25–0.91) |

Findings (overlays, keyframe contact sheet and track timeline checked by eye):

- **Desks:** the desks (white benches on grey frames, mostly seen from the side) are in view in
  most frames, but COCO `dining table` fired only once, on a fragment at the image edge
  (confidence 0.27). This is not a threshold problem as in the 23 Nov video (there the desks
  were cluttered and hardly in view): the pretrained class does not cover office desks. Lowering
  the threshold was therefore not tried again.
- **Chairs and screens:** clean masks and high confidence; the office chairs and the purple
  stools are both detected as `chair`. No false detections seen in the keyframes.
- **Tracking fragments:** 14 chair tracks for 8 chairs and 18 screen tracks for 12 screens; most
  tracks last 1–3 sampled frames and about a third of the detections have no track. At 3 fps
  and with the fast camera motion of this video, objects move too far between sampled frames
  for BoT-SORT to link them. Stage 4 merges in 3D anyway (decision 5), so this is a finding,
  not a blocker; see Open.
- 4 of the 16 keyframes show only wall, door or calendar and contain no furniture (stage 1 /
  recording guide).

## Pilot run 4.02 with YOLOE (`runs/4.02_2026-12-01_1652`)

Same video and frames (stage 1 is deterministic: again 75 / 64 / 16). `configs/detection-yoloe.yaml`:
`yoloe-26s-seg.pt`, prompts `desk`, `office chair`, `computer monitor`, otherwise default
settings. Ultralytics' default class-agnostic NMS for YOLOE was still active in this run.

| Class (prompt) | Real objects | Detections | Tracks | Untracked | Mean confidence (min–max) | COCO run: detections / tracks |
|---|---|---|---|---|---|---|
| desk (`desk`) | 8 | 84 | 9 | 42 | 0.53 (0.25–0.79) | 1 / 0 |
| chair (`office chair`) | 8 | 43 | 6 | 17 | 0.44 (0.26–0.84) | 107 / 14 |
| screen (`computer monitor`) | 12 | 7 | 0 | 7 | 0.28 (0.25–0.34) | 98 / 18 |

Findings (keyframe contact sheet and track timeline checked by eye):

- **Desks found:** every keyframe that shows a desk has at least one desk detection, with clean
  masks covering top and legs. Mostly the nearest one or two desks are found per frame (at most
  4 in one frame); desks further back or behind others are often missed. 9 desk tracks for
  8 desks, i.e. less fragmented than the chair and screen tracks of the COCO run.
- **Chairs worse:** the black office chair in the middle of the room (#100, #140) and the red
  stools are missed; COCO `chair` found them.
- **Screens almost gone:** `computer monitor` gives 7 low-confidence detections; COCO `tv` found
  the screens in almost every frame with mean confidence 0.64.
- **Screens not tracked:** the 7 screen detections are spread over the video with confidence
  0.25–0.34, so BoT-SORT never confirms a screen track; the problem is that screens are hardly
  detected, not the tracker.
- The class-agnostic NMS was suspected as a cause; run A (1 Dec, timeline) showed it is not:
  end-to-end models run no NMS. Whether the prompt wording is the cause is tested with
  `configs/detection-yoloe-short.yaml` (Open).
- One `NMS time limit 2.050s exceeded` warning, as in the 23 Nov run.

## Pilot run 4.02 with YOLOE, short prompts (`runs/4.02_2026-12-01_1701`)

Same video and frames. `configs/detection-yoloe-short.yaml`: `yoloe-26s-seg.pt`, prompts
`desk`, `chair`, `monitor`.

| Class (prompt) | Real objects | Detections | Tracks | Untracked | Mean confidence (min–max) | YOLOE long prompts | COCO |
|---|---|---|---|---|---|---|---|
| desk (`desk`) | 8 | 84 | 9 | 42 | 0.53 (0.25–0.79) | 84 / 9 | 1 / 0 |
| chair (`chair`) | 8 | 102 | 13 | 34 | 0.66 (0.25–0.89) | 43 / 6 | 107 / 14 |
| screen (`monitor`) | 12 | 3 | 0 | 3 | 0.30 (0.26–0.32) | 7 / 0 | 98 / 18 |

(Last two columns: detections / tracks.)

Findings (keyframe contact sheet checked by eye):

- **Prompt wording matters for chairs:** `chair` finds about as many chairs as COCO (102 vs.
  107, mean confidence 0.66 vs. 0.63), including the black office chair and the purple and red
  stools that `office chair` missed.
- **Desks identical** to the long-prompt run (same 84 detections and confidences): the desk
  prompt did not change, and the other prompts do not affect it.
- **Screens:** neither `computer monitor` nor `monitor` works with YOLOE-26s (7 and 3
  detections); COCO `tv` finds the same screens in almost every frame. The screens in this room
  were switched off (black).
- Conclusion: no single model covers all three classes here. YOLOE finds desks (COCO does not),
  COCO finds screens (YOLOE does not); chairs work with both.

## Pilot run 4.02 with two models (`runs/4.02_2026-12-01_1708`)

Same video and frames. `configs/detection-two-models.yaml`: `yoloe-26s-seg.pt` with the prompt
`desk`, `yolo26s-seg.pt` (COCO) with `chair` → chair and `tv` → screen.

| Class (source) | Real objects | Detections | Tracks | Untracked | Mean confidence (min–max) |
|---|---|---|---|---|---|
| desk (YOLOE `desk`) | 8 | 84 | 9 | 42 | 0.53 (0.25–0.79) |
| chair (COCO `chair`) | 8 | 107 | 14 | 42 | 0.63 (0.26–0.93) |
| screen (COCO `tv`) | 12 | 98 | 18 | 34 | 0.64 (0.25–0.91) |

Findings (keyframe contact sheet checked by eye):

- Every class is identical to the run of the model it comes from (desks as in YOLOE runs A/B,
  chairs and screens as in the COCO run): the two models do not influence each other, and no
  object is reported twice.
- All three classes are found in every keyframe that shows them. First run in which stage 2
  delivers usable input for all target classes.
- Remaining issues, unchanged from the single-model runs: tracks fragment (9 / 14 / 18 tracks
  for 8 / 8 / 12 objects; about 40 % of detections untracked) and desks further back or behind
  other desks are often missed. Both are expected to depend on the recording (fast camera
  motion, 25 s, 720p); to be checked with a new recording following guide v0.3.
- Judged by the user on the overlays (1 Dec): the models detect chairs, screens and desks; the
  weak point is the video. Some chairs are never fully in view in any frame and cannot be
  detected. Recording guide: every chair and screen fully in view at least once.

## Decisions

| # | Decision | Why | Status |
|---|---|---|---|
| 1 | Segment every kept frame, not only the keyframes | More views per object make tracking possible (at 3 fps) and give stage 4 more observations; VGGT's frame limit (measured in the stage 3 spike) does not apply to detection (`01-frames.md`, problem) | Proposed |
| 2 | Map model classes to desk / chair / screen via a config table; start with COCO `dining table`, `chair`, `tv` | Pretrained COCO has no "desk" class; the table lets a fine-tuned model with its own names use the same code. Whether COCO is good enough is decided in the spike. **1 Dec:** for desks it is not (1 of 8 desks found in the office pilot run); `chair` and `tv` work | Mapping: Implemented; COCO for desks: rejected |
| 3 | Run detection and tracking as two steps instead of `YOLO.track()` | In the Ultralytics source (8.4), track mode replaces the results with the tracked subset: a detection without a confirmed track (new object, or an object seen in only one sampled frame) is dropped. Here every detection is kept and only the track ID is missing (`null`) | Implemented |
| 4 | One tracker per target class | Ultralytics trackers associate by box overlap and ignore the class; a chair in front of a desk could take over the desk's track | Implemented |
| 5 | Track IDs are only a hint for stage 4 | Tracking on sampled frames with gaps (dropped blurry frames) will fragment tracks; stage 4 merges in 3D anyway | Proposed |
| 6 | BoT-SORT as start tracker | It has global motion compensation (sparse optical flow) for a moving camera; ByteTrack has none. Both selectable, compared in the spike | Proposed |
| 7 | Masks as outer contour polygons (frame pixels) in `detections.json`, computed from full-resolution masks (`retina_masks`) | Bit masks for every detection of every frame would be hundreds of MB per run; polygons are small and can be rasterized again. Several polygons per object, because a partly occluded desk falls into several parts. Holes are not kept | Proposed |
| 8 | Start values: `yolo26s-seg.pt`, input size 640, confidence 0.25, tracker defaults | Ultralytics defaults and a middle model size, only to run the spike; to be compared there | Proposed |
| 9 | Debug output: detections drawn on every frame, keyframe contact sheet, track timeline | Overlays to judge the detections; the timeline shows at a glance whether tracks are stable or fragmented | Implemented |
| 10 | Try open-vocabulary segmentation (Ultralytics YOLOE-seg with text prompts) before fine-tuning | COCO has no desk class (decision 2, 1 Dec). YOLOE is part of the installed Ultralytics (8.4), so masks, boxes and `detections.json` stay the same and the change is a setting (`prompts`) instead of a new adapter; it needs no annotation, while fine-tuning needs annotated frames first. Fine-tuning stays the fallback if YOLOE is not good enough. Agreed 1 Dec | Proposed |
| 11 | `prompts` is a separate setting, not new keys in `classes` | Experiment configs are merged key by key into the defaults, so prompt keys added to `classes` would be combined with the COCO names `dining table`, `chair`, `tv`, which would then become prompts too. With `prompts` set, it replaces `classes` completely | Implemented; since decision 13 per model entry (`classes` or `prompts`), and an experiment config replaces the whole `models` list |
| 12 | Class-aware NMS also for YOLOE (`agnostic_nms=False`) | Ultralytics runs YOLOE with class-agnostic NMS by default, so a chair whose box overlaps a desk box enough could suppress the desk or the other way round. **Correction 1 Dec (run A):** YOLOE-26 and YOLO26 are end-to-end models and run no NMS, so the setting has no effect on them; it only matters for models with NMS (e.g. `yoloe-11*`). Kept, because it is harmless and keeps such models class-aware like the COCO models. Consequence there: two synonymous prompts (e.g. `chair` and `office chair`) could both detect the same object, so use one prompt per target class | Implemented (no effect on the 26 models) |
| 13 | Two models per frame: YOLOE-26s with the prompt `desk` for desks, YOLO26s COCO for chairs (`chair`) and screens (`tv`) | No single model found all three classes in the office pilot run: COCO finds no desks, YOLOE finds no screens (runs A and B); both are already installed and need no annotation, unlike fine-tuning. Chairs work with both; they are taken from COCO so YOLOE is used only for what COCO lacks. Cost: a second model pass per frame. Agreed 1 Dec as the next try; the run worked (84 / 107 / 98), so it is the default since 1 Dec | Proposed (default config) |
| 14 | Each target class comes from exactly one model; a config mapping a class in two models is a user error | Two models detecting the same class would report every object twice, and stage 2 cannot tell which detections show the same object | Implemented |

## Adapted to the code review conventions (21 Nov)

The first draft was written before the stage 1 code reviews (`development/00-project.md`,
3 Nov). Before it was committed, it was adapted to the rules introduced there:

| Decision | Why | Status |
|---|---|---|
| Settings are type-checked (`image_size: 640.5`, `"640"` or `true` are rejected, not converted); a missing `detection` section is reported as a user error | Same rule as for the `frames` settings since the code review: a typo in a hand-edited config must not be silently truncated or crash with a traceback | Implemented |
| A re-run deletes `detections.json` and all debug images first | Same rule as stage 1: a failed re-run must not leave outputs behind that belong to other settings | Implemented |
| Missing or unreadable frame images in the debug output are skipped with a warning | Same behaviour as the stage 1 contact sheet | Implemented |
| The contact sheet code is shared by stages 1 and 2 (`images.contact_sheet`) | Both stages draw the same kind of grid; stage 1 output is unchanged | Implemented |

## Open

- Record the office room again following guide v0.3 (≥ 60 s, slower, 1080p) and check whether
  track fragmentation and missed far desks improve. Fine-tuning only if they do not.
- Compute time of two models per frame (reported separately for H1).
- Desks further back or behind other desks are often missed (YOLOE run); check whether a
  slower recording that walks into the aisles fixes this.
- Track fragmentation at 3 fps (pilot run 4.02): check whether a slower recording is enough,
  or whether stage 2 needs more frames than stage 1 samples (e.g. a higher `sample_fps`).
- Model size (n / s / m), BoT-SORT vs. ByteTrack, confidence threshold (tuned on pilot
  recordings only).
- Laptops on desks: COCO class `laptop` is not mapped yet; whether it counts as a screen is a
  seat-derivation question (stage 5).
- The spike runs on the GPU workstation: Ultralytics is already installed there (`gpu` extra,
  3 Nov); the laptop has no PyTorch.
- Compute time of the stage on the GPU workstation (reported separately for H1).
