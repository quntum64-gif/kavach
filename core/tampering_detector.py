"""Defensive visual & PDF structural tampering indicator detector."""

from __future__ import annotations

import io
import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

import cv2
import numpy as np
from PIL import Image, ExifTags

from core.document_loader import LoadedDocument, LoadedPage
from core.ocr_extractor import OCRToken


@dataclass
class TamperingIndicator:
    id: str
    page: int
    category: str
    title: str
    description: str
    severity: str  # "Low", "Medium", "High"
    evidence_strength: float  # 0.0 to 1.0
    points: int
    bbox: Optional[Tuple[int, int, int, int]] = None  # x1, y1, x2, y2


@dataclass
class TamperingReport:
    indicators: List[TamperingIndicator] = field(default_factory=list)
    ela_previews_rgb: Dict[int, np.ndarray] = field(default_factory=dict)
    metadata_summary: Dict[str, Any] = field(default_factory=dict)


EDITING_SOFTWARE_KEYWORDS = (
    "photoshop",
    "illustrator",
    "acrobat",
    "foxit",
    "nitro",
    "ilovepdf",
    "smallpdf",
    "sejda",
    "pdfescape",
    "canva",
    "gimp",
    "inkscape",
    "coreldraw",
    "wps",
    "pdfgear",
    "pdf24",
    "soda pdf",
    "xodo",
    "camscanner",
    "lightpdf",
    "avepdf",
    "pdffiller",
    "dochub",
    "microsoft word",
    "libreoffice",
    "phantompdf",
    "pdfelement",
    "wondershare",
)


def _parse_pdf_date_ts(val: str) -> Optional[int]:
    """Parse PDF metadata timestamp prefix D:YYYYMMDDHHMMSS into comparable integer seconds."""
    m = re.search(r"D:(\d{4})(\d{2})(\d{2})(\d{2})?(\d{2})?(\d{2})?", val or "")
    if not m:
        return None
    try:
        from datetime import datetime as _dt

        yr, mo, dy = int(m.group(1)), int(m.group(2)), int(m.group(3))
        hh = int(m.group(4) or 0)
        mm = int(m.group(5) or 0)
        ss = int(m.group(6) or 0)
        return int(_dt(yr, mo, dy, hh, mm, ss).timestamp())
    except Exception:
        return None


def _is_non_document_edge_region(bbox: Tuple[int, int, int, int], w: int, h: int) -> bool:
    """Exclude browser chrome, phone status bars, and outer page margins from forensic flagging."""
    x1, y1, x2, y2 = bbox
    bw, bh = max(1, x2 - x1), max(1, y2 - y1)
    if (y2 <= int(h * 0.032) or y1 >= int(h * 0.968)) and bw < int(w * 0.65):
        return True
    if (x2 <= int(w * 0.025) or x1 >= int(w * 0.975)) and bh < int(h * 0.55):
        return True
    return False


def _corroborate_multi_signal_regions(indicators: List[TamperingIndicator]) -> None:
    """Layer 5 rule: require 2+ independent localized signals for MID/HIGH on noisy ELA/noise regions; single weak => LOW."""
    weak_cats = {"Compression Anomaly (ELA)", "Noise Floor Anomaly"}
    for idx, ind in enumerate(indicators):
        if ind.category not in weak_cats or ind.bbox is None:
            continue
        ax1, ay1, ax2, ay2 = ind.bbox
        area_a = max(1, (ax2 - ax1) * (ay2 - ay1))
        has_corroboration = False
        for jdx, other in enumerate(indicators):
            if idx == jdx or other.page != ind.page or other.category == ind.category:
                continue
            if other.bbox is None or other.points < 10:
                continue
            bx1, by1, bx2, by2 = other.bbox
            iw = min(ax2, bx2) - max(ax1, bx1)
            ih = min(ay2, by2) - max(ay1, by1)
            if iw <= 0 or ih <= 0:
                continue
            inter_area = iw * ih
            area_b = max(1, (bx2 - bx1) * (by2 - by1))
            if inter_area < 0.20 * min(area_a, area_b):
                continue
            # Prevent a tiny single numeric dot from escalating an unrelated giant background region
            if area_a > 10.0 * area_b and other.category in weak_cats:
                continue
            if area_a > 12.0 * area_b and other.points < 18:
                continue
            has_corroboration = True
            break
        if has_corroboration:
            ind.severity = "High"
            ind.points = max(ind.points, 22)
            if "corroborated" not in ind.description.lower():
                ind.description = f"{ind.description} (corroborated by overlapping independent signal)."
        else:
            ind.severity = "Low"
            ind.points = min(ind.points, 6)
            if "weak pixel" not in ind.description.lower():
                ind.description = f"{ind.description} (single weak pixel signal; uncorroborated)."


def _classify_source_type(doc: LoadedDocument) -> str:
    """Classify input document as Digital Vector PDF, Scanned PDF, Camera Photo, or Screenshot/Re-compressed Image."""
    if doc.is_pdf:
        has_vector = any(len(getattr(p, "text_spans", []) or []) >= 15 for p in doc.pages)
        return "Digital Vector PDF" if has_vector else "Scanned / Image-Wrapped PDF"
    try:
        pil = Image.open(io.BytesIO(doc.raw_bytes))
        exif = pil.getexif()
        has_camera = False
        if exif:
            for tag_id in exif:
                name = ExifTags.TAGS.get(tag_id, "")
                if name in ("Make", "Model", "ExposureTime", "FNumber"):
                    has_camera = True
                    break
        if has_camera:
            return "Camera Photo / Raster Scan"
    except Exception:
        pass
    return "Screenshot / Re-compressed Image"


def detect_visual_tampering(doc: LoadedDocument) -> TamperingReport:
    """Run metadata, ELA, local noise, copy-move ORB, and PDF font checks without OCR tokens."""
    indicators: List[TamperingIndicator] = []
    ela_previews: Dict[int, np.ndarray] = {}
    counter = 1

    if doc.is_pdf:
        meta_inds = _analyze_pdf_structure(doc, start_idx=counter)
        indicators.extend(meta_inds)
        counter += len(meta_inds)
    else:
        exif_inds = _analyze_image_exif(doc, start_idx=counter)
        indicators.extend(exif_inds)
        counter += len(exif_inds)

    for page in doc.pages:
        is_vector_pdf = bool(doc.is_pdf and len(page.text_spans) >= 15)
        ela_heatmap, ela_inds = _analyze_ela(page, is_vector_pdf, counter)
        noise_inds = _analyze_local_noise(page, is_vector_pdf, counter + 10)
        cm_inds = _analyze_copy_move_orb(page, counter + 20)
        wm_inds = _analyze_diagonal_watermark(page, counter + 30)

        ela_previews[page.page_number] = ela_heatmap
        for group in (ela_inds, noise_inds, cm_inds, wm_inds):
            for ind in group:
                ind.id = f"IND-{counter:02d}"
                indicators.append(ind)
                counter += 1

        if doc.is_pdf and page.text_spans:
            font_inds = _analyze_pdf_font_anomalies(page, start_idx=counter)
            indicators.extend(font_inds)
            counter += len(font_inds)

    meta_summary = dict(doc.pdf_metadata) if doc.is_pdf else {
        "format": doc.validation.mime_type,
        "width": doc.pages[0].width,
        "height": doc.pages[0].height,
        "size_bytes": doc.validation.size_bytes,
    }
    meta_summary["source_classification"] = _classify_source_type(doc)
    return TamperingReport(
        indicators=indicators,
        ela_previews_rgb=ela_previews,
        metadata_summary=meta_summary,
    )


