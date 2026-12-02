"""Cached OCR service with lazy imports and fast resolution capping."""

from __future__ import annotations

from typing import Optional

from core.document_loader import LoadedDocument
from core.ocr_extractor import ExtractedFields, extract_document_fields


def _st_cache_resource(func):
    """Apply @st.cache_resource when Streamlit is active, no-op in pure Python/pytest."""
    try:
        import streamlit as st

        return st.cache_resource(show_spinner=False)(func)
    except Exception:
        return func


@_st_cache_resource
def get_cached_easyocr_reader():
    """Load and cache quantized EasyOCR reader once per Streamlit server process."""
    import easyocr

    try:
        return easyocr.Reader(["en"], gpu=False, verbose=False, quantize=True)
    except TypeError:
        return easyocr.Reader(["en"], gpu=False, verbose=False)


def run_ocr_extraction(
    doc: LoadedDocument, force_ocr: bool = False, use_cache: bool = True
) -> ExtractedFields:
    """Run field and token extraction with optional Streamlit cached reader injection."""
    if use_cache:
        try:
            import core.ocr_extractor as ocr_mod

            if ocr_mod._EASYOCR_READER is None:
                ocr_mod._EASYOCR_READER = get_cached_easyocr_reader()
        except Exception:
            pass
    return extract_document_fields(doc, force_ocr=force_ocr)
