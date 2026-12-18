"""Real Firebase Admin SDK integration for Cloud Firestore and Firebase Storage."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from dotenv import load_dotenv

load_dotenv()


def _where_eq(col_ref: Any, field: str, value: Any) -> Any:
    try:
        from google.cloud.firestore_v1.base_query import FieldFilter

        return col_ref.where(filter=FieldFilter(field, "==", value))
    except Exception:
        return col_ref.where(field, "==", value)


@dataclass
class FirebaseStatus:
    connected: bool
    project_id: Optional[str]
    storage_enabled: bool
    message: str


class FirebaseService:
    """Wrapper around firebase-admin Firestore & Storage initialized strictly via env vars."""

    def __init__(self) -> None:
        self._db = None
        self._bucket = None
        self.status = self._initialize()

    @property
    def is_connected(self) -> bool:
        return self.status.connected and self._db is not None

    def _initialize(self) -> FirebaseStatus:
        try:
            import firebase_admin
            from firebase_admin import credentials, firestore, storage
        except ImportError as exc:
            return FirebaseStatus(
                connected=False,
                project_id=None,
                storage_enabled=False,
                message=f"firebase-admin package unavailable: {exc}",
            )

        sa_json_str = (
            os.getenv("FIREBASE_SERVICE_ACCOUNT_JSON", "").strip()
            or os.getenv("FIREBASE_CREDENTIALS", "").strip()
            or os.getenv("FIREBASE_KEY", "").strip()
            or os.getenv("FIREBASE_CONFIG", "").strip()
        )
        sa_path = (
            os.getenv("FIREBASE_CREDENTIALS_PATH", "").strip()
            or os.getenv("GOOGLE_APPLICATION_CREDENTIALS", "").strip()
            or os.getenv("FIREBASE_KEY_PATH", "").strip()
        )
        if sa_path.startswith("{") and "project_id" in sa_path:
            sa_json_str = sa_path
            sa_path = ""

        bucket_name = os.getenv("FIREBASE_STORAGE_BUCKET", "").strip()

        # Automatic fallback resolution for cloud (Render/K8s) and local service account keys
        candidates = [
            "/etc/secrets/firebase-key.json",
            "/etc/secrets/firebase_credentials.json",
            "/etc/secrets/serviceAccountKey.json",
            "firebase-key.json",
            "firebase_credentials.json",
            "serviceAccountKey.json",
            os.path.join(os.path.dirname(__file__), "..", "firebase-key.json"),
            os.path.join(os.path.dirname(__file__), "..", "..", "firebase-key.json"),
        ]
        # Auto-scan /etc/secrets directory for any mounted secret JSON files on Render
        if os.path.isdir("/etc/secrets"):
            try:
                for fname in os.listdir("/etc/secrets"):
                    if fname.endswith(".json"):
                        candidates.insert(0, os.path.join("/etc/secrets", fname))
            except Exception:
                pass

        if not sa_path and not sa_json_str:
            for cand in candidates:
                if os.path.isfile(cand):
                    sa_path = os.path.abspath(cand)
                    break
        elif sa_path and not os.path.isabs(sa_path) and not os.path.isfile(sa_path):
            rel_candidates = [
                os.path.join(os.getcwd(), sa_path),
                os.path.join("/etc/secrets", sa_path),
                os.path.join(os.path.dirname(__file__), "..", sa_path),
                os.path.join(os.path.dirname(__file__), "..", "..", sa_path),
            ]
            for cand in rel_candidates:
                if os.path.isfile(cand):
                    sa_path = os.path.abspath(cand)
                    break

        cred = None
        project_id = None

        try:
            if sa_json_str:
                info = json.loads(sa_json_str)
                project_id = info.get("project_id")
                cred = credentials.Certificate(info)
            elif sa_path and os.path.isfile(sa_path):
                with open(sa_path, "r", encoding="utf-8") as fh:
                    info = json.load(fh)
                    project_id = info.get("project_id")
                cred = credentials.Certificate(sa_path)
            else:
                return FirebaseStatus(
                    connected=False,
                    project_id=None,
                    storage_enabled=False,
                    message="Set FIREBASE_SERVICE_ACCOUNT_JSON or FIREBASE_CREDENTIALS_PATH to enable Cloud Firestore.",
                )

            if not firebase_admin._apps:
                options = {"storageBucket": bucket_name} if bucket_name else {}
                firebase_admin.initialize_app(cred, options=options)

            self._db = firestore.client()
            storage_ok = False
            if bucket_name:
                self._bucket = storage.bucket(bucket_name)
                storage_ok = True

            return FirebaseStatus(
                connected=True,
                project_id=project_id,
                storage_enabled=storage_ok,
                message="Connected to Firebase Cloud Firestore.",
            )
        except Exception as exc:
            self._db = None
            self._bucket = None
            return FirebaseStatus(
                connected=False,
                project_id=None,
                storage_enabled=False,
                message=f"Firebase initialization failed: {exc}",
            )

    def find_duplicate_invoices(self, invoice_number: str) -> List[Dict[str, Any]]:
        """Query Firestore 'documents' collection for matching invoice numbers."""
        if not self.is_connected or not invoice_number:
            return []
        try:
            query = _where_eq(self._db.collection("documents"), "extracted_info.invoice_number", invoice_number).limit(5)
            return [doc.to_dict() for doc in query.stream()]
        except Exception:
            return []

    def persist_analysis(
        self,
        document_id: str,
        doc_record: Dict[str, Any],
        analysis_record: Dict[str, Any],
        analyst_id: Optional[str] = None,
        upload_artifacts: bool = False,
        raw_bytes: Optional[bytes] = None,
        raw_filename: Optional[str] = None,
        pdf_report_bytes: Optional[bytes] = None,
    ) -> Tuple[bool, str]:
        """Save analysis records to Firestore collections ('documents', 'analysis_results', 'users')."""
        if not self.is_connected:
            return False, "Firebase not configured; saved in local browser session only."

        try:
            now_iso = datetime.now(timezone.utc).isoformat()
            storage_urls: Dict[str, str] = {}

            if upload_artifacts and self._bucket is not None:
                if raw_bytes and raw_filename:
                    blob_in = self._bucket.blob(f"kavach/uploads/{document_id}/{raw_filename}")
                    blob_in.upload_from_string(raw_bytes)
                    storage_urls["uploaded_document_path"] = blob_in.name
                if pdf_report_bytes:
                    blob_rep = self._bucket.blob(f"kavach/reports/{document_id}_kavach_report.pdf")
                    blob_rep.upload_from_string(pdf_report_bytes, content_type="application/pdf")
                    storage_urls["forensic_report_path"] = blob_rep.name

            doc_payload = {
                **doc_record,
                "analyst_id": analyst_id,
                "storage_artifacts": storage_urls,
                "updated_at": now_iso,
            }
            analysis_payload = {
                **analysis_record,
                "analyst_id": analyst_id,
                "storage_artifacts": storage_urls,
                "created_at": now_iso,
            }

            batch = self._db.batch()
            batch.set(self._db.collection("documents").document(document_id), doc_payload)
            batch.set(self._db.collection("analysis_results").document(document_id), analysis_payload)

            if analyst_id:
                from firebase_admin import firestore as fb_fs

                batch.set(
                    self._db.collection("users").document(analyst_id),
                    {
                        "analyst_id": analyst_id,
                        "last_active_at": now_iso,
                        "analyses_submitted": fb_fs.Increment(1),
                    },
                    merge=True,
                )
            batch.commit()

            msg = f"Saved to Cloud Firestore (documents/{document_id} & analysis_results/{document_id})."
            if storage_urls:
                msg += " Artifacts uploaded to Firebase Storage."
            return True, msg
        except Exception as exc:
            return False, f"Firestore write failed (local session preserved): {exc}"

    def fetch_recent_analyses(
        self, limit: int = 50, owner_uid: Optional[str] = None
    ) -> Tuple[List[Dict[str, Any]], Optional[str]]:
        """Retrieve recent document summaries scoped strictly to owner_uid when provided."""
        if not self.is_connected:
            return [], "Firebase is not connected."
        fields = [
            "document_id",
            "filename",
            "document_type",
            "risk_score",
            "verdict",
            "risk_level",
            "upload_timestamp",
            "perceptual_dhash",
            "triggered_indicators",
            "extracted_info",
            "owner_uid",
            "analyst_id",
        ]
        try:
            col = self._db.collection("documents")
            if owner_uid:
                query = _where_eq(col, "owner_uid", owner_uid).limit(limit)
            else:
                query = col.order_by("upload_timestamp", direction="DESCENDING").limit(limit)
            try:
                docs = query.select(fields).stream()
            except Exception:
                docs = query.stream()
            rows = [d.to_dict() for d in docs]
            if owner_uid:
                rows.sort(key=lambda r: str(r.get("upload_timestamp") or ""), reverse=True)
            return rows, None
        except Exception as exc:
            return [], f"Failed to fetch Firestore records: {exc}"

    def fetch_analysis_detail(
        self, document_id: str, owner_uid: Optional[str] = None
    ) -> Optional[Dict[str, Any]]:
        """Fetch full archived analysis payload scoped strictly to owner_uid when provided."""
        if not self.is_connected or not document_id:
            return None
        try:
            snap = self._db.collection("analysis_results").document(str(document_id).strip()).get()
            if not snap.exists:
                return None
            data = snap.to_dict() or {}
            if owner_uid:
                rec_owner = str(data.get("owner_uid") or "").strip()
                if rec_owner and rec_owner != str(owner_uid).strip():
                    return None
            return data
        except Exception:
            return None

    def delete_documents(
        self, document_ids: List[str], owner_uid: Optional[str] = None
    ) -> Tuple[int, Optional[str]]:
        """Delete specified document & analysis records from Firestore (and Storage artifacts)."""
        if not self.is_connected:
            return 0, "Firebase is not connected."
        clean_ids = [str(did).strip() for did in document_ids if str(did or "").strip()]
        if not clean_ids:
            return 0, None

        deleted = 0
        try:
            docs_col = self._db.collection("documents")
            res_col = self._db.collection("analysis_results")
            for i in range(0, len(clean_ids), 100):
                chunk = clean_ids[i : i + 100]
                batch = self._db.batch()
                batch_ops = 0
                for did in chunk:
                    d_ref = docs_col.document(did)
                    if owner_uid:
                        try:
                            snap = d_ref.get()
                            if snap.exists:
                                data = snap.to_dict() or {}
                                rec_owner = str(data.get("owner_uid") or "").strip()
                                if rec_owner and rec_owner != owner_uid:
                                    continue
                                if self._bucket is not None:
                                    arts = data.get("storage_artifacts") or {}
                                    for path_key in ("uploaded_document_path", "forensic_report_path"):
                                        b_path = arts.get(path_key)
                                        if b_path:
                                            try:
                                                self._bucket.blob(b_path).delete()
                                            except Exception:
                                                pass
                        except Exception:
                            pass
                    batch.delete(d_ref)
                    batch.delete(res_col.document(did))
                    batch_ops += 1
                    deleted += 1
                if batch_ops:
                    batch.commit()
            return deleted, None
        except Exception as exc:
            return deleted, f"Failed to delete Firestore records: {exc}"

    def delete_all_for_owner(self, owner_uid: str) -> Tuple[int, Optional[str]]:
        """Delete all persisted documents scoped to owner_uid."""
        if not self.is_connected or not owner_uid:
            return 0, "Firebase is not connected or missing owner."
        try:
            docs = _where_eq(self._db.collection("documents"), "owner_uid", owner_uid).limit(500).stream()
            ids = [d.id for d in docs]
            return self.delete_documents(ids, owner_uid=owner_uid)
        except Exception as exc:
            return 0, f"Failed to delete owner records: {exc}"