def append_ocr_alignment_indicators(
    doc: LoadedDocument,
    report: TamperingReport,
    ocr_tokens: List[OCRToken],
) -> TamperingReport:
    """Append OCR bounding-box alignment and numeric edit anomalies onto an existing visual TamperingReport."""
    counter = len(report.indicators) + 1
    existing_boxes = {(ind.page, tuple(ind.bbox)) for ind in report.indicators if ind.bbox is not None}

    for page in doc.pages:
        page_tokens = [t for t in ocr_tokens if t.page == page.page_number]
        if not (doc.is_pdf and page.text_spans):
            align_inds = _analyze_ocr_alignment(page, page_tokens, start_idx=counter)
            for ind in align_inds:
                key = (ind.page, tuple(ind.bbox)) if ind.bbox is not None else None
                if key and key in existing_boxes:
                    continue
                ind.id = f"IND-{counter:02d}"
                report.indicators.append(ind)
                if key:
                    existing_boxes.add(key)
                counter += 1

        is_vector_pdf = bool(doc.is_pdf and len(page.text_spans) >= 15)
        num_tokens = list(page_tokens)
        if not num_tokens and doc.is_pdf and page.text_spans:
            num_tokens = [
                OCRToken(page=page.page_number, text=sp["text"], confidence=0.99, bbox=sp["bbox"])
                for sp in page.text_spans
            ]
        num_inds = _analyze_numeric_token_forensics(page, num_tokens, start_idx=counter, is_vector_pdf=is_vector_pdf)
        for ind in num_inds:
            key = (ind.page, tuple(ind.bbox)) if ind.bbox is not None else None
            if key and key in existing_boxes:
                continue
            ind.id = f"IND-{counter:02d}"
            report.indicators.append(ind)
            if key:
                existing_boxes.add(key)
            counter += 1

    _corroborate_multi_signal_regions(report.indicators)
    return report


def detect_tampering(doc: LoadedDocument, ocr_tokens: List[OCRToken]) -> TamperingReport:
    """Run defensive visual, typography, and PDF structural forensics."""
    report = detect_visual_tampering(doc)
    return append_ocr_alignment_indicators(doc, report, ocr_tokens)


def _analyze_image_exif(doc: LoadedDocument, start_idx: int) -> List[TamperingIndicator]:
    """Inspect raster EXIF Software/Processing tags for photo/screenshot editors."""
    inds: List[TamperingIndicator] = []
    try:
        pil = Image.open(io.BytesIO(doc.raw_bytes))
        exif = pil.getexif()
        if not exif:
            return inds
        software = ""
        for tag_id, val in exif.items():
            name = ExifTags.TAGS.get(tag_id, "")
            if name in ("Software", "ProcessingSoftware", "HostComputer"):
                software += f" {val}"
        low_sw = software.lower().strip()
        for kw in EDITING_SOFTWARE_KEYWORDS:
            if kw in low_sw:
                inds.append(
                    TamperingIndicator(
                        id=f"IND-{start_idx:02d}",
                        page=1,
                        category="Image EXIF Metadata",
                        title="Raster Editing Software Signature",
                        description=f"EXIF Software tag references image editing software ('{software.strip()}').",
                        severity="High",
                        evidence_strength=0.80,
                        points=18,
                        bbox=None,
                    )
                )
                break
    except Exception:
        pass
    return inds


