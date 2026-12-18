"""Enterprise Overview page: 5 KPIs, Area+Donut charts, Interactive DataFrame table, Indicators, Risk Bar & Feed."""

from __future__ import annotations

import html
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Tuple

import streamlit as st

from ui.components import (
    _go,
    format_relative_time,
    render_empty_state,
    render_kpi_card,
    render_topbar,
    render_verdict_pill,
)
from ui.icons import doc_type_icon, lucide_svg
from ui.theme import STRETCH_KW, get_plotly_theme, render_html

_st_fragment = lambda fn: fn  # Keep full-app reruns active so every button navigates cleanly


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
    layout = dict(get_plotly_theme(is_dark)["layout"])
    layout["hovermode"] = "x unified"
    return layout


def _verdict_text(score: int) -> str:
    if score <= 30:
        return "Low Risk"
    if score <= 65:
        return "Mid Risk"
    return "High Risk"


@st.cache_data(ttl=120, show_spinner=False)
def _cached_activity_series(
    compact_rows: Tuple[Tuple[str, int], ...], days: int
) -> Tuple[List[str], List[int], List[int]]:
    now = datetime.now(timezone.utc).date()
    day_buckets = [(now - timedelta(days=i)) for i in range(days - 1, -1, -1)]
    total_by_day = {d: 0 for d in day_buckets}
    susp_by_day = {d: 0 for d in day_buckets}
    for ts_str, sc in compact_rows:
        d = _parse_iso(ts_str).date()
        if d in total_by_day:
            total_by_day[d] += 1
            if sc > 65:
                susp_by_day[d] += 1
    return (
        [d.strftime("%b %d") for d in day_buckets],
        [total_by_day[d] for d in day_buckets],
        [susp_by_day[d] for d in day_buckets],
    )


@st.cache_data(ttl=120, show_spinner=False)
def _cached_activity_fig(compact_rows: Tuple[Tuple[str, int], ...], days: int, is_dark: bool):
    import plotly.graph_objects as go

    pt = get_plotly_theme(is_dark)
    base_layout = _plotly_layout_base(is_dark)
    fill_area = "rgba(29, 78, 216, 0.12)"
    x_labels, y_totals, y_susp = _cached_activity_series(compact_rows, days)
    fig_area = go.Figure()
    fig_area.add_trace(
        go.Scatter(
            x=x_labels,
            y=y_totals,
            name="Total Scans",
            mode="lines+markers",
            line={"color": pt["primary"], "width": 2.2},
            fill="tozeroy",
            fillcolor=fill_area,
            marker={"size": 4},
        )
    )
    fig_area.add_trace(
        go.Scatter(
            x=x_labels,
            y=y_susp,
            name="Suspicious (>65)",
            mode="lines",
            line={"color": pt["danger"], "width": 1.8, "dash": "dot"},
        )
    )
    fig_area.update_layout(
        {
            **base_layout,
            "height": 248,
            "margin": {"l": 8, "r": 8, "t": 12, "b": 4},
            "legend": {"orientation": "h", "y": 1.12, "x": 0},
        }
    )
    return fig_area


@st.cache_data(ttl=120, show_spinner=False)
def _cached_donut_fig(auth_c: int, rev_c: int, susp_c: int, total_cnt: int, is_dark: bool):
    import plotly.graph_objects as go

    pt = get_plotly_theme(is_dark)
    base_layout = _plotly_layout_base(is_dark)
    fig_donut = go.Figure(
        data=[
            go.Pie(
                labels=["Low Risk", "Mid Risk", "High Risk"],
                values=[auth_c, rev_c, susp_c],
                hole=0.70,
                sort=False,
                marker={
                    "colors": [pt["success"], pt["warning"], pt["danger"]],
                    "line": {"color": "#FFFFFF", "width": 2},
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
                    f"<span style='font-size:22px; font-weight:700;'>{total_cnt}</span><br>"
                    "<span style='font-size:11px; opacity:0.7;'>Total</span>"
                ),
                "x": 0.5,
                "y": 0.5,
                "showarrow": False,
                "font": {"color": pt["text"]},
            }
        ],
    )
    return fig_donut


def _segmented_control(label: str, options: List[str], default: str, key: str) -> str:
    seg_fn = getattr(st, "segmented_control", None)
    if callable(seg_fn):
        return seg_fn(label, options=options, default=default, key=key, label_visibility="collapsed") or default
    return st.radio(label, options, horizontal=True, key=f"{key}_radio", label_visibility="collapsed")


