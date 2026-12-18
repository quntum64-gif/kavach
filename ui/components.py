"""Reusable 3Dulpin-styled UI components using st.container(border=True) uniformly."""

from __future__ import annotations

import html as html_lib
from datetime import datetime, timezone
from typing import Any, Dict, List

import streamlit as st

from core.config import SHORT_DISCLAIMER
from ui.icons import doc_type_icon, lucide_svg, sparkline_svg
from ui.theme import STRETCH_KW, render_html


def esc(text: Any) -> str:
    return html_lib.escape(str(text or ""))


def format_relative_time(ts: Any) -> str:
    """Format an ISO timestamp or datetime into concise relative age (e.g. '5m ago')."""
    if not ts:
        return "Just now"
    try:
        dt = ts if isinstance(ts, datetime) else datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        secs = max(0, int((datetime.now(timezone.utc) - dt).total_seconds()))
        if secs < 60:
            return "Just now"
        if secs < 3600:
            return f"{secs // 60}m ago"
        if secs < 86400:
            return f"{secs // 3600}h ago"
        return f"{secs // 86400}d ago"
    except Exception:
        return str(ts)[:16]


def render_verdict_pill(score: int) -> str:
    """Return subtle tinted pill HTML (Teal-Green=Low Risk, Gold=Mid Risk, Red=High Risk)."""
    if score <= 30:
        return f'<span class="ds-pill success">{lucide_svg("check-circle-2", 12, "currentColor")} Low Risk</span>'
    if score <= 65:
        return f'<span class="ds-pill warning">{lucide_svg("alert-triangle", 12, "currentColor")} Mid Risk</span>'
    return f'<span class="ds-pill danger">{lucide_svg("shield-alert", 12, "currentColor")} High Risk</span>'


