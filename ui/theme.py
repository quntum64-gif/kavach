"""Single-source-of-truth Swiss Slate & Royal Cobalt Design System (Newsreader + Plus Jakarta Sans, light theme)."""

from __future__ import annotations

from typing import Any, Dict

import streamlit as st

_FONT_DISPLAY = '"Newsreader", "Playfair Display", Georgia, serif'
_FONT_STACK = '"Plus Jakarta Sans", "Inter", system-ui, -apple-system, "Segoe UI", sans-serif'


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


def get_plotly_theme(is_dark: bool = False) -> Dict[str, Any]:
    """Return crisp light Plotly layout for bordered cards on warm porcelain canvas."""
    _ = is_dark
    colors = ["#1D4ED8", "#B45309", "#182230", "#B91C1C", "#4B5563"]
    text = "#111827"
    muted = "#4B5563"
    grid = "#E5E7EB"

    layout: Dict[str, Any] = {
        "paper_bgcolor": "rgba(0,0,0,0)",
        "plot_bgcolor": "rgba(0,0,0,0)",
        "font": {"family": _FONT_STACK, "color": text, "size": 12},
        "hoverlabel": {
            "bgcolor": "#FFFFFF",
            "bordercolor": "#C9CDD6",
            "font": {"family": _FONT_STACK, "color": text, "size": 12},
        },
        "xaxis": {
            "gridcolor": grid,
            "zerolinecolor": grid,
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
        "primary": "#1D4ED8",
        "accent": "#B45309",
        "warning": "#B45309",
        "danger": "#B91C1C",
        "success": "#15803D",
        "layout": layout,
    }


@st.cache_data(show_spinner=False)
def _build_theme_css(is_dark: bool = False) -> str:
    """Build single light-theme Swiss Slate & Cobalt CSS using :root custom properties."""
    _ = is_dark
    css = f"""
    <link rel="preconnect" href="https://fonts.googleapis.com" crossorigin>
    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
    <link rel="preload" as="style" href="https://fonts.googleapis.com/css2?family=Newsreader:ital,opsz,wght@0,6..72,600;0,6..72,700;1,6..72,600&family=Plus+Jakarta+Sans:wght@400;500;600;700&display=swap" onload="this.onload=null;this.rel='stylesheet'">
    <style>
    :root {{
        color-scheme: light;
        --slate-950: #0F172A;
        --slate-900: #182230;
        --slate-800: #243245;
        --cobalt-700: #1D4ED8;
        --cobalt-800: #1E40AF;
        --cobalt-soft: rgba(29, 78, 216, 0.08);
        --stone-50: #F7F7F5;
        --stone-100: #EFEFEB;
        --ochre: #B45309;
        --ochre-soft: #FFFBEB;

        --bg-0: #F7F7F5;
        --bg-1: #F7F7F5;
        --bg: #F7F7F5;
        --surface: #FFFFFF;
        --surface-solid: #FFFFFF;
        --surface-2: #F7F7F5;
        --border: #E2E4E9;
        --border-strong: #C9CDD6;
        --text: #111827;
        --muted: #4B5563;
        --canvas-text: #111827;
        --canvas-muted: #4B5563;
        --eyebrow-fg: #1D4ED8;

        --primary: #1D4ED8;
        --primary-hover: #1E40AF;
        --primary-text: #1D4ED8;
        --on-primary: #FFFFFF;
        --primary-soft: rgba(29, 78, 216, 0.08);
        --accent: #B45309;
        --btn-grad: #1D4ED8;
        --success: #15803D;
        --warning: #B45309;
        --danger: #B91C1C;
        --info: #1D4ED8;
        --pill-success-bg: #ECFDF5;
        --pill-success-fg: #15803D;
        --pill-warning-bg: #FFFBEB;
        --pill-warning-fg: #B45309;
        --pill-danger-bg: #FEF2F2;
        --pill-danger-fg: #B91C1C;
        --pill-info-bg: #EFF6FF;
        --pill-info-fg: #1D4ED8;
        --shadow-card: 0 1px 3px rgba(17, 24, 39, 0.05), 0 8px 24px rgba(17, 24, 39, 0.04);
        --shadow-hover: 0 4px 12px rgba(17, 24, 39, 0.08), 0 12px 30px rgba(29, 78, 216, 0.07);
        --df-bg: #FFFFFF;
        --df-alt: #F7F7F5;
        --df-header: #EFEFEB;
        --code-bg: #EFEFEB;
        --sb-bg: #182230;
        --font-display: {_FONT_DISPLAY};
        --font-sans: {_FONT_STACK};
    }}

    html, body, .stApp, [data-testid="stAppViewContainer"], [data-testid="stMain"] {{
        background: var(--bg) !important;
        color: var(--text) !important;
        font-family: var(--font-sans) !important;
        font-size: 14px;
        line-height: 1.5;
        overflow-x: hidden !important;
        -webkit-font-smoothing: antialiased;
    }}
    [data-testid="stMain"] [data-testid="stMarkdownContainer"] p,
    [data-testid="stMain"] [data-testid="stMarkdownContainer"] li,
    [data-testid="stMain"] [data-testid="stWidgetLabel"] p,
    [data-testid="stMain"] [data-testid="stWidgetLabel"] span,
    [data-testid="stMain"] [data-testid="stWidgetLabel"] label,
    [data-testid="stSpinner"] * {{
        color: var(--text) !important;
        font-family: var(--font-sans) !important;
    }}
    [data-testid="stMain"] [data-testid="stCaptionContainer"],
    [data-testid="stMain"] [data-testid="stCaptionContainer"] *:not(code) {{
        color: var(--muted) !important;
    }}
    code,
    [data-testid="stMarkdownContainer"] code,
    [data-testid="stCaptionContainer"] code {{
        background: var(--code-bg) !important;
        color: var(--text) !important;
        border: 1px solid var(--border) !important;
        border-radius: 6px !important;
        padding: 1px 6px !important;
        font-size: 0.88em !important;
    }}

    /* Clean Top-Left Sidebar Toggle (3-line Drawer Button) */
    [data-testid="collapsedControl"],
    [data-testid="stExpandSidebarButton"] {{
        z-index: 99 !important;
    }}
    [data-testid="collapsedControl"] button,
    [data-testid="stExpandSidebarButton"] button,
    [data-testid="stSidebarCollapseButton"] button {{
        color: var(--text) !important;
        background: #FFFFFF !important;
        border: 1.5px solid var(--border-strong) !important;
        border-radius: 10px !important;
        box-shadow: var(--shadow-card) !important;
    }}
    [data-testid="collapsedControl"] button:hover,
    [data-testid="stExpandSidebarButton"] button:hover {{
        border-color: var(--cobalt-700) !important;
        color: var(--cobalt-700) !important;
    }}

    #MainMenu, footer, [data-testid="stDeployButton"], [data-testid="stToolbarActions"] {{
        display: none !important;
    }}
    header[data-testid="stHeader"] {{
        background: transparent !important;
        height: 2.4rem !important;
    }}
    [data-testid="stMainBlockContainer"],
    .block-container {{
        max-width: 1280px !important;
        padding: 0.75rem 2rem 3rem 2rem !important;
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
        50% {{ transform: translateY(220px); opacity: 1; }}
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
        outline: 2.5px solid var(--cobalt-700) !important;
        outline-offset: 2px !important;
    }}

    /* Crisp Dark Slate Sidebar (#182230) */
    [data-testid="stSidebar"] {{
        background-color: var(--sb-bg) !important;
        border-right: 1px solid rgba(255, 255, 255, 0.10) !important;
    }}
    [data-testid="stSidebar"] > div {{
        padding-top: 1.1rem !important;
    }}
    [data-testid="stSidebar"] hr {{
        border-color: rgba(255, 255, 255, 0.14) !important;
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
        border-radius: 10px !important;
        padding: 9px 14px !important;
        color: #CBD5E1 !important;
        font-size: 13.5px !important;
        font-weight: 500 !important;
        box-shadow: none !important;
        transition: background-color 150ms ease, color 150ms ease !important;
    }}
    [data-testid="stSidebar"] [data-testid="stButton"] button:hover {{
        background: rgba(255, 255, 255, 0.09) !important;
        color: #FFFFFF !important;
    }}
    [data-testid="stSidebar"] [data-testid="stButton"] button:hover * {{
        color: #FFFFFF !important;
    }}
    [data-testid="stSidebar"] [data-testid="stButton"] button[kind="primary"],
    [data-testid="stSidebar"] [data-testid="stButton"] button[data-testid="baseButton-primary"],
    [data-testid="stSidebar"] [data-testid="stButton"] button[data-testid="stBaseButton-primary"] {{
        background: var(--cobalt-700) !important;
        color: #FFFFFF !important;
        font-weight: 600 !important;
        box-shadow: 0 4px 12px rgba(29, 78, 216, 0.35) !important;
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
    [data-testid="stSidebar"] [data-testid="stCheckbox"] label *,
    [data-testid="stSidebar"] [data-testid="stCheckbox"] label p {{
        font-size: 13px !important;
        color: #CBD5E1 !important;
    }}

    /* Cards & Metrics: Architectural White Cards with Crisp 1px Borders */
    [data-testid="stVerticalBlockBorderWrapper"] {{
        background: #FFFFFF !important;
        border: 1px solid var(--border) !important;
        border-radius: 14px !important;
        padding: 20px 22px !important;
        box-shadow: var(--shadow-card) !important;
        height: auto !important;
        min-height: 0 !important;
        overflow: visible !important;
        transition: border-color 160ms ease, box-shadow 160ms ease !important;
    }}
    [data-testid="stVerticalBlockBorderWrapper"]:hover {{
        border-color: var(--border-strong) !important;
        box-shadow: var(--shadow-hover) !important;
    }}
    [data-testid="stVerticalBlockBorderWrapper"] > div {{
        height: auto !important;
        overflow: visible !important;
    }}

    [data-testid="stMetric"] {{
        background: #FFFFFF !important;
        border: 1px solid var(--border) !important;
        border-radius: 14px !important;
        padding: 18px 20px !important;
        box-shadow: var(--shadow-card) !important;
    }}

    .ds-eyebrow {{
        font-size: 11px;
        font-weight: 700;
        text-transform: uppercase;
        letter-spacing: 0.14em;
        color: var(--cobalt-700);
        margin: 0 0 6px 0;
    }}
    .ds-kpi-label {{
        font-size: 11px;
        font-weight: 700;
        text-transform: uppercase;
        letter-spacing: 0.08em;
        color: var(--muted);
    }}
    .ds-kpi-val {{
        font-family: var(--font-display);
        font-size: 30px;
        font-weight: 700;
        color: var(--slate-900);
        line-height: 1.12;
        margin-top: 8px;
        font-variant-numeric: tabular-nums;
        animation: dsCountFade 240ms ease-out both;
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
        color: var(--text);
        line-height: 1.16;
        margin: 0;
    }}
    .ds-page-title .ds-accent-it {{
        font-style: italic;
        color: var(--cobalt-700);
        font-weight: 600;
    }}
    .ds-subtitle {{
        font-size: 14px;
        font-weight: 400;
        color: var(--muted);
        margin: 5px 0 0 0;
    }}

    /* Top Header Brand Strip */
    .ds-header-brand {{
        display: flex;
        align-items: center;
        gap: 11px;
        background: #FFFFFF;
        border: 1px solid var(--border);
        border-radius: 12px;
        padding: 7px 13px;
        box-shadow: var(--shadow-card);
    }}
    .ds-header-tile {{
        width: 34px;
        height: 34px;
        border-radius: 9px;
        background: var(--slate-900);
        color: #FFFFFF;
        display: inline-flex;
        align-items: center;
        justify-content: center;
        flex-shrink: 0;
    }}

    /* Semantic Pills */
    .ds-pill {{
        display: inline-flex;
        align-items: center;
        gap: 5px;
        padding: 4px 10px;
        border-radius: 9999px;
        font-size: 11.5px;
        font-weight: 600;
        background: var(--stone-100);
        color: var(--muted);
        border: 1px solid var(--border);
        white-space: nowrap;
    }}
    .ds-pill.success {{ background: var(--pill-success-bg) !important; color: var(--pill-success-fg) !important; border-color: rgba(21, 128, 61, 0.24) !important; }}
    .ds-pill.warning {{ background: var(--pill-warning-bg) !important; color: var(--pill-warning-fg) !important; border-color: rgba(180, 83, 9, 0.28) !important; }}
    .ds-pill.danger  {{ background: var(--pill-danger-bg)  !important; color: var(--pill-danger-fg)  !important; border-color: rgba(185, 28, 28, 0.24) !important; }}
    .ds-pill.info    {{ background: var(--pill-info-bg)    !important; color: var(--pill-info-fg)    !important; border-color: rgba(29, 78, 216, 0.22) !important; }}
    .ds-pill.primary {{ background: var(--pill-info-bg)    !important; color: var(--pill-info-fg)    !important; border-color: rgba(29, 78, 216, 0.22) !important; }}

    /* Action Buttons (>=44px tap targets) */
    [data-testid="stMain"] [data-testid="stButton"] button:not([kind="primary"]):not([kind="segmented_control"]):not([kind="segmented_controlActive"]),
    [data-testid="stMain"] [data-testid="stDownloadButton"] button,
    [data-testid="stMain"] [data-testid="stPopover"] button,
    [data-testid="stMain"] button[data-testid="baseButton-secondary"],
    [data-testid="stMain"] button[data-testid="stBaseButton-secondary"] {{
        background: #FFFFFF !important;
        color: var(--text) !important;
        border: 1px solid var(--border-strong) !important;
        border-radius: 10px !important;
        min-height: 44px !important;
        font-weight: 600 !important;
        font-size: 13px !important;
        padding: 8px 15px !important;
        box-shadow: 0 1px 2px rgba(17, 24, 39, 0.04) !important;
        transition: background-color 150ms ease, border-color 150ms ease, transform 150ms ease !important;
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
    [data-testid="stMain"] button[data-testid="stBaseButton-secondary"]:hover {{
        background: var(--stone-100) !important;
        border-color: var(--cobalt-700) !important;
        transform: translateY(-1px);
    }}
    [data-testid="stMain"] [data-testid="stButton"] button[kind="primary"],
    [data-testid="stMain"] button[data-testid="baseButton-primary"],
    [data-testid="stMain"] button[data-testid="stBaseButton-primary"],
    [data-testid="stMain"] [data-testid="stFormSubmitButton"] button {{
        background: var(--cobalt-700) !important;
        color: #FFFFFF !important;
        border: none !important;
        border-radius: 10px !important;
        min-height: 44px !important;
        padding: 9px 18px !important;
        font-weight: 600 !important;
        font-size: 13.5px !important;
        box-shadow: 0 4px 12px rgba(29, 78, 216, 0.22) !important;
        transition: background-color 150ms ease, transform 150ms ease !important;
    }}
    [data-testid="stMain"] [data-testid="stButton"] button[kind="primary"]:hover,
    [data-testid="stMain"] button[data-testid="baseButton-primary"]:hover,
    [data-testid="stMain"] button[data-testid="stBaseButton-primary"]:hover,
    [data-testid="stMain"] [data-testid="stFormSubmitButton"] button:hover {{
        background: var(--cobalt-800) !important;
        transform: translateY(-1px);
    }}
    [data-testid="stMain"] button[kind="primary"] *,
    [data-testid="stMain"] button[kind="primary"]:hover *,
    [data-testid="stMain"] button[data-testid="baseButton-primary"] *,
    [data-testid="stMain"] button[data-testid="stBaseButton-primary"] *,
    [data-testid="stMain"] [data-testid="stFormSubmitButton"] button * {{
        color: #FFFFFF !important;
    }}

    /* Inputs & Selects */
    .stApp [data-testid="stTextInput"] input,
    .stApp [data-testid="stTextArea"] textarea,
    .stApp [data-testid="stNumberInput"] input,
    .stApp [data-baseweb="base-input"],
    .stApp [data-baseweb="input"] {{
        background: #FFFFFF !important;
        color: var(--text) !important;
        -webkit-text-fill-color: var(--text) !important;
        border: 1px solid var(--border-strong) !important;
        border-radius: 10px !important;
        font-size: 13.5px !important;
    }}
    .stApp [data-testid="stTextInput"] input,
    .stApp [data-testid="stTextArea"] textarea,
    .stApp [data-testid="stNumberInput"] input {{
        padding: 10px 14px !important;
        min-height: 44px !important;
    }}
    [data-testid="stTextInput"] input:focus,
    [data-testid="stTextArea"] textarea:focus {{
        border-color: var(--cobalt-700) !important;
        box-shadow: 0 0 0 3px var(--cobalt-soft) !important;
    }}
    .stApp [data-testid="stSelectbox"] > div > div,
    .stApp [data-testid="stSelectbox"] [data-baseweb="select"] > div,
    [data-baseweb="select"] > div {{
        background: #FFFFFF !important;
        border: 1px solid var(--border-strong) !important;
        border-radius: 10px !important;
        min-height: 44px !important;
        color: var(--text) !important;
        -webkit-text-fill-color: var(--text) !important;
    }}
    [data-baseweb="popover"],
    [data-testid="stPopoverBody"],
    [data-testid="stSelectboxVirtualDropdown"],
    [role="listbox"] {{
        background: #FFFFFF !important;
        color: var(--text) !important;
        border: 1px solid var(--border) !important;
        border-radius: 12px !important;
        box-shadow: var(--shadow-hover) !important;
    }}

    /* Segmented Filter Controls */
    [data-testid="stButtonGroup"],
    [data-testid="stSegmentedControl"],
    [data-testid="stSegmentedControl"] [data-baseweb="button-group"],
    [data-testid="stButtonGroup"] [data-baseweb="button-group"] {{
        background: var(--stone-100) !important;
        border: 1px solid var(--border) !important;
        border-radius: 10px !important;
        padding: 3px !important;
        gap: 3px !important;
    }}
    [data-testid="stButtonGroup"] button,
    [data-testid="stSegmentedControl"] button,
    button[kind="segmented_control"],
    button[data-testid="stBaseButton-segmented_control"] {{
        background: transparent !important;
        color: var(--muted) !important;
        border-radius: 8px !important;
        min-height: 36px !important;
        font-weight: 600 !important;
    }}
    [data-testid="stButtonGroup"] button[aria-pressed="true"],
    [data-testid="stButtonGroup"] button[aria-checked="true"],
    [data-testid="stSegmentedControl"] button[aria-pressed="true"],
    button[kind="segmented_controlActive"],
    button[data-testid="stBaseButton-segmented_controlActive"] {{
        background: var(--slate-900) !important;
        color: #FFFFFF !important;
    }}
    [data-testid="stButtonGroup"] button[aria-pressed="true"] *,
    button[kind="segmented_controlActive"] *,
    button[data-testid="stBaseButton-segmented_controlActive"] * {{
        color: #FFFFFF !important;
    }}

    /* File Uploader & Tables */
    [data-testid="stFileUploader"],
    [data-testid="stFileUploaderDropzone"] {{
        background: var(--stone-50) !important;
        border: 1.5px dashed var(--border-strong) !important;
        border-radius: 12px !important;
    }}
    [data-testid="stFileUploaderDropzone"] button {{
        background: #FFFFFF !important;
        color: var(--text) !important;
        border: 1px solid var(--border-strong) !important;
        border-radius: 9px !important;
        min-height: 40px !important;
    }}
    [data-testid="stDataFrame"] {{
        background: #FFFFFF !important;
        border: 1px solid var(--border) !important;
        border-radius: 12px !important;
        overflow: hidden !important;
        --gdg-bg-cell: #FFFFFF !important;
        --gdg-bg-cell-medium: #F7F7F5 !important;
        --gdg-bg-header: #EFEFEB !important;
        --gdg-text-dark: #111827 !important;
        --gdg-text-medium: #4B5563 !important;
        --gdg-text-header: #111827 !important;
        --gdg-border-color: #E2E4E9 !important;
    }}
    [data-testid="stExpander"],
    [data-testid="stExpanderDetails"] {{
        background: #FFFFFF !important;
        border: 1px solid var(--border) !important;
        border-radius: 12px !important;
    }}
    [data-testid="stAlert"],
    [data-testid="stAlertContainer"],
    [role="alert"] {{
        background: #EFF6FF !important;
        border: 1px solid #BFDBFE !important;
        border-left: 4px solid var(--cobalt-700) !important;
        border-radius: 10px !important;
    }}
    [data-testid="stCodeBlock"],
    [data-testid="stJson"] {{
        background: var(--stone-100) !important;
        border: 1px solid var(--border) !important;
        border-radius: 10px !important;
    }}

    .ds-scan-stage {{
        position: relative;
        overflow: hidden;
        border-radius: 14px;
        border: 1px solid rgba(29, 78, 216, 0.25);
        background: #FFFFFF;
        padding: 16px;
        box-shadow: var(--shadow-card);
    }}
    .ds-scan-line {{
        position: absolute;
        left: 0; right: 0; top: 0; height: 2px;
        background: linear-gradient(90deg, transparent, var(--cobalt-700), transparent);
        animation: dsScanBeam 1.9s ease-in-out infinite;
        pointer-events: none;
    }}
    .ds-skeleton {{
        height: 14px;
        border-radius: 6px;
        background: linear-gradient(90deg, var(--stone-100) 25%, var(--border) 50%, var(--stone-100) 75%);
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
        [data-testid="stMainBlockContainer"] {{ padding: 0.9rem 1rem !important; }}
        [data-testid="stVerticalBlockBorderWrapper"] {{ padding: 16px !important; }}
    }}
    @media (max-width: 768px) {{
        [data-testid="stMainBlockContainer"] {{ padding: 0.75rem 12px !important; }}
        [data-testid="stHorizontalBlock"] {{ flex-wrap: wrap !important; }}
    }}
    </style>
    """
    return "\n".join(line.strip() for line in css.strip().splitlines() if line.strip())


def inject_theme_css(is_dark: bool = False) -> None:
    """Inject cached single light-theme Swiss Slate & Royal Cobalt CSS."""
    st.markdown(_build_theme_css(bool(is_dark)), unsafe_allow_html=True)
