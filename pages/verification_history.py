"""Verification History page with search, segmented filters, interactive dataframe, and CSV export."""

from __future__ import annotations

import csv
import io
from datetime import datetime, timezone
from typing import Any, Dict, List

import streamlit as st

from ui.components import render_empty_state, render_topbar
from ui.theme import STRETCH_KW, render_html


def _parse_iso_dt(ts: Any) -> datetime:
    if isinstance(ts, datetime):
        return ts if ts.tzinfo else ts.replace(tzinfo=timezone.utc)
    if not ts:
        return datetime.now(timezone.utc)
    try:
        dt = datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except Exception:
        return datetime.now(timezone.utc)


def render(
    records: List[Dict[str, Any]],
    fb_connected: bool,
    analyst_id: str,
    admin_configured: bool = False,
) -> None:
    """Render searchable, filterable verification audit trail with click-to-open report table."""
    render_topbar("History", fb_connected, analyst_id, records, "vh", admin_configured)

    render_html(
        "<div class='ds-eyebrow'>Audit Archive</div>"
        "<h1 class='ds-page-title'>Verification <span class='ds-accent-it'>History</span></h1>"
        "<p class='ds-subtitle'>Complete audit trail of analyzed documents across Cloud Firestore and active session. Click any row to open its report.</p>"
    )
    st.markdown("<div style='height:14px;'></div>", unsafe_allow_html=True)

    if not records:
        render_empty_state(
            "history",
            "Verification history is empty",
            "Completed document scans will appear here with filterable risk verdicts and CSV export.",
        )
        return

    with st.container(border=True):
        session_ids = {
            str(item.get("document_id"))
            for item in st.session_state.get("session_results", [])
            if item.get("document_id")
        }
        s_col, _ = st.columns([1.4, 2.6], vertical_alignment="center")
        with s_col:
            scope_opts = [f"All Saved ({len(records)})", f"This Session ({len(session_ids)})"]
            seg_fn = getattr(st, "segmented_control", None)
            if callable(seg_fn):
                picked_scope = seg_fn(
                    "Scope",
                    options=scope_opts,
                    default=scope_opts[0],
                    key="vh_scope_seg",
                    label_visibility="collapsed",
                ) or scope_opts[0]
            else:
                picked_scope = st.radio(
                    "Scope",
                    scope_opts,
                    horizontal=True,
                    key="vh_scope_radio",
                    label_visibility="collapsed",
                )
        scoped_records = (
            [r for r in records if str(r.get("document_id") or "") in session_ids]
            if picked_scope.startswith("This Session")
            else list(records)
        )

        c1, c2, c3, c4 = st.columns([1.8, 1.2, 1.1, 0.85], vertical_alignment="center")
        with c1:
            search_q = st.text_input(
                "Search ID / filename / type",
                value=st.session_state.get("global_search", ""),
                placeholder="Filter by ID, filename, or type...",
                key="vh_search",
                label_visibility="collapsed",
            )
        with c2:
            doc_types = sorted({str(r.get("document_type") or "Document") for r in scoped_records})
            sel_type = st.selectbox("Document Type", ["All Types"] + doc_types, key="vh_type", label_visibility="collapsed")
        with c3:
            sel_risk = st.selectbox(
                "Verdict Tier",
                ["All Verdicts", "Authentic (0-30)", "Needs Review (31-65)", "Suspicious (66-100)"],
                key="vh_tier",
                label_visibility="collapsed",
            )
        with c4:
            csv_buf = io.StringIO()
            writer = csv.writer(csv_buf)
            writer.writerow(["Document ID", "Filename", "Type", "Risk Score", "Verdict", "Timestamp"])
            for r in scoped_records:
                writer.writerow(
                    [
                        r.get("document_id"),
                        r.get("filename"),
                        r.get("document_type"),
                        r.get("risk_score"),
                        r.get("verdict") or r.get("risk_level"),
                        r.get("upload_timestamp"),
                    ]
                )
            st.download_button(
                "Export CSV",
                data=csv_buf.getvalue().encode("utf-8"),
                file_name="doclocker_verification_history.csv",
                mime="text/csv",
                **STRETCH_KW,
            )

        filtered = list(scoped_records)
        if search_q.strip():
            ql = search_q.strip().lower()
            filtered = [
                r for r in filtered
                if ql in str(r.get("document_id", "")).lower()
                or ql in str(r.get("filename", "")).lower()
                or ql in str(r.get("document_type", "")).lower()
            ]
        if sel_type != "All Types":
            filtered = [r for r in filtered if str(r.get("document_type")) == sel_type]
        if sel_risk.startswith("Authentic"):
            filtered = [r for r in filtered if int(r.get("risk_score", 0) or 0) <= 30]
        elif sel_risk.startswith("Needs"):
            filtered = [r for r in filtered if 30 < int(r.get("risk_score", 0) or 0) <= 65]
        elif sel_risk.startswith("Suspicious"):
            filtered = [r for r in filtered if int(r.get("risk_score", 0) or 0) > 65]

        if not filtered:
            render_empty_state("search", "No matching audit records", "Scan a document or switch to All Saved to inspect previous records.", bordered=False)
            return

        page_size = 15
        total_pages = max(1, (len(filtered) + page_size - 1) // page_size)
        cur_pg = min(max(1, st.session_state.get("vh_page", 1)), total_pages)
        slice_rows = filtered[(cur_pg - 1) * page_size : cur_pg * page_size]

        rows_data = []
        row_ids = []
        for rec in slice_rows:
            doc_id = str(rec.get("document_id") or "")
            sc = int(rec.get("risk_score", 0) or 0)
            verdict_str = "Low Risk" if sc <= 30 else ("Mid Risk" if sc <= 65 else "High Risk")
            row_ids.append(doc_id)
            rows_data.append(
                {
                    "Document ID": doc_id,
                    "Filename": str(rec.get("filename") or "document"),
                    "Type": str(rec.get("document_type") or "Document"),
                    "Risk Score": sc,
                    "Verdict": verdict_str,
                    "Scanned At": _parse_iso_dt(rec.get("upload_timestamp")),
                }
            )

        sel_ev = st.dataframe(
            rows_data,
            **STRETCH_KW,
            hide_index=True,
            on_select="rerun",
            selection_mode="multi-row",
            column_config={
                "Document ID": st.column_config.TextColumn("Document ID", width="small"),
                "Filename": st.column_config.TextColumn("Document", width="medium"),
                "Type": st.column_config.TextColumn("Type", width="small"),
                "Risk Score": st.column_config.ProgressColumn("Risk Score", min_value=0, max_value=100, format="%d/100"),
                "Verdict": st.column_config.TextColumn("Verdict", width="small"),
                "Scanned At": st.column_config.DatetimeColumn("Scanned At", format="DD MMM YYYY, HH:mm"),
            },
            key="vh_history_df",
        )
        try:
            picked = list(sel_ev.selection.rows)
        except Exception:
            picked = []
        picked_ids = [row_ids[idx] for idx in picked if 0 <= idx < len(row_ids) and row_ids[idx]]

        user_obj = st.session_state.get("user") or {}
        owner_uid = str(user_obj.get("uid") or user_obj.get("email") or analyst_id).strip()

        def _open_selected_report_cb(doc_id_val: str) -> None:
            st.session_state["selected_report_doc_id"] = doc_id_val
            st.session_state["nav_page"] = "Reports"

        a_open, a_del, a_clr = st.columns([1.2, 1.4, 1.2], vertical_alignment="center")
        a_open.button(
            "Open Selected Report",
            type="primary" if len(picked_ids) == 1 else "secondary",
            disabled=len(picked_ids) != 1,
            **STRETCH_KW,
            key="vh_open_sel_btn",
            on_click=_open_selected_report_cb,
            args=(picked_ids[0] if len(picked_ids) == 1 else "",),
        )
        if a_del.button(
            f"Delete Selected ({len(picked_ids)})" if picked_ids else "Delete Selected",
            disabled=not picked_ids,
            **STRETCH_KW,
            key="vh_del_sel_btn",
        ):
            from services.firestore import delete_user_records, get_firestore_service

            svc = get_firestore_service() if fb_connected else None
            delete_user_records(picked_ids, fb_service=svc, owner_uid=owner_uid)
            st.session_state["vh_confirm_del_all"] = False
            st.rerun()

        if st.session_state.get("vh_confirm_del_all"):
            c_yes, c_no = a_clr.columns(2, gap="small")
            if c_yes.button("Confirm Delete All", type="primary", **STRETCH_KW, key="vh_del_all_yes"):
                from services.firestore import delete_user_records, get_firestore_service

                all_ids = [str(r.get("document_id")) for r in scoped_records if r.get("document_id")]
                svc = get_firestore_service() if fb_connected else None
                delete_user_records(all_ids, fb_service=svc, owner_uid=owner_uid)
                st.session_state["vh_confirm_del_all"] = False
                st.rerun()
            if c_no.button("Cancel", **STRETCH_KW, key="vh_del_all_no"):
                st.session_state["vh_confirm_del_all"] = False
                st.rerun()
        else:
            if a_clr.button(
                f"Delete All ({len(scoped_records)})",
                disabled=not scoped_records,
                **STRETCH_KW,
                key="vh_del_all_btn",
            ):
                st.session_state["vh_confirm_del_all"] = True
                st.rerun()

        if total_pages > 1:
            def _vh_set_page(pg_num: int) -> None:
                st.session_state["vh_page"] = pg_num

            p1, p2, p3 = st.columns([1, 2, 1])
            p1.button("← Prev", disabled=cur_pg <= 1, key="vh_prev", on_click=_vh_set_page, args=(cur_pg - 1,))
            p2.markdown(
                f"<div style='text-align:center; font-size:12px; color:var(--muted); padding-top:6px;'>Page {cur_pg} / {total_pages}</div>",
                unsafe_allow_html=True,
            )
            p3.button("Next →", disabled=cur_pg >= total_pages, key="vh_next", on_click=_vh_set_page, args=(cur_pg + 1,))

    with st.expander("Security & Verification Audit Log", expanded=False):
        from services.firestore import fetch_recent_audit_events, get_firestore_service

        u_obj = st.session_state.get("user") or {}
        u_owner = str(u_obj.get("uid") or u_obj.get("email") or analyst_id).strip()
        audit_rows = fetch_recent_audit_events(
            get_firestore_service() if fb_connected else None,
            owner_uid=u_owner,
            limit=20,
        )
        if not audit_rows:
            st.caption("No audit events recorded in this session yet.")
        else:
            st.dataframe(
                [
                    {
                        "Timestamp": str(ev.get("timestamp") or "")[:19].replace("T", " "),
                        "Event": str(ev.get("event_type") or ""),
                        "Document / Auth ID": str(ev.get("document_id") or ""),
                        "Actor": str(ev.get("analyst_id") or ""),
                    }
                    for ev in audit_rows
                ],
                **STRETCH_KW,
                hide_index=True,
            )
