# Technical Setup

**Project:** Semi-automated generation of 2D office seat maps from camera recordings using AI
**Context:** Bachelor thesis, Silas Bräunlich, Provadis Hochschule (BBIM23)
**Status:** 30 Nov 2026 · v0.5 (work in progress)

Status labels used in this document: **Decided** · **Proposed** (not yet confirmed) · **Open**

---

## 1. Purpose

The prototype takes an ordinary smartphone video of **a single office room** and produces a
schematic seat map for the booking tool BeSeated: a **map file in the BeSeated map format**
(JSON with one record per room and desk, see 5.6) plus an SVG preview.

The map contains one room rectangle and one equally sized rectangle per bookable seat.
What matters:

- complete seat count (every seat exactly once)
- relative arrangement (rows, columns, blocks separated by aisles)
- plausible room shape

Distances, sizes and angles are normalized; metric accuracy is out of scope.
**Desks** are the target objects. **Chairs and screens** (monitors and TVs, one merged class) are
detected but not drawn; they are context indicators used to identify seats, e.g. to split a long
desk bench into several seats.

## 2. User Workflow

```
[1] Record  →  [2] Run tool in terminal  →  [3] Automatic processing  →  [4] JSON file + SVG preview
      →  [5] Check preview, write correction file, re-export  (repeat until correct)
      →  [6] Import into BeSeated  →  [7] Use
```

1. **Record:** A person films one office room with a smartphone, following a short recording
   guide (walk slowly, every desk in view). **No persons may appear in the video**; if someone
   does, the video is recorded again.
2. **Run:** The video is passed to the tool via a terminal command, together with the room name
   (e.g. `4.02`).
3. **Process:** The pipeline runs without user interaction (see section 5).
4. **Result:** One JSON file with the room's BeSeated entities, plus an SVG preview.
5. **Correct (human in the loop):** The user checks the SVG preview. Missing, wrong or misplaced
   seats and a wrong room size are fixed in a **correction file** (section 5.7). The tool reads
   the file and exports the map again (`seatmap export`). This is repeated until the preview is
   correct. There is no custom UI; the CLI is the only interface.
6. **Import:** The corrected JSON is imported into the BeSeated backend (separate step, outside
   the tool).
7. **Use:** The map is released and seats become bookable.

BeSeated has **no map editor**: there is no UI for creating or editing maps. One is planned, but
it is not available for this project. Today a developer creates every map by hand: they write the
floor, rooms and desks directly into the BeSeated database, test the result in a local
development environment, and push it to production as an SQL script. The map is built by trial
and error: rooms and desks are created one by one, and only at the end can the developer judge
the map as a whole.

**Manual baseline (for evaluation, H1):** A developer creates the room by hand as map records
(SQL/JSON in the BeSeated map format), as is done today; steps 1–5 are skipped. The
semi-automated path is recording + tool + correction file + import. For both paths the time
ends when the map is pushed to production. Both paths are carried out by developers, so like is
compared with like; once BeSeated has an editor, non-technical persons could do this as well
(future work).

## 3. Key Decisions

| Topic | Decision | Status |
|---|---|---|
| Input | One video = one room | Decided |
| Output | One map file per room in the BeSeated map format (section 5.6); SVG only as preview; no integration into a full floor map | Decided |
| Storage in BeSeated | The map file is imported into the backend in a separate step; the tool never writes to the BeSeated database | Decided |
| User interface | Terminal (CLI) only, no custom UI | Decided |
| Human in the loop | The user corrects the generated map with a correction file (add, remove, move seats; change the room size); the tool reads it and exports the map again. No custom UI or editor | Decided |
| BeSeated map editor | BeSeated has no UI for creating or editing maps; today a developer writes maps into the database by hand and moves them to production as an SQL script. The planned BeSeated editor is out of scope (future work) | Decided |
| Manual baseline (H1) | A developer creates the room by hand as map records (SQL/JSON in the BeSeated map format), as today | Decided |
| Flagging uncertain results to the user | Out of scope | Decided |
| Privacy | No anonymization stage; persons are excluded by the recording guide | Decided |
| Uncertain detections | Confidence threshold; confidence values are kept in intermediate data for analysis. Threshold is tuned on pilot recordings, never on the evaluation rooms; the same holds for every setting chosen by looking at results (model, prompts, …). The room of the first office pilot video (`room1.mp4`, 1 Dec) is therefore a pilot room, not an evaluation room | Decided |
| Camera motion | Primary: VGGT (camera poses + depth as an aid for the 2D top view). Fallback: COLMAP | Decided |
| Time measurement (H1) | The semi-automated path is recording + tool + correction file + import; recording time counts towards it; compute time is logged and reported separately. For both paths the time ends when the map is pushed to production | Decided |
| Test persons (H1) | Developers carry out both paths (like with like); non-technical persons only once BeSeated has an editor (future work) | Decided |
| Language | Python | Decided |
| Compute | Everything runs locally, no cloud services | Decided |
| Getting started | Technical spike with one test video | Decided |

