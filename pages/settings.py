"""Settings page: profile, appearance, scan preferences, security timeout, privacy, data exports & diagnostics."""

from __future__ import annotations

import csv
import html
import io
import json
from typing import Any, Dict, List

import streamlit as st

from core.config import (
    ALLOWED_EXTENSIONS,
    APP_VERSION,
    DOCUMENT_TYPES,
    MAX_FILE_SIZE_MB,
    MAX_PDF_PAGES,
    RISK_LOW_MAX,
    RISK_MEDIUM_MAX,
)
from core.firebase_service import FirebaseService
from ui.components import render_topbar
from ui.theme import STRETCH_KW, render_html


def _records_to_csv_bytes(records: List[Dict[str, Any]]) -> bytes:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["Document ID", "Filename", "Document Type", "Risk Score", "Verdict", "Timestamp"])
    for r in records:
        writer.writerow(
            [
                r.get("document_id", ""),
                r.get("filename", ""),
                r.get("document_type", ""),
                r.get("risk_score", 0),
                r.get("verdict", ""),
                r.get("upload_timestamp", ""),
            ]
        )
    return buf.getvalue().encode("utf-8")


def render(
    records: List[Dict[str, Any]],
    fb_service: FirebaseService,
    analyst_id: str,
    admin_configured: bool = False,
) -> None:
    """Render standard SaaS Settings page with real account, theme, scan, security, and data controls."""
    render_topbar("Settings", fb_service.is_connected, analyst_id, records, "st", admin_configured)

    render_html(
        "<div class='ds-eyebrow'>Workspace Configuration</div>"
        "<h1 class='ds-page-title'>Settings</h1>"
        "<p class='ds-subtitle'>Manage your profile, appearance, scan defaults, security timeout, and data exports.</p>"
    )
    st.markdown("<div style='height:14px;'></div>", unsafe_allow_html=True)

    user_obj = st.session_state.get("user") or {}
    is_demo = bool(user_obj.get("is_demo", False))
    user_email = "Demo Analyst (Read-only)" if is_demo else str(user_obj.get("email") or "Authenticated Session")

    # Row 1: Account & Security | Appearance & Scan Preferences
    c1, c2 = st.columns(2, gap="medium")

    with c1:
        with st.container(border=True):
            render_html("<div class='ds-section-title' style='margin-bottom:4px;'>Account &amp; Security</div>")
            render_html(
                f"<div style='font-size:12px; color:var(--muted); margin-bottom:12px;'>"
                f"Signed in as <strong style='color:var(--text);'>{html.escape(user_email)}</strong></div>"
            )

            new_name = st.text_input(
                "Display Name",
                value=analyst_id,
                max_chars=48,
                key="st_inp_display_name",
                help="Shown in the workspace topbar, sidebar, and new audit logs.",
            )

            timeout_opts = [15, 30, 60, 120]
            cur_timeout = int(st.session_state.get("pref_session_timeout_mins", 30))
            if cur_timeout not in timeout_opts:
                cur_timeout = 30
            chosen_timeout = st.selectbox(
                "Auto-Logout Inactivity Timeout",
                options=timeout_opts,
                index=timeout_opts.index(cur_timeout),
                format_func=lambda m: f"{m} minutes",
                key="st_sel_timeout",
            )

            if st.button("Save Account Settings", type="primary", **STRETCH_KW, key="st_save_acct"):
                clean_name = (new_name or "").strip() or analyst_id
                st.session_state["pref_display_name"] = clean_name
                st.session_state["analyst_id"] = clean_name
                st.session_state["pref_session_timeout_mins"] = int(chosen_timeout)
                st.toast("Account & security preferences saved.")
                st.rerun()

    with c2:
        with st.container(border=True):
            render_html("<div class='ds-section-title' style='margin-bottom:4px;'>Appearance &amp; Scan Defaults</div>")
            render_html(
                "<div style='font-size:12px; color:var(--muted); margin-bottom:12px;'>"
                "Customize workspace theme and default verification behavior.</div>"
            )

            cur_theme = st.session_state.get("ui_theme", "dark")
            theme_choice = st.radio(
                "Theme Mode",
                options=["dark", "light"],
                index=0 if cur_theme == "dark" else 1,
                format_func=lambda t: "Dark Mode" if t == "dark" else "Light Mode",
                horizontal=True,
                key="st_radio_theme",
            )
            if theme_choice != cur_theme:
                st.session_state["ui_theme"] = theme_choice
                st.rerun()

            cur_dtype = st.session_state.get("selected_doc_type", DOCUMENT_TYPES[0])
            if cur_dtype not in DOCUMENT_TYPES:
                cur_dtype = DOCUMENT_TYPES[0]
            chosen_dtype = st.selectbox(
                "Default Document Type",
                options=DOCUMENT_TYPES,
                index=DOCUMENT_TYPES.index(cur_dtype),
                key="st_sel_default_dtype",
            )
            if chosen_dtype != cur_dtype:
                st.session_state["selected_doc_type"] = chosen_dtype

            d_col1, d_col2 = st.columns(2)
            with d_col1:
                pref_ela = st.toggle(
                    "Open ELA Heatmap First",
                    value=bool(st.session_state.get("pref_default_ela", False)),
                    key="st_tog_ela",
                )
                st.session_state["pref_default_ela"] = bool(pref_ela)
            with d_col2:
                pref_deep = st.toggle(
                    "Default Deep OCR (PDFs)",
                    value=bool(st.session_state.get("pref_default_deep_ocr", False)),
                    key="st_tog_deep_ocr",
                )
                st.session_state["pref_default_deep_ocr"] = bool(pref_deep)

            pref_sync = st.toggle(
                "Auto-Sync Scans to Cloud",
                value=bool(st.session_state.get("pref_default_sync_fb", True)),
                disabled=(not fb_service.is_connected) or is_demo,
                key="st_tog_sync_fb",
            )
            st.session_state["pref_default_sync_fb"] = bool(pref_sync)

    # Row 2: Verification & Privacy | Data Export & Account Actions
    c3, c4 = st.columns(2, gap="medium")

    with c3:
        with st.container(border=True):
            render_html("<div class='ds-section-title' style='margin-bottom:4px;'>Verification &amp; Privacy Protections</div>")
            render_html(
                "<div style='font-size:12px; color:var(--muted); margin-bottom:10px;'>"
                "Active automated checks applied across every uploaded PDF and image.</div>"
            )
            protections = [
                ("Whole-Document Numeric Integrity Scan", "Active", "Checks every number across all pages for compression, alignment, and font edits."),
                ("PII Digit Masking & Redaction", "Enforced", "Masks Aadhaar, PAN, and bank account numbers in audit logs & summaries."),
                ("Duplicate & Replay Detection", "Active" if fb_service.is_connected else "Session Only", "Detects repeated SHA-256 hashes, perceptual dHashes, and UTR numbers."),
                ("Risk Scoring Bands", f"0–{RISK_LOW_MAX} / {RISK_LOW_MAX + 1}–{RISK_MEDIUM_MAX} / {RISK_MEDIUM_MAX + 1}–100", "Calibrated Low / Needs Review / Likely Suspicious thresholds."),
            ]
            for title, badge, desc in protections:
                render_html(
                    f"<div style='padding:9px 11px; border-radius:9px; background:var(--surface-2); border:1px solid var(--border); margin-bottom:7px;'>"
                    f"<div style='display:flex; justify-content:space-between; align-items:center; gap:8px;'>"
                    f"<span style='font-size:12.5px; font-weight:600; color:var(--text);'>{html.escape(title)}</span>"
                    f"<span class='ds-pill primary' style='font-size:10.5px;'>{html.escape(badge)}</span></div>"
                    f"<div style='font-size:11.5px; color:var(--muted); margin-top:3px;'>{html.escape(desc)}</div></div>"
                )

    with c4:
        with st.container(border=True):
            render_html("<div class='ds-section-title' style='margin-bottom:4px;'>Data, Export &amp; Account Actions</div>")
            render_html(
                f"<div style='font-size:12px; color:var(--muted); margin-bottom:12px;'>"
                f"Export your verification history ({len(records)} record(s)) or manage session storage.</div>"
            )

            ex1, ex2 = st.columns(2, gap="small")
            ex1.download_button(
                "Export History (CSV)",
                data=_records_to_csv_bytes(records),
                file_name="doclocker_scan_history.csv",
                mime="text/csv",
                disabled=len(records) == 0,
                **STRETCH_KW,
                key="st_dl_csv",
            )
            ex2.download_button(
                "Export History (JSON)",
                data=json.dumps(records, indent=2, default=str).encode("utf-8"),
                file_name="doclocker_scan_history.json",
                mime="application/json",
                disabled=len(records) == 0,
                **STRETCH_KW,
                key="st_dl_json",
            )

            st.markdown("<div style='height:8px;'></div>", unsafe_allow_html=True)
            ac1, ac2 = st.columns(2, gap="small")
            if ac1.button("Clear Session Scans", **STRETCH_KW, key="st_clr_sess"):
                st.session_state["session_results"] = []
                st.session_state["last_analysis"] = None
                st.toast("Cleared in-memory session scans.")
                st.rerun()
            if ac2.button("Refresh Cloud Sync", **STRETCH_KW, key="st_ref_fb"):
                from services.firestore import clear_firestore_cache

                clear_firestore_cache()
                st.toast("Cloud records refreshed.")
                st.rerun()

            st.markdown("<div style='height:8px;'></div>", unsafe_allow_html=True)
            b_rst, b_out = st.columns(2, gap="small")
            if b_rst.button("Reset Preferences", **STRETCH_KW, key="st_reset_prefs"):
                for _pk in (
                    "pref_display_name",
                    "pref_session_timeout_mins",
                    "pref_default_ela",
                    "pref_default_deep_ocr",
                    "pref_default_sync_fb",
                ):
                    st.session_state.pop(_pk, None)
                st.session_state["selected_doc_type"] = DOCUMENT_TYPES[0]
                st.toast("Preferences restored to defaults.")
                st.rerun()
            if b_out.button("Sign Out", type="primary", **STRETCH_KW, key="st_sign_out"):
                from services.auth import clear_user_session_state

                clear_user_session_state()
                st.rerun()

    # Optional collapsed diagnostics (keeps technical info accessible without cluttering Settings)
    with st.expander("System & Integration Diagnostics", expanded=False):
        d1, d2 = st.columns(2)
        with d1:
            st.markdown(f"- **Cloud Backend:** {'Connected' if fb_service.is_connected else 'Offline (Session Mode)'}")
            st.markdown(f"- **Project ID:** `{fb_service.status.project_id or 'Not configured'}`")
            st.markdown(f"- **Artifact Storage:** `{'Enabled' if fb_service.status.storage_enabled else 'Disabled'}`")
        with d2:
            st.markdown(f"- **App Version:** `v{APP_VERSION}`")
            st.markdown(f"- **Allowed Formats:** `{', '.join(sorted(ALLOWED_EXTENSIONS)).upper()}`")
            st.markdown(f"- **Upload Caps:** `{MAX_FILE_SIZE_MB} MB / {MAX_PDF_PAGES} pages max`")
        st.caption(fb_service.status.message)

    render_html(
        "<div style='font-size:12px; color:var(--canvas-muted); text-align:center; margin-top:22px; padding:8px 0; letter-spacing:0.04em;'>"
        "Powered by <span style='color:var(--eyebrow-fg); font-weight:700;'>Quantum Coders</span></div>"
    )
