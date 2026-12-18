"""Single-source-of-truth Green & Cream Design System (Fraunces + Inter, one light theme)."""

from __future__ import annotations

from typing import Any, Dict

import streamlit as st

_FONT_DISPLAY = '"Fraunces", "Playfair Display", Georgia, serif'
_FONT_STACK = '"Inter", "DM Sans", system-ui, -apple-system, "Segoe UI", sans-serif'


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
    """Return consistent transparent Plotly layout for white cards on warm cream canvas."""
    _ = is_dark
    colors = ["#17573C", "#C98A2C", "#0E3B28", "#B42318", "#55665E"]
    text = "#14241D"
    muted = "#55665E"
    grid = "#E8E3D9"

    layout: Dict[str, Any] = {
        "paper_bgcolor": "rgba(0,0,0,0)",
        "plot_bgcolor": "rgba(0,0,0,0)",
        "font": {"family": _FONT_STACK, "color": text, "size": 12},
        "hoverlabel": {
            "bgcolor": "#FFFFFF",
            "bordercolor": "#CEC7B8",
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
        "primary": "#17573C",
        "accent": "#C98A2C",
        "warning": "#C98A2C",
        "danger": "#B42318",
        "success": "#17573C",
        "layout": layout,
    }


@st.cache_data(show_spinner=False)
def _build_theme_css(is_dark: bool = False) -> str:
    """Build single light-theme CSS using :root custom properties."""
    _ = is_dark
    css = f"""
    <link rel="preconnect" href="https://fonts.googleapis.com" crossorigin>
    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
    <link rel="preload" as="style" href="https://fonts.googleapis.com/css2?family=Fraunces:ital,opsz,wght@0,9..144,600;0,9..144,700;1,9..144,600&family=Inter:wght@400;500;600;700&display=swap" onload="this.onload=null;this.rel='stylesheet'">
    <style>
    :root {{
        color-scheme: light;
        --green-900: #0E3B28;
        --green-800: #17573C;
        --green-700: #1E6E4C;
        --cream-50: #FAF8F3;
        --cream-100: #F2EFE7;
        --amber: #C98A2C;
        --amber-ink: #8A5A12;

        --bg-0: #FAF8F3;
        --bg-1: #FAF8F3;
        --bg: #FAF8F3;
        --surface: #FFFFFF;
        --surface-solid: #FFFFFF;
        --surface-2: #FAF8F3;
        --border: #E4DFD4;
        --border-strong: #CEC7B8;
        --text: #14241D;
        --muted: #55665E;
        --canvas-text: #14241D;
        --canvas-muted: #55665E;
        --eyebrow-fg: #17573C;

        --primary: #17573C;
        --primary-hover: #0E3B28;
        --primary-text: #17573C;
        --on-primary: #FFFFFF;
        --primary-soft: rgba(23, 87, 60, 0.10);
        --accent: #C98A2C;
        --btn-grad: #17573C;
        --success: #17573C;
        --warning: #C98A2C;
        --danger: #B42318;
        --info: #17573C;
        --pill-success-bg: #E6F3EC;
        --pill-success-fg: #125036;
        --pill-warning-bg: #FDF5E6;
        --pill-warning-fg: #8A5A12;
        --pill-danger-bg: #FDECEC;
        --pill-danger-fg: #B42318;
        --pill-info-bg: #FDF5E6;
        --pill-info-fg: #8A5A12;
        --shadow-card: 0 10px 28px rgba(20, 36, 29, 0.06), 0 2px 8px rgba(20, 36, 29, 0.04);
        --shadow-hover: 0 16px 38px rgba(14, 59, 40, 0.10), 0 4px 12px rgba(20, 36, 29, 0.05);
        --df-bg: #FFFFFF;
        --df-alt: #FAF8F3;
        --df-header: #F2EFE7;
        --code-bg: #F2EFE7;
        --sb-bg: #0E3B28;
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

    [data-testid="collapsedControl"] button,
    [data-testid="stSidebarCollapseButton"] button {{
        color: var(--text) !important;
        background: #FFFFFF !important;
        border: 1.5px solid var(--border-strong) !important;
        border-radius: 9999px !important;
    }}

    #MainMenu, footer, [data-testid="stDeployButton"], [data-testid="stToolbarActions"] {{
        display: none !important;
    }}
    header[data-testid="stHeader"] {{
        background: transparent !important;
        height: 1.25rem !important;
    }}
    [data-testid="stMainBlockContainer"],
    .block-container {{
        max-width: 1280px !important;
        padding: 0.9rem 2rem 3rem 2rem !important;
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
        outline: 2.5px solid var(--green-800) !important;
        outline-offset: 2px !important;
    }}

    /* Deep Green Sidebar (#0E3B28) */
    [data-testid="stSidebar"] {{
        background-color: var(--sb-bg) !important;
        border-right: 1px solid rgba(255, 255, 255, 0.12) !important;
    }}
    [data-testid="stSidebar"] > div {{
        padding-top: 1.15rem !important;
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
        border-radius: 9999px !important;
        padding: 9px 14px !important;
        color: #D6E4DC !important;
        font-size: 13.5px !important;
        font-weight: 500 !important;
        box-shadow: none !important;
        transition: background-color 160ms ease, color 160ms ease, transform 160ms ease !important;
    }}
    [data-testid="stSidebar"] [data-testid="stButton"] button:hover {{
        background: rgba(255, 255, 255, 0.10) !important;
        color: #FFFFFF !important;
        transform: translateX(2px);
    }}
    [data-testid="stSidebar"] [data-testid="stButton"] button:hover * {{
        color: #FFFFFF !important;
    }}
    [data-testid="stSidebar"] [data-testid="stButton"] button[kind="primary"],
    [data-testid="stSidebar"] [data-testid="stButton"] button[data-testid="baseButton-primary"],
    [data-testid="stSidebar"] [data-testid="stButton"] button[data-testid="stBaseButton-primary"] {{
        background: #FFFFFF !important;
        color: var(--green-900) !important;
        font-weight: 700 !important;
        box-shadow: 0 6px 16px rgba(0, 0, 0, 0.16) !important;
    }}
    [data-testid="stSidebar"] [data-testid="stButton"] button[kind="primary"] *,
    [data-testid="stSidebar"] [data-testid="stButton"] button[data-testid="baseButton-primary"] *,
    [data-testid="stSidebar"] [data-testid="stButton"] button[data-testid="stBaseButton-primary"] * {{
        color: var(--green-900) !important;
        font-weight: 700 !important;
    }}
    [data-testid="stSidebar"] [data-testid="stButton"] button[kind="secondary"] * {{
        color: #D6E4DC !important;
    }}
    [data-testid="stSidebar"] [data-testid="stCheckbox"] label *,
    [data-testid="stSidebar"] [data-testid="stCheckbox"] label p {{
        font-size: 13px !important;
        color: #D6E4DC !important;
    }}

    /* Cards & Metrics: White Rounded 20px, Soft Layered Shadow & Gentle Hover Lift */
    [data-testid="stVerticalBlockBorderWrapper"] {{
        background: #FFFFFF !important;
        border: 1px solid var(--border) !important;
        border-radius: 20px !important;
        padding: 20px 24px !important;
        box-shadow: var(--shadow-card) !important;
        height: auto !important;
        min-height: 0 !important;
        overflow: visible !important;
        transition: border-color 180ms ease, box-shadow 180ms ease, transform 180ms ease !important;
    }}
    [data-testid="stVerticalBlockBorderWrapper"]:hover {{
        border-color: rgba(23, 87, 60, 0.30) !important;
        box-shadow: var(--shadow-hover) !important;
    }}
    [data-testid="stVerticalBlockBorderWrapper"] > div {{
        height: auto !important;
        overflow: visible !important;
    }}

    [data-testid="stMetric"] {{
        background: #FFFFFF !important;
        border: 1px solid var(--border) !important;
        border-radius: 20px !important;
        padding: 18px 22px !important;
        box-shadow: var(--shadow-card) !important;
    }}

    .ds-eyebrow {{
        font-size: 11px;
        font-weight: 700;
        text-transform: uppercase;
        letter-spacing: 0.16em;
        color: var(--green-800);
        margin: 0 0 6px 0;
    }}
    .ds-kpi-label {{
        font-size: 11px;
        font-weight: 700;
        text-transform: uppercase;
        letter-spacing: 0.10em;
        color: var(--muted);
    }}
    .ds-kpi-val {{
        font-family: var(--font-display);
        font-size: 30px;
        font-weight: 700;
        color: var(--green-800);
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
        color: var(--text);
        line-height: 1.18;
        margin: 0;
    }}
    .ds-page-title .ds-accent-it {{
        font-style: italic;
        color: var(--green-800);
        font-weight: 600;
    }}
    .ds-subtitle {{
        font-size: 14.5px;
        font-weight: 400;
        color: var(--muted);
        margin: 6px 0 0 0;
    }}

    /* Sticky-style Top Header Card */
    .ds-header-brand {{
        display: flex;
        align-items: center;
        gap: 12px;
        background: #FFFFFF;
        border: 1px solid var(--border);
        border-radius: 16px;
        padding: 8px 14px;
        box-shadow: var(--shadow-card);
    }}
    .ds-header-tile {{
        width: 36px;
        height: 36px;
        border-radius: 10px;
        background: var(--green-800);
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
        padding: 4px 11px;
        border-radius: 9999px;
        font-size: 11.5px;
        font-weight: 600;
        background: var(--cream-100);
        color: var(--muted);
        border: 1px solid var(--border);
        white-space: nowrap;
    }}
    .ds-pill.success {{ background: var(--pill-success-bg) !important; color: var(--pill-success-fg) !important; border-color: rgba(23, 87, 60, 0.24) !important; }}
    .ds-pill.warning {{ background: var(--pill-warning-bg) !important; color: var(--pill-warning-fg) !important; border-color: rgba(201, 138, 44, 0.42) !important; }}
    .ds-pill.danger  {{ background: var(--pill-danger-bg)  !important; color: var(--pill-danger-fg)  !important; border-color: rgba(180, 35, 24, 0.26) !important; }}
    .ds-pill.info    {{ background: var(--pill-info-bg)    !important; color: var(--pill-info-fg)    !important; border-color: rgba(201, 138, 44, 0.42) !important; }}
    .ds-pill.primary {{ background: var(--pill-success-bg) !important; color: var(--pill-success-fg) !important; border-color: rgba(23, 87, 60, 0.24) !important; }}

    /* Pill Buttons (>=44px tap targets) */
    [data-testid="stMain"] [data-testid="stButton"] button:not([kind="primary"]):not([kind="segmented_control"]):not([kind="segmented_controlActive"]),
    [data-testid="stMain"] [data-testid="stDownloadButton"] button,
    [data-testid="stMain"] [data-testid="stPopover"] button,
    [data-testid="stMain"] button[data-testid="baseButton-secondary"],
    [data-testid="stMain"] button[data-testid="stBaseButton-secondary"] {{
        background: #FFFFFF !important;
        color: var(--text) !important;
        border: 1.5px solid var(--border-strong) !important;
        border-radius: 9999px !important;
        min-height: 44px !important;
        font-weight: 600 !important;
        font-size: 13px !important;
        padding: 8px 16px !important;
        box-shadow: 0 2px 8px rgba(20, 36, 29, 0.05) !important;
        transition: transform 160ms cubic-bezier(.22,1,.36,1), background-color 160ms ease, border-color 160ms ease !important;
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
        background: var(--cream-100) !important;
        border-color: var(--green-800) !important;
        transform: translateY(-1px);
    }}
    [data-testid="stMain"] [data-testid="stButton"] button[kind="primary"],
    [data-testid="stMain"] button[data-testid="baseButton-primary"],
    [data-testid="stMain"] button[data-testid="stBaseButton-primary"],
    [data-testid="stMain"] [data-testid="stFormSubmitButton"] button {{
        background: var(--green-800) !important;
        color: #FFFFFF !important;
        border: none !important;
        border-radius: 9999px !important;
        min-height: 48px !important;
        padding: 10px 20px !important;
        font-weight: 600 !important;
        font-size: 13.5px !important;
        box-shadow: 0 8px 20px rgba(23, 87, 60, 0.22) !important;
        transition: transform 160ms cubic-bezier(.22,1,.36,1), background-color 160ms ease, box-shadow 160ms ease !important;
    }}
    [data-testid="stMain"] [data-testid="stButton"] button[kind="primary"]:hover,
    [data-testid="stMain"] button[data-testid="baseButton-primary"]:hover,
    [data-testid="stMain"] button[data-testid="stBaseButton-primary"]:hover,
    [data-testid="stMain"] [data-testid="stFormSubmitButton"] button:hover {{
        background: var(--green-900) !important;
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
        background: var(--cream-50) !important;
        color: var(--text) !important;
        -webkit-text-fill-color: var(--text) !important;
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
    [data-testid="stTextInput"] input:focus,
    [data-testid="stTextArea"] textarea:focus {{
        background: #FFFFFF !important;
        border-color: var(--green-800) !important;
        box-shadow: 0 0 0 3px var(--primary-soft) !important;
    }}
    .stApp [data-testid="stSelectbox"] > div > div,
    .stApp [data-testid="stSelectbox"] [data-baseweb="select"] > div,
    [data-baseweb="select"] > div {{
        background: var(--cream-50) !important;
        border: 1.5px solid var(--border) !important;
        border-radius: 14px !important;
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
        border: 1.5px solid var(--border) !important;
        border-radius: 16px !important;
        box-shadow: var(--shadow-card) !important;
    }}

    /* Segmented Filter Pills */
    [data-testid="stButtonGroup"],
    [data-testid="stSegmentedControl"],
    [data-testid="stSegmentedControl"] [data-baseweb="button-group"],
    [data-testid="stButtonGroup"] [data-baseweb="button-group"] {{
        background: var(--cream-50) !important;
        border: 1.5px solid var(--border) !important;
        border-radius: 9999px !important;
        padding: 4px !important;
        gap: 4px !important;
    }}
    [data-testid="stButtonGroup"] button,
    [data-testid="stSegmentedControl"] button,
    button[kind="segmented_control"],
    button[data-testid="stBaseButton-segmented_control"] {{
        background: transparent !important;
        color: var(--muted) !important;
        border-radius: 9999px !important;
        min-height: 38px !important;
        font-weight: 600 !important;
    }}
    [data-testid="stButtonGroup"] button[aria-pressed="true"],
    [data-testid="stButtonGroup"] button[aria-checked="true"],
    [data-testid="stSegmentedControl"] button[aria-pressed="true"],
    button[kind="segmented_controlActive"],
    button[data-testid="stBaseButton-segmented_controlActive"] {{
        background: var(--green-800) !important;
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
        background: var(--cream-50) !important;
        border: 1.5px dashed var(--border-strong) !important;
        border-radius: 16px !important;
    }}
    [data-testid="stFileUploaderDropzone"] button {{
        background: #FFFFFF !important;
        color: var(--text) !important;
        border: 1.5px solid var(--border-strong) !important;
        border-radius: 9999px !important;
        min-height: 40px !important;
    }}
    [data-testid="stDataFrame"] {{
        background: #FFFFFF !important;
        border: 1px solid var(--border) !important;
        border-radius: 16px !important;
        overflow: hidden !important;
        --gdg-bg-cell: #FFFFFF !important;
        --gdg-bg-cell-medium: #FAF8F3 !important;
        --gdg-bg-header: #F2EFE7 !important;
        --gdg-text-dark: #14241D !important;
        --gdg-text-medium: #55665E !important;
        --gdg-text-header: #14241D !important;
        --gdg-border-color: #E4DFD4 !important;
    }}
    [data-testid="stExpander"],
    [data-testid="stExpanderDetails"] {{
        background: #FFFFFF !important;
        border: 1px solid var(--border) !important;
        border-radius: 16px !important;
    }}
    [data-testid="stAlert"],
    [data-testid="stAlertContainer"],
    [role="alert"] {{
        background: var(--pill-info-bg) !important;
        border: 1px solid #EAD19C !important;
        border-left: 4px solid var(--amber) !important;
        border-radius: 14px !important;
    }}
    [data-testid="stCodeBlock"],
    [data-testid="stJson"] {{
        background: var(--cream-100) !important;
        border: 1px solid var(--border) !important;
        border-radius: 12px !important;
    }}

    .ds-scan-stage {{
        position: relative;
        overflow: hidden;
        border-radius: 18px;
        border: 1.5px solid rgba(23, 87, 60, 0.25);
        background: #FFFFFF;
        padding: 16px;
        box-shadow: var(--shadow-card);
    }}
    .ds-scan-line {{
        position: absolute;
        left: 0; right: 0; top: 0; height: 2px;
        background: linear-gradient(90deg, transparent, var(--green-800), transparent);
        animation: dsScanBeam 1.9s ease-in-out infinite;
        pointer-events: none;
    }}
    .ds-skeleton {{
        height: 14px;
        border-radius: 6px;
        background: linear-gradient(90deg, var(--cream-100) 25%, var(--border) 50%, var(--cream-100) 75%);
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
        [data-testid="stMainBlockContainer"] {{ padding: 1rem 1rem !important; }}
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
    """Inject cached single-theme green & cream CSS."""
    st.markdown(_build_theme_css(bool(is_dark)), unsafe_allow_html=True)
