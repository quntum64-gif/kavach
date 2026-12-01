"""Full-viewport split-screen 3D animated Login page with Firebase Auth & rate limiting."""

from __future__ import annotations

import streamlit as st

from core.config import APP_VERSION, SHORT_DISCLAIMER
from services.auth import (
    create_account_email_password,
    get_auth_provider_mode,
    is_demo_mode_enabled,
    read_config_secret,
    send_password_reset,
    sign_in_demo_user,
    sign_in_email_password,
    validate_email_format,
)
from ui.icons import lucide_svg
from ui.login_3d import render_login_3d_scene
from ui.theme import render_html


def _inject_login_chrome_css() -> None:
    """Hide sidebar & header chrome exclusively on the unauthenticated login view."""
    render_html(
        """
        <style>
        section[data-testid="stSidebar"],
        header[data-testid="stHeader"],
        [data-testid="collapsedControl"] {
            display: none !important;
        }
        .main .block-container,
        div[data-testid="stMainBlockContainer"] {
            max-width: 100% !important;
            padding: 0 24px 0 0 !important;
        }
        [data-testid="stVerticalBlockBorderWrapper"]:has(.ds-login-marker) {
            max-width: 420px;
            margin: 24px auto !important;
            background: #111827 !important;
            border: 1px solid rgba(255, 255, 255, 0.08) !important;
            border-radius: 16px !important;
            padding: 26px !important;
            box-shadow: 0 20px 50px rgba(0, 0, 0, 0.55) !important;
            animation: dsFadeUp 240ms ease-out both;
        }
        div[class*="st-key-lg_"] input[type="text"],
        div[class*="st-key-lg_"] input[type="password"] {
            height: 44px !important;
            border-radius: 10px !important;
            border: 1px solid rgba(255, 255, 255, 0.10) !important;
            background: #0B0F19 !important;
            color: #F1F5F9 !important;
        }
        div[class*="st-key-lg_"] input:focus {
            border-color: #6366F1 !important;
            box-shadow: 0 0 0 2px rgba(99, 102, 241, 0.25) !important;
        }
        @media (max-width: 768px) {
            .main .block-container,
            div[data-testid="stMainBlockContainer"] {
                padding: 12px !important;
            }
            [data-testid="stVerticalBlockBorderWrapper"]:has(.ds-login-marker) {
                margin: 12px auto !important;
                padding: 20px !important;
            }
        }
        </style>
        """
    )


