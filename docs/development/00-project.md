# Project-wide Decisions: Development Record

Decisions that are not tied to one stage, how they came about and why. The current state is in
[`technical-setup.md`](../technical-setup.md), sections 1–4 and 6. Reasons are only filled in
where they were written down; "—" means the reason still has to be recorded.

## Timeline

| Date | Step | Commit |
|---|---|---|
| 23 Oct 2026 | Project start: technical setup v0.2, repository skeleton (one package per stage, run folders, CLI) | `5167f51` |
| 26 Oct 2026 | Technical setup v0.3: output changed from SVG to the BeSeated map format (JSON) | `ff1c0ea` |
| 2 Nov 2026 | Stage 1 implemented ([`01-frames.md`](01-frames.md)) | `ff2d1b9` |
| 3 Nov 2026 | Hardware specs corrected: the GPU workstation has an RTX 5060 Ti with 16 GB; the earlier "RTX 5070, 12 GB" was wrong information | — |
| 3 Nov 2026 | Code review of the stage 1 branch: "latest run" lookup and CLI exit codes fixed (see below) | — |
| 3 Nov 2026 | Code review, remaining findings: `run` section of configs and run folder check (see below) | — |
| 3 Nov 2026 | GPU workstation set up: WSL2 + Ubuntu, Python 3.11, PyTorch cu128, VGGT, pycolmap (see below) | — |
| 21 Nov 2026 | Stage 2 implemented, not yet run on a real video ([`02-detection.md`](02-detection.md)); technical setup v0.4 | — |
| 30 Nov 2026 | Human in the loop changed: correction file instead of the BeSeated editor, which does not exist; manual baseline written as map records by a developer; technical setup v0.5 (see below) | — |
| 1 Dec 2026 | First office pilot video (`room1.mp4`, run name `4.02`); stage 2 settings (model, prompts, NMS) chosen on it, so this room is a pilot room and is not used for the evaluation (see "Scope and workflow") | `63954d4` |

## Scope and workflow

| Decision | Why | Status |
|---|---|---|
| One video = one office room | — | Decided |
| Terminal (CLI) only, no custom UI | — | Decided |
| Corrections in the existing BeSeated editor (human in the loop), no custom editor | — | Replaced 30 Nov: the editor does not exist (see below) |
| Flagging uncertain results to the user is out of scope | — | Decided |
| Metric accuracy out of scope; what counts is seat count, relative arrangement, plausible room shape | — | Decided |
| Desks are the target objects; chairs and screens are detected only as context indicators (e.g. to split a desk bench into seats) | — | Decided |
| Recording time counts towards the editing time of the semi-automated path; compute time is reported separately (H1). Since 30 Nov the path is recording + tool + correction file | — | Decided |
| Start with a technical spike on one test video | — | Decided |
| The office room of the first office pilot video (`data/raw/pilot/room1.mp4`, run name `4.02`, 1 Dec) is a pilot room and is not one of the evaluation rooms; the evaluation uses other rooms | Stage 2 settings (model, prompts, NMS, later the threshold) are chosen by looking at this room's results; evaluating on the same room would measure a result tuned to it. The room could have been an evaluation room, but another room can be used instead (confirmed 1 Dec) | Decided |

## Output format: from SVG to the BeSeated map format

**v0.2 (23 Oct):** the tool would produce one SVG per room "in BeSeated style"; storage in the
BeSeated database was planned for later. The structure of the BeSeated SVG was an open point.

**v0.3 (26 Oct):** the BeSeated map format was described from the backend
([`beseated-map-format.md`](../beseated-map-format.md)). Finding: a BeSeated map is **not** an
SVG but a list of `FloorDistribution` records (axis-aligned rectangles). So:

| Decision | Why | Status |
|---|---|---|
| Output is one map file per room in the BeSeated map format (JSON); SVG only as a preview | That is the format the backend imports and the editor works on | Decided |
| The tool never writes to the BeSeated database; the file is imported in a separate step | — | Decided |
| Reference maps for the evaluation are fetched from the BeSeated API in the same format | So the evaluation compares like with like | Proposed |
| Scale of existing maps (desk = 40 × 20 units) | BeSeated draws text and icons at fixed sizes in map units | Proposed |

