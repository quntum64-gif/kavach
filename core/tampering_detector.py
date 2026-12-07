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
    "pdf24",
    "pdfgear",
    "sodapdf",
    "dochub",
    "lumin",
    "pdfelement",
    "wondershare",
    "pdffiller",
    "lightpdf",
    "xodo",
    "libreoffice",
    "canva",
    "camscanner",
    "photopea",
    "snapseed",
    "picsart",
    "pixlr",
    "fotor",
    "gimp",
    "inkscape",
    "coreldraw",
    "wps",
)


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
    """Append OCR bounding-box alignment anomalies onto an existing visual TamperingReport."""
    counter = len(report.indicators) + 1
    for page in doc.pages:
        if not (doc.is_pdf and len(page.text_spans) >= 15):
            page_tokens = [t for t in ocr_tokens if t.page == page.page_number]
            align_inds = _analyze_ocr_alignment(page, page_tokens, start_idx=counter)
            for ind in align_inds:
                ind.id = f"IND-{counter:02d}"
                report.indicators.append(ind)
                counter += 1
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
                    severity="High" if kw in ("photoshop", "canva", "sejda", "ilovepdf", "pdfescape", "photopea") else "Medium",
                    evidence_strength=0.78,
                    points=20,
                    bbox=None,
                )
            )
            idx += 1
            break

    c_date = str(meta.get("creationDate") or "")
    m_date = str(meta.get("modDate") or "")
    if c_date and m_date and c_date != m_date:
        inds.append(
            TamperingIndicator(
                id=f"IND-{idx:02d}",
                page=1,
                category="PDF Metadata",
                title="CreationDate vs. ModDate Discrepancy",
                description=f"PDF was modified after initial creation (Created: {c_date}, Modified: {m_date}).",
                severity="Medium",
                evidence_strength=0.68,
                points=12,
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
                severity="Medium",
                evidence_strength=0.74,
                points=14 if eof_count >= 3 else 11,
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

        # Opaque whiteout patches covering existing text (handles both RGB and 1-channel Gray fills; skip large table grids)
        white_hits: List[Tuple[Tuple[int, int, int, int], bool, int]] = []
        for d in page.drawings:
            fill = d.get("fill")
            stroke = d.get("color")
            has_dark_border = bool(
                stroke
                and (
                    (len(stroke) >= 3 and any(c < 0.88 for c in stroke[:3]))
                    or (len(stroke) == 1 and stroke[0] < 0.88)
                )
            )
            if has_dark_border:
                continue
            is_white_fill = bool(
                fill
                and (
                    (len(fill) >= 3 and all(c > 0.95 for c in fill[:3]))
                    or (len(fill) == 1 and fill[0] > 0.95)
                )
            )
            if is_white_fill:
                rx1, ry1, rx2, ry2 = d["rect"]
                rw, rh = rx2 - rx1, ry2 - ry1
                if 8 <= rw <= page.width * 0.6 and 6 <= rh <= page.height * 0.2:
                    inside_spans = [
                        sp
                        for sp in page.text_spans
                        if not (sp["bbox"][2] < rx1 or sp["bbox"][0] > rx2 or sp["bbox"][3] < ry1 or sp["bbox"][1] > ry2)
                    ]
                    if not inside_spans:
                        continue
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
                    has_digit_inside = any(any(ch.isdigit() for ch in (sp.get("text") or "")) for sp in inside_spans)
                    white_hits.append(((rx1, ry1, rx2, ry2), has_stacked_text, 1 if (has_digit_inside and rw <= 90) else 0))

        # Flag stacked-text patches and small numeric whiteout patches always; suppress large unstacked table grids
        is_table_grid = len(white_hits) >= 5 and not any(st or num_f for _, st, num_f in white_hits)
        if not is_table_grid:
            for box, has_stacked, is_small_num in white_hits:
                if has_stacked or is_small_num or len(white_hits) <= 2:
                    inds.append(
                        TamperingIndicator(
                            id=f"IND-{idx:02d}",
                            page=page.page_number,
                            category="PDF Whiteout Overlay",
                            title="Opaque White Rectangle Over Text",
                            description=(
                                "Whiteout rectangle overlaps stacked/replaced text coordinates (cover-up patch)."
                                if has_stacked
                                else "Unbordered white cover-up rectangle overlaps numeric/text coordinates."
                            ),
                            severity="High",
                            evidence_strength=0.88 if has_stacked else 0.80,
                            points=22,
                            bbox=box,
                        )
                    )
                    idx += 1
                    if idx - start_idx > 8:
                        break

        # Embedded small raster image patches covering existing PDF text spans (pasted edit regions)
        for ix1, iy1, ix2, iy2 in getattr(page, "image_rects", []) or []:
            iw, ih = ix2 - ix1, iy2 - iy1
            if iw < 20 or ih < 10 or (iw * ih) > (page.width * page.height * 0.45):
                continue
            covered = [
                sp
                for sp in page.text_spans
                if not (sp["bbox"][2] < ix1 + 3 or sp["bbox"][0] > ix2 - 3 or sp["bbox"][3] < iy1 + 3 or sp["bbox"][1] > iy2 - 3)
            ]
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

        # Appended PDF content stream overlay containing numeric/CID text (Acrobat/Sejda/iLovePDF edit layer)
        appended_nums = [t for t in (getattr(page, "appended_stream_tokens", []) or []) if t != "__APPENDED_CID_TEXT_STREAM__"]
        has_cid_overlay = "__APPENDED_CID_TEXT_STREAM__" in (getattr(page, "appended_stream_tokens", []) or [])
        if appended_nums:
            matched_spans = [
                sp
                for sp in page.text_spans
                if any(tok in (sp.get("text") or "") for tok in appended_nums)
            ]
            if matched_spans:
                for sp in matched_spans[:4]:
                    inds.append(
                        TamperingIndicator(
                            id=f"IND-{idx:02d}",
                            page=page.page_number,
                            category="PDF Incremental Overlay",
                            title="Edited Number in Appended PDF Stream",
                            description=f"Numeric span '{sp['text']}' belongs to an appended content stream added after initial PDF creation.",
                            severity="High",
                            evidence_strength=0.90,
                            points=22,
                            bbox=sp["bbox"],
                        )
                    )
                    idx += 1
            else:
                inds.append(
                    TamperingIndicator(
                        id=f"IND-{idx:02d}",
                        page=page.page_number,
                        category="PDF Incremental Overlay",
                        title="Appended PDF Text Content Stream",
                        description=f"Page contains an appended content stream modifying numeric text ({', '.join(appended_nums[:3])}).",
                        severity="High",
                        evidence_strength=0.84,
                        points=20,
                        bbox=None,
                    )
                )
                idx += 1
        elif has_cid_overlay:
            inds.append(
                TamperingIndicator(
                    id=f"IND-{idx:02d}",
                    page=page.page_number,
                    category="PDF Incremental Overlay",
                    title="Appended PDF Text Content Stream (CID)",
                    description="Page contains an appended PDF text stream overlaid after initial creation.",
                    severity="High",
                    evidence_strength=0.82,
                    points=20,
                    bbox=None,
                )
            )
            idx += 1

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

    thresh_val = max(mean_val + 3.0 * std_val, 14.0)
    _, mask = cv2.threshold(gray_diff, thresh_val, 255, cv2.THRESH_BINARY)
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (13, 13))
    closed = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)

    contours, _ = cv2.findContours(closed, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    h, w = gray_diff.shape
    page_area = float(h * w)
    idx = start_idx

    # Sort contours by outlier intensity and keep up to 5 edited regions
    valid_contours = []
    for cnt in contours:
        x, y, cw, ch = cv2.boundingRect(cnt)
        area = cw * ch
        if 220 <= area <= page_area * 0.25 and cw >= 16 and ch >= 10:
            roi_mean = float(np.mean(gray_diff[y : y + ch, x : x + cw]))
            valid_contours.append((roi_mean, (x, y, x + cw, y + ch)))

    valid_contours.sort(key=lambda item: item[0], reverse=True)
    for roi_mean, bbox in valid_contours[:5]:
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
    red_mask = (r > 125) & ((r - np.maximum(g, b)) > 50)

    red_px = int(np.sum(red_mask))
    roi_area = float(roi.shape[0] * roi.shape[1])
    if red_px < max(120, int(roi_area * 0.0028)):
        return []

    ys, xs = np.where(red_mask)
    bx1, bx2 = int(xs.min()) + x1_roi, int(xs.max()) + x1_roi
    by1, by2 = int(ys.min()) + y1_roi, int(ys.max()) + y1_roi
    bw, bh = max(1, bx2 - bx1), max(1, by2 - by1)
    fill_density = red_px / float(bw * bh)

    # Diagonal stamp/watermark text spans >=35% of page width and >=12% of page height with sparse letter fill
    if bw >= int(w * 0.35) and bh >= int(h * 0.12) and fill_density <= 0.42:
        is_diagonal = False
        try:
            if len(xs) >= 40:
                corr = abs(float(np.corrcoef(xs[::4], ys[::4])[0, 1]))
                is_diagonal = corr >= 0.25
        except Exception:
            is_diagonal = True

        pts = 66 if is_diagonal else 54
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
                evidence_strength=0.92 if is_diagonal else 0.85,
                points=pts,
                bbox=(bx1, by1, bx2, by2),
            )
        ]
    return []


