"""Single-source-of-truth 3Dulpin Design System (Navy/White/Gold/Teal tokens + Playfair/DM Sans + Plotly)."""

from __future__ import annotations

from typing import Any, Dict

import streamlit as st

_FONT_DISPLAY = '"Playfair Display", Georgia, "Times New Roman", serif'
_FONT_STACK = '"DM Sans", system-ui, -apple-system, "Segoe UI", Roboto, sans-serif'


def _supports_width_stretch() -> bool:
    try:
        parts = tuple(int(p) for p in str(getattr(st, "__version__", "1.40")).split(".")[:2])
        return parts >= (1, 50)
    except Exception:
        return False


STRETCH_KW: Dict[str, Any] = {"width": "stretch"} if _supports_width_stretch() else {"use_container_width": True}


def render_html(html: str) -> None:
    """Render HTML cleanly without Markdown 4-space code block interpretation."""
    cleaned = "\n".join(line.strip() for line in html.strip().splitlines() if line.strip())
    st.markdown(cleaned, unsafe_allow_html=True)


def get_plotly_theme(is_dark: bool) -> Dict[str, Any]:
    """Return consistent transparent Plotly layout for white cards across Navy & Off-White modes."""
    _ = is_dark
    colors = ["#0F7B6C", "#0B2545", "#E3B55B", "#B42318", "#5B6B7C"]
    text = "#10243E"
    muted = "#5B6B7C"
    grid = "#E8E2D5"
    hover_bg = "#FFFFFF"
    hover_border = "#D8D1C3"

    layout: Dict[str, Any] = {
        "paper_bgcolor": "rgba(0,0,0,0)",
        "plot_bgcolor": "rgba(0,0,0,0)",
        "font": {"family": _FONT_STACK, "color": text, "size": 12},
        "hoverlabel": {
            "bgcolor": hover_bg,
            "bordercolor": hover_border,
            "font": {"family": _FONT_STACK, "color": text, "size": 12},
        },
        "xaxis": {
            "showgrid": False,
            "zeroline": False,
            "tickfont": {"color": muted, "size": 11},
            "title": {"font": {"color": muted, "size": 12}},
        },
        "yaxis": {
            "gridcolor": grid,
            "zerolinecolor": grid,
            "tickfont": {"color": muted, "size": 11},
            "title": {"font": {"color": muted, "size": 12}},
        },
    }
    return {
        "colors": colors,
        "text": text,
        "muted": muted,
        "grid": grid,
        "primary": "#0F7B6C",
        "accent": "#E3B55B",
        "warning": "#D49724",
        "danger": "#B42318",
        "success": "#0F7B6C",
        "layout": layout,
    }


