"""Stage 2 - detection and tracking of desks, chairs and screens across frames.

Reads: 01_frames/frames.json and the kept frames. Writes to 02_detections/: detections.json
(per frame: class, mask polygons, box, confidence, track ID), debug/ (detections drawn on every
frame, keyframe contact sheet, track timeline). Technology: Ultralytics YOLO26-seg +
BoT-SORT / ByteTrack.

Steps (docs/technical-setup.md, section 5.5):

1. Segment every kept frame (not only keyframes: more views per object help tracking and the
   later merge in stage 4). Only model classes listed in `classes` are detected; they are
   mapped to the target classes desk, chair and screen (pretrained COCO: "dining table" ->
   desk, "tv" -> screen). With `prompts` set, an open-vocabulary model (YOLOE) detects the
   prompt texts instead, and `prompts` replaces `classes` as the mapping.
2. Track each target class with its own tracker over the frames in time order, so a chair can
   never take over a desk's track. Track IDs (e.g. `desk-3`) are a hint for stage 4, which
   merges objects across frames in 3D; a detection whose track is not (yet) confirmed keeps
   `track_id: null` but is not dropped.
3. Masks are stored as outer contour polygons in frame pixels (frames are at most
   `frames.target_width` wide), so stage 4 can rasterize them again.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from seatmap.detection import debug, model
from seatmap.errors import UserError
from seatmap.images import read_image
from seatmap.runs import Run

TARGET_CLASSES = ("desk", "chair", "screen")
TRACKERS = ("botsort", "bytetrack")
DETECTIONS_JSON = "detections.json"
FRAMES_JSON = "frames.json"  # written by stage 1
OVERLAYS_DIRNAME = "frames"
CONTACT_SHEET = "keyframes.jpg"
TRACK_TIMELINE = "tracks.png"


@dataclass(frozen=True)
class Settings:
    model: str
    image_size: int
    confidence_threshold: float
    tracker: str
    device: str | None
    classes: dict[str, str]  # model class name -> target class
    prompts: dict[str, str] | None  # text prompt -> target class (open-vocabulary model only)

    @property
    def mapping(self) -> dict[str, str]:
        """Model class name -> target class; with prompts, the prompts are the class names."""
        return self.prompts if self.prompts is not None else self.classes

    @classmethod
    def from_config(cls, config: Any) -> Settings:
        if not isinstance(config, dict):
            raise UserError("detection: the 'detection' section of the run config is missing")
        missing = [name for name in cls.__dataclass_fields__ if name not in config]
        if missing:
            # e.g. a run created before the key existed; its frozen config.yaml must be updated
            raise UserError(f"detection: missing settings in the run config: {', '.join(missing)}")
        settings = cls(
            model=text(config, "model"),
            image_size=whole_number(config, "image_size"),
            confidence_threshold=number(config, "confidence_threshold"),
            tracker=text(config, "tracker"),
            device=None if config["device"] is None else str(config["device"]),
            classes=class_mapping(config, "classes"),
            prompts=None if config["prompts"] is None else class_mapping(config, "prompts"),
        )
        if settings.image_size <= 0:
            raise UserError("detection: image_size must be > 0")
        if not 0 < settings.confidence_threshold < 1:
            raise UserError("detection: confidence_threshold must be between 0 and 1")
        if settings.tracker not in TRACKERS:
            raise UserError(f"detection: tracker must be one of {', '.join(TRACKERS)}")
        return settings


def number(config: dict[str, Any], name: str) -> float:
    value = config[name]
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise UserError(f"detection: {name} must be a number, got {value!r}")
    return float(value)


def whole_number(config: dict[str, Any], name: str) -> int:
    """An integer setting; 640.0 is accepted, 640.5 is rejected instead of truncated."""
    value = number(config, name)
    if not value.is_integer():
        raise UserError(f"detection: {name} must be a whole number, got {config[name]!r}")
    return int(value)


def text(config: dict[str, Any], name: str) -> str:
    value = config[name]
    if not isinstance(value, str) or not value.strip():
        raise UserError(f"detection: {name} must be a non-empty text, got {value!r}")
    return value


def class_mapping(config: dict[str, Any], name: str) -> dict[str, str]:
    """`classes` (model class name -> target class) or `prompts` (prompt text -> target class)."""
    classes = config[name]
    if not isinstance(classes, dict) or not classes:
        raise UserError(f"detection: {name} must map model class names to desk, chair or screen")
    if any(not isinstance(k, str) or not k.strip() for k in classes):
        raise UserError(f"detection: {name} must map non-empty texts, got {list(classes)!r}")
    unknown = sorted({str(v) for v in classes.values()} - set(TARGET_CLASSES))
    if unknown:
        raise UserError(
            f"detection: unknown target classes {', '.join(unknown)} in {name}; "
            f"allowed: {', '.join(TARGET_CLASSES)}"
        )
    return {k: str(v) for k, v in classes.items()}


@dataclass(frozen=True)
class Detection:
    cls: str  # desk, chair or screen
    source_class: str  # class name of the model
    confidence: float
    track_id: str | None  # e.g. "desk-3"; unique per run, None if no confirmed track
    box: tuple[float, float, float, float]  # x1, y1, x2, y2 in frame pixels
    polygons: list[list[tuple[int, int]]]  # outer contours of the mask, frame pixels


@dataclass
class FrameDetections:
    index: int  # frame number in the source video, as in frames.json
    timestamp_s: float
    keyframe: bool
    file: str  # relative to 01_frames/
    width: int
    height: int
    detections: list[Detection] = field(default_factory=list)


def execute(run: Run) -> None:
    settings = Settings.from_config(run.config.get("detection"))
    out_dir = run.stage_dir("detection")
    debug_dir = run.debug_dir("detection")
    # stage may be re-run; remove the previous outputs first so a failed re-run leaves no
    # manifest or debug figures behind that belong to other settings
    (out_dir / DETECTIONS_JSON).unlink(missing_ok=True)
    for name in (CONTACT_SHEET, TRACK_TIMELINE):
        (debug_dir / name).unlink(missing_ok=True)
    debug.clear_overlays(debug_dir / OVERLAYS_DIRNAME)

    frames_dir = run.stage_dir("frames")
    frames = load_kept_frames(frames_dir)
    segmenter = model.YoloSegmenter(
        settings.model,
        settings.mapping,
        settings.image_size,
        settings.confidence_threshold,
        settings.device,
        None if settings.prompts is None else list(settings.prompts),
    )
    check_classes(settings.mapping, segmenter.class_names)
    trackers = {name: model.UltralyticsTracker(settings.tracker) for name in TARGET_CLASSES}

    results = detect_and_track(frames, frames_dir, segmenter, trackers, settings.mapping)
    summary = summarize(results)
    data = {
        "settings": asdict(settings),
        "summary": summary,
        "frames": [frame_to_json(f) for f in results],
    }
    (out_dir / DETECTIONS_JSON).write_text(json.dumps(data, indent=1), encoding="utf-8")

    debug.write_overlays(results, frames_dir, debug_dir / OVERLAYS_DIRNAME)
    debug.write_contact_sheet(results, frames_dir, debug_dir / CONTACT_SHEET)
    debug.write_track_timeline(results, debug_dir / TRACK_TIMELINE)

    counts = ", ".join(
        f"{summary['detections'][c]} {c} ({summary['tracks'][c]} tracks)" for c in TARGET_CLASSES
    )
    print(f"detection: {summary['frames']} frames, {counts}")


def load_kept_frames(frames_dir: Path) -> list[FrameDetections]:
    """Kept frames of stage 1 in time order, without detections yet."""
    path = frames_dir / FRAMES_JSON
    if not path.is_file():
        raise UserError(f"{path} not found; run stage 'frames' first")
    data = json.loads(path.read_text(encoding="utf-8"))
    frames = [
        FrameDetections(f["index"], f["timestamp_s"], f["keyframe"], f["file"], 0, 0)
        for f in data["frames"]
        if f["kept"] and f["file"] is not None
    ]
    if not frames:
        raise UserError(f"{path} lists no kept frames")
    return sorted(frames, key=lambda f: f.timestamp_s)


def check_classes(classes: dict[str, str], model_names: list[str]) -> None:
    """Every target class needs at least one model class mapped to it; unknown names are ignored,
    so one mapping can serve both the pretrained and a fine-tuned model."""
    available = {target for name, target in classes.items() if name in model_names}
    missing = [target for target in TARGET_CLASSES if target not in available]
    if missing:
        raise UserError(
            f"detection: no model class is mapped to {', '.join(missing)}; "
            f"model classes: {', '.join(model_names)}"
        )


def detect_and_track(
    frames: list[FrameDetections],
    frames_dir: Path,
    segmenter: model.Segmenter,
    trackers: Mapping[str, model.Tracker],
    classes: dict[str, str],
) -> list[FrameDetections]:
    for frame in frames:
        image = read_image(frames_dir / frame.file)
        if image is None:
            raise UserError(f"cannot read frame {frames_dir / frame.file}; re-run stage 'frames'")
        frame.height, frame.width = image.shape[:2]
        raw = [d for d in segmenter.detect(image) if d.class_name in classes]
        for target in TARGET_CLASSES:
            own = [d for d in raw if classes[d.class_name] == target]
            # every tracker sees every frame, also without detections, so lost tracks age
            ids = trackers[target].update(own, image)
            frame.detections.extend(
                Detection(
                    cls=target,
                    source_class=d.class_name,
                    confidence=d.confidence,
                    track_id=None if track is None else f"{target}-{track}",
                    box=d.box,
                    polygons=d.polygons,
                )
                for d, track in zip(own, ids, strict=True)
            )
    return frames


def summarize(frames: list[FrameDetections]) -> dict[str, Any]:
    detections = [d for f in frames for d in f.detections]
    return {
        "frames": len(frames),
        "keyframes": sum(f.keyframe for f in frames),
        "detections": {c: sum(d.cls == c for d in detections) for c in TARGET_CLASSES},
        "untracked": {
            c: sum(d.cls == c and d.track_id is None for d in detections) for c in TARGET_CLASSES
        },
        "tracks": {
            c: len({d.track_id for d in detections if d.cls == c and d.track_id is not None})
            for c in TARGET_CLASSES
        },
    }


def frame_to_json(frame: FrameDetections) -> dict[str, Any]:
    data = asdict(frame)
    data["detections"] = [{"class": d.pop("cls"), **d} for d in data["detections"]]
    return data