@_st_fragment
def _render_activity_and_donut(records: List[Dict[str, Any]], is_dark: bool) -> None:
    col_area, col_donut = st.columns([2, 1], gap="medium")
    pt = get_plotly_theme(is_dark)

    with col_area:
        with st.container(border=True):
            h_left, h_right = st.columns([1.3, 1.0], vertical_alignment="center")
            with h_left:
                render_html(
                    "<div class='ds-section-title'>Scan Activity</div>"
                    "<div style='font-size:12px; color:var(--muted);'>Daily verification volume &amp; flagged scans</div>"
                )
            with h_right:
                window_choice = _segmented_control("Range", ["7D", "30D", "90D"], "7D", "ov_seg_range")

            days = {"7D": 7, "30D": 30, "90D": 90}.get(window_choice, 7)
            compact_rows = tuple(
                (str(rec.get("upload_timestamp") or ""), int(rec.get("risk_score", 0) or 0))
                for rec in records
            )
            st.plotly_chart(_cached_activity_fig(compact_rows, days, is_dark), **STRETCH_KW, config={"displayModeBar": False})

    with col_donut:
        with st.container(border=True):
            render_html(
                "<div class='ds-section-title'>Verification Status</div>"
                "<div style='font-size:12px; color:var(--muted); margin-bottom:6px;'>Calibrated verdict split</div>"
            )
            if not records:
                render_empty_state("activity", "No scans yet", "Run a scan to inspect status distribution.", bordered=False)
            else:
                auth_c = sum(1 for r in records if int(r.get("risk_score", 0) or 0) <= 30)
                rev_c = sum(1 for r in records if 30 < int(r.get("risk_score", 0) or 0) <= 65)
                susp_c = sum(1 for r in records if int(r.get("risk_score", 0) or 0) > 65)
                tot = max(1, len(records))

                c_chart, c_leg = st.columns([1.05, 1.0], vertical_alignment="center")
                with c_chart:
                    st.plotly_chart(
                        _cached_donut_fig(auth_c, rev_c, susp_c, len(records), is_dark),
                        **STRETCH_KW,
                        config={"displayModeBar": False},
                    )

                with c_leg:
                    items = [
                        ("Low Risk", auth_c, pt["success"]),
                        ("Mid Risk", rev_c, pt["warning"]),
                        ("High Risk", susp_c, pt["danger"]),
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


def _collect_top_indicators(records: List[Dict[str, Any]]) -> List[Tuple[str, int, str]]:
    """Aggregate actual forensic check/indicator titles with severity tiers."""
    counts: Dict[str, Tuple[int, str]] = {}

    def _add(name: str, sev: str) -> None:
        clean = (name or "").strip()
        if not clean:
            return
        prev_cnt, prev_sev = counts.get(clean, (0, sev))
        rank = {"Critical": 3, "High": 3, "Medium": 2, "Low": 1}
        best_sev = sev if rank.get(sev, 1) >= rank.get(prev_sev, 1) else prev_sev
        counts[clean] = (prev_cnt + 1, best_sev)

    for item in st.session_state.get("session_results", []):
        out = item.get("output")
        if out is not None:
            for ind in getattr(out.tampering, "indicators", []):
                _add(ind.title, ind.severity)
            for chk in getattr(out, "consistency_checks", []):
                if chk.status in ("fail", "warning"):
                    _add(chk.check_name, chk.severity)

    for rec in records:
        for entry in rec.get("triggered_indicators") or []:
            if isinstance(entry, dict):
                _add(str(entry.get("name") or ""), str(entry.get("severity") or "Medium"))
            elif isinstance(entry, str):
                _add(entry, "Medium")

    ranked = [(name, c, sev) for name, (c, sev) in counts.items()]
    ranked.sort(key=lambda x: x[1], reverse=True)
    return ranked[:6]


@_st_fragment
def _render_recent_and_indicators(records: List[Dict[str, Any]]) -> None:
    col_tbl, col_ind = st.columns([2, 1], gap="medium")

    with col_tbl:
        with st.container(border=True):
            render_html(
                "<div class='ds-section-title' style='margin-bottom:2px;'>Recent Scans</div>"
                "<div style='font-size:12px; color:var(--muted); margin-bottom:10px;'>Click any row to open its full forensic report</div>"
            )
            if not records:
                render_empty_state(
                    "layers",
                    "No documents scanned yet",
                    "Upload an invoice, bank statement, UPI screenshot, marksheet, salary slip, or ID to begin.",
                    bordered=False,
                )
                def _ov_empty_scan_cb() -> None:
                    _go("Verify Document")

                st.button("Scan First Document", type="primary", key="ov_empty_scan", on_click=_ov_empty_scan_cb)
            else:
                verdict_filter = _segmented_control(
                    "Filter verdict",
                    ["All", "Low Risk", "Mid Risk", "High Risk"],
                    "All",
                    "ov_verdict_seg",
                )
                c_q, c_sort = st.columns([2.0, 1.0], vertical_alignment="center")
                q = c_q.text_input(
                    "Search scans",
                    value=st.session_state.get("global_search", ""),
                    placeholder="Filter by ID or filename...",
                    key="ov_tbl_search",
                    label_visibility="collapsed",
                )
                sort_by = c_sort.selectbox(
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
                if verdict_filter == "Low Risk":
                    filtered = [r for r in filtered if int(r.get("risk_score", 0) or 0) <= 30]
                elif verdict_filter == "Mid Risk":
                    filtered = [r for r in filtered if 30 < int(r.get("risk_score", 0) or 0) <= 65]
                elif verdict_filter == "High Risk":
                    filtered = [r for r in filtered if int(r.get("risk_score", 0) or 0) > 65]

                if sort_by == "Highest Risk":
                    filtered.sort(key=lambda r: int(r.get("risk_score", 0) or 0), reverse=True)
                elif sort_by == "Lowest Risk":
                    filtered.sort(key=lambda r: int(r.get("risk_score", 0) or 0))

                page_size = 8
                total_pages = max(1, (len(filtered) + page_size - 1) // page_size)
                cur_page = min(max(1, st.session_state.get("ov_tbl_page", 1)), total_pages)
                page_rows = filtered[(cur_page - 1) * page_size : cur_page * page_size]

                if not page_rows:
                    render_empty_state("search", "No matching scans", "Adjust your search query or verdict filter.", bordered=False)
                else:
                    df_rows = []
                    row_ids: List[str] = []
                    for r in page_rows:
                        sc = int(r.get("risk_score", 0) or 0)
                        doc_id = str(r.get("document_id") or "")
                        row_ids.append(doc_id)
                        df_rows.append(
                            {
                                "Document": str(r.get("filename") or "untitled"),
                                "Type": str(r.get("document_type") or "Document"),
                                "Risk Score": sc,
                                "Verdict": _verdict_text(sc),
                                "Time": _parse_iso(r.get("upload_timestamp")),
                                "ID": doc_id,
                            }
                        )
                    table_rows = [
                        {k: v for k, v in row.items() if k != "ID"}
                        for row in df_rows
                    ]
                    sel_event = st.dataframe(
                        table_rows,
                        **STRETCH_KW,
                        hide_index=True,
                        on_select="rerun",
                        selection_mode="single-row",
                        column_config={
                            "Document": st.column_config.TextColumn("Document", width="medium"),
                            "Type": st.column_config.TextColumn("Type", width="small"),
                            "Risk Score": st.column_config.ProgressColumn(
                                "Risk Score",
                                min_value=0,
                                max_value=100,
                                format="%d/100",
                                width="small",
                            ),
                            "Verdict": st.column_config.TextColumn("Verdict", width="small"),
                            "Time": st.column_config.DatetimeColumn("Scanned At", format="DD MMM, HH:mm", width="small"),
                        },
                        key="ov_recent_df",
                    )
                    selected_rows = []
                    try:
                        selected_rows = list(sel_event.selection.rows)
                    except Exception:
                        selected_rows = []
                    if selected_rows:
                        picked_idx = selected_rows[0]
                        if 0 <= picked_idx < len(row_ids) and row_ids[picked_idx]:
                            st.session_state["selected_report_doc_id"] = row_ids[picked_idx]
                            _go("Reports")
                            st.rerun()

                if total_pages > 1:
                    def _ov_set_page(pg_val: int) -> None:
                        st.session_state["ov_tbl_page"] = pg_val

                    p1, p2, p3 = st.columns([1, 2, 1])
                    p1.button("← Prev", disabled=cur_page <= 1, key="ov_prev_pg", on_click=_ov_set_page, args=(cur_page - 1,))
                    p2.markdown(
                        f"<div style='text-align:center; font-size:12px; color:var(--muted); padding-top:6px;'>Page {cur_page} / {total_pages}</div>",
                        unsafe_allow_html=True,
                    )
                    p3.button("Next →", disabled=cur_page >= total_pages, key="ov_next_pg", on_click=_ov_set_page, args=(cur_page + 1,))

    with col_ind:
        with st.container(border=True):
            render_html(
                "<div class='ds-section-title'>Top Risk Indicators</div>"
                "<div style='font-size:12px; color:var(--muted); margin-bottom:14px;'>Actual triggered rules &amp; anomalies</div>"
            )
            ranked = _collect_top_indicators(records)
            if not ranked:
                render_empty_state("shield-check", "No risk checks triggered", "Failed/warning rule checks will appear here.", bordered=False)
            else:
                max_c = max(c for _, c, _ in ranked)
                rows_html = ""
                for label, cnt, sev in ranked:
                    pct = int((cnt / max(1, max_c)) * 100)
                    bar_col = "var(--danger)" if sev in ("Critical", "High") else ("var(--warning)" if sev == "Medium" else "var(--primary)")
                    esc_lbl = html.escape(label)
                    rows_html += (
                        "<div style='margin-bottom:12px;'>"
                        "<div style='display:flex; align-items:center; justify-content:space-between; gap:8px; font-size:13px; margin-bottom:5px;'>"
                        f"<span title='{esc_lbl}' style='color:var(--text); font-weight:500; min-width:0; white-space:nowrap; overflow:hidden; text-overflow:ellipsis;'>{esc_lbl}</span>"
                        f"<span style='color:var(--muted); font-weight:600; font-variant-numeric:tabular-nums; flex-shrink:0;'>{cnt}</span>"
                        "</div>"
                        "<div style='height:4px; border-radius:999px; background:var(--surface-2); overflow:hidden;'>"
                        f"<div style='height:100%; width:{pct}%; background:{bar_col}; border-radius:999px;'></div>"
                        "</div></div>"
                    )
                render_html(rows_html)


@_st_fragment
def _render_type_risk_and_feed(records: List[Dict[str, Any]], is_dark: bool) -> None:
    from collections import defaultdict

    col_bar, col_feed = st.columns([1.15, 1.0], gap="medium")

    with col_bar:
        with st.container(border=True):
            render_html(
                "<div class='ds-section-title'>Risk by Document Type</div>"
                "<div style='font-size:12px; color:var(--muted); margin-bottom:8px;'>Average heuristic anomaly score by template</div>"
            )
            if not records:
                render_empty_state("activity", "No type metrics yet", "Scan documents to compare risk across templates.", bordered=False)
            else:
                sums: Dict[str, float] = defaultdict(float)
                cnts: Dict[str, int] = defaultdict(int)
                for r in records:
                    t_name = str(r.get("document_type") or "Document")
                    sums[t_name] += float(r.get("risk_score", 0) or 0)
                    cnts[t_name] += 1
                paired = sorted(((t, round(sums[t] / cnts[t], 1), cnts[t]) for t in sums), key=lambda x: x[1], reverse=True)
                bars_html = ""
                for t_name, avg_s, cnt_n in paired:
                    pct_w = max(4, min(100, int(round(avg_s))))
                    if avg_s <= 30:
                        b_col, tone_cls, tier_lbl = "var(--success)", "success", "Low Risk"
                    elif avg_s <= 65:
                        b_col, tone_cls, tier_lbl = "var(--warning)", "warning", "Mid Risk"
                    else:
                        b_col, tone_cls, tier_lbl = "var(--danger)", "danger", "High Risk"
                    bars_html += (
                        "<div style='padding:10px 12px; border-radius:10px; background:var(--surface-2); border:1px solid var(--border); margin-bottom:10px;'>"
                        "<div style='display:flex; align-items:center; justify-content:space-between; gap:8px; margin-bottom:7px; flex-wrap:wrap;'>"
                        f"<span style='font-size:13px; font-weight:600; color:var(--text);'>{html.escape(t_name)} "
                        f"<span style='font-size:11.5px; font-weight:500; color:var(--muted);'>&bull; {cnt_n} scan{'s' if cnt_n != 1 else ''}</span></span>"
                        f"<span class='ds-pill {tone_cls}'>{tier_lbl} &bull; {avg_s:.0f}/100</span>"
                        "</div>"
                        "<div style='height:8px; border-radius:999px; background:var(--border); overflow:hidden;'>"
                        f"<div style='height:100%; width:{pct_w}%; background:{b_col}; border-radius:999px;'></div>"
                        "</div>"
                        "</div>"
                    )
                render_html(
                    bars_html
                    + "<div style='display:flex; justify-content:space-between; font-size:11px; color:var(--muted); margin-top:4px;'>"
                    "<span>0 (Authentic)</span><span>50 (Review)</span><span>100 (High Risk)</span></div>"
                )

    with col_feed:
        with st.container(border=True):
            render_html(
                "<div class='ds-section-title'>Activity Feed</div>"
                "<div style='font-size:12px; color:var(--muted); margin-bottom:12px;'>Latest verification events</div>"
            )
            if not records:
                render_empty_state("history", "No recent activity", "Latest scans with relative timestamps will stream here.", bordered=False)
            else:
                feed_html = ""
                for rec in records[:5]:
                    fname = html.escape(str(rec.get("filename") or "document")[:26])
                    dtype = str(rec.get("document_type") or "Document")
                    sc = int(rec.get("risk_score", 0) or 0)
                    rel = format_relative_time(rec.get("upload_timestamp"))
                    ico = lucide_svg(doc_type_icon(dtype), 14, "currentColor")
                    pill = render_verdict_pill(sc)
                    feed_html += (
                        "<div style='display:flex; align-items:center; justify-content:space-between; gap:10px; padding:8px 0; border-bottom:1px solid var(--border);'>"
                        "<div style='display:flex; align-items:center; gap:9px; min-width:0; flex:1;'>"
                        f"<span>{ico}</span>"
                        "<div style='min-width:0;'>"
                        f"<div style='font-size:13px; font-weight:500; color:var(--text); white-space:nowrap; overflow:hidden; text-overflow:ellipsis;'>{fname}</div>"
                        f"<div style='font-size:11px; color:var(--muted);'>{html.escape(dtype)} &bull; {html.escape(rel)}</div>"
                        "</div></div>"
                        f"<div style='flex-shrink:0;'>{pill}</div>"
                        "</div>"
                    )
                render_html(feed_html)


def render(
    records: List[Dict[str, Any]],
    fb_connected: bool,
    analyst_id: str,
    is_dark: bool,
    admin_configured: bool = False,
) -> None:
    """Render clean Overview Dashboard with Latest Scan Result, KPIs, Charts & History."""
    render_topbar("Overview", fb_connected, analyst_id, records, "ov", admin_configured)

    # Row 1: Page Title + Subtitle | Primary CTA
    r1_l, r1_r = st.columns([3.4, 1.0], vertical_alignment="center")
    with r1_l:
        render_html(
            "<div class='ds-eyebrow'>Dashboard · Overview</div>"
            "<h1 class='ds-page-title'>Document <span class='ds-accent-it'>verification</span></h1>"
            "<p class='ds-subtitle'>Track verification activity, inspect latest tampered highlights, and manage reports.</p>"
        )
    with r1_r:
        def _goto_verify_cb() -> None:
            _go("Verify Document")

        st.button(
            "+ Verify Document",
            type="primary",
            **STRETCH_KW,
            key="ov_top_cta",
            on_click=_goto_verify_cb,
        )

    st.markdown("<div style='height:14px;'></div>", unsafe_allow_html=True)

    # Latest Scan Result Highlight Card (with direct Open Report + Download Marked Image)
    latest_out = st.session_state.get("last_analysis")
    if latest_out is not None:
        with st.container(border=True):
            l_info, l_acts = st.columns([2.6, 1.4], vertical_alignment="center")
            with l_info:
                pill_html = render_verdict_pill(int(getattr(latest_out.risk, "score", 0) or 0))
                render_html(
                    "<div style='font-size:11px; font-weight:700; letter-spacing:.12em; text-transform:uppercase; color:var(--cobalt-700); margin-bottom:4px;'>Latest Scan Result</div>"
                    f"<div style='display:flex; align-items:center; gap:10px; flex-wrap:wrap;'>"
                    f"<span style='font-family:var(--font-display); font-size:20px; font-weight:700; color:var(--text);'>{html.escape(latest_out.validation.sanitized_filename)}</span>"
                    f"{pill_html}"
                    f"<span class='ds-pill'>Score {latest_out.risk.score}/100</span>"
                    f"<span class='ds-pill'>{html.escape(latest_out.document_type)}</span>"
                    "</div>"
                    f"<div style='font-size:13px; color:var(--muted); margin-top:6px;'>{html.escape(latest_out.risk.summary)}</div>"
                )
            with l_acts:
                def _open_latest_rep() -> None:
                    st.session_state["selected_report_doc_id"] = latest_out.document_id
                    _go("Forensic Reports")

                st.button("Open Report", type="primary", key="ov_open_latest_rep", **STRETCH_KW, on_click=_open_latest_rep)
                b_l, b_r = st.columns(2, gap="small")
                if getattr(latest_out, "annotated_pages_rgb", None):
                    import io
                    from PIL import Image

                    first_pg = latest_out.annotated_pages_rgb[sorted(latest_out.annotated_pages_rgb.keys())[0]]
                    img_buf = io.BytesIO()
                    Image.fromarray(first_pg).save(img_buf, format="PNG")
                    b_l.download_button(
                        "Marked PNG",
                        data=img_buf.getvalue(),
                        file_name=f"{latest_out.document_id}_marked.png",
                        mime="image/png",
                        **STRETCH_KW,
                        key="ov_dl_latest_png",
                    )
                else:
                    b_l.button("Verify New", key="ov_scan_another_btn", **STRETCH_KW, on_click=_go, args=("Verify Document",))
                if getattr(latest_out, "pdf_report_bytes", b""):
                    b_r.download_button(
                        "PDF Report",
                        data=latest_out.pdf_report_bytes,
                        file_name=f"{latest_out.document_id}_report.pdf",
                        mime="application/pdf",
                        **STRETCH_KW,
                        key="ov_dl_latest_pdf",
                    )

        st.markdown("<div style='height:14px;'></div>", unsafe_allow_html=True)

    # Row 2: 5 Mutually Exclusive KPI Cards
    total = len(records)
    auth_cnt = sum(1 for r in records if int(r.get("risk_score", 0) or 0) <= 30)
    rev_cnt = sum(1 for r in records if 30 < int(r.get("risk_score", 0) or 0) <= 65)
    susp_cnt = sum(1 for r in records if int(r.get("risk_score", 0) or 0) > 65)
    avg_score = round(sum(int(r.get("risk_score", 0) or 0) for r in records) / total, 1) if total else None

    k1, k2, k3, k4, k5 = st.columns(5, gap="medium")
    with k1:
        render_kpi_card(
            "Total Scanned",
            str(total),
            f"{total} total" if total else "No scans",
            "info",
            "file-text",
            "#1D4ED8",
            [1, 2, 2, 3, max(1, total)],
        )
    with k2:
        render_kpi_card(
            "Low Risk",
            str(auth_cnt),
            f"{round((auth_cnt / total) * 100)}% · 0–30" if total else "Score 0–30",
            "success",
            "check-circle-2",
            "#15803D",
            [1, 2, 1, 3, max(0, auth_cnt)],
        )
    with k3:
        render_kpi_card(
            "Mid Risk",
            str(rev_cnt),
            f"{round((rev_cnt / total) * 100)}% · 31–65" if total else "Score 31–65",
            "warning",
            "alert-triangle",
            "#B45309",
            [0, 1, 2, 1, max(0, rev_cnt)],
        )
    with k4:
        render_kpi_card(
            "High Risk",
            str(susp_cnt),
            f"{round((susp_cnt / total) * 100)}% · 66–100" if total else "Score 66–100",
            "danger",
            "shield-alert",
            "#B91C1C",
            [0, 0, 1, 0, max(0, susp_cnt)],
        )
    with k5:
        render_kpi_card(
            "Avg Risk Score",
            f"{avg_score}" if avg_score is not None else "—",
            "Out of 100" if avg_score is not None else "No data",
            "primary" if (avg_score or 0) <= 30 else ("warning" if (avg_score or 0) <= 65 else "danger"),
            "activity",
            "#182230",
            [20, 18, 25, int(avg_score or 12)],
        )

    st.markdown("<div style='height:18px;'></div>", unsafe_allow_html=True)

    # Row 3: Scan Activity (2/3) + Donut (1/3)
    _render_activity_and_donut(records, is_dark)

    st.markdown("<div style='height:14px;'></div>", unsafe_allow_html=True)

    # Row 4: Recent Scans DataFrame (2/3) + Top Risk Indicators (1/3)
    _render_recent_and_indicators(records)

    st.markdown("<div style='height:14px;'></div>", unsafe_allow_html=True)

    # Row 5: Risk by Document Type Bar + Activity Feed
    _render_type_risk_and_feed(records, is_dark)