def render_topbar(
    section_name: str,
    fb_connected: bool,
    analyst_id: str,
    records: List[Dict[str, Any]],
    active_key: str,
    admin_configured: bool = False,
) -> None:
    """Render slim dark capability ticker + crisp white brand/navigation bar."""
    _ = admin_configured
    is_dark = st.session_state.get("ui_theme", "dark") == "dark"
    flagged = [r for r in records if int(r.get("risk_score", 0) or 0) > 65]
    review_cnt = sum(1 for r in records if 30 < int(r.get("risk_score", 0) or 0) <= 65)

    render_html(
        "<div class='ds-ticker-bar'>"
        "<span>Metadata Audit</span><span class='ds-ticker-dot'></span>"
        "<span>Visual ELA Tamper Detection</span><span class='ds-ticker-dot'></span>"
        "<span>OCR Field Extraction</span><span class='ds-ticker-dot'></span>"
        "<span>Deterministic Risk Scoring</span>"
        "</div>"
    )

    col_crumb, col_search, col_theme, col_bell, col_avatar = st.columns(
        [2.25, 2.85, 0.72, 0.9, 1.35], vertical_alignment="center"
    )
    with col_crumb:
        shield_svg = lucide_svg("shield-check", 17, "#E3B55B")
        render_html(
            "<div class='ds-header-brand'>"
            f"<div class='ds-header-tile'>{shield_svg}</div>"
            "<div style='min-width:0;'>"
            "<div style='font-family:var(--font-display); font-size:17px; font-weight:700; color:#10243E; line-height:1.1;'>DocLocker</div>"
            "<div style='font-size:9.5px; font-weight:700; letter-spacing:0.12em; text-transform:uppercase; color:#5B6B7C; margin-top:2px;'>"
            f"Defensive Forensics Console &rsaquo; <span class='ds-header-sec' style='color:#0F7B6C;'>{esc(section_name)}</span></div>"
            "</div></div>"
        )

    with col_search:
        q = st.text_input(
            "Global Search",
            value=st.session_state.get("global_search", ""),
            placeholder="Search documents, IDs, UTRs...  (Ctrl+K)",
            label_visibility="collapsed",
            key=f"tb_search_{active_key}",
        )
        if q != st.session_state.get("global_search", ""):
            st.session_state["global_search"] = q
            if q.strip() and st.session_state.get("nav_page") not in ("Verification History", "Overview"):
                st.session_state["nav_page"] = "Verification History"
                st.rerun()

    with col_theme:
        theme_lbl = "Light" if is_dark else "Navy"
        help_lbl = "Switch to Off-White Mode" if is_dark else "Switch to Navy Mode"

        def _toggle_theme_cb(next_val: str) -> None:
            st.session_state["ui_theme"] = next_val
            st.session_state["_sync_theme_ls"] = next_val

        try:
            st.button(
                theme_lbl,
                icon=":material/light_mode:" if is_dark else ":material/dark_mode:",
                key=f"tb_theme_{active_key}",
                help=help_lbl,
                **STRETCH_KW,
                on_click=_toggle_theme_cb,
                args=("light" if is_dark else "dark",),
            )
        except TypeError:
            st.button(
                theme_lbl,
                key=f"tb_theme_{active_key}",
                help=help_lbl,
                **STRETCH_KW,
                on_click=_toggle_theme_cb,
                args=("light" if is_dark else "dark",),
            )

    sync_theme = st.session_state.pop("_sync_theme_ls", None)
    if sync_theme in ("light", "dark"):
        import streamlit.components.v1 as components

        components.html(
            f"<script>try{{localStorage.setItem('docushield_theme','{sync_theme}');}}catch(_){{}}</script>",
            height=0,
        )

    with col_bell:
        bell_label = f"Alerts ({len(flagged)})" if flagged else "Alerts"
        try:
            bell_pop = st.popover(bell_label, icon=":material/notifications:", **STRETCH_KW)
        except TypeError:
            bell_pop = st.popover(bell_label, **STRETCH_KW)
        with bell_pop:
            st.markdown(f"**Risk Alerts ({len(flagged)} Suspicious, {review_cnt} Review)**")
            if not flagged:
                st.caption("No high-risk alerts recorded.")
            else:
                for idx, item in enumerate(flagged[:5]):
                    did = str(item.get("document_id") or "")
                    fname = str(item.get("filename") or "document")
                    sc = int(item.get("risk_score", 0) or 0)
                    c_txt, c_act = st.columns([2.2, 1.0], vertical_alignment="center")
                    c_txt.markdown(f"**{fname[:22]}**  \n`{did}` · `{sc}/100`")

                    def _inspect_alert_cb(doc_id_val: str) -> None:
                        st.session_state["selected_report_doc_id"] = doc_id_val
                        st.session_state["nav_page"] = "Reports"

                    c_act.button(
                        "Inspect",
                        key=f"tb_al_{active_key}_{idx}_{did}",
                        **STRETCH_KW,
                        on_click=_inspect_alert_cb,
                        args=(did,),
                    )

    with col_avatar:
        user_obj = st.session_state.get("user") or {}
        disp = user_obj.get("display_name") or analyst_id.strip() or "Analyst"
        short_name = str(disp).split()[0][:12]
        try:
            av_pop = st.popover(short_name, icon=":material/person:", **STRETCH_KW)
        except TypeError:
            av_pop = st.popover(short_name, **STRETCH_KW)
        with av_pop:
            st.markdown(f"**{disp}**")
            if user_obj.get("email"):
                st.caption(str(user_obj["email"]))
            if user_obj.get("is_demo"):
                st.caption("Mode: Demo User (Read-only)")
            else:
                st.caption("Firestore: Connected" if fb_connected else "Firestore: Local Session")
            st.divider()

            def _goto_settings_cb() -> None:
                st.session_state["nav_page"] = "Settings"

            st.button(
                "Workspace Settings",
                key=f"tb_set_{active_key}",
                **STRETCH_KW,
                on_click=_goto_settings_cb,
            )
            if st.button("Logout", key=f"tb_out_{active_key}", **STRETCH_KW):
                for _k in (
                    "user",
                    "last_activity_ts",
                    "_login_feedback",
                    "_last_login_nonce",
                    "_active_owner_uid",
                    "session_results",
                    "last_analysis",
                    "last_input_payload",
                    "selected_report_doc_id",
                    "_fb_records_session",
                    "_fb_records_session_owner",
                    "_fb_records_session_gen",
                    "_merged_records_cache",
                    "_warm_loaded",
                    "global_search",
                ):
                    st.session_state.pop(_k, None)
                st.rerun()

    st.markdown("<div style='height:10px;'></div>", unsafe_allow_html=True)