def _analyze_pdf_structure(doc: LoadedDocument, start_idx: int) -> List[TamperingIndicator]:
    inds: List[TamperingIndicator] = []
    idx = start_idx
    meta = doc.pdf_metadata

    producer = str(meta.get("producer") or "")
    creator = str(meta.get("creator") or "")
    combined_sw = f"{producer} {creator}".lower()

    for kw in EDITING_SOFTWARE_KEYWORDS:
        if kw in combined_sw:
            inds.append(
                TamperingIndicator(
                    id=f"IND-{idx:02d}",
                    page=1,
                    category="PDF Metadata",
                    title="Interactive PDF/Image Editor Signature",
                    description=f"Metadata Producer/Creator references editing tool ('{producer or creator}').",
                    severity="High",
                    evidence_strength=0.78,
                    points=22,
                    bbox=None,
                )
            )
            idx += 1
            break

    c_date = str(meta.get("creationDate") or "")
    m_date = str(meta.get("modDate") or "")
    c_ts = _parse_pdf_date_ts(c_date)
    m_ts = _parse_pdf_date_ts(m_date)
    date_diverged = bool(c_date and m_date and c_date != m_date and (c_ts is None or m_ts is None or abs(m_ts - c_ts) > 120))
    if date_diverged:
        inds.append(
            TamperingIndicator(
                id=f"IND-{idx:02d}",
                page=1,
                category="PDF Metadata",
                title="CreationDate vs. ModDate Discrepancy",
                description=f"PDF was modified after initial creation (Created: {c_date}, Modified: {m_date}).",
                severity="Medium",
                evidence_strength=0.68,
                points=16,
                bbox=None,
            )
        )
        idx += 1

    eof_count = int(meta.get("eof_marker_count", 1))
    if eof_count > 1:
        inds.append(
            TamperingIndicator(
                id=f"IND-{idx:02d}",
                page=1,
                category="PDF Structure",
                title="Incremental PDF Save Updates Detected",
                description=f"Found {eof_count} '%%EOF' trailers, indicating the PDF was re-saved or appended after creation.",
                severity="High" if eof_count >= 3 else "Medium",
                evidence_strength=0.78 if eof_count >= 3 else 0.72,
                points=28 if eof_count >= 3 else 18,
                bbox=None,
            )
        )
        idx += 1

    # Check for annotations or opaque whiteout rectangles covering text
    for page in doc.pages:
        for annot in page.annotations:
            inds.append(
                TamperingIndicator(
                    id=f"IND-{idx:02d}",
                    page=page.page_number,
                    category="PDF Overlay",
                    title=f"PDF Annotation Layer ({annot['type']})",
                    description="Interactive annotation overlay detected over document content.",
                    severity="Medium",
                    evidence_strength=0.75,
                    points=14,
                    bbox=annot["rect"],
                )
            )
            idx += 1

        # Opaque whiteout patches covering existing text (skip bordered HTML/CSS table cells)
        white_hits: List[Tuple[Tuple[int, int, int, int], bool]] = []
        for d in page.drawings:
            fill = d.get("fill")
            stroke = d.get("color")
            # Table/form cells drawn by browsers/HTML-to-PDF have dark/colored border strokes
            has_dark_border = bool(
                stroke
                and (
                    (len(stroke) == 1 and stroke[0] < 0.90)
                    or (len(stroke) >= 3 and any(c < 0.90 for c in stroke[:3]))
                )
            )
            if has_dark_border:
                continue
            is_white_fill = bool(
                fill
                and (
                    (len(fill) == 1 and fill[0] > 0.94)
                    or (len(fill) >= 3 and all(c > 0.94 for c in fill[:3]))
                )
            )
            if is_white_fill:
                rx1, ry1, rx2, ry2 = d["rect"]
                rw, rh = rx2 - rx1, ry2 - ry1
                if 10 <= rw <= page.width * 0.6 and 8 <= rh <= page.height * 0.2:
                    inside_spans = [
                        sp
                        for sp in page.text_spans
                        if not (sp["bbox"][2] < rx1 or sp["bbox"][0] > rx2 or sp["bbox"][3] < ry1 or sp["bbox"][1] > ry2)
                    ]
                    if not inside_spans:
                        continue
                    # True cover-up whiteout often has 2+ colliding/stacked text spans inside the same patch
                    has_stacked_text = False
                    for i_a in range(len(inside_spans)):
                        a = inside_spans[i_a]["bbox"]
                        for i_b in range(i_a + 1, len(inside_spans)):
                            b = inside_spans[i_b]["bbox"]
                            if not (a[2] <= b[0] or a[0] >= b[2] or a[3] <= b[1] or a[1] >= b[3]):
                                has_stacked_text = True
                                break
                        if has_stacked_text:
                            break
                    white_hits.append(((rx1, ry1, rx2, ry2), has_stacked_text))

        # Flag stacked-text patches always; only flag unstacked patches when isolated (<=2, not a whole table grid!)
        is_table_grid = len(white_hits) >= 3 and not any(st for _, st in white_hits)
        if not is_table_grid:
            for box, has_stacked in white_hits:
                if has_stacked or len(white_hits) <= 2:
                    inds.append(
                        TamperingIndicator(
                            id=f"IND-{idx:02d}",
                            page=page.page_number,
                            category="PDF Whiteout Overlay",
                            title="Opaque White Rectangle Over Text",
                            description=(
                                "Whiteout rectangle overlaps stacked/replaced text coordinates (cover-up patch)."
                                if has_stacked
                                else "Isolated unbordered white rectangle overlaps text coordinates (potential cover-up patch)."
                            ),
                            severity="High",
                            evidence_strength=0.88 if has_stacked else 0.78,
                            points=22,
                            bbox=box,
                        )
                    )
                    idx += 1
                    if idx - start_idx > 8:
                        break

        # Embedded small raster image patches covering existing PDF text spans (distinguish edits from background watermarks)
        img_meta_by_box = {
            tuple(m["bbox"]): m
            for m in (getattr(page, "image_info", []) or [])
            if m.get("bbox")
        }
        gray_pg = cv2.cvtColor(page.image_rgb, cv2.COLOR_RGB2GRAY) if page.image_rgb is not None and page.image_rgb.size else None
        page_area = float(max(1, page.width * page.height))
        for ix1, iy1, ix2, iy2 in getattr(page, "image_rects", []) or []:
            iw, ih = ix2 - ix1, iy2 - iy1
            if iw < 20 or ih < 10 or (iw * ih) > (page_area * 0.45):
                continue
            covered = [
                sp
                for sp in page.text_spans
                if not (sp["bbox"][2] < ix1 + 3 or sp["bbox"][0] > ix2 - 3 or sp["bbox"][3] < iy1 + 3 or sp["bbox"][1] > iy2 - 3)
            ]
            if not covered:
                continue

            # Exempt genuine institutional background watermarks / transparent seals behind multi-row vector text
            meta_entry = img_meta_by_box.get((ix1, iy1, ix2, iy2), {})
            has_smask = int(meta_entry.get("smask") or 0) > 0
            box_area = float(iw * ih)
            is_watermark_seal = False
            if gray_pg is not None and (has_smask or (len(covered) >= 4 and box_area >= page_area * 0.035)):
                rx1, ry1 = max(0, int(ix1)), max(0, int(iy1))
                rx2, ry2 = min(page.width, int(ix2)), min(page.height, int(iy2))
                roi_g = gray_pg[ry1:ry2, rx1:rx2]
                if roi_g.size > 0:
                    dark_frac = float(np.mean(roi_g < 110))
                    mean_lum = float(np.mean(roi_g))
                    row_ys = sorted({int(round(sp["bbox"][1] / 12.0)) for sp in covered})
                    crisp_spans = 0
                    for sp in covered[:24]:
                        sx1, sy1, sx2, sy2 = sp["bbox"]
                        sp_patch = gray_pg[max(0, int(sy1)) : min(page.height, int(sy2)), max(0, int(sx1)) : min(page.width, int(sx2))]
                        if sp_patch.size > 0 and float(np.min(sp_patch)) < 130.0 and float(np.max(sp_patch)) >= 175.0:
                            crisp_spans += 1
                    crisp_ratio = crisp_spans / float(min(len(covered), 24))
                    # Genuine institutional seal/watermark: soft-mask, pale background, or crisp multi-row vector text on top
                    if (
                        has_smask
                        or (len(row_ys) >= 3 and crisp_ratio >= 0.55 and mean_lum >= 165.0)
                        or (mean_lum >= 180.0 and dark_frac < 0.18 and crisp_ratio >= 0.60)
                    ):
                        is_watermark_seal = True

            if is_watermark_seal:
                continue

            if covered:
                inds.append(
                    TamperingIndicator(
                        id=f"IND-{idx:02d}",
                        page=page.page_number,
                        category="PDF Raster Overlay",
                        title="Embedded Raster Patch Over PDF Text",
                        description="A pasted raster image covers underlying PDF text spans (possible visual cover-up edit).",
                        severity="High",
                        evidence_strength=0.84,
                        points=20,
                        bbox=(ix1, iy1, ix2, iy2),
                    )
                )
                idx += 1
                if idx - start_idx > 8:
                    break

    return inds


