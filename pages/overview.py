"""Enterprise Overview page: Row1 title+CTA, Row2 5 KPIs, Row3 Area(2/3)+Donut(1/3), Row4 Table(2/3)+Indicators(1/3)."""

from __future__ import annotations

import html
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List

import streamlit as st

from ui.components import (
    render_empty_state,
    render_kpi_card,
    render_topbar,
    render_verdict_pill,
)
from ui.icons import doc_type_icon, lucide_svg
from ui.theme import render_html

_st_fragment = getattr(st, "fragment", lambda fn: fn)


def _parse_iso(ts: Any) -> datetime:
    if isinstance(ts, datetime):
        return ts if ts.tzinfo else ts.replace(tzinfo=timezone.utc)
    if not ts:
        return datetime.now(timezone.utc)
    try:
        dt = datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except Exception:
        return datetime.now(timezone.utc)


def _plotly_layout_base(is_dark: bool) -> Dict[str, Any]:
    muted = "#8A94A6" if is_dark else "#64748B"
    grid = "rgba(255,255,255,0.06)" if is_dark else "rgba(15,23,42,0.06)"
    tip_bg = "#151C2C" if is_dark else "#FFFFFF"
    tip_fg = "#F1F5F9" if is_dark else "#0F172A"
    return {
        "paper_bgcolor": "rgba(0,0,0,0)",
        "plot_bgcolor": "rgba(0,0,0,0)",
        "font": {"family": "Inter, sans-serif", "color": muted, "size": 12},
        "hovermode": "x unified",
        "hoverlabel": {"bgcolor": tip_bg, "font": {"color": tip_fg, "size": 12}, "bordercolor": grid},
        "xaxis": {"gridcolor": "rgba(0,0,0,0)", "zeroline": False, "showline": False},
        "yaxis": {"gridcolor": grid, "zeroline": False, "showline": False},
    }


