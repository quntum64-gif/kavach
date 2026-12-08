"""Render color-coded bounding-box annotations on document page images."""

from __future__ import annotations

from typing import Dict, List

import cv2
import numpy as np

from core.document_loader import LoadedDocument
from core.tampering_detector import TamperingIndicator

SEVERITY_COLORS_RGB = {
    "High": (239, 68, 68),     # Red
    "Medium": (234, 179, 8),   # Yellow
    "Low": (34, 197, 94),      # Green
}


def render_annotated_pages(
    doc: LoadedDocument,
    indicators: List[TamperingIndicator],
) -> Dict[int, np.ndarray]:
    """Draw severity-coded bounding boxes and ID badges onto each page."""
    annotated: Dict[int, np.ndarray] = {}

    for page in doc.pages:
        canvas = page.image_rgb.copy()
        overlay = canvas.copy()
        page_inds = [
            ind
            for ind in indicators
            if ind.page == page.page_number
            and ind.bbox is not None
            and not (ind.severity == "Low" and ind.points < 8)
        ]

        for ind in page_inds:
            x1, y1, x2, y2 = ind.bbox
            x1 = max(0, min(page.width - 1, x1))
            y1 = max(0, min(page.height - 1, y1))
            x2 = max(x1 + 1, min(page.width, x2))
            y2 = max(y1 + 1, min(page.height, y2))

            color = SEVERITY_COLORS_RGB.get(ind.severity, (217, 119, 6))
            # Semi-transparent fill
            cv2.rectangle(overlay, (x1, y1), (x2, y2), color, thickness=-1)

        cv2.addWeighted(overlay, 0.22, canvas, 0.78, 0, canvas)

        for ind in page_inds:
            x1, y1, x2, y2 = ind.bbox
            x1 = max(0, min(page.width - 1, x1))
            y1 = max(0, min(page.height - 1, y1))
            x2 = max(x1 + 1, min(page.width, x2))
            y2 = max(y1 + 1, min(page.height, y2))

            color = SEVERITY_COLORS_RGB.get(ind.severity, (234, 179, 8))
            cv2.rectangle(canvas, (x1, y1), (x2, y2), color, thickness=4)
            corner = max(12, min(28, (x2 - x1) // 4, (y2 - y1) // 4))
            for cx, cy, dx, dy in (
                (x1, y1, corner, corner),
                (x2, y1, -corner, corner),
                (x1, y2, corner, -corner),
                (x2, y2, -corner, -corner),
            ):
                cv2.line(canvas, (cx, cy), (cx + dx, cy), color, thickness=6)
                cv2.line(canvas, (cx, cy), (cx, cy + dy), color, thickness=6)

            tag_prefix = "EDITED/HIGH" if ind.severity == "High" else ("EDITED/MID" if ind.severity == "Medium" else "FLAG")
            label = f"{tag_prefix}: {ind.id}"
            font = cv2.FONT_HERSHEY_SIMPLEX
            font_scale = 0.56
            thickness = 2
            (tw, th), _ = cv2.getTextSize(label, font, font_scale, thickness)
            badge_y1 = max(0, y1 - th - 12)
            badge_y2 = badge_y1 + th + 12
            badge_x2 = min(page.width, x1 + tw + 14)

            cv2.rectangle(canvas, (x1, badge_y1), (badge_x2, badge_y2), color, thickness=-1)
            cv2.putText(
                canvas,
                label,
                (x1 + 7, badge_y2 - 5),
                font,
                font_scale,
                (255, 255, 255),
                thickness,
                lineType=cv2.LINE_AA,
            )

        annotated[page.page_number] = canvas

    return annotated