## 4. Hardware and Environment

### 4.1 Machines

| Machine | Specs | Role |
|---|---|---|
| GPU workstation | NVIDIA GeForce RTX 5060 Ti (16 GB VRAM, Blackwell), AMD Ryzen 7 7800X3D (8 cores), 32 GB DDR5-4800 RAM, Windows 11 Pro | Runs the full pipeline, model training, evaluation |
| Laptop | AMD Ryzen 5 5500U, integrated Radeon graphics (no CUDA), 16 GB RAM | Optional: coding, light stages (frame extraction, layout, SVG) |

Code is kept in sync between both machines via Git. Data and run outputs are not committed.

### 4.2 Software Environment (GPU workstation)

| Component | Choice | Notes |
|---|---|---|
| OS | Windows 11 Pro + **WSL2 with Ubuntu** | VGGT and COLMAP are much easier to install on Linux; CUDA works inside WSL2 |
| GPU driver | Current NVIDIA driver (installed on Windows; 621.01 as of 3 Nov 2026) | Required for RTX 50 series (Blackwell); WSL2 uses the Windows driver, no driver inside Ubuntu |
| CUDA / PyTorch | PyTorch build with **CUDA 12.8 or newer** | Older builds do not support the RTX 50 series |
| Python | 3.11 | |
| Package management | uv (or pip + venv) | |
| Version control | Git + GitHub | |

### 4.3 Setup Steps

1. Install the latest NVIDIA driver on Windows.
2. Enable WSL2 and install Ubuntu (`wsl --install -d Ubuntu`).
3. Inside Ubuntu: install Git, Python 3.11 and uv.
4. Clone the repository and create a virtual environment.
5. Install PyTorch with CUDA 12.8+ (from the official PyTorch index, `cu128` or newer).
6. Verify the GPU: `python -c "import torch; print(torch.cuda.is_available(), torch.cuda.get_device_name(0))"`
7. Install the project dependencies (section 6).
8. Install VGGT from its official repository with `--no-deps` (so the cu128 PyTorch build is
   kept) plus `huggingface_hub einops safetensors pillow`; install `pycolmap` as fallback.

**Done on the GPU workstation (3 Nov 2026):** PyTorch 2.11.0+cu128, VGGT-1B loads on the GPU,
pycolmap 4.2.1; details in [`development/00-project.md`](development/00-project.md).

## 5. Pipeline Architecture

### 5.1 Principles

- **One module per stage**, each with its own CLI command. A stage only reads the outputs of the
  previous stage(s) and writes to its own folder.
- **Every stage can be run and re-run on its own.** Errors are fixed where they occur without
  recomputing the whole pipeline.
- **Fixed file formats:** structured data as JSON with a defined schema, images as JPG, depth
  data as NumPy arrays (`.npy`), point clouds as PLY.
- **Every stage writes a debug visualization** (e.g. detections drawn on frames, top-view plot)
  for troubleshooting and as figures for the thesis.
- **One `config.yaml` per run**, copied into the run folder for reproducibility.

### 5.2 Stages

| # | Stage | Input | Output (intermediate product) | Technology |
|---|---|---|---|---|
| 1 | Frame extraction | Video + room name | Sharp frames, keyframe subset, frame list | OpenCV |
| 2 | Detection + tracking | Frames | Per frame: class (desk, chair, screen), mask, confidence, track ID | Ultralytics YOLO26-seg + tracking (BoT-SORT / ByteTrack) |
| 3 | Camera motion + depth | Keyframes | Camera poses, depth maps, point cloud | VGGT (fallback: COLMAP) |
| 4 | Top view | Outputs of 2 + 3 | Each furniture item exactly once as a 2D footprint; floor points of the room | Open3D, NumPy, shapely, scikit-learn |
| 5 | Seat derivation | Top-view objects | Seats with position and orientation; context indicators switchable (H3) | NumPy, shapely |
| 6 | Layout normalization | Seats + floor points | Room rectangle; equally sized seat rectangles on a grid with block, row, column | NumPy, scikit-learn |
| 7 | Export | Normalized layout (+ correction file, if present) | JSON with BeSeated entity records; SVG preview | Pydantic, svgwrite |