def _analyze_ela(page: LoadedPage, is_pdf: bool, start_idx: int) -> Tuple[np.ndarray, List[TamperingIndicator]]:
    """Compute Error Level Analysis (ELA) residual heatmap and localized outlier regions."""
    rgb = page.image_rgb
    pil_img = Image.fromarray(rgb)
    buf = io.BytesIO()
    pil_img.save(buf, format="JPEG", quality=90)
    buf.seek(0)
    recomp = np.array(Image.open(buf).convert("RGB"), dtype=np.int16)

    diff = np.abs(rgb.astype(np.int16) - recomp).astype(np.uint8)
    gray_diff = cv2.cvtColor(diff, cv2.COLOR_RGB2GRAY)

    # Amplified heatmap for visual inspection
    amp = np.clip(gray_diff.astype(np.float32) * 12.0, 0, 255).astype(np.uint8)
    heatmap_bgr = cv2.applyColorMap(amp, cv2.COLORMAP_JET)
    heatmap_rgb = cv2.cvtColor(heatmap_bgr, cv2.COLOR_BGR2RGB)

    inds: List[TamperingIndicator] = []
    # Rendered vector PDFs have uniform synthetic edges; ELA is primarily informative on raster images
    if is_pdf:
        return heatmap_rgb, inds

    mean_val = float(np.mean(gray_diff))
    std_val = float(np.std(gray_diff))
    if std_val < 0.5:
        return heatmap_rgb, inds

    # Mask pale colored watermark / seal strokes so faint institutional watermarks don't bloat ELA contours
    rgb_i = rgb.astype(np.int16)
    chroma = np.max(rgb_i, axis=2) - np.min(rgb_i, axis=2)
    gray_rgb = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    wm_mask = ((chroma >= 8) & (gray_rgb >= 165)).astype(np.uint8)
    wm_dilated = cv2.dilate(wm_mask, np.ones((5, 5), np.uint8)) > 0

    thresh_val = max(mean_val + 3.0 * std_val, 14.0)
    _, mask = cv2.threshold(gray_diff, thresh_val, 255, cv2.THRESH_BINARY)
    mask[wm_dilated] = 0
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (11, 11))
    closed = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)

    contours, _ = cv2.findContours(closed, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    h, w = gray_diff.shape
    page_area = float(h * w)
    idx = start_idx

    # Sort contours by outlier intensity and keep up to 5 localized edited regions
    valid_contours = []
    for cnt in contours:
        x, y, cw, ch = cv2.boundingRect(cnt)
        area = cw * ch
        if 220 <= area <= page_area * 0.14 and cw >= 16 and ch >= 10:
            roi_mean = float(np.mean(gray_diff[y : y + ch, x : x + cw]))
            valid_contours.append((roi_mean, (x, y, x + cw, y + ch)))

    valid_contours.sort(key=lambda item: item[0], reverse=True)
    for roi_mean, bbox in valid_contours[:5]:
        if _is_non_document_edge_region(bbox, w, h):
            continue
        z_score = (roi_mean - mean_val) / (std_val + 1e-6)
        if z_score >= 2.5:
            strength = min(0.94, round(0.45 + z_score * 0.09, 2))
            sev = "High" if z_score >= 4.5 else "Medium"
            pts = 18 if sev == "High" else 12
            inds.append(
                TamperingIndicator(
                    id=f"IND-{idx:02d}",
                    page=page.page_number,
                    category="Compression Anomaly (ELA)",
                    title="Edited / Re-compressed Region (ELA)",
                    description=f"Localized edit signature detected (ELA residual {roi_mean:.1f} vs page mean {mean_val:.1f}).",
                    severity=sev,
                    evidence_strength=strength,
                    points=pts,
                    bbox=bbox,
                )
            )
            idx += 1

    return heatmap_rgb, inds


def _analyze_diagonal_watermark(page: LoadedPage, start_idx: int) -> List[TamperingIndicator]:
    """Detect prominent red diagonal specimen/invalid watermarks (e.g. 'SAMPLE - NOT VALID') across page body."""
    rgb = page.image_rgb
    h, w = rgb.shape[:2]
    if h < 80 or w < 80:
        return []

    y1_roi, y2_roi = int(h * 0.14), int(h * 0.82)
    x1_roi, x2_roi = int(w * 0.06), int(w * 0.94)
    roi = rgb[y1_roi:y2_roi, x1_roi:x2_roi]
    r = roi[:, :, 0].astype(np.int16)
    g = roi[:, :, 1].astype(np.int16)
    b = roi[:, :, 2].astype(np.int16)
    red_mask = (r > 130) & ((r - np.maximum(g, b)) > 72)

    red_px = int(np.sum(red_mask))
    roi_area = float(roi.shape[0] * roi.shape[1])
    if red_px < max(120, int(roi_area * 0.0028)):
        return []

    ys, xs = np.where(red_mask)
    bx1, bx2 = int(xs.min()) + x1_roi, int(xs.max()) + x1_roi
    by1, by2 = int(ys.min()) + y1_roi, int(ys.max()) + y1_roi
    bw, bh = max(1, bx2 - bx1), max(1, by2 - by1)
    fill_density = red_px / float(bw * bh)

    # Diagonal stamp/watermark text spans >=35% of page width and >=12% of page height with true diagonal correlation
    if bw >= int(w * 0.35) and bh >= int(h * 0.12) and fill_density <= 0.42:
        is_diagonal = False
        try:
            if len(xs) >= 40:
                corr = abs(float(np.corrcoef(xs[::4], ys[::4])[0, 1]))
                is_diagonal = corr >= 0.35
        except Exception:
            is_diagonal = False

        if not is_diagonal:
            return []

        return [
            TamperingIndicator(
                id=f"IND-{start_idx:02d}",
                page=page.page_number,
                category="Specimen / Invalid Watermark",
                title="Diagonal Red Watermark / Sample Overlay Detected",
                description=(
                    "Detected prominent red diagonal overlay spanning the central document body, "
                    "indicative of a 'SAMPLE / NOT VALID / SPECIMEN' stamp."
                ),
                severity="High",
                evidence_strength=0.92,
                points=66,
                bbox=(bx1, by1, bx2, by2),
            )
        ]
    return []


def _analyze_local_noise(page: LoadedPage, is_pdf: bool, start_idx: int) -> List[TamperingIndicator]:
    """Detect localized high-frequency Laplacian noise variance discrepancies across blocks."""
    if is_pdf:
        return []

    gray = cv2.cvtColor(page.image_rgb, cv2.COLOR_RGB2GRAY)
    lap = np.abs(cv2.Laplacian(gray, cv2.CV_32F))

    # Mask out printed text strokes, table borders, pale watermarks, and 3px JPEG ringing halos
    rgb_i = page.image_rgb.astype(np.int16)
    chroma = np.max(rgb_i, axis=2) - np.min(rgb_i, axis=2)
    med_bg = cv2.medianBlur(gray, 5)
    edge_raw = (
        (np.abs(gray.astype(np.int16) - med_bg.astype(np.int16)) > 12)
        | ((chroma >= 8) & (gray >= 165))
    ).astype(np.uint8)
    edge_mask = cv2.dilate(edge_raw, np.ones((7, 7), np.uint8))

    h, w = gray.shape
    grid = 64
    bh, bw = h // grid, w // grid
    if bh < 2 or bw < 2:
        return []

    l_blocks = lap[: bh * grid, : bw * grid].reshape(bh, grid, bw, grid).transpose(0, 2, 1, 3).reshape(bh * bw, grid * grid)
    e_blocks = edge_mask[: bh * grid, : bw * grid].reshape(bh, grid, bw, grid).transpose(0, 2, 1, 3).reshape(bh * bw, grid * grid)

    block_stats: List[Tuple[float, Tuple[int, int, int, int]]] = []
    min_smooth = (grid * grid) // 2
    for idx_b in range(bh * bw):
        smooth_vals = l_blocks[idx_b][e_blocks[idx_b] == 0]
        if smooth_vals.size < min_smooth:
            continue
        by, bx = divmod(idx_b, bw)
        x0, y0 = bx * grid, by * grid
        block_stats.append((float(np.median(smooth_vals)), (x0, y0, x0 + grid, y0 + grid)))

    if len(block_stats) < 8:
        return []

    vals = np.array([b[0] for b in block_stats])
    med = float(np.median(vals))
    mad = max(0.4, float(np.median(np.abs(vals - med))))

    inds: List[TamperingIndicator] = []
    idx = start_idx
    outliers = [
        (abs(v - med) / mad, v, bbox)
        for v, bbox in block_stats
        if (abs(v - med) / mad) >= 7.0 and v > max(med * 2.5, 4.5)
    ]
    outliers.sort(key=lambda item: item[0], reverse=True)

    for z_mad, val, bbox in outliers[:2]:
        inds.append(
            TamperingIndicator(
                id=f"IND-{idx:02d}",
                page=page.page_number,
                category="Noise Floor Anomaly",
                title="Local Sensor/Compression Noise Discrepancy",
                description=f"Block high-frequency noise ({val:.1f}) diverges sharply from document median ({med:.1f}).",
                severity="Medium",
                evidence_strength=min(0.85, round(0.5 + z_mad * 0.03, 2)),
                points=11,
                bbox=bbox,
            )
        )
        idx += 1

    return inds


def _analyze_copy_move_orb(page: LoadedPage, start_idx: int) -> List[TamperingIndicator]:
    """Detect clustered ORB keypoint self-matches indicative of copy-move duplication."""
    gray = cv2.cvtColor(page.image_rgb, cv2.COLOR_RGB2GRAY)
    h, w = gray.shape
    scale = 1.0
    if max(h, w) > 360:
        scale = 360.0 / float(max(h, w))
        gray_in = cv2.resize(gray, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_AREA)
    else:
        gray_in = gray

    orb = cv2.ORB_create(nfeatures=160)
    kps, des = orb.detectAndCompute(gray_in, None)
    if des is None or len(kps) < 20:
        return []

    bf = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=False)
    matches = bf.knnMatch(des, des, k=3)

    displacements: List[Tuple[int, int, Tuple[float, float], Tuple[float, float]]] = []
    for m_list in matches:
        for m in m_list:
            if m.queryIdx == m.trainIdx or m.distance > 15:
                continue
            pt1 = (kps[m.queryIdx].pt[0] / scale, kps[m.queryIdx].pt[1] / scale)
            pt2 = (kps[m.trainIdx].pt[0] / scale, kps[m.trainIdx].pt[1] / scale)
            dx = pt2[0] - pt1[0]
            dy = pt2[1] - pt1[1]
            dist = np.hypot(dx, dy)
            # Ignore nearby typography repetition (< 45px) and purely axial table row/column repetitions
            if dist < 45 or abs(dx) <= 18 or abs(dy) <= 14:
                continue
            # Quantize displacement vector to 8px bins
            bin_x = int(round(dx / 8.0))
            bin_y = int(round(dy / 8.0))
            displacements.append((bin_x, bin_y, pt1, pt2))

    if not displacements:
        return []

    from collections import Counter

    counts = Counter((d[0], d[1]) for d in displacements)
    most_common_vec, freq = counts.most_common(1)[0]
    # Require a strong cluster of identical displacement vectors (not standard table lines)
    if freq < 16:
        return []

    pts = [d[3] for d in displacements if (d[0], d[1]) == most_common_vec]
    src_pts = [d[2] for d in displacements if (d[0], d[1]) == most_common_vec]
    xs = [int(p[0]) for p in pts]
    ys = [int(p[1]) for p in pts]
    bbox = (max(0, min(xs) - 12), max(0, min(ys) - 12), min(page.width, max(xs) + 12), min(page.height, max(ys) + 12))
    bw, bh = bbox[2] - bbox[0], bbox[3] - bbox[1]
    if bw < 20 or bh < 20 or bw > page.width * 0.42 or bh > page.height * 0.32 or (bw * bh) > page.width * page.height * 0.12:
        return []
    # Verify actual pixel patch similarity (stops false positives on repeating tabular marksheet text/grids)
    try:
        sxs = [int(p[0]) for p in src_pts]
        sys_ = [int(p[1]) for p in src_pts]
        sx1, sy1 = max(0, min(sxs) - 8), max(0, min(sys_) - 8)
        sx2, sy2 = min(page.width, max(sxs) + 8), min(page.height, max(sys_) + 8)
        tgt_roi = gray[bbox[1] : bbox[3], bbox[0] : bbox[2]]
        src_roi = gray[sy1:sy2, sx1:sx2]
        if tgt_roi.size >= 400 and src_roi.size >= 400:
            if float(np.std(tgt_roi)) < 12.0 or float(np.std(src_roi)) < 12.0:
                return []
            tw, th = min(tgt_roi.shape[1], src_roi.shape[1]), min(tgt_roi.shape[0], src_roi.shape[0])
            if tw >= 18 and th >= 18:
                res_cc = cv2.matchTemplate(
                    cv2.resize(tgt_roi, (tw, th)),
                    cv2.resize(src_roi, (tw, th)),
                    cv2.TM_CCOEFF_NORMED,
                )
                if float(res_cc[0, 0]) < 0.72:
                    return []
    except Exception:
        pass

    return [
        TamperingIndicator(
            id=f"IND-{start_idx:02d}",
            page=page.page_number,
            category="Copy-Move Duplication",
            title="Clustered Keypoint Cloning Pattern (ORB)",
            description=f"Detected {freq} matched keypoint pairs sharing an identical spatial shift vector.",
            severity="High" if freq >= 22 else "Medium",
            evidence_strength=min(0.90, round(0.55 + freq * 0.012, 2)),
            points=18 if freq >= 22 else 12,
            bbox=bbox,
        )
    ]