def render_login() -> None:
    """Render 60% Three.js 3D scene (left) + 40% clean auth card (right). Form renders immediately."""
    _inject_login_chrome_css()

    col_scene, col_auth = st.columns([3, 2], gap="large", vertical_alignment="center")

    with col_auth:
        with st.container(border=True):
            shield = lucide_svg("shield-check", size=20, color="#FFFFFF")
            render_html(
                f"""
                <div class="ds-login-marker" style="display:flex; align-items:center; gap:10px; margin-bottom:18px;">
                    <div style="width:34px; height:34px; border-radius:9px; background:#6366F1; display:flex; align-items:center; justify-content:center;">{shield}</div>
                    <div>
                        <div style="font-size:15px; font-weight:700; color:#F1F5F9;">DocuShield AI</div>
                        <div style="font-size:11px; color:#8A94A6;">Enterprise Forensics v{APP_VERSION}</div>
                    </div>
                </div>
                """
            )

            auth_mode = st.session_state.get("auth_ui_mode", "signin")
            tab_l, tab_r = st.columns(2, gap="small")
            if tab_l.button(
                "Sign in",
                key="lg_tab_in",
                type="primary" if auth_mode == "signin" else "secondary",
                use_container_width=True,
            ):
                st.session_state["auth_ui_mode"] = "signin"
                st.rerun()
            if tab_r.button(
                "Create account",
                key="lg_tab_up",
                type="primary" if auth_mode == "signup" else "secondary",
                use_container_width=True,
            ):
                st.session_state["auth_ui_mode"] = "signup"
                st.rerun()

            st.markdown("<div style='height:8px;'></div>", unsafe_allow_html=True)

            if auth_mode == "reset":
                render_html(
                    "<div style='font-size:20px; font-weight:600; color:#F1F5F9;'>Reset password</div>"
                    "<div style='font-size:13px; color:#8A94A6; margin:4px 0 14px 0;'>Enter your email to receive a password reset link.</div>"
                )
                with st.form("lg_reset_form"):
                    r_email = st.text_input("Email address", placeholder="you@company.com", key="lg_reset_email")
                    send_btn = st.form_submit_button("Send reset link", type="primary", use_container_width=True)
                    if send_btn:
                        if not validate_email_format(r_email):
                            st.warning("Please enter a valid email address.")
                        else:
                            with st.spinner("Sending reset link..."):
                                ok, msg = send_password_reset(r_email)
                            if ok:
                                st.success(msg)
                            else:
                                st.error(msg)
                if st.button("Back to sign in", key="lg_back_signin", use_container_width=True):
                    st.session_state["auth_ui_mode"] = "signin"
                    st.rerun()

            elif auth_mode == "signup":
                render_html(
                    "<div style='font-size:20px; font-weight:600; color:#F1F5F9;'>Create account</div>"
                    "<div style='font-size:13px; color:#8A94A6; margin:4px 0 14px 0;'>Provision your DocuShield AI analyst workspace.</div>"
                )
                with st.form("lg_signup_form"):
                    s_name = st.text_input("Full name", placeholder="Arpit Patil", key="lg_su_name")
                    s_email = st.text_input("Work email", placeholder="you@company.com", key="lg_su_email")
                    s_pass = st.text_input("Password", type="password", placeholder="At least 6 characters", key="lg_su_pass")
                    su_btn = st.form_submit_button("Create account", type="primary", use_container_width=True)
                    if su_btn:
                        if not validate_email_format(s_email):
                            st.error("Please enter a valid email address.")
                        elif len(s_pass) < 6:
                            st.error("Password must be at least 6 characters long.")
                        else:
                            with st.spinner("Creating account..."):
                                res = create_account_email_password(s_email, s_pass, s_name)
                            if res.success and res.user:
                                st.session_state["user"] = res.user
                                st.session_state["analyst_id"] = res.user["display_name"]
                                st.toast("Welcome to DocuShield AI.", icon="✅")
                                st.rerun()
                            else:
                                st.error(res.message)

            else:
                render_html(
                    "<div style='font-size:20px; font-weight:600; color:#F1F5F9;'>Welcome back</div>"
                    "<div style='font-size:13px; color:#8A94A6; margin:4px 0 14px 0;'>Sign in to your forensic document intelligence workspace.</div>"
                )
                with st.form("lg_signin_form"):
                    remembered = st.session_state.get("remembered_email", "")
                    in_email = st.text_input("Email", value=remembered, placeholder="you@company.com", key="lg_si_email")
                    in_pass = st.text_input("Password", type="password", placeholder="Enter your password", key="lg_si_pass")
                    remember = st.checkbox("Remember me", value=bool(remembered), key="lg_remember")
                    si_submit = st.form_submit_button("Sign in", type="primary", use_container_width=True)

                    if si_submit:
                        mode = get_auth_provider_mode()
                        if not in_email.strip() or not in_pass:
                            st.error("Please enter both your email/username and password.")
                        elif mode == "firebase" and not validate_email_format(in_email):
                            st.error("Please enter a valid email address.")
                        else:
                            with st.spinner("Signing in..."):
                                res = sign_in_email_password(in_email, in_pass)
                            if res.success and res.user:
                                if remember:
                                    st.session_state["remembered_email"] = in_email.strip()
                                else:
                                    st.session_state.pop("remembered_email", None)
                                st.session_state["user"] = res.user
                                st.session_state["analyst_id"] = res.user["display_name"]
                                st.toast(f"Signed in as {res.user['display_name']}", icon="✅")
                                st.rerun()
                            else:
                                st.error(res.message or "Incorrect email or password.")

                if st.button("Forgot password?", key="lg_forgot_btn"):
                    st.session_state["auth_ui_mode"] = "reset"
                    st.rerun()

                render_html(
                    "<div style='display:flex; align-items:center; gap:10px; margin:10px 0;'>"
                    "<div style='flex:1; height:1px; background:rgba(255,255,255,0.08);'></div>"
                    "<span style='font-size:11px; color:#8A94A6; text-transform:uppercase;'>or</span>"
                    "<div style='flex:1; height:1px; background:rgba(255,255,255,0.08);'></div>"
                    "</div>"
                )

                google_cid = read_config_secret("GOOGLE_OAUTH_CLIENT_ID", "")
                if st.button("Continue with Google", key="lg_google_btn", use_container_width=True):
                    if google_cid:
                        st.info("Redirect Google Sign-In flow to Firebase OAuth callback configured for this client.")
                    else:
                        st.info("Google Sign-In requires `GOOGLE_OAUTH_CLIENT_ID` & Firebase OAuth configuration in `st.secrets`.")

                if is_demo_mode_enabled():
                    if st.button("Continue as demo user (read-only)", key="lg_demo_btn", use_container_width=True):
                        demo_u = sign_in_demo_user()
                        if demo_u:
                            st.session_state["user"] = demo_u
                            st.session_state["analyst_id"] = demo_u["display_name"]
                            st.toast("Entered read-only demo workspace.", icon="🛡️")
                            st.rerun()

            if get_auth_provider_mode() == "unconfigured":
                st.warning(
                    "Configure `FIREBASE_WEB_API_KEY` (or `AUTH_USERS_JSON` / `ADMIN_PASSWORD`) in `.streamlit/secrets.toml` "
                    "or environment variables to enable sign-in."
                )

            render_html(
                f"""
                <div style="margin-top:14px; padding-top:12px; border-top:1px solid rgba(255,255,255,0.07); font-size:11px; color:#8A94A6; line-height:1.45;">
                    {SHORT_DISCLAIMER}
                    <div style="margin-top:6px;">Powered by <strong style="color:#F1F5F9;">ARPIT AND AMUL</strong></div>
                </div>
                """
            )

    with col_scene:
        render_login_3d_scene()
