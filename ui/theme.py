"""Single-source-of-truth Enterprise Design System (Light & Dark CSS tokens + Plotly palette)."""

from __future__ import annotations

from typing import Any, Dict

import streamlit as st

_FONT_STACK = 'ui-sans-serif, system-ui, -apple-system, "Segoe UI", "Inter", Roboto, sans-serif'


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
    """Return consistent transparent Plotly layout + WCAG-legible series palette for Light/Dark."""
    if is_dark:
        colors = ["#0EA5E9", "#22D3EE", "#34D399", "#F5B94C", "#FB7185"]
        text = "#EAF2FF"
        muted = "#8FA3BF"
        grid = "rgba(148, 197, 255, 0.14)"
        hover_bg = "#0D192B"
        hover_border = "rgba(148, 197, 255, 0.28)"
    else:
        colors = ["#0284C7", "#0D9488", "#D97706", "#DC2626"]
        text = "#0B1B33"
        muted = "#51637F"
        grid = "#D5E2F3"
        hover_bg = "#FFFFFF"
        hover_border = "#B8CBE3"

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
        "primary": colors[0],
        "accent": colors[1],
        "warning": "#FACC15" if is_dark else "#EAB308",
        "danger": "#EF4444" if is_dark else "#DC2626",
        "success": "#22C55E" if is_dark else "#16A34A",
        "layout": layout,
    }


