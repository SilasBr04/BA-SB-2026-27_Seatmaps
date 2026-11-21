"""Image file I/O shared by all stages.

cv2.imread/cv2.imwrite cannot handle non-ASCII paths on Windows and imwrite only reports
failure through its return value, so images are encoded in memory and written with pathlib.
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

import cv2
import numpy as np
from cv2.typing import MatLike

LABEL_HEIGHT = 22  # px, label strip above each contact sheet thumbnail


def write_image(path: Path, image: MatLike, params: Sequence[int] = ()) -> None:
    """Encode `image` in the format given by the file extension and write it; raise on failure."""
    ok, buffer = cv2.imencode(path.suffix, image, list(params))
    if not ok:
        raise ValueError(f"cannot encode image: {path}")
    path.write_bytes(buffer.tobytes())


def read_image(path: Path) -> MatLike | None:
    """Read a color image; None if the file is missing or cannot be decoded."""
    if not path.is_file():
        return None
    data = np.frombuffer(path.read_bytes(), dtype=np.uint8)
    image: MatLike | None = cv2.imdecode(data, cv2.IMREAD_COLOR)
    return image


def contact_sheet(
    items: Sequence[tuple[MatLike, str]], thumb_width: int = 320, columns: int = 8
) -> MatLike | None:
    """Grid of thumbnails, each with a one-line label above it; None if there are no items."""
    thumbs = []
    for image, text in items:
        height = round(image.shape[0] * thumb_width / image.shape[1])
        thumb = cv2.resize(image, (thumb_width, height), interpolation=cv2.INTER_AREA)
        label = np.full((LABEL_HEIGHT, thumb_width, 3), 255, dtype=np.uint8)
        cv2.putText(label, text, (4, 16), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 0, 0), 1, cv2.LINE_AA)
        thumbs.append(np.vstack([label, thumb]))
    if not thumbs:
        return None

    cell_h = max(t.shape[0] for t in thumbs)
    columns = min(columns, len(thumbs))
    rows = -(-len(thumbs) // columns)
    sheet = np.full((rows * cell_h, columns * thumb_width, 3), 255, dtype=np.uint8)
    for i, thumb in enumerate(thumbs):
        y, x = (i // columns) * cell_h, (i % columns) * thumb_width
        sheet[y : y + thumb.shape[0], x : x + thumb_width] = thumb
    return sheet