Stages 2 and 3 are independent of each other. The user's corrections are applied in stage 7
(section 5.7, Proposed).

**Outside the pipeline:** an evaluation command that compares the stage 6 output with a reference
map (seat count error, precision, recall, F1, preserved spatial relations).

### 5.3 Run Folder Layout

```
runs/4.02_2026-11-20_1430/
  config.yaml
  corrections.yaml             (written by the user, section 5.7; Proposed)
  01_frames/
  02_detections/
  03_reconstruction/
  04_topview/
  05_seats/
  06_layout/
  07_export/room_4.02.json     (map to import, corrections applied)
  07_export/room_4.02.svg      (preview)
```

### 5.4 Stage 1 – Frame Extraction (Implemented)

Two consumers with different needs: detection benefits from many frames; VGGT can only process
a limited number of frames at once (estimated 40–50 with 12 GB VRAM; the workstation has 16 GB,
the actual limit is measured in the stage 3 spike). Stage 1 therefore outputs all usable frames plus a
smaller keyframe subset.

1. **Read video:** frame rate, resolution, duration and rotation metadata (smartphones often
   store rotation as metadata only).
2. **Sample frames:** e.g. 3 frames per second.
3. **Drop blurry frames:** sharpness per frame via Laplacian variance; frames clearly below the
   video's average are removed.
4. **Resize:** e.g. to 1280 px width.
5. **Select keyframes:** split the video into e.g. 40 equal time windows and take the sharpest
   frame of each.

Output in `01_frames/`: `frames/*.jpg`, `frames.json` (frame number, timestamp, sharpness,
keyframe flag, video metadata), a keyframe contact sheet and a sharpness-over-time plot.
Configurable: sampling rate, sharpness threshold, number of keyframes, target width.

**Implemented.** Start values **Decided** (3 Nov 2026): 3 fps, 1280 px width, 40 keyframes,
sharpness ratio 0.5, minimum keyframe interval 1.5 s, minimum keyframe gap 0.75 s. The number
of keyframes is re-checked against the VRAM limit in the stage 3 spike.

- OpenCV applies the rotation metadata while decoding; frames are stored upright and the angle
  is only recorded. Timestamps come from the video's presentation times (variable frame rate).
- Frames are only downscaled, never upscaled (a 1080 px portrait video keeps its width).
- Sharpness is computed on the resized grayscale frame, so values are comparable between videos
  of different resolution.
- Dropped frames stay in `frames.json` (`kept: false`, no file) for analysis.
- Keyframes are chosen from kept frames only; a window without kept frames stays empty, so a
  video can yield fewer than `num_keyframes` keyframes (counted in the `frames.json` summary).
- Short videos get fewer keyframes: at most one per `min_keyframe_interval_s` (1.5 s), capped at
  `num_keyframes` (40). The cutoff follows from both values: 40 x 1.5 s = 60 s; longer videos
  always get 40 windows, a 28 s video gets 18.
- Adjacent keyframes are at least `min_keyframe_gap_s` (0.75 s) apart; otherwise the sharpest
  frames of two neighbouring windows can sit at their shared border and show the same view.
  With the gap, keyframes are chosen over the whole video, not greedily per window: as many
  windows as possible get a keyframe, then total sharpness is maximized. A window that cannot
  get a keyframe without breaking the gap stays empty.

How stage 1 was developed and why: [`development/01-frames.md`](development/01-frames.md).
Recording rules for the person filming: [`recording-guide.md`](recording-guide.md) (draft).

### 5.5 Stage 2 – Detection + Tracking (Proposed)

Every kept frame of stage 1 (not only the keyframes) is segmented with one or more
Ultralytics segmentation models (YOLO26-seg, YOLOE-seg); detections are then tracked over the
frames in time order.