@st.cache_data(show_spinner=False)
def _build_theme_css(is_dark: bool) -> str:
    """Build minified CSS block once per theme mode."""
    mode_class = "ds-dark" if is_dark else "ds-light"
    dark_override = (
        """
        --bg-0: #050A14;
        --bg-1: #0B1B2E;
        --bg: #050A14;
        --surface: rgba(13, 25, 43, 0.68);
        --surface-solid: #0D192B;
        --surface-2: #122138;
        --border: rgba(148, 197, 255, 0.14);
        --border-strong: rgba(148, 197, 255, 0.28);
        --text: #EAF2FF;
        --muted: #8FA3BF;
        --primary: #0EA5E9;
        --primary-hover: #38BDF8;
        --primary-text: #38BDF8;
        --on-primary: #05101F;
        --primary-soft: rgba(14, 165, 233, 0.16);
        --accent: #22D3EE;
        --btn-grad: linear-gradient(135deg, #0EA5E9 0%, #22D3EE 100%);
        --success: #22C55E;
        --warning: #FACC15;
        --danger: #EF4444;
        --info: #22D3EE;
        --pill-success-bg: rgba(34, 197, 94, 0.18);
        --pill-success-fg: #4ADE80;
        --pill-warning-bg: rgba(250, 204, 21, 0.18);
        --pill-warning-fg: #FDE047;
        --pill-danger-bg: rgba(239, 68, 68, 0.20);
        --pill-danger-fg: #FCA5A5;
        --pill-info-bg: rgba(34, 211, 238, 0.16);
        --pill-info-fg: #67E8F9;
        --shadow-card: 0 8px 28px rgba(0, 8, 24, 0.45);
        --shadow-hover: 0 14px 36px rgba(0, 8, 24, 0.58);
        --df-bg: #0D192B;
        --df-alt: #122138;
        --df-header: #122138;
        --code-bg: #081221;
        --sb-bg: #070E1B;
        """
        if is_dark
        else ""
    )

    css = f"""
    <link rel="preconnect" href="https://fonts.googleapis.com" crossorigin>
    <link rel="preload" as="style" href="https://fonts.googleapis.com/css2?family=Inter:wght@400;600&display=swap" onload="this.onload=null;this.rel='stylesheet'">
    <style>
    :root {{
        color-scheme: {"dark" if is_dark else "light"};
        --bg-0: #EAF3FF;
        --bg-1: #F5F9FF;
        --bg: #EAF3FF;
        --surface: rgba(255, 255, 255, 0.82);
        --surface-solid: #FFFFFF;
        --surface-2: #F1F6FD;
        --border: #D5E2F3;
        --border-strong: #B8CBE3;
        --text: #0B1B33;
        --muted: #51637F;
        --primary: #0284C7;
        --primary-hover: #0369A1;
        --primary-text: #0369A1;
        --on-primary: #FFFFFF;
        --primary-soft: rgba(2, 132, 199, 0.12);
        --accent: #0D9488;
        --btn-grad: linear-gradient(135deg, #0369A1 0%, #0F766E 100%);
        --success: #16A34A;
        --warning: #EAB308;
        --danger: #DC2626;
        --info: #075985;
        --pill-success-bg: #DCFCE7;
        --pill-success-fg: #166534;
        --pill-warning-bg: #FEF9C3;
        --pill-warning-fg: #854D0E;
        --pill-danger-bg: #FEE2E2;
        --pill-danger-fg: #991B1B;
        --pill-info-bg: #E0F2FE;
        --pill-info-fg: #075985;
        --shadow-card: 0 10px 30px rgba(2, 60, 120, 0.10);
        --shadow-hover: 0 14px 36px rgba(2, 60, 120, 0.14);
        --df-bg: #FFFFFF;
        --df-alt: #F1F6FD;
        --df-header: #EAF3FF;
        --code-bg: #F1F6FD;
        --sb-bg: #F5F9FF;
        {dark_override}
    }}

    /* Global Canvas & System-First Typography */
    html, body, .stApp, [data-testid="stAppViewContainer"], [data-testid="stMain"] {{
        background: linear-gradient(160deg, var(--bg-1) 0%, var(--bg-0) 100%) !important;
        color: var(--text) !important;
        font-family: {_FONT_STACK} !important;
        font-size: 14px;
        line-height: 1.5;
        overflow-x: hidden !important;
        -webkit-font-smoothing: antialiased;
    }}
    [data-testid="stMarkdownContainer"] p,
    [data-testid="stMarkdownContainer"] span,
    [data-testid="stMarkdownContainer"] li,
    [data-testid="stMarkdownContainer"] h1,
    [data-testid="stMarkdownContainer"] h2,
    [data-testid="stMarkdownContainer"] h3,
    [data-testid="stText"],
    [data-testid="stWidgetLabel"] p,
    [data-testid="stWidgetLabel"] span,
    [data-testid="stWidgetLabel"] label,
    [data-testid="stSpinner"] *,
    [data-testid="stCaptionContainer"] {{
        color: var(--text) !important;
        font-family: {_FONT_STACK} !important;
    }}
    code,
    [data-testid="stMarkdownContainer"] code,
    [data-testid="stCaptionContainer"] code {{
        background: var(--code-bg) !important;
        background-color: var(--code-bg) !important;
        color: var(--primary-text) !important;
        border: 1px solid var(--border) !important;
        border-radius: 6px !important;
        padding: 1px 6px !important;
        font-size: 0.88em !important;
    }}
    [data-testid="stCaptionContainer"],
    [data-testid="stCaptionContainer"] *:not(code) {{
        color: var(--muted) !important;
    }}
    [data-testid="collapsedControl"] button,
    [data-testid="stSidebarCollapseButton"] button {{
        color: var(--text) !important;
        background: var(--surface-solid) !important;
        border: 1px solid var(--border) !important;
    }}
    [data-testid="collapsedControl"] svg,
    [data-testid="stSidebarCollapseButton"] svg {{
        fill: var(--text) !important;
        color: var(--text) !important;
    }}

    #MainMenu, footer, [data-testid="stDeployButton"], [data-testid="stToolbarActions"] {{
        display: none !important;
    }}
    header[data-testid="stHeader"] {{
        background: transparent !important;
        height: 2rem !important;
    }}
    [data-testid="stMainBlockContainer"],
    .block-container {{
        max-width: 1280px !important;
        padding: 1.5rem 2rem 3rem 2rem !important;
    }}

    @keyframes dsFadeUp {{
        from {{ opacity: 0; transform: translateY(8px); }}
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
        outline: 2px solid var(--primary) !important;
        outline-offset: 2px !important;
    }}

    /* Sidebar */
    [data-testid="stSidebar"] {{
        background-color: var(--sb-bg) !important;
        border-right: 1px solid var(--border) !important;
    }}
    [data-testid="stSidebar"] > div {{
        padding-top: 1.25rem !important;
    }}
    [data-testid="stSidebar"] hr {{
        border-color: var(--border) !important;
        margin: 14px 0 !important;
    }}
    [data-testid="stSidebar"] [data-testid="stButton"] button {{
        display: flex !important;
        align-items: center !important;
        justify-content: flex-start !important;
        gap: 10px !important;
        width: 100% !important;
        background: transparent !important;
        border: none !important;
        border-left: 3px solid transparent !important;
        border-radius: 10px !important;
        padding: 9px 12px !important;
        color: var(--muted) !important;
        font-size: 14px !important;
        font-weight: 500 !important;
        box-shadow: none !important;
        transition: background-color 160ms ease, color 160ms ease, border-color 160ms ease !important;
    }}
    [data-testid="stSidebar"] [data-testid="stButton"] button:hover {{
        background: var(--surface-2) !important;
        color: var(--text) !important;
        border-color: transparent !important;
        border-left: 3px solid var(--border-strong) !important;
    }}
    [data-testid="stSidebar"] [data-testid="stButton"] button:hover * {{
        color: var(--text) !important;
    }}
    [data-testid="stSidebar"] [data-testid="stButton"] button[kind="primary"],
    [data-testid="stSidebar"] [data-testid="stButton"] button[data-testid="baseButton-primary"],
    [data-testid="stSidebar"] [data-testid="stButton"] button[data-testid="stBaseButton-primary"] {{
        background: var(--primary-soft) !important;
        border: none !important;
        border-left: 3px solid var(--primary) !important;
        color: var(--primary-text) !important;
        font-weight: 600 !important;
    }}
    [data-testid="stSidebar"] [data-testid="stButton"] button[kind="primary"]:hover,
    [data-testid="stSidebar"] [data-testid="stButton"] button[data-testid="baseButton-primary"]:hover,
    [data-testid="stSidebar"] [data-testid="stButton"] button[data-testid="stBaseButton-primary"]:hover {{
        background: var(--primary-soft) !important;
        border-left: 3px solid var(--primary) !important;
        color: var(--text) !important;
    }}
    [data-testid="stSidebar"] [data-testid="stButton"] button[kind="primary"] *,
    [data-testid="stSidebar"] [data-testid="stButton"] button[data-testid="baseButton-primary"] *,
    [data-testid="stSidebar"] [data-testid="stButton"] button[data-testid="stBaseButton-primary"] * {{
        color: var(--primary-text) !important;
        font-weight: 600 !important;
    }}
    [data-testid="stSidebar"] [data-testid="stButton"] button[kind="secondary"] * {{
        color: var(--muted) !important;
    }}
    [data-testid="stSidebar"] [data-testid="stButton"] button[kind="secondary"]:hover * {{
        color: var(--text) !important;
    }}
    [data-testid="stSidebar"] [data-testid="stCheckbox"] label p {{
        font-size: 13px !important;
        color: var(--muted) !important;
    }}

    /* Cards & Metrics (opaque surface-solid for fast GPU rendering without blur/fade lag) */
    [data-testid="stVerticalBlockBorderWrapper"] {{
        background: var(--surface-solid) !important;
        border: 1px solid var(--border) !important;
        border-radius: 14px !important;
        padding: 20px 24px !important;
        box-shadow: var(--shadow-card) !important;
        height: auto !important;
        min-height: 0 !important;
        overflow: visible !important;
        transition: border-color 140ms ease, box-shadow 140ms ease !important;
    }}
    [data-testid="stVerticalBlockBorderWrapper"]:hover {{
        border-color: var(--border-strong) !important;
        box-shadow: var(--shadow-hover) !important;
    }}
    [data-testid="stVerticalBlockBorderWrapper"] > div {{
        height: auto !important;
        overflow: visible !important;
    }}

    [data-testid="stColumn"]:nth-child(1) [data-testid="stVerticalBlockBorderWrapper"] {{ animation-delay: 0ms; }}
    [data-testid="stColumn"]:nth-child(2) [data-testid="stVerticalBlockBorderWrapper"] {{ animation-delay: 40ms; }}
    [data-testid="stColumn"]:nth-child(3) [data-testid="stVerticalBlockBorderWrapper"] {{ animation-delay: 80ms; }}
    [data-testid="stColumn"]:nth-child(4) [data-testid="stVerticalBlockBorderWrapper"] {{ animation-delay: 120ms; }}
    [data-testid="stColumn"]:nth-child(5) [data-testid="stVerticalBlockBorderWrapper"] {{ animation-delay: 160ms; }}

    [data-testid="stMetric"] {{
        background: var(--surface-solid) !important;
        border: 1px solid var(--border) !important;
        border-radius: 14px !important;
        padding: 16px 20px !important;
    }}
    [data-testid="stMetricLabel"] *,
    [data-testid="stMetricDelta"] {{
        color: var(--muted) !important;
    }}
    [data-testid="stMetricValue"] {{
        color: var(--text) !important;
    }}

    .ds-kpi-label {{
        font-size: 12px;
        font-weight: 600;
        text-transform: uppercase;
        letter-spacing: 0.04em;
        color: var(--muted);
    }}
    .ds-kpi-val {{
        font-size: 28px;
        font-weight: 600;
        color: var(--text);
        line-height: 1.15;
        margin-top: 8px;
        font-variant-numeric: tabular-nums;
        animation: dsCountFade 240ms ease-out both;
    }}
    .ds-section-title {{
        font-size: 16px;
        font-weight: 600;
        color: var(--text);
        margin: 0 0 2px 0;
    }}
    .ds-page-title {{
        font-size: 28px;
        font-weight: 600;
        letter-spacing: -0.02em;
        color: var(--text);
        line-height: 1.2;
        margin: 0;
    }}
    .ds-subtitle {{
        font-size: 14px;
        font-weight: 400;
        color: var(--muted);
        margin: 4px 0 0 0;
    }}

    /* High-Contrast Semantic Pills (WCAG AA compliant in Light & Dark) */
    .ds-pill {{
        display: inline-flex;
        align-items: center;
        gap: 5px;
        padding: 3px 10px;
        border-radius: 9999px;
        font-size: 12px;
        font-weight: 600;
        background: var(--surface-2);
        color: var(--muted);
        white-space: nowrap;
    }}
    .ds-pill.success {{ background: var(--pill-success-bg); color: var(--pill-success-fg); }}
    .ds-pill.warning {{ background: var(--pill-warning-bg); color: var(--pill-warning-fg); }}
    .ds-pill.danger  {{ background: var(--pill-danger-bg);  color: var(--pill-danger-fg); }}
    .ds-pill.info    {{ background: var(--pill-info-bg);    color: var(--pill-info-fg); }}
    .ds-pill.primary {{ background: var(--primary-soft); color: var(--primary-text); }}

    /* Main Content Buttons (explicit text + child span colors in idle, hover & focus for Dark/Light) */
    [data-testid="stMain"] [data-testid="stButton"] button:not([kind="primary"]):not([kind="segmented_control"]):not([kind="segmented_controlActive"]),
    [data-testid="stMain"] [data-testid="stDownloadButton"] button,
    [data-testid="stMain"] [data-testid="stPopover"] button,
    [data-testid="stMain"] button[data-testid="baseButton-secondary"],
    [data-testid="stMain"] button[data-testid="stBaseButton-secondary"] {{
        background: var(--surface-2) !important;
        color: var(--text) !important;
        border: 1px solid var(--border-strong) !important;
        border-radius: 10px !important;
        font-weight: 500 !important;
        font-size: 13px !important;
        padding: 7px 14px !important;
        box-shadow: none !important;
        transition: background-color 120ms ease, border-color 120ms ease, color 120ms ease !important;
    }}
    [data-testid="stMain"] [data-testid="stButton"] button:not([kind="primary"]):not([kind="segmented_control"]):not([kind="segmented_controlActive"]) *,
    [data-testid="stMain"] [data-testid="stDownloadButton"] button *,
    [data-testid="stMain"] [data-testid="stPopover"] button *,
    [data-testid="stMain"] button[data-testid="baseButton-secondary"] *,
    [data-testid="stMain"] button[data-testid="stBaseButton-secondary"] * {{
        color: var(--text) !important;
    }}
    [data-testid="stMain"] [data-testid="stButton"] button:not([kind="primary"]):not([kind="segmented_control"]):not([kind="segmented_controlActive"]):hover,
    [data-testid="stMain"] [data-testid="stDownloadButton"] button:hover,
    [data-testid="stMain"] [data-testid="stPopover"] button:hover,
    [data-testid="stMain"] button[data-testid="baseButton-secondary"]:hover,
    [data-testid="stMain"] button[data-testid="stBaseButton-secondary"]:hover,
    [data-testid="stMain"] [data-testid="stPopover"] button:focus {{
        background: var(--primary-soft) !important;
        border-color: var(--primary) !important;
        color: var(--text) !important;
    }}
    [data-testid="stMain"] [data-testid="stButton"] button:not([kind="primary"]):not([kind="segmented_control"]):not([kind="segmented_controlActive"]):hover *,
    [data-testid="stMain"] [data-testid="stDownloadButton"] button:hover *,
    [data-testid="stMain"] [data-testid="stPopover"] button:hover * {{
        color: var(--text) !important;
    }}
    [data-testid="stMain"] [data-testid="stButton"] button[kind="primary"],
    [data-testid="stMain"] button[data-testid="baseButton-primary"],
    [data-testid="stMain"] button[data-testid="stBaseButton-primary"],
    [data-testid="stMain"] [data-testid="stFormSubmitButton"] button {{
        background: var(--btn-grad) !important;
        color: var(--on-primary) !important;
        border: none !important;
        font-weight: 600 !important;
        box-shadow: 0 6px 18px var(--primary-soft) !important;
    }}
    [data-testid="stMain"] [data-testid="stButton"] button[kind="primary"]:hover,
    [data-testid="stMain"] button[data-testid="baseButton-primary"]:hover,
    [data-testid="stMain"] button[data-testid="stBaseButton-primary"]:hover,
    [data-testid="stMain"] [data-testid="stFormSubmitButton"] button:hover {{
        filter: brightness(1.07);
        background: var(--btn-grad) !important;
        color: var(--on-primary) !important;
    }}
    [data-testid="stMain"] button[kind="primary"] *,
    [data-testid="stMain"] button[kind="primary"]:hover *,
    [data-testid="stMain"] button[data-testid="baseButton-primary"] *,
    [data-testid="stMain"] button[data-testid="baseButton-primary"]:hover *,
    [data-testid="stMain"] button[data-testid="stBaseButton-primary"] *,
    [data-testid="stMain"] button[data-testid="stBaseButton-primary"]:hover *,
    [data-testid="stMain"] [data-testid="stFormSubmitButton"] button *,
    [data-testid="stMain"] [data-testid="stFormSubmitButton"] button:hover * {{
        color: var(--on-primary) !important;
    }}

    /* Inputs, Selectbox, Popovers & Dropdown Menus */
    .stApp [data-testid="stTextInput"] input,
    .stApp [data-testid="stTextArea"] textarea,
    .stApp [data-testid="stNumberInput"] input,
    .stApp [data-baseweb="base-input"],
    .stApp [data-baseweb="input"] {{
        background: var(--surface-solid) !important;
        background-color: var(--surface-solid) !important;
        color: var(--text) !important;
        -webkit-text-fill-color: var(--text) !important;
        border: 1px solid var(--border-strong) !important;
        border-radius: 10px !important;
        font-size: 13px !important;
    }}
    .stApp [data-testid="stTextInput"] input,
    .stApp [data-testid="stTextArea"] textarea,
    .stApp [data-testid="stNumberInput"] input {{
        padding: 8px 12px !important;
    }}
    .stApp [data-baseweb="base-input"] > input,
    .stApp [data-baseweb="input"] > input {{
        background: transparent !important;
        border: none !important;
        color: var(--text) !important;
        -webkit-text-fill-color: var(--text) !important;
    }}
    [data-testid="stTextInput"] input::placeholder,
    [data-testid="stTextArea"] textarea::placeholder {{
        color: var(--muted) !important;
        -webkit-text-fill-color: var(--muted) !important;
        opacity: 1 !important;
    }}
    [data-testid="stTextInput"] input:focus,
    [data-testid="stTextArea"] textarea:focus {{
        border-color: var(--primary) !important;
        box-shadow: 0 0 0 3px var(--primary-soft) !important;
    }}

    .stApp [data-testid="stSelectbox"] > div > div,
    .stApp [data-testid="stSelectbox"] [data-baseweb="select"],
    .stApp [data-testid="stSelectbox"] [data-baseweb="select"] > div,
    .stApp [data-testid="stMultiSelect"] [data-baseweb="select"] > div,
    [data-baseweb="select"] > div {{
        background: var(--surface-solid) !important;
        background-color: var(--surface-solid) !important;
        border: 1px solid var(--border-strong) !important;
        border-radius: 10px !important;
        min-height: 40px !important;
        color: var(--text) !important;
        -webkit-text-fill-color: var(--text) !important;
        box-shadow: none !important;
    }}
    .stApp [data-testid="stSelectbox"] [data-baseweb="select"] > div:hover,
    [data-baseweb="select"] > div:hover {{
        background: var(--surface-2) !important;
        background-color: var(--surface-2) !important;
        border-color: var(--primary) !important;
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
        color: var(--text) !important;
        -webkit-text-fill-color: var(--text) !important;
    }}
    [data-baseweb="select"] svg {{
        background: transparent !important;
        color: var(--text) !important;
        fill: var(--text) !important;
    }}
    [data-baseweb="popover"],
    [data-baseweb="popover"] > div,
    [data-testid="stPopoverBody"],
    [data-testid="stSelectboxVirtualDropdown"],
    [data-baseweb="menu"],
    [role="listbox"] {{
        background: var(--surface-solid) !important;
        background-color: var(--surface-solid) !important;
        color: var(--text) !important;
        -webkit-text-fill-color: var(--text) !important;
        border: 1px solid var(--border-strong) !important;
        border-radius: 12px !important;
    }}
    [data-testid="stPopoverBody"] *,
    [data-baseweb="popover"] *,
    [data-testid="stSelectboxVirtualDropdown"] *,
    [role="listbox"] *,
    [role="option"],
    [role="option"] *,
    [data-baseweb="menu-item"],
    [data-baseweb="menu-item"] * {{
        color: var(--text) !important;
        -webkit-text-fill-color: var(--text) !important;
    }}
    [data-baseweb="menu-item"],
    [role="option"],
    [data-baseweb="menu"] li {{
        background: transparent !important;
        background-color: transparent !important;
        color: var(--text) !important;
        -webkit-text-fill-color: var(--text) !important;
    }}
    [data-baseweb="menu-item"]:hover,
    [data-baseweb="menu-item"][aria-selected="true"],
    [role="option"]:hover,
    [role="option"][aria-selected="true"],
    [role="option"][data-highlighted="true"] {{
        background: var(--primary-soft) !important;
        background-color: var(--primary-soft) !important;
        color: var(--text) !important;
        -webkit-text-fill-color: var(--text) !important;
    }}
    [data-baseweb="menu-item"]:hover *,
    [role="option"]:hover *,
    [role="option"][aria-selected="true"] * {{
        color: var(--text) !important;
        -webkit-text-fill-color: var(--text) !important;
    }}

    /* Segmented Control (Streamlit stButtonGroup / baseweb button-group / segmented_control) */
    [data-testid="stButtonGroup"],
    [data-testid="stSegmentedControl"],
    [data-testid="stSegmentedControl"] [data-baseweb="button-group"],
    [data-testid="stButtonGroup"] [data-baseweb="button-group"] {{
        background: var(--surface-2) !important;
        border: 1px solid var(--border-strong) !important;
        border-radius: 10px !important;
        padding: 3px !important;
        gap: 3px !important;
    }}
    [data-testid="stButtonGroup"] button,
    [data-testid="stSegmentedControl"] button,
    button[kind="segmented_control"],
    button[data-testid="stBaseButton-segmented_control"],
    button[data-testid="baseButton-segmented_control"] {{
        background: transparent !important;
        background-color: transparent !important;
        color: var(--muted) !important;
        border: 1px solid transparent !important;
        border-radius: 8px !important;
        box-shadow: none !important;
        font-weight: 500 !important;
    }}
    [data-testid="stButtonGroup"] button *,
    [data-testid="stSegmentedControl"] button *,
    button[kind="segmented_control"] *,
    button[data-testid="stBaseButton-segmented_control"] * {{
        color: var(--muted) !important;
    }}
    [data-testid="stButtonGroup"] button:hover,
    [data-testid="stSegmentedControl"] button:hover,
    button[kind="segmented_control"]:hover,
    button[data-testid="stBaseButton-segmented_control"]:hover {{
        background: var(--primary-soft) !important;
        background-color: var(--primary-soft) !important;
        border-color: var(--primary) !important;
        color: var(--text) !important;
    }}
    [data-testid="stButtonGroup"] button:hover *,
    [data-testid="stSegmentedControl"] button:hover *,
    button[kind="segmented_control"]:hover *,
    button[data-testid="stBaseButton-segmented_control"]:hover * {{
        color: var(--text) !important;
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
        background: var(--btn-grad) !important;
        color: var(--on-primary) !important;
        border: 1px solid transparent !important;
        font-weight: 600 !important;
        box-shadow: 0 2px 8px var(--primary-soft) !important;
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
        color: var(--on-primary) !important;
    }}

    [data-baseweb="tab-list"] {{
        border-bottom: 1px solid var(--border) !important;
        gap: 6px !important;
    }}
    [data-baseweb="tab"] {{
        color: var(--muted) !important;
        background: transparent !important;
    }}
    [data-baseweb="tab"]:hover {{
        color: var(--text) !important;
    }}
    [data-baseweb="tab"][aria-selected="true"] {{
        color: var(--primary-text) !important;
        font-weight: 600 !important;
    }}

    /* File Uploader */
    [data-testid="stFileUploader"],
    [data-testid="stFileUploaderDropzone"] {{
        background: var(--surface-2) !important;
        border: 1.5px dashed var(--border-strong) !important;
        border-radius: 12px !important;
        color: var(--text) !important;
    }}
    [data-testid="stFileUploaderDropzone"] *,
    [data-testid="stFileUploaderFile"],
    [data-testid="stFileUploaderFile"] * {{
        color: var(--text) !important;
    }}
    [data-testid="stFileUploaderFile"] {{
        background: var(--surface-solid) !important;
        border: 1px solid var(--border) !important;
        border-radius: 10px !important;
        padding: 6px 10px !important;
    }}
    [data-testid="stFileUploaderDropzone"] small,
    [data-testid="stFileUploaderFile"] small {{
        color: var(--muted) !important;
    }}
    [data-testid="stFileUploaderDropzone"] button {{
        background: var(--surface-solid) !important;
        color: var(--text) !important;
        border: 1px solid var(--border-strong) !important;
        border-radius: 9px !important;
    }}
    [data-testid="stFileUploaderDropzone"] button:hover {{
        background: var(--primary-soft) !important;
        border-color: var(--primary) !important;
        color: var(--text) !important;
    }}
    [data-testid="stFileUploaderDropzone"] button:hover * {{
        color: var(--text) !important;
    }}
    [data-testid="stCheckbox"] label,
    [data-testid="stCheckbox"] label *,
    [data-testid="stToggle"] label,
    [data-testid="stToggle"] label *,
    [data-testid="stRadio"] label,
    [data-testid="stRadio"] label * {{
        color: var(--text) !important;
    }}
    [data-testid="stMain"] [data-testid="stButton"] button:disabled,
    [data-testid="stMain"] [data-testid="stButton"] button[kind="primary"]:disabled,
    [data-testid="stMain"] button[data-testid="baseButton-primary"]:disabled,
    [data-testid="stMain"] button[data-testid="stBaseButton-primary"]:disabled {{
        background: var(--surface-2) !important;
        background-color: var(--surface-2) !important;
        color: var(--muted) !important;
        border: 1px solid var(--border) !important;
        opacity: 0.72 !important;
        box-shadow: none !important;
        cursor: not-allowed !important;
    }}
    [data-testid="stMain"] [data-testid="stButton"] button:disabled *,
    [data-testid="stMain"] [data-testid="stButton"] button[kind="primary"]:disabled * {{
        background: transparent !important;
        background-color: transparent !important;
        color: var(--muted) !important;
    }}
    [data-testid="stExpander"] summary:hover {{
        background: var(--surface-2) !important;
    }}

    /* DataFrame, Alerts, Toasts, Tooltips, Code/JSON, Progress */
    [data-testid="stDataFrame"] {{
        background: var(--df-bg) !important;
        border: 1px solid var(--border-strong) !important;
        border-radius: 12px !important;
        overflow: hidden !important;
        --gdg-bg-cell: var(--df-bg) !important;
        --gdg-bg-cell-medium: var(--df-alt) !important;
        --gdg-bg-header: var(--df-header) !important;
        --gdg-text-dark: var(--text) !important;
        --gdg-text-medium: var(--muted) !important;
        --gdg-text-header: var(--text) !important;
        --gdg-border-color: var(--border) !important;
    }}
    {"[data-testid='stDataFrame'] canvas { filter: invert(0.94) hue-rotate(180deg) saturate(1.1); }" if not is_dark else ""}
    [data-testid="stElementToolbar"],
    [data-testid="stElementToolbar"] button {{
        background: var(--surface-solid) !important;
        color: var(--text) !important;
        border-color: var(--border) !important;
    }}
    [data-testid="stExpander"],
    [data-testid="stExpanderDetails"] {{
        background: var(--surface-solid) !important;
        border: 1px solid var(--border) !important;
        border-radius: 12px !important;
        color: var(--text) !important;
    }}
    [data-testid="stExpander"] summary,
    [data-testid="stExpander"] summary * {{
        color: var(--text) !important;
    }}
    [data-testid="stAlert"],
    [data-testid="stAlertContainer"],
    [data-testid="stAlert"] > div,
    [data-testid="stAlertContainer"] > div,
    [data-baseweb="notification"],
    [role="alert"] {{
        background: var(--surface-2) !important;
        background-color: var(--surface-2) !important;
        border: 1px solid var(--border-strong) !important;
        border-left: 4px solid var(--primary) !important;
        color: var(--text) !important;
        border-radius: 12px !important;
    }}
    [data-testid="stAlert"] *,
    [data-testid="stAlertContainer"] *,
    [data-baseweb="notification"] *,
    [role="alert"] * {{
        color: var(--text) !important;
    }}
    [data-testid="stToast"] {{
        background: var(--surface-solid) !important;
        color: var(--text) !important;
        border: 1px solid var(--border) !important;
        box-shadow: var(--shadow-card) !important;
    }}
    [data-testid="stTooltipContent"],
    [role="tooltip"] {{
        background: var(--surface-solid) !important;
        color: var(--text) !important;
        border: 1px solid var(--border) !important;
    }}
    [data-testid="stCodeBlock"],
    [data-testid="stJson"],
    [data-testid="stCodeBlock"] pre,
    [data-testid="stJson"] pre {{
        background: var(--code-bg) !important;
        color: var(--text) !important;
        border: 1px solid var(--border) !important;
        border-radius: 10px !important;
    }}
    [data-testid="stJson"] * {{
        color: var(--text) !important;
    }}
    [data-testid="stProgress"] > div > div > div {{
        background: linear-gradient(90deg, var(--primary), var(--accent)) !important;
    }}

    /* Scan Stage & Skeleton Shimmer */
    .ds-scan-stage {{
        position: relative;
        overflow: hidden;
        border-radius: 14px;
        border: 1px solid var(--border);
        background: var(--surface-2);
        padding: 12px;
    }}
    .ds-scan-line {{
        position: absolute;
        left: 0;
        right: 0;
        top: 0;
        height: 2px;
        background: linear-gradient(90deg, transparent, var(--primary), transparent);
        animation: dsScanBeam 1.9s ease-in-out infinite;
        pointer-events: none;
    }}
    .ds-skeleton {{
        height: 14px;
        border-radius: 6px;
        background: linear-gradient(90deg, var(--surface-2) 25%, var(--border) 50%, var(--surface-2) 75%);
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
            padding: 1.25rem 1rem !important;
        }}
        [data-testid="stVerticalBlockBorderWrapper"] {{
            padding: 16px !important;
        }}
    }}
    @media (max-width: 768px) {{
        [data-testid="stMainBlockContainer"] {{
            padding: 0.75rem 12px !important;
        }}
        [data-testid="stHorizontalBlock"] {{
            flex-wrap: wrap !important;
        }}
    }}
    </style>
    """
    _ = mode_class
    return "\n".join(line.strip() for line in css.strip().splitlines() if line.strip())


def inject_theme_css(is_dark: bool) -> None:
    """Inject cached enterprise design system CSS for the active theme."""
    st.markdown(_build_theme_css(is_dark), unsafe_allow_html=True)