def render_kpi_card(
    label: str,
    value: str,
    delta: str,
    delta_tone: str,
    icon_name: str,
    icon_color: str,
    spark_values: List[int],
) -> None:
    """Render an equal-height 3Dulpin white KPI card inside st.container(border=True)."""
    with st.container(border=True):
        render_html(
            f"""
            <div style="display:flex; justify-content:space-between; align-items:flex-start; gap:8px;">
                <div>
                    <div class="ds-kpi-label">{esc(label)}</div>
                    <div class="ds-kpi-val">{esc(value)}</div>
                </div>
                <span style="width:36px; height:36px; border-radius:10px; background:var(--surface-2); border:1px solid var(--border); display:inline-flex; align-items:center; justify-content:center; flex-shrink:0;">
                    {lucide_svg(icon_name, 16, icon_color)}
                </span>
            </div>
            <div style="display:flex; justify-content:space-between; align-items:center; margin-top:14px; gap:8px;">
                <span class="ds-pill {delta_tone}">{esc(delta)}</span>
                {sparkline_svg(spark_values, icon_color)}
            </div>
            """
        )


def render_verdict_card(
    doc_id: str,
    doc_type: str,
    filename: str,
    score: int,
    summary: str,
    duplicate_hit: bool = False,
) -> None:
    """Render designed verdict card inside st.container(border=True) with risk ring + bar gauge."""
    clamped = max(0, min(100, int(score)))
    if clamped <= 30:
        verdict_label, tone, ring_col = "Low Risk · Authentic", "success", "#0F7B6C"
    elif clamped <= 65:
        verdict_label, tone, ring_col = "Mid Risk · Needs Review", "warning", "#D49724"
    else:
        verdict_label, tone, ring_col = "High Risk · Tampered / Edited", "danger", "#B42318"

    circumference = 251.2
    dash_offset = round(circumference * (1.0 - (clamped / 100.0)), 2)
    dup_chip = (
        f'<span class="ds-pill primary">{lucide_svg("database", 12, "currentColor")} Duplicate Hash Match</span>'
        if duplicate_hit
        else ""
    )
    t_icon = lucide_svg(doc_type_icon(doc_type), 14, "#9A6C14")

    with st.container(border=True):
        render_html(
            f"""
            <div style="display:flex; align-items:center; gap:20px; flex-wrap:wrap;">
                <div style="position:relative; width:94px; height:94px; flex-shrink:0;" aria-label="Risk score ring">
                    <svg width="94" height="94" viewBox="0 0 96 96">
                        <circle cx="48" cy="48" r="40" fill="none" stroke="var(--border)" stroke-width="7"/>
                        <circle cx="48" cy="48" r="40" fill="none" stroke="{ring_col}" stroke-width="7"
                            stroke-linecap="round" stroke-dasharray="{circumference}" stroke-dashoffset="{dash_offset}"
                            transform="rotate(-90 48 48)"/>
                    </svg>
                    <div style="position:absolute; inset:0; display:flex; flex-direction:column; align-items:center; justify-content:center;">
                        <span style="font-family:var(--font-display); font-size:22px; font-weight:700; color:var(--text); line-height:1;">{clamped}</span>
                        <span style="font-size:10px; font-weight:700; letter-spacing:0.08em; color:var(--muted); margin-top:2px;">RISK</span>
                    </div>
                </div>
                <div style="flex:1; min-width:220px;">
                    <div style="display:flex; align-items:center; gap:6px; font-size:12px; color:var(--muted); margin-bottom:6px; flex-wrap:wrap;">
                        {t_icon}<span>{esc(doc_type)}</span><span>&bull;</span><code>{esc(doc_id)}</code><span>&bull;</span><span>{esc(filename)}</span>
                    </div>
                    <div style="display:flex; align-items:center; gap:10px; flex-wrap:wrap;">
                        <span style="font-family:var(--font-display); font-size:23px; font-weight:700; color:var(--text);">{verdict_label}</span>
                        <span class="ds-pill {tone}">Score {clamped} / 100</span>
                        {dup_chip}
                    </div>
                    <p style="font-size:13.5px; color:var(--muted); margin:8px 0 0 0; line-height:1.5;">{esc(summary)}</p>
                    <div style="margin-top:12px;">
                        <div style="height:7px; border-radius:9999px; background:var(--surface-2); border:1px solid var(--border); overflow:hidden;">
                            <div style="height:100%; width:{max(3, clamped)}%; background:{ring_col}; border-radius:9999px;"></div>
                        </div>
                        <div style="display:flex; justify-content:space-between; font-size:10.5px; font-weight:600; color:var(--muted); margin-top:4px;">
                            <span>0 · Verified</span><span>31 · Review</span><span>66–100 · Flagged</span>
                        </div>
                    </div>
                </div>
            </div>
            <div style="margin-top:14px; padding:10px 14px; border-radius:12px; background:var(--surface-2); border:1px solid var(--border); font-size:12px; color:var(--muted);">
                {esc(SHORT_DISCLAIMER)}
            </div>
            """
        )