@_st_fragment
def _render_activity_and_donut(records: List[Dict[str, Any]], is_dark: bool) -> None:
    import plotly.graph_objects as go

    col_area, col_donut = st.columns([2, 1], gap="medium")
    base_layout = _plotly_layout_base(is_dark)

    with col_area:
        with st.container(border=True):
            h_left, h_right = st.columns([1.4, 1.0], vertical_alignment="center")
            with h_left:
                render_html(
                    "<div class='ds-section-title'>Scan Activity</div>"
                    "<div style='font-size:12px; color:var(--muted);'>Daily verification volume &amp; flagged anomalies</div>"
                )
            with h_right:
                seg_fn = getattr(st, "segmented_control", None)
                if callable(seg_fn):
                    window_choice = seg_fn(
                        "Range",
                        options=["7D", "30D", "90D"],
                        default="7D",
                        key="ov_seg_range",
                        label_visibility="collapsed",
                    ) or "7D"
                else:
                    window_choice = st.radio(
                        "Range",
                        ["7D", "30D", "90D"],
                        horizontal=True,
                        key="ov_radio_range",
                        label_visibility="collapsed",
                    )

            days = {"7D": 7, "30D": 30, "90D": 90}.get(window_choice, 7)
            now = datetime.now(timezone.utc).date()
            day_buckets = [(now - timedelta(days=i)) for i in range(days - 1, -1, -1)]
            total_by_day = {d: 0 for d in day_buckets}
            susp_by_day = {d: 0 for d in day_buckets}
            for rec in records:
                d = _parse_iso(rec.get("upload_timestamp")).date()
                if d in total_by_day:
                    total_by_day[d] += 1
                    if int(rec.get("risk_score", 0) or 0) > 65:
                        susp_by_day[d] += 1

            x_labels = [d.strftime("%b %d") for d in day_buckets]
            y_total = [total_by_day[d] for d in day_buckets]
            y_susp = [susp_by_day[d] for d in day_buckets]

            fig_area = go.Figure()
            fig_area.add_trace(
                go.Scatter(
                    x=x_labels,
                    y=y_total,
                    name="Total Scans",
                    mode="lines+markers",
                    line={"color": "#6366F1", "width": 2.2},
                    fill="tozeroy",
                    fillcolor="rgba(99,102,241,0.12)",
                    marker={"size": 4},
                )
            )
            fig_area.add_trace(
                go.Scatter(
                    x=x_labels,
                    y=y_susp,
                    name="Suspicious (>65)",
                    mode="lines",
                    line={"color": "#F43F5E", "width": 1.8, "dash": "dot"},
                )
            )
            fig_area.update_layout(
                **base_layout,
                height=248,
                margin={"l": 8, "r": 8, "t": 12, "b": 4},
                legend={"orientation": "h", "y": 1.12, "x": 0},
            )
            st.plotly_chart(fig_area, use_container_width=True, config={"displayModeBar": False})

    with col_donut:
        with st.container(border=True):
            render_html(
                "<div class='ds-section-title'>Verification Status</div>"
                "<div style='font-size:12px; color:var(--muted); margin-bottom:6px;'>Calibrated verdict breakdown</div>"
            )
            if not records:
                render_empty_state("activity", "No scans recorded yet", "Run a scan to inspect status distribution.")
            else:
                auth_c = sum(1 for r in records if int(r.get("risk_score", 0) or 0) <= 30)
                rev_c = sum(1 for r in records if 30 < int(r.get("risk_score", 0) or 0) <= 65)
                susp_c = sum(1 for r in records if int(r.get("risk_score", 0) or 0) > 65)
                tot = max(1, len(records))

                c_chart, c_leg = st.columns([1.05, 1.0], vertical_alignment="center")
                with c_chart:
                    fig_donut = go.Figure(
                        data=[
                            go.Pie(
                                labels=["Authentic", "Needs Review", "Suspicious"],
                                values=[auth_c, rev_c, susp_c],
                                hole=0.72,
                                sort=False,
                                marker={
                                    "colors": ["#10B981", "#F59E0B", "#F43F5E"],
                                    "line": {"color": "#111827" if is_dark else "#FFFFFF", "width": 2},
                                },
                                textinfo="none",
                                hovertemplate="<b>%{label}</b><br>%{value} scans (%{percent})<extra></extra>",
                            )
                        ]
                    )
                    fig_donut.update_layout(
                        paper_bgcolor="rgba(0,0,0,0)",
                        font=base_layout["font"],
                        height=210,
                        margin={"l": 4, "r": 4, "t": 4, "b": 4},
                        showlegend=False,
                        annotations=[
                            {
                                "text": (
                                    f"<span style='font-size:22px; font-weight:700;'>{len(records)}</span><br>"
                                    "<span style='font-size:11px; opacity:0.7;'>Scans</span>"
                                ),
                                "x": 0.5,
                                "y": 0.5,
                                "showarrow": False,
                                "font": {"color": "#F1F5F9" if is_dark else "#0F172A"},
                            }
                        ],
                    )
                    st.plotly_chart(fig_donut, use_container_width=True, config={"displayModeBar": False})

                with c_leg:
                    items = [
                        ("Authentic", auth_c, "#10B981"),
                        ("Needs Review", rev_c, "#F59E0B"),
                        ("Suspicious", susp_c, "#F43F5E"),
                    ]
                    leg_html = "<div style='display:flex; flex-direction:column; gap:12px;'>"
                    for lbl, cnt, col in items:
                        pct = round((cnt / tot) * 100)
                        leg_html += (
                            "<div style='display:flex; align-items:center; justify-content:space-between; gap:6px;'>"
                            "<span style='display:inline-flex; align-items:center; gap:7px; font-size:12px; color:var(--text); font-weight:500;'>"
                            f"<span style='width:8px; height:8px; border-radius:999px; background:{col}; display:inline-block;'></span>{lbl}</span>"
                            f"<span style='font-size:12px; color:var(--muted); font-variant-numeric:tabular-nums;'><b>{cnt}</b> ({pct}%)</span>"
                            "</div>"
                        )
                    leg_html += "</div>"
                    render_html(leg_html)


