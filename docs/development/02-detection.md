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

## Decisions

| # | Decision | Why | Status |
|---|---|---|---|
| 1 | Segment every kept frame, not only the keyframes | More views per object make tracking possible (at 3 fps) and give stage 4 more observations; VGGT's frame limit (measured in the stage 3 spike) does not apply to detection (`01-frames.md`, problem) | Proposed |
| 2 | Map model classes to desk / chair / screen via a config table; start with COCO `dining table`, `chair`, `tv` | Pretrained COCO has no "desk" class; the table lets a fine-tuned model with its own names use the same code. Whether COCO is good enough is decided in the spike | Proposed |
| 3 | Run detection and tracking as two steps instead of `YOLO.track()` | In the Ultralytics source (8.4), track mode replaces the results with the tracked subset: a detection without a confirmed track (new object, or an object seen in only one sampled frame) is dropped. Here every detection is kept and only the track ID is missing (`null`) | Implemented |
| 4 | One tracker per target class | Ultralytics trackers associate by box overlap and ignore the class; a chair in front of a desk could take over the desk's track | Implemented |
| 5 | Track IDs are only a hint for stage 4 | Tracking on sampled frames with gaps (dropped blurry frames) will fragment tracks; stage 4 merges in 3D anyway | Proposed |
| 6 | BoT-SORT as start tracker | It has global motion compensation (sparse optical flow) for a moving camera; ByteTrack has none. Both selectable, compared in the spike | Proposed |
| 7 | Masks as outer contour polygons (frame pixels) in `detections.json`, computed from full-resolution masks (`retina_masks`) | Bit masks for every detection of every frame would be hundreds of MB per run; polygons are small and can be rasterized again. Several polygons per object, because a partly occluded desk falls into several parts. Holes are not kept | Proposed |
| 8 | Start values: `yolo26s-seg.pt`, input size 640, confidence 0.25, tracker defaults | Ultralytics defaults and a middle model size, only to run the spike; to be compared there | Proposed |
| 9 | Debug output: detections drawn on every frame, keyframe contact sheet, track timeline | Overlays to judge the detections; the timeline shows at a glance whether tracks are stable or fragmented | Implemented |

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

- Run the spike on the pilot frames: detection quality of the pretrained classes, model size
  (n / s / m), BoT-SORT vs. ByteTrack, confidence threshold (tuned on pilot recordings only).
- Laptops on desks: COCO class `laptop` is not mapped yet; whether it counts as a screen is a
  seat-derivation question (stage 5).
- The spike runs on the GPU workstation: Ultralytics is already installed there (`gpu` extra,
  3 Nov); the laptop has no PyTorch.
- Compute time of the stage on the GPU workstation (reported separately for H1).
