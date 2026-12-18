"""Cached and paginated Cloud Firestore service with SHA-256, dHash, and UTR lookup."""

from __future__ import annotations

import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

_MEM_RECENT_CACHE: Dict[Tuple[int, str], Tuple[float, List[Dict[str, Any]], Optional[str]]] = {}
_MEM_AUDIT_LOG: List[Dict[str, Any]] = []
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
    """Clear memory and Streamlit data caches after explicit cache refresh."""
    global _CACHE_GENERATION
    _CACHE_GENERATION += 1
    _MEM_RECENT_CACHE.clear()
    try:
        import streamlit as st

        fetch_recent_analyses_cached.clear()
    except Exception:
        pass


def upsert_cached_record(owner_uid: Optional[str], record: Dict[str, Any]) -> None:
    """Insert or update a newly scanned record in memory cache without forcing a Firestore reload."""
    if not record or not record.get("document_id"):
        return
    did = str(record["document_id"])
    now_m = time.monotonic()
    for (lim, uid), (ts, rows, err) in list(_MEM_RECENT_CACHE.items()):
        if owner_uid and uid and uid != owner_uid:
            continue
        filtered = [r for r in rows if str(r.get("document_id") or "") != did]
        filtered.insert(0, dict(record))
        _MEM_RECENT_CACHE[(lim, uid)] = (now_m, filtered[:lim], err)


def remove_cached_records(owner_uid: Optional[str], document_ids: List[str]) -> None:
    """Evict deleted document IDs from cached record lists cleanly."""
    target = {str(d).strip() for d in document_ids if d}
    if not target:
        return
    now_m = time.monotonic()
    for (lim, uid), (_ts, rows, err) in list(_MEM_RECENT_CACHE.items()):
        if owner_uid and uid and uid != owner_uid:
            continue
        _MEM_RECENT_CACHE[(lim, uid)] = (
            now_m,
            [r for r in rows if str(r.get("document_id") or "") not in target],
            err,
        )
    try:
        import streamlit as st

        fetch_recent_analyses_cached.clear()
    except Exception:
        pass


def delete_user_records(
    document_ids: List[str],
    fb_service: Optional[FirebaseService] = None,
    owner_uid: Optional[str] = None,
) -> Tuple[int, Optional[str]]:
    """Delete documents from active Streamlit session, memory caches, and Cloud Firestore."""
    target = {str(d).strip() for d in document_ids if str(d or "").strip()}
    if not target:
        return 0, None

    try:
        import streamlit as st

        sess = st.session_state.get("session_results", [])
        st.session_state["session_results"] = [
            item for item in sess if str(item.get("document_id") or "") not in target
        ]
        last_out = st.session_state.get("last_analysis")
        if last_out is not None and str(getattr(last_out, "document_id", "")) in target:
            st.session_state["last_analysis"] = None
        if str(st.session_state.get("selected_report_doc_id") or "") in target:
            st.session_state["selected_report_doc_id"] = None
        fb_sess = st.session_state.get("_fb_records_session")
        if isinstance(fb_sess, list):
            st.session_state["_fb_records_session"] = [
                r for r in fb_sess if str(r.get("document_id") or "") not in target
            ]
        st.session_state.pop("_merged_records_cache", None)
    except Exception:
        pass

    remove_cached_records(owner_uid, list(target))
    if fb_service and fb_service.is_connected:
        return fb_service.delete_documents(list(target), owner_uid=owner_uid)
    return len(target), None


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
    owner_uid: Optional[str] = None,
) -> None:
    """Persist masked verification audit event to local audit ring and Cloud Firestore."""
    payload = {
        "document_id": document_id,
        "event_type": event_type,
        "analyst_id": analyst_id or "anonymous",
        "owner_uid": owner_uid or analyst_id or "",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "details": build_masked_audit_metadata(details),
    }
    _MEM_AUDIT_LOG.insert(0, payload)
    if len(_MEM_AUDIT_LOG) > 200:
        del _MEM_AUDIT_LOG[200:]
    if not service or not service.is_connected:
        return
    try:
        doc_key = f"{document_id}_{event_type}_{int(time.time() * 1000)}"
        service._db.collection("audit_logs").document(doc_key).set(payload)
    except Exception:
        pass


def fetch_recent_audit_events(
    service: Optional[FirebaseService] = None,
    owner_uid: Optional[str] = None,
    limit: int = 25,
) -> List[Dict[str, Any]]:
    """Return recent audit log entries scoped to owner_uid."""
    rows: List[Dict[str, Any]] = []
    if service and service.is_connected:
        try:
            col = service._db.collection("audit_logs")
            q = _where_eq(col, "owner_uid", owner_uid).limit(limit) if owner_uid else col.limit(limit)
            rows = [d.to_dict() for d in q.stream()]
            rows.sort(key=lambda r: str(r.get("timestamp") or ""), reverse=True)
        except Exception:
            rows = []
    if not rows:
        rows = [
            ev
            for ev in _MEM_AUDIT_LOG
            if not owner_uid or str(ev.get("owner_uid") or "") in ("", owner_uid)
        ][:limit]
    return rows[:limit]
