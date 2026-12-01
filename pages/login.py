"""Split-screen enterprise sign-in gate (preserves ADMIN_USERNAME / ADMIN_PASSWORD gate)."""

from __future__ import annotations

import hmac
import streamlit as st

from core.config import APP_VERSION, SHORT_DISCLAIMER
from ui.icons import lucide_svg
from ui.theme import render_html


def render_login(admin_user: str, admin_pass: str) -> None:
    """Render clean split-screen enterprise sign-in card."""
    left, right = st.columns([1.15, 1.0], gap="large")

    with left:
        shield = lucide_svg("shield", size=28, color="#3B82F6")
        check = lucide_svg("check_circle", size=16, color="#14B8A6")
        render_html(
            f"""
            <div class="ds-hero-banner ds-fade-up" style="padding:2rem 2.1rem; min-height:420px; display:flex; flex-direction:column; justify-content:space-between;">
                <div>
                    <div style="display:inline-flex; align-items:center; gap:8px; padding:5px 12px; border-radius:999px; background:rgba(59,130,246,0.12); border:1px solid rgba(59,130,246,0.28); color:#3B82F6; font-size:0.74rem; font-weight:700;">
                        {shield} DocuShield AI · Enterprise Forensics v{APP_VERSION}
                    </div>
                    <h1 style="margin:18px 0 10px 0; font-size:2rem; line-height:1.18; font-weight:800; letter-spacing:-0.03em; color:var(--ds-text);">
                        Defensive Document Authenticity &amp; Tampering Defense
                    </h1>
                    <p style="margin:0 0 22px 0; font-size:0.94rem; line-height:1.6; color:var(--ds-muted);">
                        Multi-layer pixel ELA, copy-move detection, deterministic arithmetic verification, and encrypted Cloud Firestore audit sync.
                    </p>
                </div>
                <div style="display:flex; flex-direction:column; gap:10px;">
                    <div style="display:flex; align-items:center; gap:10px; font-size:0.86rem; color:var(--ds-text);">{check} <span>UPI Screenshots, Marksheets, Aadhaar/PAN/DL, Invoices &amp; Bank Statements</span></div>
                    <div style="display:flex; align-items:center; gap:10px; font-size:0.86rem; color:var(--ds-text);">{check} <span>Zero-trust SHA-256 &amp; perceptual hash replay detection</span></div>
                    <div style="display:flex; align-items:center; gap:10px; font-size:0.86rem; color:var(--ds-text);">{check} <span>Strict PII masking prior to database persistence</span></div>
                </div>
                <div style="margin-top:24px; padding-top:14px; border-top:1px solid var(--ds-border); font-size:0.75rem; color:var(--ds-muted);">
                    {SHORT_DISCLAIMER}
                </div>
            </div>
            """
        )

    with right:
        render_html(
            """
            <div class="ds-card ds-fade-up" style="padding:1.6rem 1.8rem; margin-bottom:0.8rem;">
                <div style="font-size:1.25rem; font-weight:700; color:var(--ds-text);">Analyst Sign In</div>
                <div style="font-size:0.84rem; color:var(--ds-muted); margin-top:4px;">Authenticate to access verification pipelines &amp; Firestore records.</div>
            </div>
            """
        )
        with st.form("ds_login_form", clear_on_submit=False):
            in_user = st.text_input("Username", placeholder="Enter analyst username")
            in_pass = st.text_input("Password", type="password", placeholder="Enter password")
            submit = st.form_submit_button("Sign In", type="primary", use_container_width=True)
            if submit:
                if not in_user.strip() or not in_pass:
                    st.warning("Please enter both username and password.")
                elif hmac.compare_digest(in_user.strip(), admin_user) and hmac.compare_digest(in_pass, admin_pass):
                    st.session_state["authenticated"] = True
                    st.session_state["auth_ok"] = True
                    st.session_state["analyst_id"] = in_user.strip()
                    st.toast("Authenticated successfully.", icon="✅")
                    st.rerun()
                else:
                    st.error("Invalid credentials. Check ADMIN_USERNAME / ADMIN_PASSWORD.")