Details and the consequences for stages 6 and 7: `technical-setup.md`, section 5.6 (section 5.5
until v0.3; renumbered when stage 2 got its own section).

The reason "the editor works on" this format assumed a BeSeated map editor; that assumption was
wrong (see the next section). The format decision itself is unchanged.

## Human in the loop: correction file instead of the BeSeated editor (30 Nov)

**Up to v0.4:** generated maps were to be imported into BeSeated and corrected in "the existing
BeSeated editor"; for the manual baseline the test person would draw the room directly in that
editor.

**Finding:** that editor does not exist. BeSeated has no UI for creating or editing maps; one is
planned, but it is not available for this project. Today a developer creates every map by hand:

- they write the floor, rooms and desks directly into the BeSeated database;
- they test the result in a local development environment, then push it to production as an
  SQL script;
- the floor plan comes together by trial and error: rooms and desks are created one by one, and
  only at the end can the developer judge the map as a whole;
- scale is a particular problem: existing maps do not share one scale or aspect ratio.

| Decision | Why | Status |
|---|---|---|
| The user corrects the generated map with a correction file (add, remove, move seats; maybe change the room size); the tool reads it and exports the map again. CLI only, no custom UI | The BeSeated editor the workflow relied on does not exist; a custom UI or editor was already ruled out | Decided |
| Manual baseline (H1): a developer creates the room by hand as map records (SQL/JSON in the BeSeated map format) | That is how maps are created today | Decided |
| Semi-automated path for H1 = recording + tool + correction file + import; recording time still counts, compute time is still reported separately | Follows from the new correction step; the time rule itself is unchanged | Decided |
| For both paths the H1 time ends when the map is pushed to production | — | Decided |
| Developers carry out both paths; non-technical persons only once BeSeated has an editor (future work) | Like is compared with like: the baseline needs people who can write map records by hand | Decided |
| Fields without a result (`owner`, `reservable`, …) get default values or `null`; they are adjusted later via the BeSeated endpoints or set directly in the JSON when known | They are required by the format but not produced by the tool; there is no editor to set them | Decided |
| The planned BeSeated editor is out of scope; it can be mentioned as future work | It is not available for this project | Decided |
| Corrections are applied in stage 7, not in a new stage or a separate command | Re-export is just `seatmap export`; validation and SVG drawing exist only once; a stage 8 would run inside `seatmap run` without a correction file; a separate command's output would go stale when stage 7 is re-run | Proposed |
| Correction file `corrections.yaml` at the top level of the run folder | Stages delete their previous outputs before running, so a file in a stage folder would be lost on a re-run; no stage writes to the top level | Proposed |
| Seats referenced by the number shown in the SVG preview; no renumbering after corrections | The user reads the numbers off the preview; stable numbers let the correction loop be repeated | Proposed |
| Correction file stores a fingerprint of the stage 6 layout; a mismatch is a user error | Seat numbers only mean something for the layout they were read from; after a stage 6 re-run, corrections could silently hit the wrong seats | Proposed |
| The uncorrected map is kept next to the corrected one (`room_<name>.generated.json`) | The generated result is still evaluated; the difference shows which corrections were needed | Proposed |

Format and details: `technical-setup.md`, section 5.7.

**Open, found while updating the docs:** section 5.6 asks stage 6 to use "the scale of existing
maps" (one desk = 40 × 20 units), but existing maps do not share one scale. Not resolved yet
(`todo.md`, stage 6).

## Privacy

| Decision | Why | Status |
|---|---|---|
| No anonymization stage; persons are excluded by the recording guide, a video with a person is recorded again | — | Decided |
| Reflections (mirrors, glass, switched-off screens) count as persons | Pilot run 1: the person filming was visible in a mirror ([`01-frames.md`](01-frames.md)) | Proposed |