1. **Segment:** `detection.models` lists the models. Per model, `classes` maps the model's
   class names to desk, chair or screen (pretrained COCO: `dining table` → desk, `chair` →
   chair, `tv` → screen; names the model does not have are ignored, so the same setting can
   hold the names of a fine-tuned model), or, for an open-vocabulary model (YOLOE-seg),
   `prompts` maps text prompts (e.g. `desk`) to them. Each target class comes from exactly one
   model, so no object is detected twice. Default (Proposed, 1 Dec): YOLOE-26s with the prompt
   `desk` for desks plus YOLO26s COCO for chairs (`chair`) and screens (`tv`).
2. **Track:** one tracker per target class (BoT-SORT, ByteTrack as alternative), so a chair
   cannot take over a desk's track. Detection and tracking are separate steps instead of
   `YOLO.track()`, because track mode drops every detection without a confirmed track (e.g. a
   desk seen in only one frame). Here every detection is kept; `track_id` (e.g. `desk-3`) is
   `null` where the tracker did not confirm a track. Track IDs are a hint for stage 4, which
   merges objects across frames in 3D.
3. **Masks** are stored as outer contour polygons in frame pixels (one object can have several
   parts when partly occluded); boxes and confidences are stored as well.

Output in `02_detections/`: `detections.json` (settings, summary, per kept frame: index,
timestamp, keyframe flag, image size and its detections with class, model class, confidence,
track ID, box, polygons) and `debug/` (detections drawn on every frame, keyframe contact sheet,
track timeline).
Configurable: models (weights plus class mapping or text prompts each), input size, confidence
threshold, tracker, device.
Official weights given by name are downloaded to `models/` (not committed).

**Status:** implemented; first run on a real office room on 1 Dec 2026. Result: the pretrained
COCO classes find chairs and screens but only 1 of 8 desks, so **the pretrained classes do not
suffice for desks**. A first test with YOLOE-seg and text prompts (`configs/detection-yoloe.yaml`,
Proposed) finds the desks; with the prompt `chair` the chairs as well as COCO, but no prompt tried finds
the screens, which COCO `tv` finds reliably (1 Dec). Both models together find all three
classes (84 desk, 107 chair, 98 screen detections in the office pilot run), so this is the
default now (Proposed); fine-tuning remains the fallback. Open: track fragmentation and desks
further back being missed, both to be checked with a better recording. Start values (`s` model sizes, input size 640,
confidence 0.25, BoT-SORT) are Proposed. Model, tracker and threshold are decided after the
spike on the GPU workstation.

How stage 2 was developed and why: [`development/02-detection.md`](development/02-detection.md).

Stages 3–7 will be detailed step by step.

### 5.6 BeSeated Map Format (target of stages 6 + 7)

The output format is defined by the BeSeated backend in
[`beseated-map-format.md`](beseated-map-format.md) (file format, field rules, JSON Schema,
geometric conventions). The file is imported into the backend; importing is a separate step
outside the tool.

**Key facts:**

- A BeSeated map is **not** an SVG. It is a list of `FloorDistribution` records per floor
  (rooms, desks, …), each an axis-aligned rectangle.
- Desks are not linked to rooms; a desk belongs to a room only because it lies inside the room's
  rectangle and is drawn on a higher layer (`z`).
- Coordinates: origin top-left, y downwards, `x`/`y` = top-left corner, integers ≥ 0.

**What the tool produces (Decided):** one map file per room,
`07_export/room_<room name>.json`: a `floor` object plus `distributions` with one `ROOM` and one
`TABLE` per bookable seat. The fields that carry the result are `name`, `shape`, `type`, `x`,
`y`, `width`, `height`; all other required fields get the convention values below so the file is
schema-valid. They must exist: some have default values (table below), some are `null`. They are
adjusted later via the BeSeated endpoints, or set directly in the JSON when they are known. The
correction file does not change them (section 5.7, Proposed).

| Field | `ROOM` | `TABLE` |
|---|---|---|
| `name` | Room name from the CLI | `<room name>-T<n>`, n = table number (e.g. `FFM-4OG-4.01-T8`) |
| `shape` | `Viereck` | `Viereck` |
| `x`, `y` | `0`, `0` | Top-left corner, inside the room |
| `width` × `height` | From the layout | `40 × 20` or `20 × 40` |
| `z` | `0` | `2` |
| `reservable`, `requestable`, `locked` | `false`, `false`, `false` | `true`, `true`, `false` |
| `owner`, `notification`, `icons` | `null`, `null`, `[]` | `null`, `null`, `[]` |