def render_extracted_details_grid(
    detected_fields: Dict[str, Any],
    missing_fields: List[str] | None = None,
) -> None:
    """Render clean two-column extracted key-value grid hiding NULLs and flagging low-yield scans."""
    clean_detected = {
        k: v
        for k, v in (detected_fields or {}).items()
        if v not in (None, "", [], 0)
        and k not in ("raw_text", "ocr_tokens", "line_items", "ocr_engine_used", "line_item_count")
    }

    if len(clean_detected) < 2:
        st.info(
            "Few structured fields could be reliably extracted. Try uploading a higher-resolution capture "
            "or confirming the document type before scanning."
        )

    if not clean_detected:
        render_empty_state(
            "search",
            "No structured fields detected",
            "Upload a sharper, uncropped scan or switch the selected document template.",
            bordered=False,
        )
    else:
        items_html = ""
        for k, v in clean_detected.items():
            label = k.replace("_", " ").title() if "_" in k else k
            items_html += (
                "<div style='padding:11px 14px; border-radius:14px; background:var(--surface-2); border:1px solid var(--border);'>"
                f"<div style='font-size:10.5px; text-transform:uppercase; letter-spacing:0.08em; color:var(--gold-ink); font-weight:700;'>{esc(label)}</div>"
                f"<div style='font-size:14px; color:var(--text); font-weight:600; margin-top:3px; word-break:break-word;'>{esc(v)}</div>"
                "</div>"
            )
        render_html(
            f"<div style='display:grid; grid-template-columns:repeat(2, minmax(0, 1fr)); gap:10px;'>{items_html}</div>"
        )

    missing = [m for m in (missing_fields or []) if m]
    if missing:
        chips = " ".join(
            f"<span class='ds-pill' style='font-size:11px; opacity:0.88;'>{esc(m)}: Not detected</span>"
            for m in missing[:6]
        )
        render_html(f"<div style='display:flex; flex-wrap:wrap; gap:6px; margin-top:12px;'>{chips}</div>")


def render_empty_state(icon_name: str, title: str, subtitle: str, bordered: bool = True) -> None:
    """Render restrained empty-state placeholder cleanly (optional outer border)."""
    inner = (
        f'<div style="text-align:center; padding:24px 12px;">'
        f'<div style="width:44px; height:44px; border-radius:12px; margin:0 auto 12px auto; background:#0B2545; color:#E3B55B; display:flex; align-items:center; justify-content:center;">'
        f'{lucide_svg(icon_name, 19, "currentColor")}'
        f'</div>'
        f'<div style="font-family:var(--font-display); font-size:17px; font-weight:700; color:var(--text);">{esc(title)}</div>'
        f'<p style="font-size:13px; color:var(--muted); max-width:440px; margin:6px auto 0 auto;">{esc(subtitle)}</p>'
        f'</div>'
    )
    if bordered:
        with st.container(border=True):
            render_html(inner)
    else:
        render_html(inner)


def render_skeleton_loader() -> None:
    """Render subtle shimmering skeleton cards inside st.container(border=True)."""
    with st.container(border=True):
        render_html(
            """
            <div class="ds-skeleton" style="width:32%; margin-bottom:12px;"></div>
            <div class="ds-skeleton" style="width:88%; margin-bottom:8px;"></div>
            <div class="ds-skeleton" style="width:62%;"></div>
            """
        )
