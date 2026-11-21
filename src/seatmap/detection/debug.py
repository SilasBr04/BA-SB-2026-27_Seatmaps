"""Debug visualizations of stage 2: detections drawn on every frame, a keyframe contact sheet
and a track timeline."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import TYPE_CHECKING

import cv2
import numpy as np
from cv2.typing import MatLike

from seatmap.images import contact_sheet, read_image, write_image

if TYPE_CHECKING:
    from seatmap.detection.stage import FrameDetections

# BGR colors per target class
CLASS_COLORS = {"desk": (30, 140, 240), "chair": (200, 110, 30), "screen": (60, 160, 60)}
WHITE = (255, 255, 255)
BLACK = (0, 0, 0)
GRAY = (200, 200, 200)
LIGHT_GRAY = (240, 240, 240)
FONT = cv2.FONT_HERSHEY_SIMPLEX
MASK_ALPHA = 0.35

TIMELINE_WIDTH = 1400
MARGIN_LEFT, MARGIN_RIGHT, MARGIN_TOP, MARGIN_BOTTOM = 110, 20, 40, 50
ROW_HEIGHT = 14  # px per track


def draw_detections(image: MatLike, frame: FrameDetections) -> MatLike:
    """Masks filled semi-transparent, boxes outlined, each labelled with track ID and confidence."""
    fill = image.copy()
    for d in frame.detections:
        polygons = [np.array(p, dtype=np.int32) for p in d.polygons]
        cv2.fillPoly(fill, polygons, CLASS_COLORS[d.cls])
    out = cv2.addWeighted(fill, MASK_ALPHA, image, 1 - MASK_ALPHA, 0)
    for d in frame.detections:
        color = CLASS_COLORS[d.cls]
        x1, y1, x2, y2 = (round(v) for v in d.box)
        cv2.rectangle(out, (x1, y1), (x2, y2), color, 2)
        text = f"{d.track_id or d.cls + '-?'} {d.confidence:.2f}"
        (w, h), _ = cv2.getTextSize(text, FONT, 0.5, 1)
        y = max(y1, h + 4)
        cv2.rectangle(out, (x1, y - h - 4), (x1 + w + 4, y), color, -1)
        cv2.putText(out, text, (x1 + 2, y - 3), FONT, 0.5, WHITE, 1, cv2.LINE_AA)
    return out


def clear_overlays(out_dir: Path) -> None:
    """Remove the overlays of an earlier run, so frames dropped since then leave none behind."""
    out_dir.mkdir(exist_ok=True)
    for old in out_dir.glob("*.jpg"):
        old.unlink()


def write_overlays(frames: Sequence[FrameDetections], frames_root: Path, out_dir: Path) -> None:
    """One JPG per kept frame with its detections drawn on it."""
    out_dir.mkdir(exist_ok=True)
    for frame in frames:
        image = read_image(frames_root / frame.file)
        if image is None:
            print(f"Warning: frame image missing or unreadable, skipped: {frame.file}")
            continue
        path = out_dir / Path(frame.file).name
        write_image(path, draw_detections(image, frame), [cv2.IMWRITE_JPEG_QUALITY, 85])


def write_contact_sheet(frames: Sequence[FrameDetections], frames_root: Path, path: Path) -> None:
    """Grid of the keyframes (the frames VGGT sees) with their detections drawn on them."""
    items = []
    for frame in frames:
        if not frame.keyframe:
            continue
        image = read_image(frames_root / frame.file)
        if image is None:
            print(f"Warning: keyframe image missing or unreadable, skipped: {frame.file}")
            continue
        counts = "  ".join(
            f"{c[0]}{sum(d.cls == c for d in frame.detections)}" for c in CLASS_COLORS
        )
        items.append((draw_detections(image, frame), f"#{frame.index}  {counts}"))
    sheet = contact_sheet(items)
    if sheet is None:
        path.unlink(missing_ok=True)  # do not leave a sheet from an earlier run behind
        return
    write_image(path, sheet, [cv2.IMWRITE_JPEG_QUALITY, 90])


def write_track_timeline(frames: Sequence[FrameDetections], path: Path) -> None:
    """One row per track (grouped by class), one dot per frame the track was detected in.

    Many short rows for one class mean fragmented tracks; a long row is a stable track.
    Untracked detections are counted per class in the left margin.
    """
    rows: dict[str, list[float]] = {}  # track ID -> timestamps, in order of first appearance
    untracked = dict.fromkeys(CLASS_COLORS, 0)
    for frame in frames:
        for d in frame.detections:
            if d.track_id is None:
                untracked[d.cls] += 1
            else:
                rows.setdefault(d.track_id, []).append(frame.timestamp_s)
    order = sorted(rows, key=lambda t: (list(CLASS_COLORS).index(t.rsplit("-", 1)[0]), rows[t][0]))

    height = MARGIN_TOP + MARGIN_BOTTOM + max(len(order), 1) * ROW_HEIGHT
    plot = np.full((height, TIMELINE_WIDTH, 3), 255, dtype=np.uint8)
    x0, x1 = MARGIN_LEFT, TIMELINE_WIDTH - MARGIN_RIGHT
    y_axis = height - MARGIN_BOTTOM
    t_start, t_end = frames[0].timestamp_s, frames[-1].timestamp_s
    t_span = max(t_end - t_start, 1e-6)

    def x_of(t: float) -> int:
        return round(x0 + (t - t_start) / t_span * (x1 - x0))

    for frame in frames:  # light vertical line per processed frame
        x = x_of(frame.timestamp_s)
        cv2.line(plot, (x, MARGIN_TOP), (x, y_axis), LIGHT_GRAY, 1)
    for row, track in enumerate(order):
        y = MARGIN_TOP + row * ROW_HEIGHT + ROW_HEIGHT // 2
        color = CLASS_COLORS[track.rsplit("-", 1)[0]]
        times = rows[track]
        cv2.line(plot, (x_of(times[0]), y), (x_of(times[-1]), y), GRAY, 1)
        for t in times:
            cv2.circle(plot, (x_of(t), y), 3, color, -1, cv2.LINE_AA)
        cv2.putText(plot, track, (8, y + 4), FONT, 0.4, color, 1, cv2.LINE_AA)

    cv2.line(plot, (x0, y_axis), (x1, y_axis), BLACK, 1)
    for i in range(11):
        t = t_start + t_span * i / 10
        x = x_of(t)
        cv2.line(plot, (x, y_axis), (x, y_axis + 5), BLACK, 1)
        cv2.putText(plot, f"{t:.0f}s", (x - 12, y_axis + 22), FONT, 0.4, BLACK, 1, cv2.LINE_AA)

    per_class = ", ".join(
        f"{c}: {sum(t.startswith(c + '-') for t in order)} tracks, {untracked[c]} untracked"
        for c in CLASS_COLORS
    )
    cv2.putText(plot, f"Tracks over time - {per_class}", (x0, 25), FONT, 0.5, BLACK, 1, cv2.LINE_AA)
    write_image(path, plot)
