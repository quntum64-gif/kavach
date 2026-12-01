"""Reusable UI components for DocuShield AI."""

from __future__ import annotations

import html as html_lib
from typing import Any, List

import streamlit as st

from core.config import SHORT_DISCLAIMER
from ui.icons import lucide_svg, sparkline_svg
from ui.theme import render_html


def esc(text: Any) -> str:
    return html_lib.escape(str(text or ""))


def render_topbar(
    page_title: str,
    breadcrumb: str,
    fb_connected: bool,
    analyst_id: str,
    flagged_count: int,
    active_key: str,
) -> None:
    """Render compact enterprise top bar with status chip, notifications, theme toggle, and profile."""
    is_dark = st.session_state.get("ui_theme", "dark") == "dark"
    status_chip = (
        f'<span class="ds-badge success">{lucide_svg("database", 12, "#22C55E")} Synced</span>'
        if fb_connected
        else f'<span class="ds-badge warning">{lucide_svg("database", 12, "#F59E0B")} Local Mode</span>'
    )
    alert_chip = (
        f'<span class="ds-badge danger">{lucide_svg("bell", 12, "#EF4444")} {flagged_count}</span>'
        if flagged_count > 0
        else f'<span class="ds-badge">{lucide_svg("bell", 12)} 0</span>'
    )
    render_html(
        f"""
        <div class="ds-topbar" role="banner">
            <div>
                <div style="font-size:12px; color:var(--text-muted); font-weight:500;">DocuShield AI / {esc(breadcrumb)}</div>
                <h1 style="margin:2px 0 0 0; font-size:20px; font-weight:700; color:var(--text-heading); letter-spacing:-0.01em;">{esc(page_title)}</h1>
            </div>
            <div style="display:flex; align-items:center; gap:8px; flex-wrap:wrap;">
                {status_chip}
                {alert_chip}
                <span class="ds-badge">{lucide_svg("user", 12)} {esc(analyst_id.strip() or "Auditor")}</span>
            </div>
        </div>
        """
    )

    c1, c2, c3 = st.columns([6.6, 2.0, 1.4], vertical_alignment="center")
    with c1:
        q = st.text_input(
            "Global Search",
            value=st.session_state.get("global_search", ""),
            placeholder="Search scans by ID, entity, UTR, or filename...",
            label_visibility="collapsed",
            key=f"top_search_{active_key}",
        )
        if q != st.session_state.get("global_search", ""):
            st.session_state["global_search"] = q
    with c2:
        if st.button("Search History", key=f"top_btn_hist_{active_key}", use_container_width=True):
            st.session_state["nav_page"] = "Verification History"
            st.rerun()
    with c3:
        lbl = "Light Theme" if is_dark else "Dark Theme"
        if st.button(lbl, key=f"top_btn_theme_{active_key}", use_container_width=True):
            st.session_state["ui_theme"] = "light" if is_dark else "dark"
            st.rerun()


def render_kpi_card(
    label: str,
    value: str,
    delta: str,
    delta_tone: str,
    icon_name: str,
    icon_color: str,
    spark_values: List[int],
) -> None:
    """Render an equal-height KPI card with delta badge and sparkline."""
    render_html(
        f"""
        <div class="ds-kpi">
            <div style="display:flex; justify-content:space-between; align-items:flex-start; gap:8px;">
                <div>
                    <div class="ds-kpi-label">{esc(label)}</div>
                    <div class="ds-kpi-val">{esc(value)}</div>
                </div>
                <span style="width:32px; height:32px; border-radius:8px; background:var(--bg-surface-2); border:1px solid var(--border-subtle); display:inline-flex; align-items:center; justify-content:center;">
                    {lucide_svg(icon_name, 16, icon_color)}
                </span>
            </div>
            <div style="display:flex; justify-content:space-between; align-items:center; margin-top:12px;">
                <span class="ds-badge {delta_tone}">{esc(delta)}</span>
                {sparkline_svg(spark_values, icon_color)}
            </div>
        </div>
        """
    )


def render_status_badge(score: int) -> str:
    """Return calibrated status badge HTML for 0-30 / 31-65 / 66-100 thresholds."""
    if score <= 30:
        return f'<span class="ds-badge success">{lucide_svg("check-circle-2", 12, "#22C55E")} Authentic</span>'
    if score <= 65:
        return f'<span class="ds-badge warning">{lucide_svg("alert-triangle", 12, "#F59E0B")} Needs Review</span>'
    return f'<span class="ds-badge danger">{lucide_svg("shield-alert", 12, "#EF4444")} Suspicious</span>'


