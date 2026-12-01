"""Single-source-of-truth Enterprise Design System CSS using stable Streamlit data-testid selectors."""

from __future__ import annotations

import streamlit as st


def render_html(html: str) -> None:
    """Render HTML cleanly without Markdown 4-space code block interpretation."""
    cleaned = "\n".join(line.strip() for line in html.strip().splitlines() if line.strip())
    st.markdown(cleaned, unsafe_allow_html=True)


def inject_theme_css(is_dark: bool) -> None:
    """Inject all dashboard CSS once at app startup using stable selectors only."""
    if is_dark:
        tokens = """
        --bg: #060B14;
        --surface: #0D1726;
        --surface-2: #121E31;
        --border: rgba(148, 197, 255, 0.10);
        --border-strong: rgba(148, 197, 255, 0.20);
        --text: #EAF2FF;
        --muted: #8FA3BF;
        --shadow-card: 0 1px 2px rgba(0, 0, 0, 0.35), 0 8px 24px -10px rgba(0, 0, 0, 0.50);
        --shadow-hover: 0 6px 16px rgba(0, 0, 0, 0.45), 0 12px 28px -10px rgba(0, 0, 0, 0.60);
        --df-bg: #0D1726;
        --df-alt: #121E31;
        --df-header: #121E31;
        """
    else:
        tokens = """
        --bg: #F4F7FB;
        --surface: #FFFFFF;
        --surface-2: #EEF2F7;
        --border: #E2E8F0;
        --border-strong: #CBD5E1;
        --text: #0F172A;
        --muted: #64748B;
        --shadow-card: 0 1px 3px rgba(15, 23, 42, 0.04), 0 6px 16px -6px rgba(15, 23, 42, 0.07);
        --shadow-hover: 0 4px 12px rgba(15, 23, 42, 0.06), 0 12px 24px -8px rgba(15, 23, 42, 0.10);
        --df-bg: #FFFFFF;
        --df-alt: #F8FAFC;
        --df-header: #F1F5F9;
        """

    css = f"""
    <link rel="preconnect" href="https://fonts.googleapis.com" crossorigin>
    <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap" rel="stylesheet">
    <style>
    :root {{
        --primary: #0EA5E9;
        --primary-hover: #0284C7;
        --primary-soft: rgba(14, 165, 233, 0.12);
        --accent: #22D3EE;
        --success: #34D399;
        --success-soft: rgba(52, 211, 153, 0.14);
        --warning: #F5B94C;
        --warning-soft: rgba(245, 185, 76, 0.14);
        --danger: #FB7185;
        --danger-soft: rgba(251, 113, 133, 0.14);
        --info: #22D3EE;
        --info-soft: rgba(34, 211, 238, 0.14);
        --brand-gold: #F5C451;
        {tokens}
    }}

    /* Global Canvas & Inter Typography (8px grid) */
    html, body, .stApp, [data-testid="stAppViewContainer"], [data-testid="stMain"] {{
        background-color: var(--bg) !important;
        color: var(--text) !important;
        font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif !important;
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
    [data-testid="stWidgetLabel"] p {{
        color: var(--text) !important;
        font-family: 'Inter', sans-serif !important;
    }}

    /* Hide Streamlit Default Chrome */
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

    /* CSS Micro-Animations (150-250ms, GPU-friendly + reduced motion) */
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
    @keyframes dsRingDraw {{
        from {{ stroke-dashoffset: 251.2; }}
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

    /* ==============================================================
       SIDEBAR (Stable selectors, built-in icon + label single row)
       ============================================================== */
    [data-testid="stSidebar"] {{
        background-color: var(--bg) !important;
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
    }}
    [data-testid="stSidebar"] [data-testid="stButton"] button[kind="primary"],
    [data-testid="stSidebar"] [data-testid="stButton"] button[data-testid="baseButton-primary"],
    [data-testid="stSidebar"] [data-testid="stButton"] button[data-testid="stBaseButton-primary"] {{
        background: var(--primary-soft) !important;
        border: none !important;
        border-left: 3px solid var(--primary) !important;
        color: var(--text) !important;
        font-weight: 600 !important;
    }}
    [data-testid="stSidebar"] [data-testid="stButton"] button[kind="primary"] p,
    [data-testid="stSidebar"] [data-testid="stButton"] button[kind="primary"] span {{
        color: var(--primary) !important;
        font-weight: 600 !important;
    }}
    [data-testid="stSidebar"] [data-testid="stButton"] button[kind="secondary"] p,
    [data-testid="stSidebar"] [data-testid="stButton"] button[kind="secondary"] span {{
        color: inherit !important;
    }}
    [data-testid="stSidebar"] [data-testid="stCheckbox"] {{
        padding: 2px 0 !important;
    }}
    [data-testid="stSidebar"] [data-testid="stCheckbox"] label p {{
        font-size: 13px !important;
        color: var(--muted) !important;
    }}

    /* ==============================================================
       UNIFORM CARDS & METRIC CONTAINERS (st.container(border=True))
       ============================================================== */
    [data-testid="stVerticalBlockBorderWrapper"] {{
        background: var(--surface) !important;
        border: 1px solid var(--border) !important;
        border-radius: 14px !important;
        padding: 20px 24px !important;
        box-shadow: var(--shadow-card) !important;
        height: auto !important;
        min-height: 0 !important;
        overflow: visible !important;
        transition: transform 180ms ease, box-shadow 180ms ease !important;
        animation: dsFadeUp 220ms ease-out both;
    }}
    [data-testid="stVerticalBlockBorderWrapper"]:hover {{
        transform: translateY(-2px);
        box-shadow: var(--shadow-hover) !important;
    }}
    [data-testid="stVerticalBlockBorderWrapper"] > div {{
        height: auto !important;
        overflow: visible !important;
    }}

    /* Staggered card entrance across row columns */
    [data-testid="stColumn"]:nth-child(1) [data-testid="stVerticalBlockBorderWrapper"] {{ animation-delay: 0ms; }}
    [data-testid="stColumn"]:nth-child(2) [data-testid="stVerticalBlockBorderWrapper"] {{ animation-delay: 40ms; }}
    [data-testid="stColumn"]:nth-child(3) [data-testid="stVerticalBlockBorderWrapper"] {{ animation-delay: 80ms; }}
    [data-testid="stColumn"]:nth-child(4) [data-testid="stVerticalBlockBorderWrapper"] {{ animation-delay: 120ms; }}
    [data-testid="stColumn"]:nth-child(5) [data-testid="stVerticalBlockBorderWrapper"] {{ animation-delay: 160ms; }}

    [data-testid="stMetric"] {{
        background: var(--surface) !important;
        border: 1px solid var(--border) !important;
        border-radius: 14px !important;
        padding: 16px 20px !important;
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

    /* Tinted Status Pills */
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
    .ds-pill.success {{ background: var(--success-soft); color: var(--success); }}
    .ds-pill.warning {{ background: var(--warning-soft); color: var(--warning); }}
    .ds-pill.danger  {{ background: var(--danger-soft);  color: var(--danger); }}
    .ds-pill.info    {{ background: var(--info-soft);    color: var(--info); }}
    .ds-pill.primary {{ background: var(--primary-soft); color: var(--primary); }}

    /* ==============================================================
       MAIN CONTENT BUTTONS (Neutral secondary, gradient ONLY on main CTA)
       ============================================================== */
    [data-testid="stMain"] [data-testid="stButton"] button,
    [data-testid="stMain"] [data-testid="stDownloadButton"] button,
    [data-testid="stMain"] [data-testid="stPopover"] button {{
        background: var(--surface) !important;
        color: var(--text) !important;
        border: 1px solid var(--border) !important;
        border-radius: 10px !important;
        font-weight: 500 !important;
        font-size: 13px !important;
        padding: 7px 14px !important;
        box-shadow: none !important;
        transition: background-color 150ms ease, border-color 150ms ease, transform 150ms ease !important;
    }}
    [data-testid="stMain"] [data-testid="stButton"] button:hover,
    [data-testid="stMain"] [data-testid="stDownloadButton"] button:hover,
    [data-testid="stMain"] [data-testid="stPopover"] button:hover {{
        background: var(--surface-2) !important;
        border-color: var(--border-strong) !important;
    }}
    [data-testid="stMain"] [data-testid="stButton"] button[kind="primary"],
    [data-testid="stMain"] button[data-testid="baseButton-primary"],
    [data-testid="stMain"] button[data-testid="stBaseButton-primary"],
    [data-testid="stMain"] [data-testid="stFormSubmitButton"] button {{
        background: linear-gradient(90deg, var(--primary) 0%, var(--accent) 100%) !important;
        color: #03111E !important;
        border: none !important;
        font-weight: 600 !important;
    }}
    [data-testid="stMain"] button[kind="primary"] *,
    [data-testid="stMain"] [data-testid="stFormSubmitButton"] button * {{
        color: #03111E !important;
    }}

    /* ==============================================================
       INPUTS, UNIFIED SELECTS, SEGMENTED CONTROL, DATAFRAMES, EXPANDERS
       ============================================================== */
    [data-testid="stTextInput"] input,
    [data-testid="stTextArea"] textarea {{
        background-color: var(--surface-2) !important;
        color: var(--text) !important;
        border: 1px solid var(--border) !important;
        border-radius: 10px !important;
        padding: 8px 12px !important;
        font-size: 13px !important;
    }}
    [data-testid="stTextInput"] input:focus {{
        border-color: var(--primary) !important;
    }}

    [data-baseweb="select"] > div {{
        background-color: var(--surface-2) !important;
        border: 1px solid var(--border) !important;
        border-radius: 10px !important;
        min-height: 40px !important;
        height: 40px !important;
        color: var(--text) !important;
        box-shadow: none !important;
    }}
    [data-baseweb="select"] > div > div,
    [data-baseweb="select"] span,
    [data-baseweb="select"] input,
    [data-baseweb="select"] svg {{
        background-color: transparent !important;
        border: none !important;
        color: var(--text) !important;
        fill: var(--muted) !important;
    }}
    [data-baseweb="popover"],
    [data-baseweb="menu"],
    li[data-baseweb="menu-item"] {{
        background-color: var(--surface) !important;
        color: var(--text) !important;
    }}
    li[data-baseweb="menu-item"]:hover {{
        background-color: var(--surface-2) !important;
    }}

    [data-testid="stFileUploader"] {{
        background: var(--surface-2) !important;
        border: 1.5px dashed var(--border-strong) !important;
        border-radius: 12px !important;
        padding: 12px !important;
    }}
    [data-testid="stDataFrame"] {{
        background: var(--df-bg) !important;
        border: 1px solid var(--border) !important;
        border-radius: 12px !important;
        --gdg-bg-cell: var(--df-bg) !important;
        --gdg-bg-cell-medium: var(--df-alt) !important;
        --gdg-bg-header: var(--df-header) !important;
        --gdg-text-dark: var(--text) !important;
        --gdg-text-medium: var(--text) !important;
        --gdg-border-color: var(--border) !important;
    }}
    [data-testid="stExpander"] {{
        background: var(--surface) !important;
        border: 1px solid var(--border) !important;
        border-radius: 12px !important;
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
    [data-testid="stSidebar"] button[data-testid="stWidgetLabelHelp"] {{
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
    st.markdown("\n".join(line.strip() for line in css.strip().splitlines() if line.strip()), unsafe_allow_html=True)