The `floor` object (`locationId`, `name`, `number`, `main`, `type`) is unknown to the tool and
comes from the `export` section of the config (placeholders for the experiment, Proposed).
Naming is low priority for the experiment; for later use on whole floors, the tool asks for a
floor name and uses it as the prefix instead of the room name.

**Consequences for the pipeline (Proposed):**

- **Stage 6 – axis alignment:** the room is rotated so its main axis lines up with x/y. A seat's
  orientation is expressed only by choosing `40 × 20` or `20 × 40`.
- **Stage 6 – scale:** units have no fixed meaning, but BeSeated draws text and icons at fixed
  sizes in map units, so the map must use the scale of existing maps: one desk = 40 × 20 units
  (roughly 25 units per metre for a 1.6 m desk), rooms about 115–121 wide. Values are rounded
  to integers.
  **Open:** this conflicts with the fact that existing maps do not share one scale or aspect
  ratio (they are built by hand, by trial and error, see section 2). "The scale of existing
  maps" is therefore not well defined; which scale the tool uses still has to be decided.
- **Stage 6 – geometry rules:** every `TABLE` lies completely inside the `ROOM`, desks do not
  overlap (touching edges are allowed), and a strip of about 15 units at the top of the room is
  kept free for the room name.
- **Name length:** element names ≤ 30 characters, so the room name may be at most 26 characters
  (`-T` plus two digits); the CLI rejects longer names.
- **Stage 7 – validation:** the file is checked against the JSON Schema and the geometric
  conventions (format document, sections 6–8) before it is written; after corrections it is
  checked again (section 5.7).
- **Evaluation:** reference maps of the manual baseline are in the same format, so the
  evaluation compares like with like. The developer creates them as map records (SQL/JSON); how
  they get into `data/reference/` (the developer's JSON directly, or fetched via
  `GET /BeSeated/api/locations/{locationId}/floors/{floorId}/floor-distributions` from the
  environment they were tested in) is Open.

**SVG preview (stage 7, debugging and thesis figures only):** drawn from the same records the
way BeSeated draws them: the `viewBox` is the bounding box of all elements, one `<rect>` per
element painted in ascending `z` (room below desks), the room name as text at (5, 12) inside
the room, and the tool's own seat numbers on the desks.

### 5.7 Correction File (Proposed)

The human-in-the-loop step (section 2, step 5) is **Decided**: the user corrects the generated
map with a correction file, the tool exports the map again. Everything below (placement, file
format, CLI) is **Proposed**.

**Placement: part of stage 7, no new stage, no new command.** Stage 7 reads the optional
correction file, applies it to the generated records and validates the result. Reasons:

- A re-export is then just `seatmap export` (or `seatmap resume --from export`); the CLI does not
  grow.
- Validation and SVG drawing exist only once; the generated and the corrected map pass the same
  checks.
- A new stage 8 would run as part of `seatmap run`, although the pipeline runs without user
  interaction and the correction file does not exist yet at that point.
- A separate command writing its own folder would go stale silently: re-running stage 7 would
  not update it.

**Location:** `<run folder>/corrections.yaml`, at the top level of the run folder, not in a stage
folder. Stages delete their previous outputs before they run, so a correction file inside
`06_layout/` or `07_export/` would be lost on a re-run. No stage writes to the top level, so a
re-export never overwrites the corrections. Stage 7 writes a template
(`07_export/corrections.template.yaml`) with the current seats and the layout fingerprint; the
user copies it to the run folder and edits it.

**Format:** YAML (comments allowed, hand-editable, PyYAML is already used for configs).

```yaml
layout: 3f9c2a1b                  # fingerprint of the 06_layout output, copied from the template
room: {width: 130, height: 95}    # optional; the room stays at x = 0, y = 0
remove: [4, 11]
move:
  - {seat: 2, x: 60, y: 30}       # new top-left corner, map units
orient:
  - {seat: 7, orientation: vertical}              # 20 × 40; top-left corner stays
add:
  - {seat: 13, x: 80, y: 70, orientation: horizontal}  # 40 × 20
```