@_st_fragment
def _render_recent_and_indicators(records: List[Dict[str, Any]]) -> None:
    col_tbl, col_ind = st.columns([2, 1], gap="medium")

    with col_tbl:
        with st.container(border=True):
            render_html(
                "<div style='display:flex; justify-content:space-between; align-items:center; margin-bottom:10px;'>"
                "<div><div class='ds-section-title'>Recent Scans</div>"
                "<div style='font-size:12px; color:var(--muted);'>Latest document verifications &amp; risk verdicts</div></div>"
                "</div>"
            )
            if not records:
                render_empty_state(
                    "inbox",
                    "No documents scanned yet",
                    "Upload an invoice, bank statement, UPI screenshot, marksheet, salary slip, or ID to begin.",
                )
                if st.button("Scan First Document", type="primary", key="ov_empty_scan"):
                    st.session_state["nav_page"] = "Verify Document"
                    st.rerun()
            else:
                f1, f2, f3 = st.columns([1.8, 1.1, 1.0])
                q = f1.text_input(
                    "Filter",
                    value=st.session_state.get("global_search", ""),
                    placeholder="Filter by ID or filename...",
                    key="ov_tbl_search",
                    label_visibility="collapsed",
                )
                verdict_f = f2.selectbox(
                    "Verdict",
                    ["All Verdicts", "Authentic", "Needs Review", "Suspicious"],
                    key="ov_tbl_status",
                    label_visibility="collapsed",
                )
                sort_by = f3.selectbox(
                    "Sort",
                    ["Newest First", "Highest Risk", "Lowest Risk"],
                    key="ov_tbl_sort",
                    label_visibility="collapsed",
                )

                filtered = list(records)
                if q.strip():
                    ql = q.strip().lower()
                    filtered = [
                        r for r in filtered
                        if ql in str(r.get("document_id", "")).lower()
                        or ql in str(r.get("filename", "")).lower()
                        or ql in str(r.get("document_type", "")).lower()
                    ]
                if verdict_f == "Authentic":
                    filtered = [r for r in filtered if int(r.get("risk_score", 0) or 0) <= 30]
                elif verdict_f == "Needs Review":
                    filtered = [r for r in filtered if 30 < int(r.get("risk_score", 0) or 0) <= 65]
                elif verdict_f == "Suspicious":
                    filtered = [r for r in filtered if int(r.get("risk_score", 0) or 0) > 65]

                if sort_by == "Highest Risk":
                    filtered.sort(key=lambda r: int(r.get("risk_score", 0) or 0), reverse=True)
                elif sort_by == "Lowest Risk":
                    filtered.sort(key=lambda r: int(r.get("risk_score", 0) or 0))

                page_size = 7
                total_pages = max(1, (len(filtered) + page_size - 1) // page_size)
                cur_page = min(max(1, st.session_state.get("ov_tbl_page", 1)), total_pages)
                page_rows = filtered[(cur_page - 1) * page_size : cur_page * page_size]

                hdr = st.columns([2.0, 1.3, 1.0, 1.1, 1.0, 0.7])
                for col_w, label in zip(hdr, ["Document", "Type", "Risk", "Verdict", "Time", ""]):
                    col_w.markdown(
                        f"<span style='font-size:11px; font-weight:600; color:var(--muted); text-transform:uppercase; letter-spacing:0.04em;'>{label}</span>",
                        unsafe_allow_html=True,
                    )
                st.divider()

                for idx, rec in enumerate(page_rows):
                    doc_id = str(rec.get("document_id") or "—")
                    fname = str(rec.get("filename") or "untitled")
                    dtype = str(rec.get("document_type") or "Document")
                    score = int(rec.get("risk_score", 0) or 0)
                    ts = str(rec.get("upload_timestamp") or "")[:16].replace("T", " ")

                    cols = st.columns([2.0, 1.3, 1.0, 1.1, 1.0, 0.7], vertical_alignment="center")
                    ico_svg = lucide_svg(doc_type_icon(dtype), 14, "#8A94A6")
                    cols[0].markdown(
                        f"<div style='display:flex; align-items:center; gap:8px;'>"
                        f"<span>{ico_svg}</span>"
                        f"<div style='min-width:0;'>"
                        f"<div style='font-weight:600; font-size:13px; color:var(--text); white-space:nowrap; overflow:hidden; text-overflow:ellipsis;'>{html.escape(fname[:24])}</div>"
                        f"<div style='font-size:11px; color:var(--muted);'>{html.escape(doc_id[:18])}</div>"
                        f"</div></div>",
                        unsafe_allow_html=True,
                    )
                    cols[1].markdown(f"<span style='font-size:12px; color:var(--muted);'>{html.escape(dtype[:20])}</span>", unsafe_allow_html=True)
                    bar_col = "#10B981" if score <= 30 else ("#F59E0B" if score <= 65 else "#F43F5E")
                    cols[2].markdown(
                        f"<div style='font-size:12px; font-weight:600; color:var(--text);'>{score}</div>"
                        f"<div style='height:4px; border-radius:999px; background:var(--surface-2); margin-top:3px;'><div style='height:100%; width:{score}%; background:{bar_col}; border-radius:999px;'></div></div>",
                        unsafe_allow_html=True,
                    )
                    cols[3].markdown(render_verdict_pill(score), unsafe_allow_html=True)
                    cols[4].markdown(f"<span style='font-size:11px; color:var(--muted);'>{html.escape(ts or 'Recent')}</span>", unsafe_allow_html=True)
                    if cols[5].button("View", key=f"ov_view_{cur_page}_{idx}_{doc_id}", use_container_width=True):
                        st.session_state["selected_report_doc_id"] = doc_id
                        st.session_state["nav_page"] = "Reports"
                        st.rerun()
                    if idx < len(page_rows) - 1:
                        st.divider()

                if total_pages > 1:
                    p1, p2, p3 = st.columns([1, 2, 1])
                    if p1.button("← Prev", disabled=cur_page <= 1, key="ov_prev_pg"):
                        st.session_state["ov_tbl_page"] = cur_page - 1
                        st.rerun()
                    p2.markdown(
                        f"<div style='text-align:center; font-size:12px; color:var(--muted); padding-top:6px;'>Page {cur_page} / {total_pages}</div>",
                        unsafe_allow_html=True,
                    )
                    if p3.button("Next →", disabled=cur_page >= total_pages, key="ov_next_pg"):
                        st.session_state["ov_tbl_page"] = cur_page + 1
                        st.rerun()

    with col_ind:
        with st.container(border=True):
            render_html(
                "<div class='ds-section-title'>Top Risk Indicators</div>"
                "<div style='font-size:12px; color:var(--muted); margin-bottom:14px;'>Most frequent signals across scanned documents</div>"
            )
            session_results = st.session_state.get("session_results", [])
            ind_counts: Dict[str, int] = {}
            for item in session_results:
                out = item.get("output")
                if out:
                    for ind in getattr(out.tampering, "indicators", []):
                        ind_counts[ind.title] = ind_counts.get(ind.title, 0) + 1
                    for chk in getattr(out, "consistency_checks", []):
                        if chk.status in ("fail", "warning"):
                            ind_counts[chk.check_name] = ind_counts.get(chk.check_name, 0) + 1
            if not ind_counts:
                for r in records:
                    sc = int(r.get("risk_score", 0) or 0)
                    if sc > 30:
                        t = str(r.get("document_type") or "Document")
                        key = f"Review trigger ({t})" if sc <= 65 else f"High-risk signal ({t})"
                        ind_counts[key] = ind_counts.get(key, 0) + 1

            if not ind_counts:
                render_empty_state("shield-check", "No risk triggers yet", "Triggered rules & pixel checks will rank here.")
            else:
                sorted_inds = sorted(ind_counts.items(), key=lambda x: x[1], reverse=True)[:6]
                max_c = max(c for _, c in sorted_inds)
                rows_html = ""
                for label, cnt in sorted_inds:
                    pct = int((cnt / max(1, max_c)) * 100)
                    rows_html += (
                        "<div style='margin-bottom:12px;'>"
                        "<div style='display:flex; justify-content:space-between; font-size:13px; margin-bottom:5px;'>"
                        f"<span style='color:var(--text); font-weight:500;'>{html.escape(label[:34])}</span>"
                        f"<span style='color:var(--muted); font-weight:600; font-variant-numeric:tabular-nums;'>{cnt}</span>"
                        "</div>"
                        "<div style='height:5px; border-radius:999px; background:var(--surface-2); overflow:hidden;'>"
                        f"<div style='height:100%; width:{pct}%; background:#6366F1; border-radius:999px;'></div>"
                        "</div></div>"
                    )
                render_html(rows_html)


def render(
    records: List[Dict[str, Any]],
    fb_connected: bool,
    analyst_id: str,
    is_dark: bool,
    admin_configured: bool = False,
) -> None:
    """Render clean Stripe/Linear-grade Overview dashboard."""
    render_topbar("Overview", fb_connected, analyst_id, records, "ov", admin_configured)

    # Row 1: Page Title + Subtitle on left, Primary Scan CTA on right
    r1_l, r1_r = st.columns([3.4, 1.0], vertical_alignment="center")
    with r1_l:
        render_html(
            "<h1 class='ds-page-title'>Overview</h1>"
            "<p class='ds-subtitle'>Real-time verification throughput, risk distribution, and forensic signals.</p>"
        )
    with r1_r:
        if st.button("Scan Document", type="primary", use_container_width=True, key="ov_top_cta"):
            st.session_state["nav_page"] = "Verify Document"
            st.rerun()

    st.markdown("<div style='height:16px;'></div>", unsafe_allow_html=True)

    # Row 2: 5 Mutually Exclusive KPI Cards (Total, Authentic, Needs Review, Suspicious, Avg Risk)
    total = len(records)
    auth_cnt = sum(1 for r in records if int(r.get("risk_score", 0) or 0) <= 30)
    rev_cnt = sum(1 for r in records if 30 < int(r.get("risk_score", 0) or 0) <= 65)
    susp_cnt = sum(1 for r in records if int(r.get("risk_score", 0) or 0) > 65)
    avg_score = round(sum(int(r.get("risk_score", 0) or 0) for r in records) / total, 1) if total else None

    k1, k2, k3, k4, k5 = st.columns(5, gap="medium")
    with k1:
        render_kpi_card(
            "Total Scanned",
            str(total) if total else "0",
            f"{total} total" if total else "Awaiting scan",
            "info",
            "file-text",
            "#38BDF8",
            [1, 2, 2, 3, max(1, total)],
        )
    with k2:
        pct_a = f"{round((auth_cnt / total) * 100)}% of scans" if total else "Score 0-30"
        render_kpi_card(
            "Likely Authentic",
            str(auth_cnt),
            pct_a,
            "success",
            "check-circle-2",
            "#10B981",
            [1, 2, 1, 3, max(0, auth_cnt)],
        )
    with k3:
        pct_r = f"{round((rev_cnt / total) * 100)}% of scans" if total else "Score 31-65"
        render_kpi_card(
            "Needs Review",
            str(rev_cnt),
            pct_r,
            "warning",
            "alert-triangle",
            "#F59E0B",
            [0, 1, 2, 1, max(0, rev_cnt)],
        )
    with k4:
        pct_s = f"{round((susp_cnt / total) * 100)}% of scans" if total else "Score 66-100"
        render_kpi_card(
            "Suspicious",
            str(susp_cnt),
            pct_s,
            "danger",
            "shield-alert",
            "#F43F5E",
            [0, 0, 1, 0, max(0, susp_cnt)],
        )
    with k5:
        render_kpi_card(
            "Avg Risk Score",
            f"{avg_score}" if avg_score is not None else "—",
            "Out of 100" if avg_score is not None else "No data yet",
            "primary" if (avg_score or 0) <= 30 else ("warning" if (avg_score or 0) <= 65 else "danger"),
            "activity",
            "#6366F1",
            [20, 18, 25, int(avg_score or 12)],
        )

    st.markdown("<div style='height:18px;'></div>", unsafe_allow_html=True)

    # Row 3: Scan Activity (2/3) + Verification Status Donut (1/3)
    _render_activity_and_donut(records, is_dark)

    st.markdown("<div style='height:12px;'></div>", unsafe_allow_html=True)

    # Row 4: Recent Scans Table (2/3) + Top Risk Indicators (1/3)
    _render_recent_and_indicators(records)
