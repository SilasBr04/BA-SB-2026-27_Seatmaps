import json
from collections.abc import Sequence
from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from cv2.typing import MatLike

from seatmap.detection import model, stage
from seatmap.detection.model import RawDetection, mask_polygons
from seatmap.detection.stage import Settings, check_classes
from seatmap.errors import UserError
from seatmap.images import write_image
from seatmap.runs import Run, create_run

CLASSES = {
    "dining table": "desk",
    "tv": "screen",
    "chair": "chair",
    "desk": "desk",  # names of a fine-tuned model
    "screen": "screen",
}
SETTINGS: dict[str, Any] = {
    "models": [{"model": "fake-seg.pt", "classes": CLASSES}],
    "image_size": 640,
    "confidence_threshold": 0.25,
    "tracker": "botsort",
    "device": None,
}
COCO_NAMES = ["person", "chair", "dining table", "tv", "laptop"]


def detection(name: str, conf: float = 0.9) -> RawDetection:
    return RawDetection(name, conf, (10.0, 10.0, 50.0, 40.0), [[(10, 10), (50, 10), (50, 40)]])


class FakeSegmenter:
    """Per frame: one desk, one chair, one laptop (not mapped); no screen in the second frame."""

    def __init__(self, *args: Any) -> None:
        self.calls = 0

    @property
    def class_names(self) -> list[str]:
        return COCO_NAMES

    def detect(self, image: MatLike) -> list[RawDetection]:
        self.calls += 1
        found = [detection("dining table"), detection("chair", 0.5), detection("laptop")]
        if self.calls != 2:
            found.append(detection("tv", 0.3))
        return found


class FakeTracker:
    """Confirms a track from the second sighting on, like Ultralytics for new tracks."""

    def __init__(self, name: str) -> None:
        self.seen = 0
        self.frames = 0

    def update(self, detections: Sequence[RawDetection], image: MatLike) -> list[int | None]:
        self.frames += 1
        if not detections:
            return []
        self.seen += 1
        return [1 if self.seen > 1 else None for _ in detections]


def make_run(tmp_path: Path, frames: list[dict[str, Any]]) -> Run:
    video = tmp_path / "room.mp4"
    video.write_bytes(b"")
    now = datetime(2026, 11, 10)
    run = create_run("4.02", video, {"detection": SETTINGS}, runs_root=tmp_path / "runs", now=now)
    out = run.stage_dir("frames")
    (out / "frames").mkdir()
    for f in frames:
        if f["file"]:
            write_image(out / f["file"], np.zeros((90, 160, 3), dtype=np.uint8))
    (out / "frames.json").write_text(json.dumps({"frames": frames}), encoding="utf-8")
    return run


def frame(index: int, kept: bool = True, keyframe: bool = False) -> dict[str, Any]:
    file = f"frames/frame_{index:06d}.jpg" if kept else None
    return {"index": index, "timestamp_s": index / 30, "kept": kept, "keyframe": keyframe} | {
        "file": file
    }


