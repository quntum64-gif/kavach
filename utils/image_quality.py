"""Image quality diagnostics, orientation hints, and QR/barcode decoding."""

from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional, Tuple
import numpy as np
from PIL import Image


@dataclass
class ImageQualityReport:
    width: int
    height: int
    laplacian_variance: float
    is_low_resolution: bool
    is_blurry: bool
    orientation_hint: str
    warnings: List[str]


def _to_grayscale(image_rgb: np.ndarray) -> np.ndarray:
    if image_rgb.ndim == 2:
        return image_rgb.astype(np.float32)
    return (
        0.299 * image_rgb[:, :, 0]
        + 0.587 * image_rgb[:, :, 1]
        + 0.114 * image_rgb[:, :, 2]
    ).astype(np.float32)


def compute_laplacian_variance(image_rgb: np.ndarray) -> float:
    """Compute sharpness metric using discrete 3x3 Laplacian variance."""
    if image_rgb is None or image_rgb.size == 0:
        return 0.0
    gray = _to_grayscale(image_rgb)
    if gray.shape[0] < 3 or gray.shape[1] < 3:
        return 0.0
    lap = (
        gray[:-2, 1:-1]
        + gray[2:, 1:-1]
        + gray[1:-1, :-2]
        + gray[1:-1, 2:]
        - 4.0 * gray[1:-1, 1:-1]
    )
    return float(np.var(lap))


def detect_orientation_hint(image_rgb: np.ndarray) -> str:
    """Estimate if text strokes run predominantly vertically (90/270 deg rotated)."""
    if image_rgb is None or image_rgb.size == 0:
        return "upright"
    h, w = image_rgb.shape[:2]
    pil_small = Image.fromarray(image_rgb).convert("L")
    if max(h, w) > 640:
        scale = 640.0 / max(h, w)
        pil_small = pil_small.resize(
            (max(32, int(w * scale)), max(32, int(h * scale))),
            Image.Resampling.BILINEAR,
        )
    arr = np.asarray(pil_small, dtype=np.float32)
    horiz_grad = float(np.mean(np.abs(np.diff(arr, axis=1)))) if arr.shape[1] > 1 else 0.0
    vert_grad = float(np.mean(np.abs(np.diff(arr, axis=0)))) if arr.shape[0] > 1 else 0.0
    if horiz_grad > vert_grad * 1.65 and h > w * 1.15:
        return "possibly_rotated_90"
    return "upright"


def assess_image_quality(image_rgb: np.ndarray) -> ImageQualityReport:
    """Check resolution, blur, and rotation plausibility for a loaded page."""
    h, w = image_rgb.shape[:2]
    lap_var = compute_laplacian_variance(image_rgb)
    is_low_res = min(w, h) < 400
    is_blurry = lap_var < 28.0
    orient = detect_orientation_hint(image_rgb)
    warnings: List[str] = []
    if is_low_res:
        warnings.append(
            f"Low resolution ({w}x{h}px < 400px minimum edge): forensic pixel & OCR accuracy may be reduced."
        )
    if is_blurry:
        warnings.append(
            f"Blurry capture detected (Laplacian variance {lap_var:.1f} < 28.0): fine font/seal inspection is degraded."
        )
    if orient != "upright":
        warnings.append(
            "Image strokes appear vertically oriented (possibly rotated 90/270 degrees)."
        )
    return ImageQualityReport(
        width=w,
        height=h,
        laplacian_variance=round(lap_var, 2),
        is_low_resolution=is_low_res,
        is_blurry=is_blurry,
        orientation_hint=orient,
        warnings=warnings,
    )


def decode_qr_barcodes(image_rgb: np.ndarray) -> List[str]:
    """Decode QR payloads from an RGB image using lazy-imported OpenCV."""
    if image_rgb is None or image_rgb.size == 0:
        return []
    payloads: List[str] = []
    try:
        import cv2  # lazy import for cold-start performance

        h, w = image_rgb.shape[:2]
        if max(h, w) > 480:
            sc = 480.0 / float(max(h, w))
            small = cv2.resize(image_rgb, (max(1, int(w * sc)), max(1, int(h * sc))), interpolation=cv2.INTER_AREA)
        else:
            small = image_rgb
        detector = cv2.QRCodeDetector()
        bgr = cv2.cvtColor(small, cv2.COLOR_RGB2BGR)
        if hasattr(detector, "detectAndDecodeMulti"):
            ok, decoded_info, _, _ = detector.detectAndDecodeMulti(bgr)
            if ok and decoded_info:
                for item in decoded_info:
                    text = (item or "").strip()
                    if text and text not in payloads:
                        payloads.append(text)
        else:
            single, _, _ = detector.detectAndDecode(bgr)
            if single and single.strip():
                payloads.append(single.strip())
    except Exception:
        return payloads
    return payloads