def _int_rgb_dist(c1: Any, c2: Any) -> float:
    """Euclidean RGB distance between two PyMuPDF 24-bit color integers."""
    try:
        v1 = int(c1)
        v2 = int(c2)
    except Exception:
        return 0.0
    r1, g1, b1 = (v1 >> 16) & 0xFF, (v1 >> 8) & 0xFF, v1 & 0xFF
    r2, g2, b2 = (v2 >> 16) & 0xFF, (v2 >> 8) & 0xFF, v2 & 0xFF
    return float(np.sqrt((r1 - r2) ** 2 + (g1 - g2) ** 2 + (b1 - b2) ** 2))


def _analyze_pdf_font_anomalies(page: LoadedPage, start_idx: int) -> List[TamperingIndicator]:
    """Check for mixed font families, sizes, or ink colors on numeric spans in digital PDFs."""
    spans = page.text_spans
    if len(spans) < 4:
        return []

    rows: List[List[Dict[str, Any]]] = []
    for sp in sorted(spans, key=lambda s: s["bbox"][1]):
        cy = (sp["bbox"][1] + sp["bbox"][3]) / 2.0
        placed = False
        for r in rows:
            rcy = (r[0]["bbox"][1] + r[0]["bbox"][3]) / 2.0
            if abs(cy - rcy) <= 6:
                r.append(sp)
                placed = True
                break
        if not placed:
            rows.append([sp])

    from collections import Counter

    inds: List[TamperingIndicator] = []
    idx = start_idx
    seen_boxes = set()

    for r in rows:
        if len(r) < 3:
            continue
        raw_fonts = [str(s.get("font") or "") for s in r if s.get("font")]
        fonts = [re.sub(r"^[A-Z]{6}\+", "", f) for f in raw_fonts]
        sizes = [float(s["size"]) for s in r if float(s.get("size") or 0) > 0]
        colors = [int(s.get("color", 0)) for s in r]
        cys = [(float(s["bbox"][1]) + float(s["bbox"][3])) * 0.5 for s in r]
        if not fonts or not sizes:
            continue
        maj_raw_font = Counter(raw_fonts).most_common(1)[0][0]
        maj_font = Counter(fonts).most_common(1)[0][0]
        med_size = float(np.median(sizes))
        maj_color = Counter(colors).most_common(1)[0][0]
        med_cy = float(np.median(cys))

        for sp in r:
            txt = (sp.get("text") or "").strip()
            if not re.search(r"\d", txt):
                continue
            sp_raw_font = str(sp.get("font") or "")
            sp_font = re.sub(r"^[A-Z]{6}\+", "", sp_raw_font)
            sp_size = float(sp.get("size") or med_size)
            sp_color = int(sp.get("color", maj_color))
            sp_cy = (float(sp["bbox"][1]) + float(sp["bbox"][3])) * 0.5

            subset_diff = bool(sp_raw_font and maj_raw_font and sp_raw_font != maj_raw_font)
            font_diff = bool(sp_font and maj_font and sp_font != maj_font)
            size_diff = abs(sp_size - med_size) >= 0.75
            color_diff = _int_rgb_dist(sp_color, maj_color) >= 30.0
            y_diff = abs(sp_cy - med_cy) >= 2.5
            if (subset_diff and len(r) >= 4) or (font_diff and (size_diff or len(r) >= 4)) or color_diff or abs(sp_size - med_size) >= 1.2 or (subset_diff and y_diff):
                bx = tuple(sp["bbox"])
                if bx in seen_boxes:
                    continue
                seen_boxes.add(bx)
                reasons = []
                if font_diff:
                    reasons.append(f"font '{sp_font}' vs '{maj_font}'")
                elif subset_diff:
                    reasons.append(f"PDF font subset '{sp_raw_font}' vs '{maj_raw_font}'")
                if size_diff:
                    reasons.append(f"size {sp_size:.1f}pt vs {med_size:.1f}pt")
                if color_diff:
                    reasons.append("ink color mismatch")
                if y_diff:
                    reasons.append("baseline shift")
                is_strong = color_diff or (font_diff and size_diff) or (subset_diff and (size_diff or y_diff))
                inds.append(
                    TamperingIndicator(
                        id=f"IND-{idx:02d}",
                        page=page.page_number,
                        category="Typography / PDF Span Forensics",
                        title="Edited Number Font / Color Mismatch (PDF)",
                        description=f"Numeric field '{txt}' diverges from row baseline ({', '.join(reasons)}).",
                        severity="High" if is_strong else "Medium",
                        evidence_strength=0.86 if is_strong else 0.78,
                        points=24 if is_strong else 18,
                        bbox=bx,
                    )
                )
                idx += 1
                if idx - start_idx >= 5:
                    return inds

    return inds