The exposé still describes blurring; it has to be updated (`todo.md`).

## Technology and environment

| Decision | Why | Status |
|---|---|---|
| Python | — | Decided |
| Everything runs locally, no cloud services | — | Decided |
| VGGT for camera poses and depth, COLMAP as fallback | — | Decided |
| Ultralytics YOLO26-seg for detection and tracking | — | Decided |
| GPU workstation runs Windows + WSL2 with Ubuntu | VGGT and COLMAP are much easier to install on Linux; CUDA works inside WSL2 | Decided |
| PyTorch with CUDA 12.8 or newer | Older builds do not support the RTX 50 series | Decided |
| Confidence threshold for detections, tuned on pilot recordings only, never on evaluation rooms | — | Decided |
| The same applies to every other setting chosen by looking at results (model, prompts, NMS, frame and tracker settings): only pilot rooms, never evaluation rooms | Same reason as for the threshold; stage 2 is the first stage where settings are chosen by looking at detections (1 Dec) | Decided |
| Fixed file formats per stage (JSON, JPG, `.npy`, PLY), one module and CLI command per stage, debug output per stage, frozen `config.yaml` per run | Every stage can be re-run on its own; runs are reproducible; debug images help troubleshooting and serve as thesis figures | Decided |

**GPU workstation specs corrected (3 Nov):** up to v0.3 the setup listed the GPU workstation as
an RTX 5070 with 12 GB VRAM. **That was wrong information, not a hardware change:** the machine
was never a 12 GB machine. Checked on the machine itself (`nvidia-smi`, system info): NVIDIA
GeForce RTX 5060 Ti with 16 GB VRAM (Blackwell, driver 621.01), AMD Ryzen 7 7800X3D, 32 GB
DDR5-4800, Windows 11 Pro.

Consequences:

- Still RTX 50 series, so the CUDA 12.8+ requirement is unchanged.
- Everything sized for 12 GB was based on the wrong value. In particular the VGGT estimate of
  40–50 frames at once, and with it the choice of 40 keyframes in stage 1
  ([`01-frames.md`](01-frames.md), decision 10). With 16 GB more keyframes may fit; the actual
  limit is measured in the stage 3 spike.

## Run folders and CLI: fixes from the code review (3 Nov)

| Decision | Why | Status |
|---|---|---|
| Each run stores its exact creation time with UTC offset (`run.created` in `config.yaml`); "latest run" (stage commands without a run folder) is chosen by it, not by the folder name. Older runs without it fall back to the timestamp in the folder name (see second review below) | The folder name only has minute resolution and local time: two rooms started in the same minute were ordered alphabetically, and after the switch to winter time a newer run could sort before an older one, so a stage could silently re-process the wrong room | Implemented |
| `seatmap run` / `resume` without `--until` fail (exit code 1) if not a single stage ran; with `--until` every requested stage must run | `resume --from detection` returned 0 although nothing was computed, while `seatmap detection` returned 1 for the same situation; scripts would treat it as success | Implemented |
| The `run` section of a run's config is always written by the tool: a `run` section in the default or experiment config is replaced (with a note on the console), not merged | A `run:` key in an experiment config silently overwrote the room and video, and the stage then crashed. It is replaced rather than rejected, so the frozen `config.yaml` of an earlier run can be passed as `--config` to repeat an experiment | Implemented |
| A folder only counts as a run folder if its `config.yaml` has a `run` section with room and video | A copy of `configs/default.yaml` in a folder was accepted and failed later inside the stage with a traceback | Implemented |

## Run folders and CLI: second code review (3 Nov)

