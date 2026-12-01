"""Overview Dashboard page with KPIs, interactive Plotly analytics, and sortable Recent Scans."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List
import html

import streamlit as st

from ui.components import (
    render_empty_state,
    render_kpi_card,
    render_status_badge,
    render_topbar,
)
from ui.icons import lucide_svg
from ui.theme import render_html

_st_fragment = getattr(st, "fragment", lambda fn: fn)


def _plotly_layout_base(is_dark: bool) -> Dict[str, Any]:
    text_color = "#94A3B8" if is_dark else "#475569"
    grid_color = "rgba(148,163,184,0.10)" if is_dark else "rgba(15,23,42,0.08)"
    return {
        "paper_bgcolor": "rgba(0,0,0,0)",
        "plot_bgcolor": "rgba(0,0,0,0)",
        "font": {"family": "Inter, sans-serif", "color": text_color, "size": 12},
        "xaxis": {"gridcolor": grid_color, "zeroline": False},
        "yaxis": {"gridcolor": grid_color, "zeroline": False},
    }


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


@_st_fragment
def _render_charts_fragment(records: List[Dict[str, Any]], is_dark: bool) -> None:
    import pandas as pd
    import plotly.graph_objects as go

    c_ctl, _ = st.columns([1.4, 2.6])
    with c_ctl:
        window_choice = st.radio(
            "Activity Window",
            ["7D", "30D", "90D"],
            horizontal=True,
            key="ov_window_range",
            label_visibility="collapsed",
        )
    days_map = {"7D": 7, "30D": 30, "90D": 90}
    days = days_map.get(window_choice, 7)

    col_area, col_donut = st.columns([1.65, 1.0], gap="medium")
    base_layout = _plotly_layout_base(is_dark)

    with col_area:
        with st.container(border=True):
            render_html(
                "<div style='font-size:0.96rem; font-weight:700; color:var(--ds-text); margin-bottom:2px;'>Scan Activity &amp; Flagged Volume</div>"
                f"<div style='font-size:0.78rem; color:var(--ds-muted); margin-bottom:8px;'>Daily processed inspections across the last {days} days</div>"
            )
            now = datetime.now(timezone.utc).date()
            day_buckets = [(now - timedelta(days=i)) for i in range(days - 1, -1, -1)]
            total_by_day = {d: 0 for d in day_buckets}
            flag_by_day = {d: 0 for d in day_buckets}
            for rec in records:
                d = _parse_iso(rec.get("upload_timestamp")).date()
                if d in total_by_day:
                    total_by_day[d] += 1
                    if int(rec.get("risk_score", 0) or 0) > 65:
                        flag_by_day[d] += 1

            x_labels = [d.strftime("%b %d") for d in day_buckets]
            y_total = [total_by_day[d] for d in day_buckets]
            y_flag = [flag_by_day[d] for d in day_buckets]

            fig_area = go.Figure()
            fig_area.add_trace(
                go.Scatter(
                    x=x_labels,
                    y=y_total,
                    name="Total Scans",
                    mode="lines+markers",
                    line={"color": "#3B82F6", "width": 2.5},
                    fill="tozeroy",
                    fillcolor="rgba(59,130,246,0.14)",
                    marker={"size": 5},
                )
            )
            fig_area.add_trace(
                go.Scatter(
                    x=x_labels,
                    y=y_flag,
                    name="Flagged (>65)",
                    mode="lines",
                    line={"color": "#EF4444", "width": 2, "dash": "dot"},
                )
            )
            fig_area.update_layout(
                **base_layout,
                height=260,
                margin={"l": 12, "r": 12, "t": 10, "b": 10},
                legend={"orientation": "h", "y": 1.12, "x": 0},
            )
            st.plotly_chart(fig_area, use_container_width=True, config={"displayModeBar": False})

    with col_donut:
        with st.container(border=True):
            render_html(
                "<div style='font-size:0.96rem; font-weight:700; color:var(--ds-text); margin-bottom:2px;'>Verification Status Mix</div>"
                "<div style='font-size:0.78rem; color:var(--ds-muted); margin-bottom:8px;'>Calibrated verdict breakdown</div>"
            )
            if not records:
                render_empty_state("pie_chart", "No scan data yet", "Run a verification to populate status distribution.")
            else:
                auth_c = sum(1 for r in records if int(r.get("risk_score", 0) or 0) <= 30)
                rev_c = sum(1 for r in records if 30 < int(r.get("risk_score", 0) or 0) <= 65)
                susp_c = sum(1 for r in records if int(r.get("risk_score", 0) or 0) > 65)
                fig_donut = go.Figure(
                    data=[
                        go.Pie(
                            labels=["Authentic", "Needs Review", "Suspicious"],
                            values=[auth_c, rev_c, susp_c],
                            hole=0.64,
                            marker={"colors": ["#22C55E", "#F59E0B", "#EF4444"]},
                            textinfo="percent",
                            hovertemplate="%{label}: %{value}<extra></extra>",
                        )
                    ]
                )
                fig_donut.update_layout(
                    paper_bgcolor="rgba(0,0,0,0)",
                    font=base_layout["font"],
                    height=260,
                    margin={"l": 8, "r": 8, "t": 8, "b": 8},
                    annotations=[
                        {
                            "text": f"<b>{len(records)}</b><br><span style='font-size:11px'>Total</span>",
                            "x": 0.5,
                            "y": 0.5,
                            "showarrow": False,
                            "font": {"size": 16, "color": "#E5E7EB" if is_dark else "#0F172A"},
                        }
                    ],
                    legend={"orientation": "h", "y": -0.08},
                )
                st.plotly_chart(fig_donut, use_container_width=True, config={"displayModeBar": False})

    # Second chart row: Risk by document type bar + Top fraud indicators
    col_bar, col_ind = st.columns([1.25, 1.0], gap="medium")
    with col_bar:
        with st.container(border=True):
            render_html(
                "<div style='font-size:0.96rem; font-weight:700; color:var(--ds-text); margin-bottom:2px;'>Average Risk Score by Document Type</div>"
                "<div style='font-size:0.78rem; color:var(--ds-muted); margin-bottom:8px;'>Mean forensic anomaly score (0-100)</div>"
            )
            if not records:
                render_empty_state("bar_chart", "No data yet", "Verify multiple document types to compare risk.")
            else:
                df_tmp = pd.DataFrame(
                    [
                        {
                            "type": str(r.get("document_type") or "Unknown"),
                            "score": float(r.get("risk_score", 0) or 0),
                        }
                        for r in records
                    ]
                )
                grouped = df_tmp.groupby("type", as_index=False)["score"].mean().sort_values("score")
                colors = [
                    "#22C55E" if s <= 30 else ("#F59E0B" if s <= 65 else "#EF4444")
                    for s in grouped["score"]
                ]
                fig_bar = go.Figure(
                    go.Bar(
                        x=grouped["score"].round(1),
                        y=grouped["type"],
                        orientation="h",
                        marker_color=colors,
                        text=grouped["score"].round(1),
                        textposition="auto",
                    )
                )
                fig_bar.update_layout(
                    **base_layout,
                    height=240,
                    margin={"l": 12, "r": 16, "t": 8, "b": 8},
                )
                st.plotly_chart(fig_bar, use_container_width=True, config={"displayModeBar": False})

    with col_ind:
        with st.container(border=True):
            render_html(
                "<div style='font-size:0.96rem; font-weight:700; color:var(--ds-text); margin-bottom:2px;'>Top Fraud Indicators Triggered</div>"
                "<div style='font-size:0.78rem; color:var(--ds-muted); margin-bottom:10px;'>Most frequent forensic findings across scans</div>"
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
                # Fallback summary from Firestore risk levels if no local session outputs yet
                flagged_types: Dict[str, int] = {}
                for r in records:
                    if int(r.get("risk_score", 0) or 0) > 30:
                        t = str(r.get("document_type") or "Document")
                        flagged_types[f"Anomaly on {t}"] = flagged_types.get(f"Anomaly on {t}", 0) + 1
                ind_counts = flagged_types

            if not ind_counts:
                render_empty_state("activity", "No indicators triggered yet", "Triggered rules and pixel findings will rank here.")
            else:
                sorted_inds = sorted(ind_counts.items(), key=lambda x: x[1], reverse=True)[:5]
                max_c = max(c for _, c in sorted_inds)
                rows_html = ""
                for label, cnt in sorted_inds:
                    pct = int((cnt / max(1, max_c)) * 100)
                    rows_html += (
                        "<div style='margin-bottom:10px;'>"
                        "<div style='display:flex; justify-content:space-between; font-size:0.82rem; margin-bottom:4px;'>"
                        f"<span style='color:var(--ds-text); font-weight:600;'>{html.escape(label)}</span>"
                        f"<span style='color:var(--ds-muted); font-weight:700;'>{cnt}</span>"
                        "</div>"
                        "<div style='height:6px; border-radius:999px; background:var(--ds-surface-2); overflow:hidden;'>"
                        f"<div style='height:100%; width:{pct}%; background:linear-gradient(90deg,#3B82F6,#14B8A6); border-radius:999px;'></div>"
                        "</div></div>"
                    )
                render_html(rows_html)


@_st_fragment
def _render_recent_scans_table(records: List[Dict[str, Any]]) -> None:
    render_html(
        "<div style='font-size:1.05rem; font-weight:700; color:var(--ds-text); margin:8px 0 10px 0;'>Recent Scans</div>"
    )
    if not records:
        render_empty_state(
            "inbox",
            "No documents verified yet",
            "Upload your first UPI screenshot, marksheet, ID card, invoice, or bank statement in Verify Document.",
        )
        if st.button("Go to Verify Document", type="primary", key="ov_empty_cta"):
            st.session_state["nav_page"] = "Verify Document"
            st.rerun()
        return

    f1, f2, f3 = st.columns([1.8, 1.1, 1.0])
    with f1:
        q = st.text_input("Filter recent scans", placeholder="Search document ID or filename...", key="ov_tbl_search", label_visibility="collapsed")
    with f2:
        verdict_f = st.selectbox("Status Filter", ["All Statuses", "Authentic", "Needs Review", "Suspicious"], key="ov_tbl_status", label_visibility="collapsed")
    with f3:
        sort_by = st.selectbox("Sort", ["Newest First", "Highest Risk", "Lowest Risk"], key="ov_tbl_sort", label_visibility="collapsed")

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

    # Pagination
    page_size = 8
    total_pages = max(1, (len(filtered) + page_size - 1) // page_size)
    pg_key = "ov_tbl_page"
    cur_page = min(max(1, st.session_state.get(pg_key, 1)), total_pages)
    start = (cur_page - 1) * page_size
    page_rows = filtered[start : start + page_size]

    with st.container(border=True):
        hdr = st.columns([1.8, 1.4, 1.1, 1.0, 1.3, 0.9])
        for col_w, label in zip(hdr, ["Document", "Type", "Status", "Risk Score", "Timestamp", "Action"]):
            col_w.markdown(f"<span style='font-size:0.74rem; font-weight:700; color:var(--ds-muted); text-transform:uppercase;'>{label}</span>", unsafe_allow_html=True)
        st.divider()
        for idx, rec in enumerate(page_rows):
            doc_id = str(rec.get("document_id") or "—")
            fname = str(rec.get("filename") or "untitled")
            dtype = str(rec.get("document_type") or "Document")
            score = int(rec.get("risk_score", 0) or 0)
            ts = str(rec.get("upload_timestamp") or "")[:19].replace("T", " ")

            cols = st.columns([1.8, 1.4, 1.1, 1.0, 1.3, 0.9], vertical_alignment="center")
            cols[0].markdown(
                f"<div style='font-weight:600; font-size:0.86rem; color:var(--ds-text);'>{html.escape(fname[:28])}</div>"
                f"<div style='font-size:0.74rem; color:var(--ds-muted);'>{html.escape(doc_id)}</div>",
                unsafe_allow_html=True,
            )
            cols[1].markdown(f"<span style='font-size:0.82rem; color:var(--ds-muted);'>{html.escape(dtype[:26])}</span>", unsafe_allow_html=True)
            cols[2].markdown(render_status_badge(score), unsafe_allow_html=True)
            bar_col = "#22C55E" if score <= 30 else ("#F59E0B" if score <= 65 else "#EF4444")
            cols[3].markdown(
                f"<div style='font-size:0.8rem; font-weight:700; color:var(--ds-text);'>{score}/100</div>"
                f"<div style='height:5px; border-radius:999px; background:var(--ds-surface-2); margin-top:3px;'><div style='height:100%; width:{score}%; background:{bar_col}; border-radius:999px;'></div></div>",
                unsafe_allow_html=True,
            )
            cols[4].markdown(f"<span style='font-size:0.78rem; color:var(--ds-muted);'>{html.escape(ts)}</span>", unsafe_allow_html=True)
            if cols[5].button("View report", key=f"ov_view_{start}_{idx}_{doc_id}", use_container_width=True):
                st.session_state["selected_report_doc_id"] = doc_id
                st.session_state["nav_page"] = "Reports"
                st.rerun()

    if total_pages > 1:
        p1, p2, p3 = st.columns([1, 2, 1])
        if p1.button("← Previous", disabled=cur_page <= 1, key="ov_prev_pg"):
            st.session_state[pg_key] = cur_page - 1
            st.rerun()
        p2.markdown(
            f"<div style='text-align:center; font-size:0.82rem; color:var(--ds-muted); padding-top:6px;'>Page {cur_page} of {total_pages} ({len(filtered)} scans)</div>",
            unsafe_allow_html=True,
        )
        if p3.button("Next →", disabled=cur_page >= total_pages, key="ov_next_pg"):
            st.session_state[pg_key] = cur_page + 1
            st.rerun()


def render(records: List[Dict[str, Any]], fb_connected: bool, analyst_id: str, is_dark: bool) -> None:
    """Render the Overview SaaS analytics dashboard."""
    flagged_cnt = sum(1 for r in records if int(r.get("risk_score", 0) or 0) > 65)
    render_topbar("Overview", "DocuShield AI / Analytics Overview", fb_connected, analyst_id, flagged_cnt, "ov")

    total = len(records)
    authentic_cnt = sum(1 for r in records if int(r.get("risk_score", 0) or 0) <= 30)
    review_cnt = sum(1 for r in records if 30 < int(r.get("risk_score", 0) or 0) <= 65)
    avg_risk = round(sum(int(r.get("risk_score", 0) or 0) for r in records) / total, 1) if total else None

    k1, k2, k3, k4 = st.columns(4, gap="medium")
    with k1:
        render_kpi_card(
            "Documents Scanned",
            str(total) if total else "No data yet",
            f"{total} indexed records" if total else "Awaiting first scan",
            "neutral",
            "file_text",
            "#3B82F6",
            [2, 4, 3, 6, 5, max(1, total)],
        )
    with k2:
        pct_auth = f"{int((authentic_cnt / total) * 100)}% authentic rate" if total else "No scans recorded"
        render_kpi_card(
            "Likely Authentic",
            str(authentic_cnt) if total else "No data yet",
            pct_auth,
            "up" if authentic_cnt else "neutral",
            "check_circle",
            "#22C55E",
            [1, 3, 2, 4, max(1, authentic_cnt)],
        )
    with k3:
        render_kpi_card(
            "Flagged / Suspicious",
            str(flagged_cnt) if total else "No data yet",
            f"{review_cnt} needing manual review" if total else "Threshold > 65",
            "down" if flagged_cnt else "neutral",
            "alert_triangle",
            "#EF4444",
            [0, 1, 0, 2, max(0, flagged_cnt)],
        )
    with k4:
        render_kpi_card(
            "Mean Risk Index",
            f"{avg_risk}/100" if avg_risk is not None else "No data yet",
            "0-30 Auth · 31-65 Review · 66+ Susp" if avg_risk is not None else "Calibrated scoring engine",
            "neutral",
            "activity",
            "#14B8A6",
            [22, 18, 28, int(avg_risk or 15)],
        )

    st.markdown("<div style='height:12px;'></div>", unsafe_allow_html=True)
    _render_charts_fragment(records, is_dark)
    st.markdown("<div style='height:8px;'></div>", unsafe_allow_html=True)
    _render_recent_scans_table(records)
