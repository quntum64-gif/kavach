"""Split-screen enterprise authentication gate (preserves ADMIN_USERNAME / ADMIN_PASSWORD)."""

from __future__ import annotations

import hmac
import streamlit as st

from core.config import APP_VERSION, SHORT_DISCLAIMER
from ui.icons import lucide_svg
from ui.theme import render_html


def render_login(admin_user: str, admin_pass: str) -> None:
    """Render minimalist SaaS split-screen login."""
    left, right = st.columns([1.15, 1.0], gap="large")

    with left:
        shield = lucide_svg("shield-check", size=20, color="#6366F1")
        check = lucide_svg("check-circle-2", size=15, color="#10B981")
        render_html(
            f"""
            <div class="ds-card" style="min-height:400px; display:flex; flex-direction:column; justify-content:space-between;">
                <div>
                    <div class="ds-pill primary" style="margin-bottom:18px;">
                        {shield} DocuShield AI &middot; v{APP_VERSION}
                    </div>
                    <h1 class="ds-page-title" style="font-size:28px; line-height:1.22;">
                        Enterprise Document Forensics &amp; Integrity Verification
                    </h1>
                    <p class="ds-subtitle" style="margin-top:10px; line-height:1.6;">
                        Defensive pixel ELA, structural metadata inspection, deterministic arithmetic checks, and PII-masked Cloud Firestore audit logging.
                    </p>
                </div>
                <div style="display:flex; flex-direction:column; gap:10px; margin-top:24px;">
                    <div style="display:flex; align-items:center; gap:10px; font-size:13px; color:var(--text);">{check} <span>Auto-classifies Invoices, Bank Statements, Salary Slips, UPI, Marksheets &amp; IDs</span></div>
                    <div style="display:flex; align-items:center; gap:10px; font-size:13px; color:var(--text);">{check} <span>SHA-256 &amp; perceptual hash duplicate replay detection</span></div>
                    <div style="display:flex; align-items:center; gap:10px; font-size:13px; color:var(--text);">{check} <span>Strict PII masking prior to database storage</span></div>
                </div>
                <div style="margin-top:24px; padding-top:14px; border-top:1px solid var(--border); font-size:12px; color:var(--muted);">
                    {SHORT_DISCLAIMER}
                    <div style="margin-top:10px; font-size:11px; letter-spacing:0.03em;">Powered by <span style="color:var(--text); font-weight:600;">ARPIT AND AMUL</span></div>
                </div>
            </div>
            """
        )

    with right:
        with st.container(border=True):
            render_html(
                "<div style='font-size:20px; font-weight:600; color:var(--text);'>Analyst Sign In</div>"
                "<div style='font-size:13px; color:var(--muted); margin:4px 0 16px 0;'>Authenticate to access forensic pipelines and Cloud Firestore history.</div>"
            )
            with st.form("ds_login_form", clear_on_submit=False):
                in_user = st.text_input("Username", placeholder="Enter username")
                in_pass = st.text_input("Password", type="password", placeholder="Enter password")
                submit = st.form_submit_button("Sign In", type="primary", use_container_width=True)
                if submit:
                    if not in_user.strip() or not in_pass:
                        st.warning("Please enter both username and password.")
                    elif hmac.compare_digest(in_user.strip(), admin_user) and hmac.compare_digest(in_pass, admin_pass):
                        st.session_state["authenticated"] = True
                        st.session_state["analyst_id"] = in_user.strip()
                        st.toast("Authenticated successfully.", icon="✅")
                        st.rerun()
                    else:
                        st.error("Invalid credentials. Check ADMIN_USERNAME / ADMIN_PASSWORD.")