@st.cache_data(show_spinner=False)
def _build_theme_css(is_dark: bool) -> str:
    """Build minified 3Dulpin-inspired CSS block once per theme mode."""
    canvas_bg = (
        "linear-gradient(155deg, #0B2545 0%, #13315C 100%)"
        if is_dark
        else "linear-gradient(155deg, #F8F6F1 0%, #EFECE4 100%)"
    )
    canvas_text = "#FFFFFF" if is_dark else "#10243E"
    canvas_muted = "#CBD5E1" if is_dark else "#5B6B7C"
    eyebrow_color = "#E3B55B" if is_dark else "#9A6C14"
    card_border = "rgba(227, 181, 91, 0.28)" if is_dark else "#E2DDD2"
    card_shadow = (
        "0 20px 50px rgba(6, 24, 46, 0.34), 0 4px 14px rgba(6, 24, 46, 0.16)"
        if is_dark
        else "0 12px 30px rgba(16, 36, 62, 0.08)"
    )
    card_shadow_hover = (
        "0 24px 56px rgba(6, 24, 46, 0.42), 0 6px 18px rgba(6, 24, 46, 0.20)"
        if is_dark
        else "0 16px 36px rgba(16, 36, 62, 0.12)"
    )

    css = f"""
    <link rel="preconnect" href="https://fonts.googleapis.com" crossorigin>
    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
    <link rel="preload" as="style" href="https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=Playfair+Display:wght@600;700&display=swap" onload="this.onload=null;this.rel='stylesheet'">
    <style>
    :root {{
        color-scheme: light;
        --navy-950: #06182E;
        --navy-900: #0B2545;
        --navy-800: #13315C;
        --gold: #E3B55B;
        --gold-ink: #9A6C14;
        --teal: #0F7B6C;
        --teal-hover: #0B6155;
        --offwhite: #F8F6F1;
        --ink: #10243E;
        --slate: #5B6B7C;
        --canvas-text: {canvas_text};
        --canvas-muted: {canvas_muted};
        --eyebrow-fg: {eyebrow_color};

        --bg-0: #0B2545;
        --bg-1: #13315C;
        --bg: #0B2545;
        --surface: #FFFFFF;
        --surface-solid: #FFFFFF;
        --surface-2: #F8F6F1;
        --border: #E2DDD2;
        --border-strong: #D0C9BA;
        --card-border: {card_border};
        --text: #10243E;
        --muted: #5B6B7C;
        --primary: #0F7B6C;
        --primary-hover: #0B6155;
        --primary-text: #0F7B6C;
        --on-primary: #FFFFFF;
        --primary-soft: rgba(15, 123, 108, 0.12);
        --accent: #E3B55B;
        --btn-grad: #0F7B6C;
        --success: #0F7B6C;
        --warning: #B47B14;
        --danger: #B42318;
        --info: #0B2545;
        --pill-success-bg: #E6F4F1;
        --pill-success-fg: #0B5E52;
        --pill-warning-bg: #FDF4E2;
        --pill-warning-fg: #8F5D0A;
        --pill-danger-bg: #FDECEC;
        --pill-danger-fg: #B42318;
        --pill-info-bg: #FDF6E7;
        --pill-info-fg: #7A5610;
        --shadow-card: {card_shadow};
        --shadow-hover: {card_shadow_hover};
        --df-bg: #FFFFFF;
        --df-alt: #F8F6F1;
        --df-header: #F8F6F1;
        --code-bg: #F8F6F1;
        --sb-bg: #06182E;
        --font-display: {_FONT_DISPLAY};
        --font-sans: {_FONT_STACK};
    }}

    /* Global Canvas: Deep Navy Gradient (or Off-White in Light toggle) */
    html, body, .stApp, [data-testid="stAppViewContainer"], [data-testid="stMain"] {{
        background: {canvas_bg} !important;
        color: var(--canvas-text) !important;
        font-family: var(--font-sans) !important;
        font-size: 14px;
        line-height: 1.5;
        overflow-x: hidden !important;
        -webkit-font-smoothing: antialiased;
    }}

    /* Contrast separation: Canvas text outside white cards vs Dark Ink inside white cards */
    [data-testid="stMain"] [data-testid="stMarkdownContainer"] > p,
    [data-testid="stMain"] [data-testid="stMarkdownContainer"] > ul li,
    [data-testid="stMain"] [data-testid="stWidgetLabel"] p,
    [data-testid="stMain"] [data-testid="stWidgetLabel"] span,
    [data-testid="stMain"] [data-testid="stWidgetLabel"] label,
    [data-testid="stMain"] [data-testid="stCaptionContainer"] {{
        color: var(--canvas-text) !important;
        font-family: var(--font-sans) !important;
    }}
    [data-testid="stMain"] [data-testid="stCaptionContainer"],
    [data-testid="stMain"] [data-testid="stCaptionContainer"] *:not(code) {{
        color: var(--canvas-muted) !important;
    }}
    .ds-gold-accent {{
        color: var(--gold) !important;
    }}
    .ds-header-brand,
    .ds-header-brand *,
    .ds-scan-stage,
    .ds-scan-stage * {{
        color: var(--ink) !important;
    }}
    .ds-header-brand .ds-header-sec {{
        color: var(--teal) !important;
    }}
    .ds-pill {{
        color: var(--muted) !important;
    }}
    .ds-pill.success {{ background: var(--pill-success-bg) !important; color: var(--pill-success-fg) !important; border-color: rgba(15, 123, 108, 0.25) !important; }}
    .ds-pill.warning {{ background: var(--pill-warning-bg) !important; color: var(--pill-warning-fg) !important; border-color: rgba(227, 181, 91, 0.55) !important; }}
    .ds-pill.danger  {{ background: var(--pill-danger-bg)  !important; color: var(--pill-danger-fg)  !important; border-color: rgba(180, 35, 24, 0.25) !important; }}
    .ds-pill.info    {{ background: var(--pill-info-bg)    !important; color: var(--pill-info-fg)    !important; border-color: rgba(227, 181, 91, 0.45) !important; }}
    .ds-pill.primary {{ background: #E6F4F1 !important; color: #0B5E52 !important; border-color: rgba(15, 123, 108, 0.30) !important; }}

    [data-testid="stVerticalBlockBorderWrapper"] [data-testid="stMarkdownContainer"] p,
    [data-testid="stVerticalBlockBorderWrapper"] [data-testid="stMarkdownContainer"] span,
    [data-testid="stVerticalBlockBorderWrapper"] [data-testid="stMarkdownContainer"] li,
    [data-testid="stVerticalBlockBorderWrapper"] [data-testid="stWidgetLabel"] p,
    [data-testid="stVerticalBlockBorderWrapper"] [data-testid="stWidgetLabel"] span,
    [data-testid="stVerticalBlockBorderWrapper"] [data-testid="stWidgetLabel"] label,
    [data-testid="stExpander"] [data-testid="stMarkdownContainer"] p,
    [data-testid="stExpander"] [data-testid="stMarkdownContainer"] span,
    [data-testid="stExpander"] [data-testid="stMarkdownContainer"] li,
    [data-testid="stExpander"] [data-testid="stWidgetLabel"] p,
    [data-testid="stPopoverBody"] *,
    [data-testid="stSpinner"] * {{
        color: var(--text) !important;
        font-family: var(--font-sans) !important;
    }}
    [data-testid="stVerticalBlockBorderWrapper"] [data-testid="stCaptionContainer"],
    [data-testid="stVerticalBlockBorderWrapper"] [data-testid="stCaptionContainer"] *:not(code),
    [data-testid="stExpander"] [data-testid="stCaptionContainer"] *:not(code) {{
        color: var(--muted) !important;
    }}

    code,
    [data-testid="stMarkdownContainer"] code,
    [data-testid="stCaptionContainer"] code {{
        background: var(--code-bg) !important;
        background-color: var(--code-bg) !important;
        color: var(--ink) !important;
        border: 1px solid var(--border) !important;
        border-radius: 6px !important;
        padding: 1px 6px !important;
        font-size: 0.88em !important;
    }}
    [data-testid="collapsedControl"] button,
    [data-testid="stSidebarCollapseButton"] button {{
        color: #FFFFFF !important;
        background: var(--navy-950) !important;
        border: 1px solid rgba(227, 181, 91, 0.35) !important;
        border-radius: 9999px !important;
    }}
    [data-testid="collapsedControl"] svg,
    [data-testid="stSidebarCollapseButton"] svg {{
        fill: #E3B55B !important;
        color: #E3B55B !important;
    }}

    #MainMenu, footer, [data-testid="stDeployButton"], [data-testid="stToolbarActions"] {{
        display: none !important;
    }}
    header[data-testid="stHeader"] {{
        background: transparent !important;
        height: 1.5rem !important;
    }}
    [data-testid="stMainBlockContainer"],
    .block-container {{
        max-width: 1280px !important;
        padding: 0.85rem 2rem 3rem 2rem !important;
    }}

    @keyframes dsFadeUp {{
        from {{ opacity: 0; transform: translateY(10px); }}
        to {{ opacity: 1; transform: translateY(0); }}
    }}
    @keyframes dsCountFade {{
        from {{ opacity: 0; transform: translateY(4px); }}
        to {{ opacity: 1; transform: translateY(0); }}
    }}
    @keyframes dsShimmer {{
        0% {{ background-position: -200% 0; }}
        100% {{ background-position: 200% 0; }}
    }}
    @keyframes dsScanBeam {{
        0% {{ transform: translateY(0); opacity: 0.65; }}
        50% {{ transform: translateY(240px); opacity: 1; }}
        100% {{ transform: translateY(0); opacity: 0.65; }}
    }}
    @media (prefers-reduced-motion: reduce) {{
        *, *::before, *::after {{
            animation-duration: 0.01ms !important;
            animation-iteration-count: 1 !important;
            transition-duration: 0.01ms !important;
        }}
    }}

    button:focus-visible, input:focus-visible, select:focus-visible {{
        outline: 2px solid var(--gold) !important;
        outline-offset: 2px !important;
    }}

    /* Sidebar (Darker Navy #06182E with Gold Accents) */
    [data-testid="stSidebar"] {{
        background-color: var(--sb-bg) !important;
        border-right: 1px solid rgba(227, 181, 91, 0.20) !important;
    }}
    [data-testid="stSidebar"] > div {{
        padding-top: 1.15rem !important;
    }}
    [data-testid="stSidebar"] hr {{
        border-color: rgba(227, 181, 91, 0.18) !important;
        margin: 14px 0 !important;
    }}
    [data-testid="stSidebar"] [data-testid="stButton"] button {{
        display: flex !important;
        align-items: center !important;
        justify-content: flex-start !important;
        gap: 10px !important;
        width: 100% !important;
        min-height: 44px !important;
        background: transparent !important;
        border: 1px solid transparent !important;
        border-left: 3px solid transparent !important;
        border-radius: 9999px !important;
        padding: 9px 14px !important;
        color: #CBD5E1 !important;
        font-size: 13.5px !important;
        font-weight: 500 !important;
        box-shadow: none !important;
        transition: background-color 180ms ease, color 180ms ease, border-color 180ms ease, transform 180ms ease !important;
    }}
    [data-testid="stSidebar"] [data-testid="stButton"] button:hover {{
        background: rgba(19, 49, 92, 0.72) !important;
        color: #FFFFFF !important;
        border-color: rgba(227, 181, 91, 0.28) !important;
        transform: translateX(2px);
    }}
    [data-testid="stSidebar"] [data-testid="stButton"] button:hover * {{
        color: #FFFFFF !important;
    }}
    [data-testid="stSidebar"] [data-testid="stButton"] button[kind="primary"],
    [data-testid="stSidebar"] [data-testid="stButton"] button[data-testid="baseButton-primary"],
    [data-testid="stSidebar"] [data-testid="stButton"] button[data-testid="stBaseButton-primary"] {{
        background: var(--teal) !important;
        border: 1px solid rgba(227, 181, 91, 0.45) !important;
        color: #FFFFFF !important;
        font-weight: 600 !important;
        box-shadow: 0 6px 16px rgba(15, 123, 108, 0.28) !important;
    }}
    [data-testid="stSidebar"] [data-testid="stButton"] button[kind="primary"]:hover,
    [data-testid="stSidebar"] [data-testid="stButton"] button[data-testid="baseButton-primary"]:hover,
    [data-testid="stSidebar"] [data-testid="stButton"] button[data-testid="stBaseButton-primary"]:hover {{
        background: var(--teal-hover) !important;
        color: #FFFFFF !important;
    }}
    [data-testid="stSidebar"] [data-testid="stButton"] button[kind="primary"] *,
    [data-testid="stSidebar"] [data-testid="stButton"] button[data-testid="baseButton-primary"] *,
    [data-testid="stSidebar"] [data-testid="stButton"] button[data-testid="stBaseButton-primary"] * {{
        color: #FFFFFF !important;
        font-weight: 600 !important;
    }}
    [data-testid="stSidebar"] [data-testid="stButton"] button[kind="secondary"] * {{
        color: #CBD5E1 !important;
    }}
    [data-testid="stSidebar"] [data-testid="stButton"] button[kind="secondary"]:hover * {{
        color: #FFFFFF !important;
    }}
    [data-testid="stSidebar"] [data-testid="stCheckbox"] label,
    [data-testid="stSidebar"] [data-testid="stCheckbox"] label *,
    [data-testid="stSidebar"] [data-testid="stCheckbox"] label p {{
        font-size: 13px !important;
        color: #CBD5E1 !important;
    }}

    /* Cards & Metrics: White Rounded 24px with Soft Layered Shadows */
    [data-testid="stVerticalBlockBorderWrapper"] {{
        background: var(--surface-solid) !important;
        border: 1px solid var(--card-border) !important;
        border-radius: 24px !important;
        padding: 22px 24px !important;
        box-shadow: var(--shadow-card) !important;
        height: auto !important;
        min-height: 0 !important;
        overflow: visible !important;
        color: var(--text) !important;
        transition: border-color 180ms ease, box-shadow 180ms ease, transform 180ms ease !important;
    }}
    [data-testid="stVerticalBlockBorderWrapper"]:hover {{
        border-color: rgba(227, 181, 91, 0.55) !important;
        box-shadow: var(--shadow-hover) !important;
    }}
    [data-testid="stVerticalBlockBorderWrapper"] > div {{
        height: auto !important;
        overflow: visible !important;
    }}

    [data-testid="stMetric"] {{
        background: var(--surface-solid) !important;
        border: 1px solid var(--card-border) !important;
        border-radius: 24px !important;
        padding: 18px 22px !important;
        box-shadow: var(--shadow-card) !important;
    }}
    [data-testid="stMetricLabel"] *,
    [data-testid="stMetricDelta"] {{
        color: var(--muted) !important;
    }}
    [data-testid="stMetricValue"] {{
        color: var(--text) !important;
        font-family: var(--font-display) !important;
    }}

    /* Typography Tokens */
    .ds-eyebrow {{
        font-size: 11px;
        font-weight: 700;
        text-transform: uppercase;
        letter-spacing: 0.16em;
        color: var(--eyebrow-fg);
        margin: 0 0 6px 0;
    }}
    [data-testid="stVerticalBlockBorderWrapper"] .ds-eyebrow {{
        color: var(--gold-ink);
    }}
    .ds-kpi-label {{
        font-size: 11px;
        font-weight: 700;
        text-transform: uppercase;
        letter-spacing: 0.10em;
        color: var(--gold-ink);
    }}
    .ds-kpi-val {{
        font-family: var(--font-display);
        font-size: 30px;
        font-weight: 700;
        color: var(--text);
        line-height: 1.12;
        margin-top: 8px;
        font-variant-numeric: tabular-nums;
        animation: dsCountFade 260ms ease-out both;
    }}
    .ds-section-title {{
        font-family: var(--font-display);
        font-size: 18px;
        font-weight: 700;
        color: var(--text);
        margin: 0 0 2px 0;
    }}
    .ds-page-title {{
        font-family: var(--font-display);
        font-size: 32px;
        font-weight: 700;
        letter-spacing: -0.015em;
        color: var(--canvas-text);
        line-height: 1.18;
        margin: 0;
    }}
    .ds-page-title .ds-gold-accent {{
        color: var(--gold);
    }}
    .ds-subtitle {{
        font-size: 14.5px;
        font-weight: 400;
        color: var(--canvas-muted);
        margin: 6px 0 0 0;
    }}

    /* Slim Dark Ticker + White Header inside App Topbar */
    .ds-ticker-bar {{
        background: var(--navy-950);
        color: #CBD5E1;
        border: 1px solid rgba(227, 181, 91, 0.24);
        border-radius: 9999px;
        padding: 6px 18px;
        margin-bottom: 10px;
        font-size: 10.5px;
        font-weight: 600;
        letter-spacing: 0.12em;
        text-transform: uppercase;
        display: flex;
        align-items: center;
        justify-content: center;
        gap: 14px;
        flex-wrap: wrap;
        text-align: center;
    }}
    .ds-ticker-dot {{
        width: 4px;
        height: 4px;
        border-radius: 50%;
        background: var(--gold);
        display: inline-block;
    }}
    .ds-header-brand {{
        display: flex;
        align-items: center;
        gap: 12px;
        background: #FFFFFF;
        border: 1px solid var(--border);
        border-radius: 16px;
        padding: 8px 14px;
        box-shadow: 0 6px 18px rgba(6, 24, 46, 0.16);
    }}
    .ds-header-tile {{
        width: 36px;
        height: 36px;
        border-radius: 10px;
        background: var(--navy-900);
        color: var(--gold);
        display: inline-flex;
        align-items: center;
        justify-content: center;
        flex-shrink: 0;
    }}

    /* High-Contrast Semantic Pills (Green Verified, Gold Review, Red Flagged) */
    .ds-pill {{
        display: inline-flex;
        align-items: center;
        gap: 5px;
        padding: 4px 11px;
        border-radius: 9999px;
        font-size: 11.5px;
        font-weight: 600;
        background: var(--surface-2);
        color: var(--muted);
        border: 1px solid var(--border);
        white-space: nowrap;
    }}
    .ds-pill.success {{ background: var(--pill-success-bg); color: var(--pill-success-fg); border-color: rgba(15, 123, 108, 0.25); }}
    .ds-pill.warning {{ background: var(--pill-warning-bg); color: var(--pill-warning-fg); border-color: rgba(227, 181, 91, 0.55); }}
    .ds-pill.danger  {{ background: var(--pill-danger-bg);  color: var(--pill-danger-fg);  border-color: rgba(180, 35, 24, 0.25); }}
    .ds-pill.info    {{ background: var(--pill-info-bg);    color: var(--pill-info-fg);    border-color: rgba(227, 181, 91, 0.45); }}
    .ds-pill.primary {{ background: var(--primary-soft); color: var(--primary-text); border-color: rgba(15, 123, 108, 0.25); }}

    /* Pill Buttons: 46-52px height, Solid Teal Primary & Outlined Secondary */
    [data-testid="stMain"] [data-testid="stButton"] button:not([kind="primary"]):not([kind="segmented_control"]):not([kind="segmented_controlActive"]),
    [data-testid="stMain"] [data-testid="stDownloadButton"] button,
    [data-testid="stMain"] [data-testid="stPopover"] button,
    [data-testid="stMain"] button[data-testid="baseButton-secondary"],
    [data-testid="stMain"] button[data-testid="stBaseButton-secondary"] {{
        background: var(--white, #FFFFFF) !important;
        color: var(--ink) !important;
        border: 1.5px solid var(--border-strong) !important;
        border-radius: 9999px !important;
        min-height: 44px !important;
        font-weight: 600 !important;
        font-size: 13px !important;
        padding: 8px 16px !important;
        box-shadow: 0 2px 8px rgba(6, 24, 46, 0.08) !important;
        transition: transform 160ms cubic-bezier(.22,1,.36,1), background-color 160ms ease, border-color 160ms ease !important;
    }}
    [data-testid="stMain"] [data-testid="stButton"] button:not([kind="primary"]):not([kind="segmented_control"]):not([kind="segmented_controlActive"]) *,
    [data-testid="stMain"] [data-testid="stDownloadButton"] button *,
    [data-testid="stMain"] [data-testid="stPopover"] button *,
    [data-testid="stMain"] button[data-testid="baseButton-secondary"] *,
    [data-testid="stMain"] button[data-testid="stBaseButton-secondary"] * {{
        color: var(--ink) !important;
    }}
    [data-testid="stMain"] [data-testid="stButton"] button:not([kind="primary"]):not([kind="segmented_control"]):not([kind="segmented_controlActive"]):hover,
    [data-testid="stMain"] [data-testid="stDownloadButton"] button:hover,
    [data-testid="stMain"] [data-testid="stPopover"] button:hover,
    [data-testid="stMain"] button[data-testid="baseButton-secondary"]:hover,
    [data-testid="stMain"] button[data-testid="stBaseButton-secondary"]:hover,
    [data-testid="stMain"] [data-testid="stPopover"] button:focus {{
        background: var(--offwhite) !important;
        border-color: var(--navy-900) !important;
        color: var(--ink) !important;
        transform: translateY(-1px);
    }}
    [data-testid="stMain"] [data-testid="stButton"] button:not([kind="primary"]):not([kind="segmented_control"]):not([kind="segmented_controlActive"]):hover *,
    [data-testid="stMain"] [data-testid="stDownloadButton"] button:hover *,
    [data-testid="stMain"] [data-testid="stPopover"] button:hover * {{
        color: var(--ink) !important;
    }}
    [data-testid="stMain"] [data-testid="stButton"] button[kind="primary"],
    [data-testid="stMain"] button[data-testid="baseButton-primary"],
    [data-testid="stMain"] button[data-testid="stBaseButton-primary"],
    [data-testid="stMain"] [data-testid="stFormSubmitButton"] button {{
        background: var(--teal) !important;
        color: #FFFFFF !important;
        border: none !important;
        border-radius: 9999px !important;
        min-height: 48px !important;
        padding: 10px 20px !important;
        font-weight: 600 !important;
        font-size: 13.5px !important;
        box-shadow: 0 8px 20px rgba(15, 123, 108, 0.28) !important;
        transition: transform 160ms cubic-bezier(.22,1,.36,1), background-color 160ms ease, box-shadow 160ms ease !important;
    }}
    [data-testid="stMain"] [data-testid="stButton"] button[kind="primary"]:hover,
    [data-testid="stMain"] button[data-testid="baseButton-primary"]:hover,
    [data-testid="stMain"] button[data-testid="stBaseButton-primary"]:hover,
    [data-testid="stMain"] [data-testid="stFormSubmitButton"] button:hover {{
        background: var(--teal-hover) !important;
        color: #FFFFFF !important;
        transform: translateY(-1px);
        box-shadow: 0 12px 24px rgba(15, 123, 108, 0.34) !important;
    }}
    [data-testid="stMain"] button[kind="primary"] *,
    [data-testid="stMain"] button[kind="primary"]:hover *,
    [data-testid="stMain"] button[data-testid="baseButton-primary"] *,
    [data-testid="stMain"] button[data-testid="baseButton-primary"]:hover *,
    [data-testid="stMain"] button[data-testid="stBaseButton-primary"] *,
    [data-testid="stMain"] button[data-testid="stBaseButton-primary"]:hover *,
    [data-testid="stMain"] [data-testid="stFormSubmitButton"] button *,
    [data-testid="stMain"] [data-testid="stFormSubmitButton"] button:hover * {{
        color: #FFFFFF !important;
    }}

    /* Off-White Inputs & Crisp Selectboxes */
    .stApp [data-testid="stTextInput"] input,
    .stApp [data-testid="stTextArea"] textarea,
    .stApp [data-testid="stNumberInput"] input,
    .stApp [data-baseweb="base-input"],
    .stApp [data-baseweb="input"] {{
        background: var(--offwhite) !important;
        background-color: var(--offwhite) !important;
        color: var(--ink) !important;
        -webkit-text-fill-color: var(--ink) !important;
        border: 1.5px solid var(--border) !important;
        border-radius: 14px !important;
        font-size: 13.5px !important;
    }}
    .stApp [data-testid="stTextInput"] input,
    .stApp [data-testid="stTextArea"] textarea,
    .stApp [data-testid="stNumberInput"] input {{
        padding: 10px 14px !important;
        min-height: 44px !important;
    }}
    .stApp [data-baseweb="base-input"] > input,
    .stApp [data-baseweb="input"] > input {{
        background: transparent !important;
        border: none !important;
        color: var(--ink) !important;
        -webkit-text-fill-color: var(--ink) !important;
    }}
    [data-testid="stTextInput"] input::placeholder,
    [data-testid="stTextArea"] textarea::placeholder {{
        color: var(--slate) !important;
        -webkit-text-fill-color: var(--slate) !important;
        opacity: 1 !important;
    }}
    [data-testid="stTextInput"] input:focus,
    [data-testid="stTextArea"] textarea:focus {{
        background: #FFFFFF !important;
        border-color: var(--teal) !important;
        box-shadow: 0 0 0 3px var(--primary-soft) !important;
    }}

    .stApp [data-testid="stSelectbox"] > div > div,
    .stApp [data-testid="stSelectbox"] [data-baseweb="select"],
    .stApp [data-testid="stSelectbox"] [data-baseweb="select"] > div,
    .stApp [data-testid="stMultiSelect"] [data-baseweb="select"] > div,
    [data-baseweb="select"] > div {{
        background: var(--offwhite) !important;
        background-color: var(--offwhite) !important;
        border: 1.5px solid var(--border) !important;
        border-radius: 14px !important;
        min-height: 44px !important;
        color: var(--ink) !important;
        -webkit-text-fill-color: var(--ink) !important;
        box-shadow: none !important;
    }}
    .stApp [data-testid="stSelectbox"] [data-baseweb="select"] > div:hover,
    [data-baseweb="select"] > div:hover {{
        background: #FFFFFF !important;
        border-color: var(--teal) !important;
    }}
    .stApp [data-baseweb="select"] > div > div,
    .stApp [data-baseweb="select"] [role="combobox"],
    .stApp [data-baseweb="select"] span,
    .stApp [data-baseweb="select"] input,
    [data-baseweb="select"] > div > div,
    [data-baseweb="select"] span {{
        background: transparent !important;
        background-color: transparent !important;
        border: none !important;
        color: var(--ink) !important;
        -webkit-text-fill-color: var(--ink) !important;
    }}
    [data-baseweb="select"] svg {{
        background: transparent !important;
        color: var(--ink) !important;
        fill: var(--ink) !important;
    }}
    [data-baseweb="popover"],
    [data-baseweb="popover"] > div,
    [data-testid="stPopoverBody"],
    [data-testid="stSelectboxVirtualDropdown"],
    [data-baseweb="menu"],
    [role="listbox"] {{
        background: #FFFFFF !important;
        background-color: #FFFFFF !important;
        color: var(--ink) !important;
        -webkit-text-fill-color: var(--ink) !important;
        border: 1.5px solid var(--border) !important;
        border-radius: 16px !important;
        box-shadow: var(--shadow-card) !important;
    }}
    [data-testid="stPopoverBody"] *,
    [data-baseweb="popover"] *,
    [data-testid="stSelectboxVirtualDropdown"] *,
    [role="listbox"] *,
    [role="option"],
    [role="option"] *,
    [data-baseweb="menu-item"],
    [data-baseweb="menu-item"] * {{
        color: var(--ink) !important;
        -webkit-text-fill-color: var(--ink) !important;
    }}
    [data-baseweb="menu-item"],
    [role="option"],
    [data-baseweb="menu"] li {{
        background: transparent !important;
        background-color: transparent !important;
        color: var(--ink) !important;
        -webkit-text-fill-color: var(--ink) !important;
    }}
    [data-baseweb="menu-item"]:hover,
    [data-baseweb="menu-item"][aria-selected="true"],
    [role="option"]:hover,
    [role="option"][aria-selected="true"],
    [role="option"][data-highlighted="true"] {{
        background: var(--primary-soft) !important;
        background-color: var(--primary-soft) !important;
        color: var(--ink) !important;
        -webkit-text-fill-color: var(--ink) !important;
    }}

    /* Segmented Control Pill Tabs */
    [data-testid="stButtonGroup"],
    [data-testid="stSegmentedControl"],
    [data-testid="stSegmentedControl"] [data-baseweb="button-group"],
    [data-testid="stButtonGroup"] [data-baseweb="button-group"] {{
        background: var(--offwhite) !important;
        border: 1.5px solid var(--border) !important;
        border-radius: 9999px !important;
        padding: 4px !important;
        gap: 4px !important;
    }}
    [data-testid="stButtonGroup"] button,
    [data-testid="stSegmentedControl"] button,
    button[kind="segmented_control"],
    button[data-testid="stBaseButton-segmented_control"],
    button[data-testid="baseButton-segmented_control"] {{
        background: transparent !important;
        color: var(--slate) !important;
        border: 1px solid transparent !important;
        border-radius: 9999px !important;
        box-shadow: none !important;
        font-weight: 600 !important;
        min-height: 36px !important;
    }}
    [data-testid="stButtonGroup"] button *,
    [data-testid="stSegmentedControl"] button *,
    button[kind="segmented_control"] *,
    button[data-testid="stBaseButton-segmented_control"] * {{
        color: var(--slate) !important;
    }}
    [data-testid="stButtonGroup"] button:hover,
    [data-testid="stSegmentedControl"] button:hover,
    button[kind="segmented_control"]:hover,
    button[data-testid="stBaseButton-segmented_control"]:hover {{
        background: #FFFFFF !important;
        color: var(--ink) !important;
    }}
    [data-testid="stButtonGroup"] button:hover *,
    [data-testid="stSegmentedControl"] button:hover * {{
        color: var(--ink) !important;
    }}
    [data-testid="stButtonGroup"] button[aria-pressed="true"],
    [data-testid="stButtonGroup"] button[aria-checked="true"],
    [data-testid="stSegmentedControl"] button[aria-pressed="true"],
    [data-testid="stSegmentedControl"] button[kind="active"],
    [data-testid="stButtonGroup"] button[kind="segmented_controlActive"],
    [data-testid="stSegmentedControl"] button[kind="segmented_controlActive"],
    button[kind="segmented_controlActive"],
    button[data-testid="stBaseButton-segmented_controlActive"],
    button[data-testid="baseButton-segmented_controlActive"] {{
        background: var(--navy-900) !important;
        color: #FFFFFF !important;
        border: 1px solid transparent !important;
        font-weight: 600 !important;
        box-shadow: 0 3px 10px rgba(11, 37, 69, 0.20) !important;
    }}
    [data-testid="stButtonGroup"] button[aria-pressed="true"] *,
    [data-testid="stButtonGroup"] button[aria-checked="true"] *,
    [data-testid="stSegmentedControl"] button[aria-pressed="true"] *,
    [data-testid="stButtonGroup"] button[kind="segmented_controlActive"] *,
    [data-testid="stButtonGroup"] button[kind="segmented_controlActive"]:hover,
    [data-testid="stButtonGroup"] button[kind="segmented_controlActive"]:hover *,
    button[kind="segmented_controlActive"] *,
    button[data-testid="stBaseButton-segmented_controlActive"] *,
    button[kind="segmented_controlActive"]:hover,
    button[kind="segmented_controlActive"]:hover * {{
        color: #FFFFFF !important;
    }}

    /* File Uploader */
    [data-testid="stFileUploader"],
    [data-testid="stFileUploaderDropzone"] {{
        background: var(--offwhite) !important;
        border: 1.5px dashed var(--border-strong) !important;
        border-radius: 16px !important;
        color: var(--ink) !important;
    }}
    [data-testid="stFileUploaderDropzone"] *,
    [data-testid="stFileUploaderFile"],
    [data-testid="stFileUploaderFile"] * {{
        color: var(--ink) !important;
    }}
    [data-testid="stFileUploaderFile"] {{
        background: #FFFFFF !important;
        border: 1px solid var(--border) !important;
        border-radius: 12px !important;
        padding: 6px 10px !important;
    }}
    [data-testid="stFileUploaderDropzone"] small,
    [data-testid="stFileUploaderFile"] small {{
        color: var(--slate) !important;
    }}
    [data-testid="stFileUploaderDropzone"] button {{
        background: #FFFFFF !important;
        color: var(--ink) !important;
        border: 1.5px solid var(--border-strong) !important;
        border-radius: 9999px !important;
        min-height: 40px !important;
    }}
    [data-testid="stFileUploaderDropzone"] button:hover {{
        background: var(--primary-soft) !important;
        border-color: var(--teal) !important;
    }}

    [data-testid="stVerticalBlockBorderWrapper"] [data-testid="stCheckbox"] label *,
    [data-testid="stVerticalBlockBorderWrapper"] [data-testid="stToggle"] label *,
    [data-testid="stVerticalBlockBorderWrapper"] [data-testid="stRadio"] label * {{
        color: var(--ink) !important;
    }}
    [data-testid="stMain"] [data-testid="stButton"] button:disabled,
    [data-testid="stMain"] [data-testid="stButton"] button[kind="primary"]:disabled,
    [data-testid="stMain"] button[data-testid="baseButton-primary"]:disabled,
    [data-testid="stMain"] button[data-testid="stBaseButton-primary"]:disabled {{
        background: var(--offwhite) !important;
        color: var(--slate) !important;
        border: 1px solid var(--border) !important;
        opacity: 0.72 !important;
        box-shadow: none !important;
        cursor: not-allowed !important;
    }}
    [data-testid="stMain"] [data-testid="stButton"] button:disabled *,
    [data-testid="stMain"] [data-testid="stButton"] button[kind="primary"]:disabled * {{
        background: transparent !important;
        color: var(--slate) !important;
    }}

    /* Clean Tables with Subtle Row Dividers */
    [data-testid="stDataFrame"] {{
        background: #FFFFFF !important;
        border: 1px solid var(--border) !important;
        border-radius: 16px !important;
        overflow: hidden !important;
        --gdg-bg-cell: #FFFFFF !important;
        --gdg-bg-cell-medium: #F8F6F1 !important;
        --gdg-bg-header: #F8F6F1 !important;
        --gdg-text-dark: #10243E !important;
        --gdg-text-medium: #5B6B7C !important;
        --gdg-text-header: #10243E !important;
        --gdg-border-color: #EBE6DA !important;
    }}
    [data-testid="stElementToolbar"],
    [data-testid="stElementToolbar"] button {{
        background: #FFFFFF !important;
        color: var(--ink) !important;
        border-color: var(--border) !important;
    }}
    [data-testid="stExpander"],
    [data-testid="stExpanderDetails"] {{
        background: #FFFFFF !important;
        border: 1px solid var(--card-border) !important;
        border-radius: 18px !important;
        color: var(--ink) !important;
    }}
    [data-testid="stExpander"] summary,
    [data-testid="stExpander"] summary * {{
        color: var(--ink) !important;
    }}
    [data-testid="stExpander"] summary:hover {{
        background: var(--offwhite) !important;
    }}
    [data-testid="stAlert"],
    [data-testid="stAlertContainer"],
    [data-testid="stAlert"] > div,
    [data-testid="stAlertContainer"] > div,
    [data-baseweb="notification"],
    [role="alert"] {{
        background: #FDF7EA !important;
        border: 1px solid rgba(227, 181, 91, 0.65) !important;
        border-left: 4px solid var(--gold) !important;
        color: var(--ink) !important;
        border-radius: 16px !important;
    }}
    [data-testid="stAlert"] *,
    [data-testid="stAlertContainer"] *,
    [data-baseweb="notification"] *,
    [role="alert"] * {{
        color: var(--ink) !important;
    }}
    [data-testid="stToast"] {{
        background: #FFFFFF !important;
        color: var(--ink) !important;
        border: 1px solid var(--border) !important;
        box-shadow: var(--shadow-card) !important;
    }}
    [data-testid="stTooltipContent"],
    [role="tooltip"] {{
        background: #FFFFFF !important;
        color: var(--ink) !important;
        border: 1px solid var(--border) !important;
    }}
    [data-testid="stCodeBlock"],
    [data-testid="stJson"],
    [data-testid="stCodeBlock"] pre,
    [data-testid="stJson"] pre {{
        background: var(--offwhite) !important;
        color: var(--ink) !important;
        border: 1px solid var(--border) !important;
        border-radius: 12px !important;
    }}
    [data-testid="stJson"] * {{
        color: var(--ink) !important;
    }}
    [data-testid="stProgress"] > div > div > div {{
        background: linear-gradient(90deg, var(--teal), var(--gold)) !important;
    }}

    /* Scan Stage & Skeleton Shimmer */
    .ds-scan-stage {{
        position: relative;
        overflow: hidden;
        border-radius: 18px;
        border: 1.5px solid rgba(227, 181, 91, 0.45);
        background: #FFFFFF;
        color: var(--ink);
        padding: 16px;
        box-shadow: var(--shadow-card);
    }}
    .ds-scan-line {{
        position: absolute;
        left: 0;
        right: 0;
        top: 0;
        height: 2px;
        background: linear-gradient(90deg, transparent, var(--gold), transparent);
        animation: dsScanBeam 1.9s ease-in-out infinite;
        pointer-events: none;
    }}
    .ds-skeleton {{
        height: 14px;
        border-radius: 6px;
        background: linear-gradient(90deg, var(--offwhite) 25%, var(--border) 50%, var(--offwhite) 75%);
        background-size: 200% 100%;
        animation: dsShimmer 1.3s infinite linear;
    }}

    [data-testid="stSidebar"] [data-testid="stTooltipHoverTarget"],
    [data-testid="stSidebar"] [data-testid="stTooltipIcon"],
    [data-testid="stSidebar"] button[data-testid="stWidgetLabelHelp"],
    [data-testid="stStatusWidget"] {{
        display: none !important;
    }}
    @media (max-width: 1024px) {{
        [data-testid="stMainBlockContainer"] {{
            padding: 1rem 1rem !important;
        }}
        [data-testid="stVerticalBlockBorderWrapper"] {{
            padding: 18px !important;
            border-radius: 20px !important;
        }}
    }}
    @media (max-width: 768px) {{
        [data-testid="stMainBlockContainer"] {{
            padding: 0.75rem 12px !important;
        }}
        [data-testid="stHorizontalBlock"] {{
            flex-wrap: wrap !important;
        }}
        .ds-ticker-bar {{
            display: none !important;
        }}
    }}
    </style>
    """
    return "\n".join(line.strip() for line in css.strip().splitlines() if line.strip())


def inject_theme_css(is_dark: bool) -> None:
    """Inject cached 3Dulpin design system CSS for the active theme."""
    st.markdown(_build_theme_css(is_dark), unsafe_allow_html=True)
