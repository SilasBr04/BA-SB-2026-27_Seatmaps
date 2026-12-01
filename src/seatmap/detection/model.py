"""Ultralytics adapter: the only module that imports ultralytics (optional `gpu` extra).

Supports closed-vocabulary models (YOLO26-seg, COCO or fine-tuned classes) and open-vocabulary
YOLOE-seg models whose classes are set by text prompts (e.g. "desk", which COCO lacks).

Detection and tracking are run as two separate steps instead of `YOLO.track()`: in track mode,
Ultralytics drops every detection that does not belong to a confirmed track (e.g. an object seen
in only one sampled frame). Here every detection is kept and only gets a track ID if the
tracker confirmed one.
"""

from __future__ import annotations

from collections.abc import Collection, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

import cv2
import numpy as np
from cv2.typing import MatLike

from seatmap.errors import UserError

MODELS_DIR = Path("models")  # downloaded weights; not committed
POLYGON_EPSILON = 1.0  # px, simplification of mask contours
MIN_POLYGON_AREA = 4.0  # px², contours below this are mask noise


@dataclass(frozen=True)
class RawDetection:
    class_name: str  # class name of the model, before mapping to desk / chair / screen
    confidence: float
    box: tuple[float, float, float, float]  # x1, y1, x2, y2 in frame pixels
    polygons: list[list[tuple[int, int]]]  # outer contours of the mask, frame pixels


class Segmenter(Protocol):
    @property
    def class_names(self) -> list[str]: ...

    def detect(self, image: MatLike) -> list[RawDetection]: ...


class Tracker(Protocol):
    def update(self, detections: Sequence[RawDetection], image: MatLike) -> list[int | None]:
        """Track IDs for `detections` of one frame, None where no confirmed track matches."""
        ...


def import_ultralytics() -> Any:
    try:
        import ultralytics
    except ImportError as error:
        raise UserError(
            "detection needs ultralytics: install PyTorch first, then `pip install -e .[gpu]` "
            "(docs/technical-setup.md, section 4.3)"
        ) from error
    return ultralytics


class YoloSegmenter:
    def __init__(
        self,
        model: str,
        wanted: Collection[str],
        image_size: int,
        confidence: float,
        device: str | None,
        prompts: Sequence[str] | None = None,
    ) -> None:
        """`prompts`: text prompts that replace the vocabulary of an open-vocabulary model
        (YOLOE); its class names are then the prompts. None keeps the model's own classes."""
        ultralytics = import_ultralytics()
        path = Path(model)
        if not path.is_file():
            # official weights by name are downloaded into models/ on first use
            MODELS_DIR.mkdir(exist_ok=True)
            path = MODELS_DIR / model
        self.model = ultralytics.YOLO(str(path))  # YOLOE checkpoints load as ultralytics.YOLOE
        if self.model.task != "segment":
            task = self.model.task
            raise UserError(f"detection: {model} is not a segmentation model (task {task})")
        if prompts is not None:
            if not isinstance(self.model, ultralytics.YOLOE):
                raise UserError(
                    f"detection: prompts need an open-vocabulary model (e.g. yoloe-26s-seg.pt), "
                    f"{model} has fixed classes; set prompts to null"
                )
            # embeds the prompts with the MobileCLIP text encoder (downloaded on first use)
            self.model.set_classes(list(prompts))
        names: dict[int, str] = self.model.names
        self.names = names
        self.class_ids = [i for i, name in names.items() if name in wanted]
        self.image_size = image_size
        self.confidence = confidence
        self.device = device

    @property
    def class_names(self) -> list[str]:
        return list(self.names.values())

    def detect(self, image: MatLike) -> list[RawDetection]:
        result = self.model.predict(
            image,
            imgsz=self.image_size,
            conf=self.confidence,
            classes=self.class_ids,
            retina_masks=True,  # masks at frame resolution, so contours are in frame pixels
            # per-class NMS also for YOLOE (its default is class-agnostic), so a chair in front
            # of a desk cannot suppress the desk; no effect on end-to-end models (YOLO26,
            # YOLOE-26), which run no NMS
            agnostic_nms=False,
            device=self.device,
            verbose=False,
        )[0]
        if result.boxes is None or result.masks is None:
            return []
        boxes = result.boxes.cpu().numpy()
        masks = result.masks.data.cpu().numpy().astype(np.uint8)
        return [
            RawDetection(
                class_name=self.names[int(cls)],
                confidence=round(float(conf), 4),
                box=(
                    round(float(box[0]), 1),
                    round(float(box[1]), 1),
                    round(float(box[2]), 1),
                    round(float(box[3]), 1),
                ),
                polygons=mask_polygons(mask),
            )
            for cls, conf, box, mask in zip(boxes.cls, boxes.conf, boxes.xyxy, masks, strict=True)
        ]


def mask_polygons(mask: np.ndarray) -> list[list[tuple[int, int]]]:
    """Outer contours of a binary mask, simplified; a partly occluded object can have several."""
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    polygons = []
    for contour in contours:
        if cv2.contourArea(contour) < MIN_POLYGON_AREA:
            continue
        simplified = cv2.approxPolyDP(contour, POLYGON_EPSILON, True).reshape(-1, 2)
        if len(simplified) >= 3:
            polygons.append([(int(x), int(y)) for x, y in simplified])
    return polygons


@dataclass
class TrackerInput:
    """The subset of Ultralytics' `Boxes` interface its trackers read."""

    conf: np.ndarray
    cls: np.ndarray
    xywh: np.ndarray
    xyxy: np.ndarray  # BoT-SORT's motion compensation (GMC) masks the detections with it

    def __len__(self) -> int:
        return len(self.conf)

    def __getitem__(self, index: Any) -> TrackerInput:
        return TrackerInput(self.conf[index], self.cls[index], self.xywh[index], self.xyxy[index])


class UltralyticsTracker:
    def __init__(self, name: str) -> None:
        import_ultralytics()
        from ultralytics.trackers.track import TRACKER_MAP
        from ultralytics.utils import YAML, IterableSimpleNamespace
        from ultralytics.utils.checks import check_yaml

        cfg = IterableSimpleNamespace(**YAML.load(check_yaml(f"{name}.yaml")))
        self.tracker = TRACKER_MAP[cfg.tracker_type](args=cfg)

    def update(self, detections: Sequence[RawDetection], image: MatLike) -> list[int | None]:
        xyxy = np.array([d.box for d in detections], dtype=np.float32).reshape(-1, 4)
        xywh = np.column_stack([(xyxy[:, :2] + xyxy[:, 2:]) / 2, xyxy[:, 2:] - xyxy[:, :2]])
        conf = np.array([d.confidence for d in detections], dtype=np.float32)
        tracks = self.tracker.update(
            TrackerInput(conf, np.zeros(len(detections), dtype=np.float32), xywh, xyxy), image
        )
        ids: list[int | None] = [None] * len(detections)
        for row in tracks:  # [x1, y1, x2, y2, track_id, score, cls, detection index]
            ids[int(row[-1])] = int(row[4])
        return ids