def render_verdict_card(doc_id: str, doc_type: str, filename: str, score: int, summary: str, duplicate_hit: bool = False) -> None:
    """Render verdict card with calibrated confidence ring and likely-language guidance."""
    confidence = max(0, min(100, 100 - score))
    if score <= 30:
        verdict_label = "Likely Authentic"
        tone_cls, col = "success", "#22C55E"
    elif score <= 65:
        verdict_label = "Needs Review"
        tone_cls, col = "warning", "#F59E0B"
    else:
        verdict_label = "Likely Suspicious"
        tone_cls, col = "danger", "#EF4444"

    circumference = 251.2
    dash_offset = round(circumference * (1.0 - (confidence / 100.0)), 2)
    dup_chip = f'<span class="ds-badge blue">{lucide_svg("database", 12, "#3B82F6")} SHA-256 Cache / Duplicate Match</span>' if duplicate_hit else ""

    render_html(
        f"""
        <div class="ds-card" style="border-top:3px solid {col}; margin-bottom:16px;">
            <div style="display:flex; align-items:center; gap:20px; flex-wrap:wrap;">
                <div style="position:relative; width:96px; height:96px; flex-shrink:0;" aria-label="Confidence ring">
                    <svg width="96" height="96" viewBox="0 0 96 96">
                        <circle cx="48" cy="48" r="40" fill="none" stroke="var(--border-subtle)" stroke-width="8"/>
                        <circle cx="48" cy="48" r="40" fill="none" stroke="{col}" stroke-width="8"
                            stroke-linecap="round" stroke-dasharray="{circumference}" stroke-dashoffset="{dash_offset}"
                            transform="rotate(-90 48 48)" style="animation: dsRingDraw 500ms ease-out;"/>
                    </svg>
                    <div style="position:absolute; inset:0; display:flex; flex-direction:column; align-items:center; justify-content:center;">
                        <span style="font-size:20px; font-weight:700; color:var(--text-heading); line-height:1;">{confidence}%</span>
                        <span style="font-size:10px; font-weight:600; color:var(--text-muted);">TRUST</span>
                    </div>
                </div>
                <div style="flex:1; min-width:240px;">
                    <div style="font-size:12px; color:var(--text-muted); font-weight:500; margin-bottom:4px;">
                        {esc(doc_id)} &bull; {esc(doc_type)} &bull; {esc(filename)}
                    </div>
                    <div style="display:flex; align-items:center; gap:10px; flex-wrap:wrap;">
                        <span style="font-size:24px; font-weight:700; color:var(--text-heading);">{verdict_label}</span>
                        <span class="ds-badge {tone_cls}">Risk Score: {score} / 100</span>
                        {dup_chip}
                    </div>
                    <p style="font-size:14px; color:var(--text-muted); margin:8px 0 0 0; line-height:1.5;">{esc(summary)}</p>
                </div>
            </div>
            <div style="margin-top:14px; padding:10px 14px; border-radius:8px; background:var(--bg-surface-2); border-left:3px solid var(--accent); font-size:12px; color:var(--text-muted);">
                <strong style="color:var(--text-primary);">Calibration Note:</strong> {esc(SHORT_DISCLAIMER)}
            </div>
        </div>
        """
    )


def render_empty_state(icon_name: str, title: str, subtitle: str) -> None:
    """Render clean empty-state card."""
    render_html(
        f"""
        <div class="ds-card" style="text-align:center; padding:32px 20px; margin-top:8px;">
            <div style="width:44px; height:44px; border-radius:12px; margin:0 auto 10px auto; background:var(--bg-surface-2); border:1px solid var(--border-subtle); display:flex; align-items:center; justify-content:center;">
                {lucide_svg(icon_name, 20, "#3B82F6")}
            </div>
            <div style="font-size:16px; font-weight:600; color:var(--text-heading);">{esc(title)}</div>
            <p style="font-size:14px; color:var(--text-muted); max-width:460px; margin:6px auto 0 auto;">{esc(subtitle)}</p>
        </div>
        """
    )


def render_skeleton_loader() -> None:
    """Render shimmering skeleton cards during cold starts or data fetches."""
    render_html(
        """
        <div class="ds-card" style="margin-bottom:16px;">
            <div class="ds-skeleton" style="width:35%; margin-bottom:12px;"></div>
            <div class="ds-skeleton" style="width:85%; margin-bottom:8px;"></div>
            <div class="ds-skeleton" style="width:65%;"></div>
        </div>
        """
    )