def _analyze_ocr_alignment(page: LoadedPage, tokens: List[OCRToken], start_idx: int) -> List[TamperingIndicator]:
    """Detect baseline vertical shifts or height outliers in numeric OCR tokens on scanned images."""
    if len(tokens) < 6:
        return []

    # Group tokens into horizontal lines
    lines: List[List[OCRToken]] = []
    for tok in sorted(tokens, key=lambda t: t.bbox[1]):
        cy = (tok.bbox[1] + tok.bbox[3]) / 2.0
        placed = False
        for ln in lines:
            lcy = (ln[0].bbox[1] + ln[0].bbox[3]) / 2.0
            if abs(cy - lcy) <= 14:
                ln.append(tok)
                placed = True
                break
        if not placed:
            lines.append([tok])

    inds: List[TamperingIndicator] = []
    idx = start_idx
    for ln in lines:
        if len(ln) < 2:
            continue
        heights = [t.bbox[3] - t.bbox[1] for t in ln]
        med_h = float(np.median(heights))
        if med_h < 10:
            continue
        for tok in ln:
            if not any(ch.isdigit() for ch in tok.text):
                continue
            th = tok.bbox[3] - tok.bbox[1]
            if abs(th - med_h) / med_h >= 0.35:
                inds.append(
                    TamperingIndicator(
                        id=f"IND-{idx:02d}",
                        page=page.page_number,
                        category="Typography / Alignment",
                        title="Edited Number / Font Size Mismatch",
                        description=f"Text '{tok.text}' height ({th}px) diverges from row median ({med_h:.0f}px), indicating possible edit.",
                        severity="Medium",
                        evidence_strength=0.68,
                        points=9,
                        bbox=tok.bbox,
                    )
                )
                idx += 1
                break
        if idx - start_idx >= 4:
            break

    return inds