def _analyze_local_noise(page: LoadedPage, is_pdf: bool, start_idx: int) -> List[TamperingIndicator]:
    """Detect localized background noise-floor anomalies on smooth non-edge regions (ignores logos & printed text)."""
    if is_pdf:
        return []

    gray = cv2.cvtColor(page.image_rgb, cv2.COLOR_RGB2GRAY)
    gray_f = gray.astype(np.float32)
    gx = np.abs(np.diff(gray_f, axis=1, prepend=gray_f[:, :1]))
    gy = np.abs(np.diff(gray_f, axis=0, prepend=gray_f[:1, :]))
    smooth_mask = (gx + gy) < 14.0
    lap = np.abs(cv2.Laplacian(gray, cv2.CV_32F))

    h, w = gray.shape
    grid = 64
    bh, bw = h // grid, w // grid
    if bh < 2 or bw < 2:
        return []

    g_blocks = gray[: bh * grid, : bw * grid].reshape(bh, grid, bw, grid).transpose(0, 2, 1, 3).reshape(bh * bw, grid * grid)
    l_blocks = lap[: bh * grid, : bw * grid].reshape(bh, grid, bw, grid).transpose(0, 2, 1, 3).reshape(bh * bw, grid * grid)
    s_blocks = smooth_mask[: bh * grid, : bw * grid].reshape(bh, grid, bw, grid).transpose(0, 2, 1, 3).reshape(bh * bw, grid * grid)
    g_std = np.std(g_blocks, axis=1)

    block_stats: List[Tuple[float, Tuple[int, int, int, int]]] = []
    for idx_b in range(bh * bw):
        if g_std[idx_b] < 4.0:
            continue
        sm = s_blocks[idx_b]
        # Skip blocks dominated by logos, crests, table borders, or dense printed text
        if float(np.mean(sm)) < 0.45:
            continue
        smooth_noise = float(np.mean(l_blocks[idx_b][sm]))
        by, bx = divmod(idx_b, bw)
        x0, y0 = bx * grid, by * grid
        block_stats.append((smooth_noise, (x0, y0, x0 + grid, y0 + grid)))

    if len(block_stats) < 8:
        return []

    vals = np.array([b[0] for b in block_stats])
    med = float(np.median(vals))
    mad = float(np.median(np.abs(vals - med))) + 1e-6

    inds: List[TamperingIndicator] = []
    idx = start_idx
    outliers = [
        (abs(v - med) / mad, v, bbox)
        for v, bbox in block_stats
        if abs(v - med) / mad >= 7.5 and v > max(med * 2.8, 6.0)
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
            if m.queryIdx == m.trainIdx or m.distance > 22:
                continue
            pt1 = (kps[m.queryIdx].pt[0] / scale, kps[m.queryIdx].pt[1] / scale)
            pt2 = (kps[m.trainIdx].pt[0] / scale, kps[m.trainIdx].pt[1] / scale)
            dx = pt2[0] - pt1[0]
            dy = pt2[1] - pt1[1]
            dist = np.hypot(dx, dy)
            # Ignore nearby typography repetition (< 45px)
            if dist < 45:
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
    if freq < 14:
        return []

    pts = [d[3] for d in displacements if (d[0], d[1]) == most_common_vec]
    xs = [int(p[0]) for p in pts]
    ys = [int(p[1]) for p in pts]
    bbox = (max(0, min(xs) - 12), max(0, min(ys) - 12), min(page.width, max(xs) + 12), min(page.height, max(ys) + 12))
    bw, bh = bbox[2] - bbox[0], bbox[3] - bbox[1]
    if bw < 20 or bh < 20 or (bw * bh) > page.width * page.height * 0.35:
        return []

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


def _analyze_pdf_font_anomalies(page: LoadedPage, start_idx: int) -> List[TamperingIndicator]:
    """Check numeric spans in digital PDFs row-wise and column-wise for font, size, color, baseline, and overlap edits."""
    spans = page.text_spans
    if len(spans) < 2:
        return []

    inds: List[TamperingIndicator] = []
    flagged_boxes: List[Tuple[int, int, int, int]] = []
    idx = start_idx

    # 1. Row-wise checks (stacked text, baseline Y shift, size/font mismatch, ink color diff)
    rows: List[List[Dict[str, Any]]] = []
    for sp in sorted(spans, key=lambda s: s["bbox"][1]):
        cy = (sp["bbox"][1] + sp["bbox"][3]) / 2.0
        placed = False
        for r in rows:
            rcy = (r[0]["bbox"][1] + r[0]["bbox"][3]) / 2.0
            if abs(cy - rcy) <= 8:
                r.append(sp)
                placed = True
                break
        if not placed:
            rows.append([sp])

    for r in rows:
        if len(r) < 2:
            continue
        num_spans = [s for s in r if any(ch.isdigit() for ch in (s.get("text") or ""))]
        if not num_spans:
            continue

        # Stacked/overlapping spans on numeric text
        stacked_box = None
        for sa in num_spans:
            ax1, ay1, ax2, ay2 = sa["bbox"]
            for sb in r:
                if sb is sa:
                    continue
                bx1, by1, bx2, by2 = sb["bbox"]
                ox = max(0, min(ax2, bx2) - max(ax1, bx1))
                oy = max(0, min(ay2, by2) - max(ay1, by1))
                area_a = max(1, (ax2 - ax1) * (ay2 - ay1))
                if (ox * oy) / float(area_a) >= 0.35:
                    stacked_box = sa["bbox"]
                    break
            if stacked_box is not None:
                break

        if stacked_box is not None:
            inds.append(
                TamperingIndicator(
                    id=f"IND-{idx:02d}",
                    page=page.page_number,
                    category="Typography Inconsistency",
                    title="Overlapping Text Layer on Numeric Value",
                    description="Numeric text span overlaps underlying PDF text coordinates (possible overlaid edit).",
                    severity="High",
                    evidence_strength=0.86,
                    points=18,
                    bbox=stacked_box,
                )
            )
            flagged_boxes.append(stacked_box)
            idx += 1
            if idx - start_idx >= 6:
                return inds

        # Baseline Y-origin shift on numeric spans vs other spans on the same row
        row_oy = [float(s.get("origin_y", (s["bbox"][1] + s["bbox"][3]) / 2.0)) for s in r]
        med_oy = float(np.median(row_oy))
        for ns in num_spans:
            if any(_boxes_overlap(ns["bbox"], fb) for fb in flagged_boxes):
                continue
            noy = float(ns.get("origin_y", (ns["bbox"][1] + ns["bbox"][3]) / 2.0))
            if abs(noy - med_oy) >= 0.85:
                inds.append(
                    TamperingIndicator(
                        id=f"IND-{idx:02d}",
                        page=page.page_number,
                        category="Typography Inconsistency",
                        title="Edited Number Baseline Shift (PDF)",
                        description=f"Number '{ns['text']}' baseline shifts by {abs(noy - med_oy):.1f}pt from the row.",
                        severity="High",
                        evidence_strength=0.82,
                        points=15,
                        bbox=ns["bbox"],
                    )
                )
                flagged_boxes.append(ns["bbox"])
                idx += 1
                if idx - start_idx >= 6:
                    return inds

        # Ink color mismatch on numeric span vs majority row color
        row_colors = [s.get("color", 0) for s in r]
        if len(set(row_colors)) >= 2:
            maj_col = max(set(row_colors), key=row_colors.count)
            for ns in num_spans:
                if ns.get("color", 0) != maj_col and not any(_boxes_overlap(ns["bbox"], fb) for fb in flagged_boxes):
                    inds.append(
                        TamperingIndicator(
                            id=f"IND-{idx:02d}",
                            page=page.page_number,
                            category="Typography Inconsistency",
                            title="Edited Number Ink Color Mismatch",
                            description=f"Numeric value '{ns['text']}' uses a different ink color than neighboring text on the row.",
                            severity="Medium",
                            evidence_strength=0.72,
                            points=11,
                            bbox=ns["bbox"],
                        )
                    )
                    flagged_boxes.append(ns["bbox"])
                    idx += 1
                    break

        # Numeric-to-numeric font/size mismatch on the same row (keeps label bold vs value regular safe)
        if len(num_spans) >= 2:
            raw_fonts = [s.get("font", "") for s in num_spans if s.get("font")]
            sizes = [float(s.get("size", 0)) for s in num_spans if s.get("size", 0) > 0]
            if raw_fonts and sizes:
                maj_font = max(set(raw_fonts), key=raw_fonts.count)
                med_sz = float(np.median(sizes))
                for ns in num_spans:
                    if any(_boxes_overlap(ns["bbox"], fb) for fb in flagged_boxes):
                        continue
                    f_diff = bool(ns.get("font") and ns.get("font") != maj_font)
                    s_diff = abs(float(ns.get("size", med_sz)) - med_sz) >= 0.25
                    if f_diff or s_diff:
                        inds.append(
                            TamperingIndicator(
                                id=f"IND-{idx:02d}",
                                page=page.page_number,
                                category="Typography Inconsistency",
                                title="Edited Number Font / Size Mismatch (PDF)",
                                description=(
                                    f"Numeric value '{ns['text']}' uses font '{ns.get('font')}' ({ns.get('size')}pt) "
                                    f"differing from peer numbers on the row ({maj_font}, {med_sz}pt)."
                                ),
                                severity="High" if (f_diff and s_diff) else "Medium",
                                evidence_strength=0.84 if (f_diff and s_diff) else 0.75,
                                points=16 if (f_diff and s_diff) else 12,
                                bbox=ns["bbox"],
                            )
                        )
                        flagged_boxes.append(ns["bbox"])
                        idx += 1
                        break

        if idx - start_idx >= 6:
            return inds

    # 2. Column-wise checks across table columns (catches numbers edited cleanly with different font subset / size / X-offset)
    short_num_spans = [
        s
        for s in spans
        if any(ch.isdigit() for ch in (s.get("text") or ""))
        and len((s.get("text") or "").strip()) <= 16
        and re.fullmatch(r"[\d,.\-/₹RsINRpPfF\s]+", (s.get("text") or "").strip())
    ]
    cols: List[List[Dict[str, Any]]] = []
    for sp in sorted(short_num_spans, key=lambda s: (s["bbox"][0] + s["bbox"][2]) * 0.5):
        cx = (sp["bbox"][0] + sp["bbox"][2]) * 0.5
        placed = False
        for c in cols:
            col_cx = float(np.median([(x["bbox"][0] + x["bbox"][2]) * 0.5 for x in c]))
            if abs(cx - col_cx) <= 22:
                c.append(sp)
                placed = True
                break
        if not placed:
            cols.append([sp])

    for col in cols:
        if len(col) < 3 or (idx - start_idx) >= 6:
            continue
        c_fonts = [s.get("font", "") for s in col if s.get("font")]
        c_sizes = [float(s.get("size", 0)) for s in col if s.get("size", 0) > 0]
        c_colors = [s.get("color", 0) for s in col]
        c_x1s = [float(s["bbox"][0]) for s in col]
        c_cxs = [(s["bbox"][0] + s["bbox"][2]) * 0.5 for s in col]
        c_x2s = [float(s["bbox"][2]) for s in col]
        if not c_fonts or not c_sizes:
            continue
        maj_font = max(set(c_fonts), key=c_fonts.count)
        med_sz = float(np.median(c_sizes))
        maj_col = max(set(c_colors), key=c_colors.count)
        med_x1 = float(np.median(c_x1s))
        med_cx = float(np.median(c_cxs))
        med_x2 = float(np.median(c_x2s))
        x1_mad = float(np.median([abs(x - med_x1) for x in c_x1s]))
        cx_mad = float(np.median([abs(x - med_cx) for x in c_cxs]))
        x2_mad = float(np.median([abs(x - med_x2) for x in c_x2s]))

        for sp in col:
            if (idx - start_idx) >= 6:
                break
            if any(_boxes_overlap(sp["bbox"], fb) for fb in flagged_boxes):
                continue
            reasons: List[str] = []
            if sp.get("font") and sp.get("font") != maj_font:
                reasons.append(f"font '{sp.get('font')}' vs column '{maj_font}'")
            if abs(float(sp.get("size", med_sz)) - med_sz) >= 0.25:
                reasons.append(f"size {sp.get('size')}pt vs column {med_sz}pt")
            if sp.get("color", 0) != maj_col:
                reasons.append("different ink color")
            sp_x1 = float(sp["bbox"][0])
            sp_cx = (sp["bbox"][0] + sp["bbox"][2]) * 0.5
            sp_x2 = float(sp["bbox"][2])
            if (
                (x1_mad <= 1.2 and abs(sp_x1 - med_x1) >= 2.8)
                and (cx_mad <= 1.2 and abs(sp_cx - med_cx) >= 2.8)
                and (x2_mad <= 1.2 and abs(sp_x2 - med_x2) >= 2.8)
            ):
                reasons.append(f"horizontal column shift ({abs(sp_cx - med_cx):.1f}px)")

            if reasons:
                inds.append(
                    TamperingIndicator(
                        id=f"IND-{idx:02d}",
                        page=page.page_number,
                        category="Typography Inconsistency",
                        title="Edited Number in Table Column (PDF)",
                        description=f"Value '{sp['text']}' differs from its column: {'; '.join(reasons)}.",
                        severity="High" if len(reasons) >= 2 or "font" in reasons[0] else "Medium",
                        evidence_strength=0.88 if len(reasons) >= 2 else 0.78,
                        points=20 if len(reasons) >= 2 else 14,
                        bbox=sp["bbox"],
                    )
                )
                flagged_boxes.append(sp["bbox"])
                idx += 1

    return inds


def _boxes_overlap(a: Tuple[int, int, int, int], b: Tuple[int, int, int, int]) -> bool:
    return not (a[2] <= b[0] or a[0] >= b[2] or a[3] <= b[1] or a[1] >= b[3])


def _analyze_ocr_alignment(page: LoadedPage, tokens: List[OCRToken], start_idx: int) -> List[TamperingIndicator]:
    """Scan all numeric OCR tokens for baseline shifts, size mismatches, local ELA spikes, and patch/edge jumps."""
    if len(tokens) < 2:
        return []

    num_tokens = [t for t in tokens if any(ch.isdigit() for ch in (t.text or ""))]
    if not num_tokens:
        return []

    inds: List[TamperingIndicator] = []
    flagged_boxes: List[Tuple[int, int, int, int]] = []
    idx = start_idx

    # 1. Group tokens into horizontal rows to detect font-height and vertical baseline shifts on numbers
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

    for ln in lines:
        if len(ln) < 2:
            continue
        heights = [max(1, t.bbox[3] - t.bbox[1]) for t in ln]
        cys = [(t.bbox[1] + t.bbox[3]) / 2.0 for t in ln]
        med_h = float(np.median(heights))
        med_cy = float(np.median(cys))
        if med_h < 6:
            continue
        for tok in ln:
            if not any(ch.isdigit() for ch in (tok.text or "")):
                continue
            th = max(1, tok.bbox[3] - tok.bbox[1])
            tok_cy = (tok.bbox[1] + tok.bbox[3]) / 2.0
            size_div = abs(th - med_h) / med_h
            base_shift = abs(tok_cy - med_cy)
            if size_div >= 0.24 or base_shift >= max(3.0, med_h * 0.22):
                reason = (
                    f"height ({th}px vs row median {med_h:.0f}px)"
                    if size_div >= 0.30
                    else f"vertical baseline shift ({base_shift:.1f}px)"
                )
                inds.append(
                    TamperingIndicator(
                        id=f"IND-{idx:02d}",
                        page=page.page_number,
                        category="Typography / Alignment",
                        title="Edited Number Alignment / Size Mismatch",
                        description=f"Numeric token '{tok.text}' shows {reason}, indicating possible edit.",
                        severity="Medium",
                        evidence_strength=0.72,
                        points=10,
                        bbox=tok.bbox,
                    )
                )
                flagged_boxes.append(tok.bbox)
                idx += 1
                if idx - start_idx >= 4:
                    break
        if idx - start_idx >= 4:
            break

    # 2. Whole-page localized JPEG ELA + local edge-sharpness scan on every numeric token
    rgb = page.image_rgb
    if rgb is not None and rgb.size > 0 and (idx - start_idx) < 6:
        try:
            pil = Image.fromarray(rgb)
            buf = io.BytesIO()
            pil.save(buf, format="JPEG", quality=90)
            buf.seek(0)
            recomp = np.asarray(Image.open(buf).convert("RGB"), dtype=np.int16)
            gray_diff = cv2.cvtColor(np.abs(rgb.astype(np.int16) - recomp).astype(np.uint8), cv2.COLOR_RGB2GRAY)
            ela_mean = float(np.mean(gray_diff))
            ela_std = float(np.std(gray_diff))

            gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
            lap = np.abs(cv2.Laplacian(gray, cv2.CV_32F))

            # Baseline token sharpness across all text tokens on the page
            tok_laps: List[float] = []
            h_img, w_img = gray.shape[:2]
            for t in tokens:
                tx1 = max(0, min(w_img - 1, t.bbox[0]))
                ty1 = max(0, min(h_img - 1, t.bbox[1]))
                tx2 = max(tx1 + 1, min(w_img, t.bbox[2]))
                ty2 = max(ty1 + 1, min(h_img, t.bbox[3]))
                if (tx2 - tx1) >= 6 and (ty2 - ty1) >= 6:
                    tok_laps.append(float(np.mean(lap[ty1:ty2, tx1:tx2])))
            med_lap = float(np.median(tok_laps)) if len(tok_laps) >= 3 else 0.0

            candidates: List[Tuple[float, str, OCRToken, str]] = []
            for tok in num_tokens:
                if any(_boxes_overlap(tok.bbox, fb) for fb in flagged_boxes):
                    continue
                x1 = max(0, min(w_img - 1, tok.bbox[0]))
                y1 = max(0, min(h_img - 1, tok.bbox[1]))
                x2 = max(x1 + 1, min(w_img, tok.bbox[2]))
                y2 = max(y1 + 1, min(h_img, tok.bbox[3]))
                if (x2 - x1) < 4 or (y2 - y1) < 5:
                    continue

                if ela_std >= 0.5:
                    patch_ela = float(np.mean(gray_diff[y1:y2, x1:x2]))
                    z_ela = (patch_ela - ela_mean) / (ela_std + 1e-6)
                    mx1, my1 = max(0, x1 - 10), max(0, y1 - 10)
                    mx2, my2 = min(w_img, x2 + 10), min(h_img, y2 + 10)
                    ring_area = max(1, ((mx2 - mx1) * (my2 - my1)) - ((x2 - x1) * (y2 - y1)))
                    ring_sum = float(np.sum(gray_diff[my1:my2, mx1:mx2])) - float(np.sum(gray_diff[y1:y2, x1:x2]))
                    ring_mean = max(0.2, ring_sum / float(ring_area))
                    if z_ela >= 2.15 and patch_ela >= 4.5 and patch_ela > ring_mean * 1.38:
                        candidates.append(
                            (
                                z_ela,
                                "Edited Number Compression Anomaly",
                                tok,
                                f"Numeric value '{tok.text}' shows localized compression spike (ELA z={z_ela:.2f} vs surrounding area).",
                            )
                        )
                        continue

                if med_lap > 5.0:
                    tok_lap = float(np.mean(lap[y1:y2, x1:x2]))
                    ratio = tok_lap / med_lap
                    if ratio >= 2.8 or ratio <= 0.25:
                        candidates.append(
                            (
                                abs(ratio - 1.0),
                                "Edited Number Edge / Sharpness Mismatch",
                                tok,
                                f"Numeric value '{tok.text}' stroke sharpness ({tok_lap:.1f}) diverges from page median ({med_lap:.1f}).",
                            )
                        )

            # 3. Vertical column-wise consistency on short numeric OCR tokens (height, X-shift, ink darkness)
            short_num_toks = [
                t
                for t in num_tokens
                if len((t.text or "").strip()) <= 14
                and re.fullmatch(r"[\d,.\-/₹RsINRpPfF\s]+", (t.text or "").strip())
            ]
            cols: List[List[OCRToken]] = []
            for t in sorted(short_num_toks, key=lambda item: (item.bbox[0] + item.bbox[2]) * 0.5):
                cx = (t.bbox[0] + t.bbox[2]) * 0.5
                placed = False
                for col in cols:
                    col_cx = float(np.median([(x.bbox[0] + x.bbox[2]) * 0.5 for x in col]))
                    if abs(cx - col_cx) <= 20:
                        col.append(t)
                        placed = True
                        break
                if not placed:
                    cols.append([t])

            for col in cols:
                if len(col) < 3:
                    continue
                c_hs = [max(1, x.bbox[3] - x.bbox[1]) for x in col]
                c_x1s = [float(x.bbox[0]) for x in col]
                c_cxs = [(x.bbox[0] + x.bbox[2]) * 0.5 for x in col]
                c_x2s = [float(x.bbox[2]) for x in col]
                med_ch = float(np.median(c_hs))
                med_cx1 = float(np.median(c_x1s))
                med_ccx = float(np.median(c_cxs))
                med_cx2 = float(np.median(c_x2s))
                cx1_mad = float(np.median([abs(v - med_cx1) for v in c_x1s]))
                ccx_mad = float(np.median([abs(v - med_ccx) for v in c_cxs]))
                cx2_mad = float(np.median([abs(v - med_cx2) for v in c_x2s]))

                c_inks: List[Tuple[OCRToken, float]] = []
                c_p10s: List[Tuple[OCRToken, float]] = []
                c_elas: List[Tuple[OCRToken, float]] = []
                c_laps: List[Tuple[OCRToken, float]] = []
                c_bgs: List[Tuple[OCRToken, float]] = []
                for x in col:
                    x1 = max(0, min(w_img - 1, x.bbox[0]))
                    y1 = max(0, min(h_img - 1, x.bbox[1]))
                    x2 = max(x1 + 1, min(w_img, x.bbox[2]))
                    y2 = max(y1 + 1, min(h_img, x.bbox[3]))
                    patch = gray[y1:y2, x1:x2]
                    dark = patch[patch < 155]
                    if dark.size > 0:
                        c_inks.append((x, float(np.mean(dark))))
                    if patch.size >= 4:
                        c_p10s.append((x, float(np.percentile(patch, 10))))
                    c_elas.append((x, float(np.mean(gray_diff[y1:y2, x1:x2]))))
                    c_laps.append((x, float(np.mean(lap[y1:y2, x1:x2]))))
                    px1, py1 = max(0, x1 - 3), max(0, y1 - 3)
                    px2, py2 = min(w_img, x2 + 3), min(h_img, y2 + 3)
                    pad_p = gray[py1:py2, px1:px2]
                    bright = pad_p[pad_p > 170]
                    if bright.size > 0:
                        c_bgs.append((x, float(np.mean(bright))))

                med_ink = float(np.median([v for _, v in c_inks])) if len(c_inks) >= 3 else -1.0
                ink_mad = float(np.median([abs(v - med_ink) for _, v in c_inks])) if len(c_inks) >= 3 else 0.0
                ink_map = {id(t): v for t, v in c_inks}

                med_p10 = float(np.median([v for _, v in c_p10s])) if len(c_p10s) >= 3 else -1.0
                p10_mad = float(np.median([abs(v - med_p10) for _, v in c_p10s])) if len(c_p10s) >= 3 else 0.0
                p10_map = {id(t): v for t, v in c_p10s}

                med_col_ela = float(np.median([v for _, v in c_elas])) if len(c_elas) >= 3 else -1.0
                ela_col_mad = float(np.median([abs(v - med_col_ela) for _, v in c_elas])) if len(c_elas) >= 3 else 0.0
                ela_map = {id(t): v for t, v in c_elas}

                med_col_lap = float(np.median([v for _, v in c_laps])) if len(c_laps) >= 3 else -1.0
                lap_map = {id(t): v for t, v in c_laps}

                med_bg = float(np.median([v for _, v in c_bgs])) if len(c_bgs) >= 3 else -1.0
                bg_mad = float(np.median([abs(v - med_bg) for _, v in c_bgs])) if len(c_bgs) >= 3 else 0.0
                bg_map = {id(t): v for t, v in c_bgs}

                for t in col:
                    if any(_boxes_overlap(t.bbox, fb) for fb in flagged_boxes):
                        continue
                    th = max(1, t.bbox[3] - t.bbox[1])
                    tx1 = float(t.bbox[0])
                    tcx = (t.bbox[0] + t.bbox[2]) * 0.5
                    tx2 = float(t.bbox[2])
                    col_reasons: List[str] = []
                    if med_ch >= 6 and abs(th - med_ch) / med_ch >= 0.20:
                        col_reasons.append(f"height ({th}px vs column {med_ch:.0f}px)")
                    if (
                        (cx1_mad <= 1.6 and abs(tx1 - med_cx1) >= 3.6)
                        and (ccx_mad <= 1.6 and abs(tcx - med_ccx) >= 3.6)
                        and (cx2_mad <= 1.6 and abs(tx2 - med_cx2) >= 3.6)
                    ):
                        col_reasons.append(f"horizontal column shift ({abs(tcx - med_ccx):.1f}px)")
                    if med_ink >= 0 and id(t) in ink_map:
                        ink_z = abs(ink_map[id(t)] - med_ink) / max(ink_mad, 3.0)
                        if ink_z >= 3.2 and abs(ink_map[id(t)] - med_ink) >= 14.0:
                            col_reasons.append(f"ink darkness shift ({ink_map[id(t)]:.0f} vs {med_ink:.0f})")
                    if med_p10 >= 0 and id(t) in p10_map:
                        p10_z = abs(p10_map[id(t)] - med_p10) / max(p10_mad, 3.0)
                        if p10_z >= 3.4 and abs(p10_map[id(t)] - med_p10) >= 18.0:
                            col_reasons.append(f"stroke intensity mismatch ({p10_map[id(t)]:.0f} vs {med_p10:.0f})")
                    if med_col_ela >= 0 and id(t) in ela_map:
                        ce = ela_map[id(t)]
                        if ce - med_col_ela >= max(2.8, 2.8 * ela_col_mad) and ce > med_col_ela * 1.35:
                            col_reasons.append(f"column ELA spike ({ce:.1f} vs {med_col_ela:.1f})")
                    if med_col_lap >= 4.0 and id(t) in lap_map:
                        cl_ratio = lap_map[id(t)] / med_col_lap
                        if cl_ratio >= 2.0 or cl_ratio <= 0.42:
                            col_reasons.append(f"stroke edge sharpness jump ({lap_map[id(t)]:.1f} vs {med_col_lap:.1f})")
                    if med_bg >= 0 and id(t) in bg_map and bg_mad <= 4.0:
                        if abs(bg_map[id(t)] - med_bg) >= 12.0:
                            col_reasons.append(f"background patch jump ({bg_map[id(t)]:.0f} vs {med_bg:.0f})")
                    if col_reasons:
                        candidates.append(
                            (
                                2.8 + len(col_reasons),
                                "Edited Number in Table Column",
                                t,
                                f"Numeric value '{t.text}' differs from its column: {'; '.join(col_reasons)}.",
                            )
                        )

            candidates.sort(key=lambda item: item[0], reverse=True)
            for score_val, title, tok, desc in candidates:
                if (idx - start_idx) >= 6:
                    break
                if any(_boxes_overlap(tok.bbox, fb) for fb in flagged_boxes):
                    continue
                is_high = (
                    (title == "Edited Number Compression Anomaly" and score_val >= 3.5)
                    or (title == "Edited Number in Table Column" and score_val >= 4.5)
                )
                inds.append(
                    TamperingIndicator(
                        id=f"IND-{idx:02d}",
                        page=page.page_number,
                        category="Numeric Compression / Pixel Forensics",
                        title=title,
                        description=desc,
                        severity="High" if is_high else "Medium",
                        evidence_strength=min(0.92, round(0.68 + min(score_val, 5.0) * 0.045, 2)),
                        points=18 if is_high else 13,
                        bbox=tok.bbox,
                    )
                )
                flagged_boxes.append(tok.bbox)
                idx += 1
        except Exception:
            pass

    return inds