| Decision | Why | Status |
|---|---|---|
| Runs without `run.created` are ordered by the timestamp in their folder name, not by the modification time of `config.yaml` | The stage's own error message asks the user to edit an old run's `config.yaml`; that changed its modification time and made the old run the "latest run", so the next command without a run folder would process the wrong room | Implemented |
| "Latest run" skips folders that cannot be loaded (invalid YAML, no `run` section, `run.created` not ISO 8601) with a warning instead of failing | One broken or foreign folder in `runs/` made every command without an explicit run folder fail, even if the newest run was fine | Implemented |
| Invalid YAML in a config or run `config.yaml` is reported as a user error (message, exit code 1) | It crashed with a Python traceback, although a typo in a hand-edited config is a user error | Implemented |
| Room names must not start or end with whitespace or contain control characters | `--room " 4.02"` was accepted, so the folder name and later the BeSeated element names (` 4.02-T1`) would not match the reference map | Implemented |
| `seatmap evaluate <reference> [run_dir]` keeps the new argument order | The review flagged that the order changed against `main`. Kept: an optional positional (`run_dir`, default latest run) must come last, the README already shows this order, and evaluation is not implemented yet, so no existing calls break. Confirmed 3 Nov | Decided |

## Windows setup without uv (3 Nov)

Observed on the GPU workstation (Windows, PowerShell): `seatmap` was not found. PyCharm had
created `.venv` on Python 3.14 (the only installed version) without installing the project, so
it held only pip. Fix: install Python 3.11, recreate `.venv` with `py -3.11 -m venv`, then
`pip install -e ".[dev]"`; 56 tests pass.

| Decision | Why | Status |
|---|---|---|
| README setup also covers Windows PowerShell without uv (venv via `py -3.11`, `Activate.ps1`, execution policy), the PyCharm interpreter choice, and the direct commands behind the `make` targets | uv was not installed and the README only showed uv; `make` does not exist on Windows; the `.venv\Scripts\activate` hint does not work in PowerShell; PyCharm's own venv caused the problem | Implemented |

## GPU workstation setup in WSL2 (3 Nov)

Setup steps from `technical-setup.md`, section 4.3, carried out on the GPU workstation.

- **WSL2:** the first attempt failed. `wsl --status` reported that WSL2 could not start because
  the *Virtual Machine Platform* feature was missing, although Task Manager showed CPU
  virtualization as enabled. After WSL was installed again and Windows restarted, Ubuntu ran.
- **Python:** Ubuntu ships Python 3.14.4 as system Python; Python 3.11.18 was installed with
  `uv python install 3.11` and the venv created with `uv venv --python 3.11`.
- **Repository:** cloned into the Linux home folder (`~/BA-SB-2026-27_Seatmaps`), not under
  `/mnt/c`, because file access across the Windows mount is slow.
- **PyTorch:** 2.11.0+cu128 from the `cu128` index; `torch.cuda.is_available()` is `True`,
  device RTX 5060 Ti. `nvidia-smi` works inside Ubuntu through the Windows driver
  (KMD 621.01, 16 311 MiB); no driver is installed inside Ubuntu.
- **Project:** `uv pip install -e ".[dev,gpu,colmap]"`; 56 tests pass on Python 3.11 in WSL.
- **VGGT:** cloned from `facebookresearch/vggt` into `~/vggt`, installed with
  `uv pip install --no-deps -e ~/vggt` plus `huggingface_hub einops safetensors pillow`.
  `--no-deps` was used as a precaution against VGGT's pinned dependencies replacing the cu128
  PyTorch build with an older one (the pins themselves were not checked). Afterwards PyTorch
  was still 2.11.0+cu128. The `facebook/VGGT-1B` weights (5.03 GB) download and load onto the
  GPU with 5.03 GB VRAM allocated; no inference has been run yet.
- **COLMAP fallback:** pycolmap 4.2.1 (from the `colmap` extra); the COLMAP binary is not
  installed.

| Decision | Why | Status |
|---|---|---|
| VGGT is installed from source without its dependencies (`--no-deps`), its runtime dependencies are added by hand | Keeps the PyTorch cu128 build that the RTX 50 series needs | Implemented |

**Licensing note:** Ultralytics YOLO is AGPL-3.0 (fine for the thesis, commercial use in
BeSeated would need an Enterprise license). VGGT and SAM 3 licenses still to be checked.