def _analyze_numeric_token_forensics(
    page: LoadedPage,
    tokens: List[OCRToken],
    start_idx: int,
    is_vector_pdf: bool = False,
) -> List[TamperingIndicator]:
    """Compare standalone numeric OCR/PDF tokens against document & column peers for splice/whiteout/ink edits."""
    # Native vector PDFs are verified via PDF font/subset/color/overlay structure rather than synthetic raster grain
    if is_vector_pdf:
        return []
    num_tokens = [
        t
        for t in tokens
        if re.fullmatch(r"\d{1,5}(?:[.,]\d{1,2})?", (t.text or "").strip())
        and (t.bbox[2] - t.bbox[0]) >= 5
        and (t.bbox[3] - t.bbox[1]) >= 6
    ]
    if len(num_tokens) < 5:
        return []

    rgb = page.image_rgb
    h_img, w_img = rgb.shape[:2]
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY).astype(np.float32)

    # Single fast JPEG quality-90 ELA diff map for localized numeric patch residuals
    pil_img = Image.fromarray(rgb)
    buf = io.BytesIO()
    pil_img.save(buf, format="JPEG", quality=90)
    buf.seek(0)
    recomp = np.array(Image.open(buf).convert("RGB"), dtype=np.int16)
    ela_gray = cv2.cvtColor(np.abs(rgb.astype(np.int16) - recomp).astype(np.uint8), cv2.COLOR_RGB2GRAY).astype(np.float32)

    stats: List[Dict[str, Any]] = []
    for tok in num_tokens:
        x1, y1, x2, y2 = tok.bbox
        x1c = max(0, min(w_img - 2, int(x1) - 2))
        y1c = max(0, min(h_img - 2, int(y1) - 2))
        x2c = max(x1c + 2, min(w_img, int(x2) + 2))
        y2c = max(y1c + 2, min(h_img, int(y2) + 2))

        patch_g = gray[y1c:y2c, x1c:x2c]
        patch_rgb = rgb[y1c:y2c, x1c:x2c].astype(np.float32)
        patch_ela = ela_gray[y1c:y2c, x1c:x2c]
        if patch_g.size < 20 or _is_non_document_edge_region(tok.bbox, w_img, h_img):
            continue

        # Darkest 18% represent ink strokes; neutral paper >=72nd percentile excluding watermark tint
        patch_chroma = np.max(patch_rgb, axis=2) - np.min(patch_rgb, axis=2)
        ink_thresh = float(np.percentile(patch_g, 18))
        bg_thresh = float(np.percentile(patch_g, 72))
        ink_mask = patch_g <= ink_thresh
        neutral_bg_mask = (patch_g >= bg_thresh) & (patch_chroma <= 10.0)
        bg_mask = neutral_bg_mask if int(np.sum(neutral_bg_mask)) >= 4 else (patch_g >= bg_thresh)
        ink_lum = float(np.median(patch_g[ink_mask])) if np.any(ink_mask) else float(np.min(patch_g))
        bg_in = float(np.median(patch_g[bg_mask])) if np.any(bg_mask) else float(np.max(patch_g))
        bg_in_std = float(np.std(patch_g[bg_mask])) if int(np.sum(bg_mask)) >= 4 else 0.0
        stroke_density = float(np.mean(patch_g <= max(40.0, bg_in - 55.0)))

        ink_tint = 0.0
        if np.any(ink_mask):
            ink_px = patch_rgb[ink_mask]
            ink_tint = float(np.median(np.max(ink_px, axis=1) - np.min(ink_px, axis=1)))

        # Outer 3px ring excluding inner box and colored watermark rings for clean neutral paper comparison
        ox1, oy1 = max(0, x1c - 3), max(0, y1c - 3)
        ox2, oy2 = min(w_img, x2c + 3), min(h_img, y2c + 3)
        outer_mask = np.ones((oy2 - oy1, ox2 - ox1), dtype=bool)
        outer_mask[y1c - oy1 : y2c - oy1, x1c - ox1 : x2c - ox1] = False
        outer_vals = gray[oy1:oy2, ox1:ox2][outer_mask]
        outer_rgb = rgb[oy1:oy2, ox1:ox2][outer_mask].astype(np.int16)
        outer_chroma = (
            np.max(outer_rgb, axis=1) - np.min(outer_rgb, axis=1)
            if outer_rgb.size > 0
            else np.array([], dtype=np.int16)
        )
        # Exclude dark border strokes (<205) and tinted watermark strokes (chroma > 8 on pale background)
        neutral_mask = (outer_vals >= 205.0) & (outer_chroma <= 8) if outer_vals.size > 0 else np.array([], dtype=bool)
        light_outer = outer_vals[neutral_mask] if outer_vals.size > 0 else np.array([], dtype=np.float32)
        if light_outer.size >= 6:
            outer_top = light_outer[light_outer >= float(np.percentile(light_outer, 45))]
            bg_out = float(np.median(outer_top))
            bg_out_std = float(np.std(outer_top))
            valid_ring = True
        else:
            bg_out = bg_in
            bg_out_std = bg_in_std
            valid_ring = False

        sharp_val = float(np.std(cv2.Laplacian(patch_g, cv2.CV_32F))) / max(10.0, bg_in - ink_lum)
        stats.append(
            {
                "tok": tok,
                "ela": float(np.mean(patch_ela)),
                "sharp": sharp_val,
                "stroke_density": stroke_density,
                "ink_lum": ink_lum,
                "ink_tint": ink_tint,
                "contrast": bg_in - ink_lum,
                "bg_in": bg_in,
                "bg_in_std": bg_in_std,
                "bg_out": bg_out,
                "bg_diff": (bg_in - bg_out) if valid_ring else 0.0,
                "smooth_ratio": (bg_in_std / max(0.5, bg_out_std)) if valid_ring else 1.0,
                "bg_out_std": bg_out_std,
                "valid_ring": valid_ring,
                "cx": (tok.bbox[0] + tok.bbox[2]) * 0.5,
                "cy": (tok.bbox[1] + tok.bbox[3]) * 0.5,
                "h": float(tok.bbox[3] - tok.bbox[1]),
            }
        )

    if len(stats) < 5:
        return []

    ela_vals = np.array([s["ela"] for s in stats])
    med_ela = float(np.median(ela_vals))
    mad_ela = float(np.median(np.abs(ela_vals - med_ela))) + 0.35

    sharp_vals = np.array([s["sharp"] for s in stats if s["contrast"] >= 40.0])
    med_sharp = float(np.median(sharp_vals)) if sharp_vals.size >= 4 else None
    mad_sharp = (float(np.median(np.abs(sharp_vals - med_sharp))) + 0.05) if med_sharp is not None else 0.1

    ink_vals = np.array([s["ink_lum"] for s in stats if s["contrast"] >= 45.0])
    med_ink = float(np.median(ink_vals)) if ink_vals.size >= 4 else None
    tint_vals = np.array([s["ink_tint"] for s in stats if s["contrast"] >= 45.0])
    med_tint = float(np.median(tint_vals)) if tint_vals.size >= 4 else 0.0

    # Group vertical columns for alignment, height, ELA & stroke uniformity checks
    cols: List[List[Dict[str, Any]]] = []
    for s in sorted(stats, key=lambda item: item["cx"]):
        placed = False
        for col in cols:
            if abs(s["cx"] - col[0]["cx"]) <= 20.0:
                col.append(s)
                placed = True
                break
        if not placed:
            cols.append([s])

    col_ref: Dict[int, Tuple[float, float, float, float, float]] = {}
    for col in cols:
        if len(col) < 3:
            continue
        cxs = np.array([c["cx"] for c in col])
        hs = np.array([c["h"] for c in col])
        c_elas = np.array([c["ela"] for c in col])
        c_dens = np.array([c["stroke_density"] for c in col])
        med_cx = float(np.median(cxs))
        mad_cx = float(np.median(np.abs(cxs - med_cx)))
        med_ch = float(np.median(hs))
        col_med_ela = float(np.median(c_elas))
        col_med_den = float(np.median(c_dens))
        for c in col:
            col_ref[id(c)] = (med_cx, mad_cx, med_ch, col_med_ela, col_med_den)

    candidates: List[Tuple[float, TamperingIndicator]] = []
    for s in stats:
        tok = s["tok"]
        ela_z = (s["ela"] - med_ela) / mad_ela
        ela_hit = ela_z >= 4.5 and s["ela"] >= max(8.5, med_ela * 2.0)

        sharp_hit = bool(
            med_sharp is not None
            and s["contrast"] >= 40.0
            and abs(s["sharp"] - med_sharp) / mad_sharp >= 4.2
        )

        # Detect both off-white cover-ups AND pure-white digital patch pastes (bg_in>=250, flat inside vs natural grain outside)
        offwhite_patch = bool(
            s["valid_ring"]
            and s["bg_in"] >= 245.0
            and 205.0 <= s["bg_out"] <= 243.0
            and (
                (s["bg_diff"] >= 12.0 and s["smooth_ratio"] <= 0.44)
                or (s["bg_out_std"] >= 4.0 and s["smooth_ratio"] <= 0.28 and s["bg_diff"] >= 6.0)
            )
        )
        purewhite_patch = bool(
            s["valid_ring"]
            and s["bg_in"] >= 250.0
            and s["bg_in_std"] <= 0.45
            and s["bg_out_std"] >= 2.2
            and s["smooth_ratio"] <= 0.20
        )
        whiteout_hit = offwhite_patch or purewhite_patch
        ink_hit = bool(
            med_ink is not None
            and s["contrast"] >= 45.0
            and (abs(s["ink_lum"] - med_ink) >= 24.0 or (s["ink_tint"] - med_tint) >= 20.0)
        )

        align_hit = False
        stroke_hit = False
        if id(s) in col_ref:
            med_cx, mad_cx, med_ch, col_med_ela, col_med_den = col_ref[id(s)]
            x_shift = abs(s["cx"] - med_cx) >= 7.5 and mad_cx <= 2.5
            h_shift = med_ch >= 9.0 and abs(s["h"] - med_ch) / med_ch >= 0.26
            align_hit = x_shift or h_shift
            if s["ela"] >= max(9.0, col_med_ela * 2.5) and (s["ela"] - col_med_ela) >= 5.5:
                ela_hit = True
            if abs(s["stroke_density"] - col_med_den) >= 0.16 and s["contrast"] >= 50.0:
                stroke_hit = True

        cues: List[str] = []
        if ela_hit:
            cues.append(f"ELA residual {s['ela']:.1f} vs median {med_ela:.1f}")
        if sharp_hit or stroke_hit:
            cues.append("stroke sharpness/width mismatch")
        if whiteout_hit:
            cues.append("whiteout/smoothed background patch")
        if ink_hit:
            cues.append("stroke ink tone mismatch")
        if align_hit:
            cues.append("column alignment/height shift")

        # Require >=2 independent localized cues OR extreme ELA/noisy-grain whiteout contrast
        strong_whiteout_only = bool(
            (offwhite_patch and s["bg_diff"] >= 15.0 and s["bg_out_std"] >= 3.2 and s["smooth_ratio"] <= 0.22)
            or (purewhite_patch and s["bg_out_std"] >= 3.0)
        )
        if (ela_hit and ela_z >= 5.2 and s["ela"] >= 13.0) or strong_whiteout_only or len(cues) >= 2:
            score_w = (2.0 if ela_hit else 0.0) + (1.8 if whiteout_hit else 0.0) + (1.4 if (sharp_hit or stroke_hit) else 0.0) + (1.2 if ink_hit else 0.0) + (1.1 if align_hit else 0.0)
            sev = "High" if (len(cues) >= 2 or ela_z >= 5.2) else "Medium"
            pts = 28 if sev == "High" else 18
            candidates.append(
                (
                    score_w,
                    TamperingIndicator(
                        id=f"IND-{start_idx:02d}",
                        page=page.page_number,
                        category="Numeric Field Forensics",
                        title="Edited / Tampered Number Detected",
                        description=f"Numeric field '{tok.text.strip()}' shows localized tampering signals ({', '.join(cues)}).",
                        severity=sev,
                        evidence_strength=min(0.92, round(0.68 + 0.07 * len(cues), 2)),
                        points=pts,
                        bbox=tok.bbox,
                    ),
                )
            )

    candidates.sort(key=lambda item: item[0], reverse=True)
    inds: List[TamperingIndicator] = []
    for idx_off, (_w, ind) in enumerate(candidates[:4]):
        ind.id = f"IND-{start_idx + idx_off:02d}"
        inds.append(ind)
    return inds