- **Seat reference:** the seat number `n` as drawn in the SVG preview (the `T<n>` of the desk
  name). Numbers are not renumbered after corrections: removed numbers leave a gap, added seats
  carry the number given in the file (it must not be a generated seat's number). So the
  corrected preview shows the same numbers the file refers to, and the loop can be repeated.
- **Coordinates:** map units, top-left corner, as in the map format (section 5.6). The SVG
  preview gets a coordinate grid so positions can be read off.
- **Operations:** `room` (change width/height), `remove`, `move` (absolute `x`, `y`), `orient`
  (`horizontal` = 40 × 20, `vertical` = 20 × 40) and `add`. Applied in this order. An unknown
  seat number, a seat that is both removed and moved, or a duplicate number is a user error.
- **Stale references:** seat numbers are only valid for the layout they were read from. The
  file stores the fingerprint of the `06_layout` output; if stage 6 is re-run and the layout
  changes, stage 7 stops with a user error instead of applying the corrections to the wrong
  seats.
- **Validation:** the corrected map is checked again against the JSON Schema and the geometric
  conventions (section 5.6). If it fails, the error names the seats concerned and no
  `room_<name>.json` is written.

**Output:** `07_export/room_<name>.json` and `.svg` are the map to import (with corrections, or
the generated map if there is no correction file). The uncorrected map is kept as
`07_export/room_<name>.generated.json` and `.svg`, so the generated result can still be evaluated
and compared with the corrected one. Together with the correction file it also records which
corrections were needed.

## 6. Tech Stack

| Area | Library / Tool | Used in | Status |
|---|---|---|---|
| Deep learning framework | PyTorch (CUDA 12.8+) | 2, 3 | Decided |
| Video / image processing | OpenCV | 1, debug images | Decided |
| Object detection + tracking | Ultralytics YOLO26-seg | 2 | Decided |
| Camera poses + depth | VGGT | 3 | Decided |
| Camera poses (fallback) | COLMAP / pycolmap | 3 | Decided |
| 3D processing, floor plane | Open3D | 4 | Decided |
| Numerics | NumPy | all | Decided |
| 2D geometry | shapely | 4, 5, 6 | Decided |
| Clustering (deduplication, rows/columns) | scikit-learn | 4, 6 | Decided |
| SVG preview | svgwrite | 7 | Decided |
| Data schemas | Pydantic | all | Proposed |
| Config | PyYAML | all | Proposed |
| CLI | Typer | all | Proposed |
| Evaluation (matching) | SciPy (Hungarian matching) | evaluation | Proposed |
| Analysis + plots | pandas, matplotlib | evaluation, debug | Proposed |
| Annotation for fine-tuning | Label Studio or CVAT, pre-annotation with SAM 3 | training data | Proposed |
| Testing / linting | pytest, ruff, mypy | dev | Proposed |

**Licensing note:** Ultralytics YOLO is AGPL-3.0 (fine for the thesis; a commercial use in
BeSeated would require an Enterprise license). Licenses of VGGT and SAM 3 must be checked before
any productive use.

## 7. Open Points

| Item | Clarify with | Why it matters |
|---|---|---|
| Import of the map file into the BeSeated backend (who builds it, when) | BeSeated | Without it a generated map cannot be used in BeSeated, and H1 cannot be measured (the time ends when the map is in production) |
| Map scale: existing maps do not share one scale or aspect ratio (section 5.6) | self / BeSeated | Stage 6 needs one fixed scale |
| `floor` values for the test rooms (`locationId`, floor name and number) | BeSeated | Needed for a schema-valid file; placeholders until then |
| Measuring correction time (writing the correction file, re-exports) and the baseline time (developer writing map records); stopwatch or screen recording | self | Measurement data for H1 and H3 |
| Access to the three test rooms | BeSeated / office | Required for the spike and the evaluation |
| Update the privacy statement in the exposé (exclusion of persons instead of blurring) | supervisors | Consistency between exposé and implementation |
| Stage 1 keyframe strategy (equal time windows, sharpest frame each); start values decided 3 Nov | self | Pending confirmation |
| Stage 2: desk detection (COCO insufficient, 1 Dec; YOLOE text prompts vs. fine-tuning), model size, tracker, confidence threshold | self (spike) | Without desks there is no seat map; start values are only Ultralytics defaults |

## 8. Next Steps

1. Confirm stage 1 and detail stages 2–7.
2. Define the technical spike (test video, success criteria).
3. Define build order and timeline.
