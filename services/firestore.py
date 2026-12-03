"""Cached and paginated Cloud Firestore service with SHA-256, dHash, and UTR lookup."""

from __future__ import annotations

import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

_MEM_RECENT_CACHE: Dict[Tuple[int, str], Tuple[float, List[Dict[str, Any]], Optional[str]]] = {}
_MEM_CACHE_TTL_SEC = 300.0
_CACHE_GENERATION = 0

from core.firebase_service import FirebaseService
from utils.hashing import hamming_distance
from utils.validators import mask_sensitive_id


def _st_cache_resource(func):
    try:
        import streamlit as st

        return st.cache_resource(show_spinner=False)(func)
    except Exception:
        return func


def _st_cache_data(ttl: int = 300):
    def decorator(func):
        try:
            import streamlit as st

            return st.cache_data(ttl=ttl, show_spinner=False)(func)
        except Exception:
            return func

    return decorator


@_st_cache_resource
def get_firestore_service() -> FirebaseService:
    """Return process-cached FirebaseService instance."""
    return FirebaseService()


def get_firestore_cache_generation() -> int:
    return _CACHE_GENERATION


def clear_firestore_cache() -> None:
    """Clear memory and Streamlit data caches after new document persistence."""
    global _CACHE_GENERATION
    _CACHE_GENERATION += 1
    _MEM_RECENT_CACHE.clear()
    try:
        import streamlit as st

        fetch_recent_analyses_cached.clear()
    except Exception:
        pass


def prewarm_recent_analyses(limit: int = 50, owner_uid: Optional[str] = None) -> None:
    """Warm up Firebase client & scoped summary records."""
    svc = get_firestore_service()
    if svc.is_connected:
        key = (limit, owner_uid or "")
        rows, err = svc.fetch_recent_analyses(limit=limit, owner_uid=owner_uid)
        if not err:
            _MEM_RECENT_CACHE[key] = (time.monotonic(), rows, err)


@_st_cache_data(ttl=300)
def fetch_recent_analyses_cached(
    limit: int = 50, owner_uid: Optional[str] = None
) -> Tuple[List[Dict[str, Any]], Optional[str]]:
    """Fetch recent Firestore documents scoped per user and cached for 5 minutes."""
    key = (limit, owner_uid or "")
    cached = _MEM_RECENT_CACHE.get(key)
    if cached and (time.monotonic() - cached[0]) < _MEM_CACHE_TTL_SEC:
        return cached[1], cached[2]
    svc = get_firestore_service()
    rows, err = svc.fetch_recent_analyses(limit=limit, owner_uid=owner_uid)
    if not err:
        _MEM_RECENT_CACHE[key] = (time.monotonic(), rows, err)
    return rows, err


def fetch_paginated_analyses(
    service: FirebaseService,
    limit: int = 25,
    start_after_ts: Optional[str] = None,
) -> Tuple[List[Dict[str, Any]], Optional[str], Optional[str]]:
    """Fetch a single page of recent analyses using cursor pagination.

    Returns (records, next_cursor_ts, error_msg).
    """
    if not service or not service.is_connected:
        return [], None, "Firebase is not connected."
    try:
        query = (
            service._db.collection("documents")
            .order_by("upload_timestamp", direction="DESCENDING")
            .limit(limit)
        )
        if start_after_ts:
            query = query.start_after({"upload_timestamp": start_after_ts})
        rows = [d.to_dict() for d in query.stream()]
        next_cursor = rows[-1].get("upload_timestamp") if len(rows) == limit else None
        return rows, next_cursor, None
    except Exception as exc:
        return [], None, f"Failed to paginate Firestore records: {exc}"


def _where_eq(col_ref: Any, field: str, value: Any) -> Any:
    try:
        from google.cloud.firestore_v1.base_query import FieldFilter

        return col_ref.where(filter=FieldFilter(field, "==", value))
    except Exception:
        return col_ref.where(field, "==", value)


def find_duplicate_by_sha256(
    service: Optional[FirebaseService], sha256_hash: str
) -> List[Dict[str, Any]]:
    """Find prior Firestore verification records sharing the exact SHA-256 digest."""
    if not service or not service.is_connected or not sha256_hash:
        return []
    try:
        docs = _where_eq(service._db.collection("documents"), "sha256_hash", sha256_hash).limit(5).stream()
        return [d.to_dict() for d in docs]
    except Exception:
        return []


def find_duplicate_by_utr(
    service: Optional[FirebaseService], utr_number: str
) -> List[Dict[str, Any]]:
    """Find prior UPI records in Firestore sharing the same 12-digit UTR."""
    if not service or not service.is_connected or not utr_number:
        return []
    try:
        docs = _where_eq(service._db.collection("documents"), "utr_number", utr_number).limit(5).stream()
        return [d.to_dict() for d in docs]
    except Exception:
        return []


def find_similar_by_dhash(
    service: Optional[FirebaseService], dhash: str, max_distance: int = 6, owner_uid: Optional[str] = None
) -> List[Dict[str, Any]]:
    """Check recent analyses for near-identical perceptual hashes scoped to user."""
    if not service or not service.is_connected or not dhash:
        return []
    try:
        recent, err = fetch_recent_analyses_cached(limit=50, owner_uid=owner_uid)
        if err or not recent:
            return []
        matches: List[Dict[str, Any]] = []
        for rec in recent:
            other = rec.get("perceptual_dhash")
            if other and hamming_distance(dhash, other) <= max_distance:
                matches.append(rec)
        return matches
    except Exception:
        return []


def build_masked_audit_metadata(extracted_dict: Dict[str, Any]) -> Dict[str, Any]:
    """Ensure all PII fields are masked before saving to Firestore audit logs."""
    safe = dict(extracted_dict)
    for key in ("aadhaar_number", "pan_number", "driving_licence", "account_number"):
        if safe.get(key):
            safe[key] = mask_sensitive_id(str(safe[key]))
    return safe


def log_audit_event(
    service: Optional[FirebaseService],
    document_id: str,
    event_type: str,
    analyst_id: Optional[str],
    details: Dict[str, Any],
) -> None:
    """Persist masked verification audit event cleanly without throwing."""
    if not service or not service.is_connected:
        return
    try:
        payload = {
            "document_id": document_id,
            "event_type": event_type,
            "analyst_id": analyst_id or "anonymous",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "details": build_masked_audit_metadata(details),
        }
        service._db.collection("audit_logs").document(f"{document_id}_{event_type}").set(payload)
    except Exception:
        pass
