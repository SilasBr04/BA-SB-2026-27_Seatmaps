# CLAUDE.md

Bachelor thesis prototype: semi-automated generation of 2D office seat maps (BeSeated entity JSON + SVG preview)
from smartphone videos of a single office room.

The full technical setup (purpose, workflow, key decisions, hardware, pipeline stages, tech
stack, open points) lives in `docs/technical-setup.md` and is imported below. Respect the
status labels there: only **Decided** items are fixed; **Proposed** and **Open** items need
confirmation before being treated as settled. Keep that file updated when decisions change.

## Documentation

This is a thesis project, so the way it was built is documented, not only the result:

- `docs/technical-setup.md` — current state (what the system does). Update it when a decision
  changes.
- `docs/development/<NN>-<stage>.md` (`00-project.md` for cross-cutting topics) — development
  record: timeline, decisions with reasons and status, pilot runs with numbers and findings,
  rejected alternatives. Whenever something is decided, implemented or changed after a test,
  add it there in the same change. Record only reasons that were actually given or observed;
  ask if the reason is unknown.
- `docs/todo.md` — tick off items when done; add new ones that come up.
- `docs/recording-guide.md` — rules for the person filming; update with findings from pilot runs.

## Code structure

- `src/seatmap/<stage>/stage.py` — one package per stage with entry point `execute(run: Run)`.
  Stages: `frames`, `detection`, `reconstruction`, `topview`, `seats`, `layout`, `export`;
  `evaluation/evaluate.py` sits outside the pipeline.
- `runs.py` — `Run` (run folder + frozen config) and `STAGE_DIRS`. A stage reads only previous
  stages' folders via `run.stage_dir(name)`, writes only to its own, and puts debug
  visualizations in `run.debug_dir(name)`.
- `pipeline.py` — ordered `STAGES` registry; `cli.py` derives one command per stage from it.
- `config.py` — `configs/default.yaml` merged with an optional experiment config; stage
  settings live under a key named after the stage.
- New stage settings go into `configs/default.yaml`; mark unconfirmed values as proposed.

## Code conventions (from the code reviews)

- Stage settings: `Settings.from_config` with type checks; a missing section or a wrong type
  raises `UserError` (a user mistake: message and exit code 1, no traceback).
- A stage deletes its previous outputs and debug images first, so a failed re-run leaves
  nothing stale behind.
- Images only via `seatmap.images` (`cv2.imread`/`imwrite` fail on non-ASCII Windows paths).
- Heavy GPU libraries are imported only in one adapter module (e.g. `detection/model.py`) and
  replaced by fakes in the tests, so the tests run on the laptop.

## Commands

- `make test` / `make lint` (ruff + strict mypy) / `make format`
- Windows has no `make`; in the active `.venv`: `pytest`, `ruff check src tests`,
  `ruff format --check src tests`, `mypy src tests` (format: `ruff check --fix src tests`,
  `ruff format src tests`)
- `python -m seatmap --help`

## Machines

- Laptop (Windows, no CUDA): coding, tests, light stages. No PyTorch, Ultralytics or VGGT;
  do not run or install the GPU stages there.
- GPU workstation: the GPU stages run in WSL2 (Ubuntu), in a separate clone in
  `~/BA-SB-2026-27_Seatmaps`. Code moves between machines only via Git; videos are copied by
  hand (README, "Working on the GPU workstation").

## Git and data

- The GitHub repository is **public**. Never commit videos, `data/`, `runs/` or model weights.
- Check `git status` and pull before starting work; the branch may have moved on another
  machine.
- **The user commits and pushes.** Prepare the change and suggest a commit message; do not
  commit yourself.
- One branch per stage (`Stage-<n>`). Commit messages: `Seatmapsgenerator-<N> : <summary>`;
  `<N>` is a running number the user increases after a bigger change is finished.
- Commit hashes are filled into the timelines in `docs/development/` afterwards (`—` until
  then), together with the next doc change.

@docs/technical-setup.md
