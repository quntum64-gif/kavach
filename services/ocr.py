"""Cached OCR service with lazy imports and fast resolution capping."""

from __future__ import annotations

from typing import Optional

from core.document_loader import LoadedDocument
from core.ocr_extractor import ExtractedFields, build_rapidocr_engine, extract_document_fields


def _st_cache_resource(func):
    """Apply @st.cache_resource when Streamlit is active, no-op in pure Python/pytest."""
    try:
        import streamlit as st

        return st.cache_resource(show_spinner=False)(func)
    except Exception:
        return func


@_st_cache_resource
def get_cached_rapidocr_engine():
    """Load and cache low-RAM single-thread PP-OCRv4 mobile RapidOCR engine once per server process."""
    return build_rapidocr_engine()


@_st_cache_resource
def get_cached_easyocr_reader():
    """Fallback cached EasyOCR reader (used only when RapidOCR/Tesseract are absent)."""
    import easyocr

    try:
        return easyocr.Reader(["en"], gpu=False, verbose=False, quantize=True)
    except TypeError:
        return easyocr.Reader(["en"], gpu=False, verbose=False)


def run_ocr_extraction(
    doc: LoadedDocument, force_ocr: bool = False, use_cache: bool = True
) -> ExtractedFields:
    """Run field and token extraction, loading RapidOCR lazily only when visual OCR is required."""
    has_digital_text = doc.is_pdf and any(len(p.embedded_text.strip()) >= 40 for p in doc.pages)
    if use_cache and (force_ocr or not has_digital_text):
        try:
            import core.ocr_extractor as ocr_mod

            if ocr_mod._RAPID_OCR_ENGINE is None:
                try:
                    ocr_mod._RAPID_OCR_ENGINE = get_cached_rapidocr_engine()
                except Exception:
                    pass
        except Exception:
            pass
    return extract_document_fields(doc, force_ocr=force_ocr)