@pytest.fixture
def fake_model(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(model, "YoloSegmenter", FakeSegmenter)
    monkeypatch.setattr(model, "UltralyticsTracker", FakeTracker)


@pytest.mark.usefixtures("fake_model")
def test_stage_writes_detections_with_tracks_and_debug(tmp_path: Path) -> None:
    run = make_run(tmp_path, [frame(0, keyframe=True), frame(10, kept=False), frame(20), frame(30)])
    stage.execute(run)

    out = run.stage_dir("detection")
    data = json.loads((out / "detections.json").read_text(encoding="utf-8"))
    frames = data["frames"]
    assert [f["index"] for f in frames] == [0, 20, 30]  # dropped frame 10 skipped
    assert (frames[0]["width"], frames[0]["height"]) == (160, 90)

    first = frames[0]["detections"]
    assert [d["class"] for d in first] == ["desk", "chair", "screen"]  # laptop not mapped
    assert first[0]["source_class"] == "dining table"
    assert first[0]["track_id"] is None  # unconfirmed, but kept
    assert [d["track_id"] for d in frames[1]["detections"]] == ["desk-1", "chair-1"]

    assert data["summary"]["detections"] == {"desk": 3, "chair": 3, "screen": 2}
    assert data["summary"]["tracks"] == {"desk": 1, "chair": 1, "screen": 1}
    assert data["summary"]["untracked"] == {"desk": 1, "chair": 1, "screen": 1}

    debug = out / "debug"
    assert len(list((debug / "frames").glob("*.jpg"))) == 3
    assert (debug / "keyframes.jpg").is_file()
    assert (debug / "tracks.png").is_file()


def test_missing_frames_stage_is_reported(tmp_path: Path, fake_model: None) -> None:
    run = make_run(tmp_path, [frame(0)])
    (run.stage_dir("frames") / "frames.json").unlink()
    with pytest.raises(UserError, match="run stage 'frames' first"):
        stage.execute(run)


def test_rerun_removes_stale_overlays(tmp_path: Path, fake_model: None) -> None:
    run = make_run(tmp_path, [frame(0), frame(10)])
    stage.execute(run)
    stale = run.debug_dir("detection") / "frames" / "frame_999999.jpg"
    stale.write_bytes(b"")
    stage.execute(run)
    assert not stale.exists()


def test_every_target_class_needs_a_model_class() -> None:
    check_classes([(CLASSES, COCO_NAMES)])
    check_classes([(CLASSES, ["desk", "chair", "screen"])])  # fine-tuned model
    with pytest.raises(UserError, match="screen"):
        check_classes([(CLASSES, ["chair", "dining table"])])
    # two models together cover all target classes
    check_classes([({"desk": "desk"}, ["desk"]), (CLASSES, ["chair", "tv"])])


@pytest.mark.parametrize(
    ("key", "value", "message"),
    [
        ("models", None, "models"),
        ("models", [], "models"),
        ("confidence_threshold", 1.0, "confidence_threshold"),
        ("tracker", "sort", "tracker"),
        ("image_size", "640", "image_size"),
        ("image_size", 640.5, "whole number"),
        ("confidence_threshold", True, "confidence_threshold"),
    ],
)
def test_invalid_settings_are_rejected(key: str, value: Any, message: str) -> None:
    with pytest.raises(UserError, match=message):
        Settings.from_config(SETTINGS | {key: value})


@pytest.mark.parametrize(
    ("entry", "message"),
    [
        ("yolo26s-seg.pt", "must be a mapping"),
        ({"classes": CLASSES}, "needs a model"),
        ({"model": None, "classes": CLASSES}, r"models\[0\]\.model"),
        ({"model": "m.pt"}, "exactly one of classes"),
        ({"model": "m.pt", "classes": CLASSES, "prompts": {"desk": "desk"}}, "exactly one"),
        ({"model": "m.pt", "classes": CLASSES, "conf": 0.1}, "unknown keys conf"),
        ({"model": "m.pt", "classes": {"tv": "monitor"}}, "monitor"),
        ({"model": "m.pt", "classes": None}, "classes"),
        ({"model": "m.pt", "prompts": {"office chair": "seat"}}, r"seat in models\[0\]\.prompts"),
        ({"model": "m.pt", "prompts": {}}, "prompts"),
        ({"model": "m.pt", "prompts": {"": "desk"}}, "non-empty"),
    ],
)
def test_invalid_model_entries_are_rejected(entry: Any, message: str) -> None:
    with pytest.raises(UserError, match=message):
        Settings.from_config(SETTINGS | {"models": [entry]})


def test_a_target_class_from_two_models_is_rejected() -> None:
    models = [
        {"model": "yoloe.pt", "prompts": {"desk": "desk", "chair": "chair"}},
        {"model": "coco.pt", "classes": {"chair": "chair", "tv": "screen"}},
    ]
    with pytest.raises(UserError, match=r"chair is mapped in both yoloe.pt and coco.pt"):
        Settings.from_config(SETTINGS | {"models": models})


def test_missing_section_is_reported() -> None:
    with pytest.raises(UserError, match="'detection' section"):
        Settings.from_config(None)


def test_failed_rerun_leaves_no_stale_outputs(tmp_path: Path, fake_model: None) -> None:
    run = make_run(tmp_path, [frame(0, keyframe=True), frame(10)])
    stage.execute(run)
    (run.stage_dir("frames") / "frames.json").unlink()
    with pytest.raises(UserError):
        stage.execute(run)
    out = run.stage_dir("detection")
    assert not (out / "detections.json").exists()
    assert not (out / "debug" / "keyframes.jpg").exists()
    assert not (out / "debug" / "tracks.png").exists()
    assert not list((out / "debug" / "frames").glob("*.jpg"))


def test_missing_settings_are_reported_by_name() -> None:
    config = {k: v for k, v in SETTINGS.items() if k != "tracker"}
    with pytest.raises(UserError, match="tracker"):
        Settings.from_config(config)


def test_mask_polygons_keep_separate_parts_and_drop_noise() -> None:
    mask = np.zeros((50, 100), dtype=np.uint8)
    mask[5:20, 5:40] = 1  # desk part left of an occluding chair
    mask[5:20, 60:95] = 1  # part right of it
    mask[40, 50] = 1  # single-pixel noise
    polygons = mask_polygons(mask)
    assert len(polygons) == 2
    xs = sorted(min(x for x, _ in p) for p in polygons)
    assert xs == [5, 60]


def test_missing_ultralytics_gives_install_hint(monkeypatch: pytest.MonkeyPatch) -> None:
    import builtins

    real_import = builtins.__import__

    def no_ultralytics(name: str, *args: Any, **kwargs: Any) -> Any:
        if name == "ultralytics":
            raise ImportError(name)
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", no_ultralytics)
    with pytest.raises(UserError, match=r"\.\[gpu\]"):
        model.import_ultralytics()


class PromptSegmenter:
    """Open-vocabulary fake: its class names are the prompts it was given; it also "sees" a
    chair and a monitor, which are not in its prompts here and must be ignored."""

    def __init__(self, *args: Any) -> None:
        self.args = args

    @property
    def class_names(self) -> list[str]:
        return list(self.args[5])

    def detect(self, image: MatLike) -> list[RawDetection]:
        return [detection("desk", 0.6), detection("chair"), detection("monitor")]


def test_two_models_each_provide_their_target_classes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    created: list[Any] = []

    def segmenter(*args: Any) -> Any:
        fake = FakeSegmenter(*args) if args[5] is None else PromptSegmenter(*args)
        created.append(fake)
        return fake

    monkeypatch.setattr(model, "YoloSegmenter", segmenter)
    monkeypatch.setattr(model, "UltralyticsTracker", FakeTracker)
    models = [
        {"model": "yoloe.pt", "prompts": {"desk": "desk"}},
        {"model": "coco.pt", "classes": {"chair": "chair", "tv": "screen"}},
    ]
    run = make_run(tmp_path, [frame(0)])
    run.config["detection"] = SETTINGS | {"models": models}
    stage.execute(run)

    yoloe, coco = created
    assert (yoloe.args[0], yoloe.args[1], yoloe.args[5]) == ("yoloe.pt", {"desk": "desk"}, ["desk"])
    assert isinstance(coco, FakeSegmenter)  # fixed-class model: no prompts
    data = json.loads((run.stage_dir("detection") / "detections.json").read_text("utf-8"))
    found = data["frames"][0]["detections"]
    # desk only from YOLOE (COCO's "dining table" is not mapped), chair and screen only from COCO
    assert [(d["class"], d["source_class"], d["confidence"]) for d in found] == [
        ("desk", "desk", 0.6),
        ("chair", "chair", 0.5),
        ("screen", "tv", 0.3),
    ]
    assert [m["model"] for m in data["settings"]["models"]] == ["yoloe.pt", "coco.pt"]
