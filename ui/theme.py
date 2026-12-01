"""Single-source-of-truth Enterprise SaaS Design System CSS & tokens for DocuShield AI."""

from __future__ import annotations

import streamlit as st

from ui.icons import lucide_mask_url


def render_html(html: str) -> None:
    """Render HTML cleanly without Markdown 4-space indentation interpretation."""
    cleaned = "\n".join(line.strip() for line in html.strip().splitlines() if line.strip())
    st.markdown(cleaned, unsafe_allow_html=True)


def inject_theme_css(is_dark: bool) -> None:
    """Inject Stripe/Linear/Vercel-grade dark & light CSS variables and layout styling."""
    if is_dark:
        tokens = """
        --bg: #050A14;
        --bg-1: #0B1B2E;
        --surface: #0D192B;
        --surface-2: #12233B;
        --border: rgba(148, 197, 255, 0.14);
        --border-strong: rgba(148, 197, 255, 0.24);
        --text: #EAF2FF;
        --muted: #8FA3BF;
        --shadow-card: 0 1px 2px rgba(0, 0, 0, 0.40), 0 8px 24px -8px rgba(0, 0, 0, 0.50);
        --shadow-hover: 0 4px 12px rgba(0, 0, 0, 0.45), 0 12px 28px -8px rgba(0, 0, 0, 0.60);
        --df-bg: #0D192B;
        --df-alt: #12233B;
        --df-header: #12233B;
        """
    else:
        tokens = """
        --bg: #F6F7FB;
        --bg-1: #FFFFFF;
        --surface: #FFFFFF;
        --surface-2: #F1F5F9;
        --border: #E5E7EB;
        --border-strong: #CBD5E1;
        --text: #0F172A;
        --muted: #64748B;
        --shadow-card: 0 1px 2px rgba(15, 23, 42, 0.04), 0 4px 16px -4px rgba(15, 23, 42, 0.06);
        --shadow-hover: 0 4px 10px rgba(15, 23, 42, 0.06), 0 12px 24px -6px rgba(15, 23, 42, 0.09);
        --df-bg: #FFFFFF;
        --df-alt: #F8FAFC;
        --df-header: #F1F5F9;
        """

    # Inline mask URIs so sidebar buttons render crisp Lucide icons directly inside the nav row
    m_overview = lucide_mask_url("layout-dashboard")
    m_verify = lucide_mask_url("file-scan")
    m_history = lucide_mask_url("history")
    m_reports = lucide_mask_url("file-text")
    m_settings = lucide_mask_url("settings")

    render_html(
        f"""
        <link rel="preconnect" href="https://fonts.googleapis.com" crossorigin>
        <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap" rel="stylesheet">
        <style>
        :root {{
            --primary: #0EA5E9;
            --primary-hover: #0284C7;
            --primary-2: #22D3EE;
            --primary-soft: rgba(14, 165, 233, 0.14);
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

        /* Global Base Typography & 8px Spacing Grid */
        html, body, .stApp, [data-testid="stAppViewContainer"], .main {{
            background-color: var(--bg) !important;
            color: var(--text) !important;
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif !important;
            font-size: 14px;
            line-height: 1.5;
            overflow-x: hidden !important;
            -webkit-font-smoothing: antialiased;
        }}
        .stMarkdown p, .stMarkdown span, .stMarkdown li, label, h1, h2, h3, h4 {{
            color: var(--text);
        }}

        /* Hide Streamlit chrome cleanly */
        #MainMenu, footer, [data-testid="stDeployButton"], [data-testid="stToolbarActions"] {{
            display: none !important;
        }}
        header[data-testid="stHeader"] {{
            background: transparent !important;
            height: 2rem !important;
        }}
        .main .block-container,
        div[data-testid="stMainBlockContainer"],
        .block-container {{
            max-width: 1280px !important;
            padding: 1.5rem 2rem 3rem 2rem !important;
        }}

        /* Micro-animations (150-250ms GPU only + reduced motion) */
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

        /* Focus Rings */
        button:focus-visible, input:focus-visible, select:focus-visible {{
            outline: 2px solid var(--primary) !important;
            outline-offset: 2px !important;
        }}

        /* ==============================================================
           SIDEBAR NAVIGATION (Icon + Label aligned in ONE row, no idle box)
           ============================================================== */
        section[data-testid="stSidebar"] {{
            background-color: var(--bg) !important;
            border-right: 1px solid var(--border) !important;
        }}
        section[data-testid="stSidebar"] > div {{
            padding-top: 1.25rem !important;
        }}
        section[data-testid="stSidebar"] hr {{
            border-color: var(--border) !important;
            margin: 14px 0 !important;
        }}
        section[data-testid="stSidebar"] div[class*="st-key-sb_nav_"] button {{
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
            margin: 1px 0 !important;
            color: var(--muted) !important;
            font-size: 14px !important;
            font-weight: 500 !important;
            box-shadow: none !important;
            transition: background-color 160ms ease, color 160ms ease, border-color 160ms ease !important;
        }}
        section[data-testid="stSidebar"] div[class*="st-key-sb_nav_"] button:hover {{
            background-color: var(--surface-2) !important;
            color: var(--text) !important;
        }}
        section[data-testid="stSidebar"] div[class*="st-key-sb_nav_"] button p {{
            color: inherit !important;
            margin: 0 !important;
            font-size: 14px !important;
            font-weight: inherit !important;
        }}
        section[data-testid="stSidebar"] div[class*="st-key-sb_nav_"] button::before {{
            content: "";
            display: inline-block;
            width: 16px;
            height: 16px;
            flex-shrink: 0;
            background-color: currentColor;
            -webkit-mask-repeat: no-repeat;
            mask-repeat: no-repeat;
            -webkit-mask-position: center;
            mask-position: center;
            -webkit-mask-size: contain;
            mask-size: contain;
        }}
        section[data-testid="stSidebar"] div[class*="st-key-sb_nav_overview"] button::before {{ -webkit-mask-image: {m_overview}; mask-image: {m_overview}; }}
        section[data-testid="stSidebar"] div[class*="st-key-sb_nav_verify_document"] button::before {{ -webkit-mask-image: {m_verify}; mask-image: {m_verify}; }}
        section[data-testid="stSidebar"] div[class*="st-key-sb_nav_verification_history"] button::before {{ -webkit-mask-image: {m_history}; mask-image: {m_history}; }}
        section[data-testid="stSidebar"] div[class*="st-key-sb_nav_reports"] button::before {{ -webkit-mask-image: {m_reports}; mask-image: {m_reports}; }}
        section[data-testid="stSidebar"] div[class*="st-key-sb_nav_settings"] button::before {{ -webkit-mask-image: {m_settings}; mask-image: {m_settings}; }}

        section[data-testid="stSidebar"] div[class*="st-key-sb_nav_"] button[kind="primary"] {{
            background: var(--primary-soft) !important;
            border-left: 3px solid var(--primary) !important;
            color: var(--text) !important;
            font-weight: 600 !important;
        }}
        section[data-testid="stSidebar"] div[class*="st-key-sb_nav_"] button[kind="primary"]::before {{
            background-color: var(--primary) !important;
        }}
        section[data-testid="stSidebar"] div[class*="st-key-sb_nav_"] button[kind="primary"] p {{
            color: var(--text) !important;
            font-weight: 600 !important;
        }}
        section[data-testid="stSidebar"] [data-testid="stCheckbox"] {{
            padding: 2px 0 !important;
            border: none !important;
            background: transparent !important;
        }}
        section[data-testid="stSidebar"] [data-testid="stCheckbox"] label p {{
            font-size: 13px !important;
            color: var(--muted) !important;
        }}

        /* ==============================================================
           CARDS, KPIs, PILLS & CONTAINERS (zero clipped heights)
           ============================================================== */
        .ds-card,
        [data-testid="stVerticalBlockBorderWrapper"] {{
            background: var(--surface) !important;
            border: 1px solid var(--border) !important;
            border-radius: 14px !important;
            box-shadow: var(--shadow-card) !important;
            height: auto !important;
            min-height: 0 !important;
            overflow: visible !important;
            transition: transform 180ms ease, box-shadow 180ms ease !important;
            animation: dsFadeUp 220ms ease-out both;
        }}
        [data-testid="stVerticalBlockBorderWrapper"] {{
            padding: 20px 24px !important;
        }}
        [data-testid="stVerticalBlockBorderWrapper"] > div {{
            height: auto !important;
            overflow: visible !important;
        }}
        .ds-card {{
            padding: 20px 24px;
        }}
        .ds-card:hover {{
            transform: translateY(-2px);
            box-shadow: var(--shadow-hover);
        }}
        .ds-kpi {{
            background: var(--surface);
            border: 1px solid var(--border);
            border-radius: 14px;
            padding: 20px;
            min-height: 136px;
            height: auto;
            overflow: visible;
            display: flex;
            flex-direction: column;
            justify-content: space-between;
            box-shadow: var(--shadow-card);
            transition: transform 180ms ease, box-shadow 180ms ease;
            animation: dsFadeUp 220ms ease-out both;
        }}
        .ds-kpi:hover {{
            transform: translateY(-2px);
            box-shadow: var(--shadow-hover);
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

        /* Tinted Pills (soft bg + solid text, zero heavy borders) */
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
           BUTTONS (Neutral secondary, clean flat Indigo CTA — NO gradients)
           ============================================================== */
        html body .stApp button,
        html body [data-testid="stButton"] button,
        html body [data-testid="stDownloadButton"] button,
        html body [data-testid="stPopover"] button {{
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
        html body .stApp button:hover,
        html body [data-testid="stButton"] button:hover,
        html body [data-testid="stDownloadButton"] button:hover,
        html body [data-testid="stPopover"] button:hover {{
            background: var(--surface-2) !important;
            border-color: var(--border-strong) !important;
        }}
        html body .stApp button[kind="primary"],
        html body button[data-testid="baseButton-primary"],
        html body [data-testid="stFormSubmitButton"] button {{
            background: var(--primary) !important;
            color: #FFFFFF !important;
            border: 1px solid var(--primary) !important;
            font-weight: 600 !important;
        }}
        html body .stApp button[kind="primary"]:hover,
        html body button[data-testid="baseButton-primary"]:hover,
        html body [data-testid="stFormSubmitButton"] button:hover {{
            background: var(--primary-hover) !important;
            border-color: var(--primary-hover) !important;
        }}
        html body button[kind="primary"] *,
        html body [data-testid="stFormSubmitButton"] button * {{
            color: #FFFFFF !important;
        }}

        /* Re-apply sidebar active/idle override after global button rules */
        section[data-testid="stSidebar"] div[class*="st-key-sb_nav_"] button {{
            background: transparent !important;
            border: none !important;
            border-left: 3px solid transparent !important;
            color: var(--muted) !important;
        }}
        section[data-testid="stSidebar"] div[class*="st-key-sb_nav_"] button:hover {{
            background: var(--surface-2) !important;
            color: var(--text) !important;
        }}
        section[data-testid="stSidebar"] div[class*="st-key-sb_nav_"] button[kind="primary"] {{
            background: var(--primary-soft) !important;
            border: none !important;
            border-left: 3px solid var(--primary) !important;
            color: var(--text) !important;
        }}

        /* Compact icon-style ghost buttons inside Slim Top Bar */
        div[class*="st-key-tb_"] button,
        div[class*="st-key-tb_"] [data-testid="stPopover"] button {{
            background: var(--surface) !important;
            border: 1px solid var(--border) !important;
            border-radius: 10px !important;
            height: 38px !important;
            padding: 0 12px !important;
            color: var(--text) !important;
        }}

        /* Inputs, Selects, Uploader, Dataframes */
        html body [data-testid="stTextInput"] input,
        html body input[type="text"],
        html body input[type="password"] {{
            background-color: var(--surface) !important;
            color: var(--text) !important;
            border: 1px solid var(--border) !important;
            border-radius: 10px !important;
            padding: 7px 12px !important;
            font-size: 13px !important;
        }}
        html body [data-testid="stTextInput"] input:focus {{
            border-color: var(--primary) !important;
        }}
        /* Unified Dropdown Select Boxes (NO detached arrow box) */
        html body div[data-baseweb="select"] > div {{
            background-color: var(--surface-2) !important;
            border: 1px solid var(--border) !important;
            border-radius: 10px !important;
            min-height: 40px !important;
            height: 40px !important;
            color: var(--text) !important;
            box-shadow: none !important;
        }}
        html body div[data-baseweb="select"] > div > div,
        html body div[data-baseweb="select"] span,
        html body div[data-baseweb="select"] input,
        html body div[data-baseweb="select"] svg {{
            background-color: transparent !important;
            border: none !important;
            color: var(--text) !important;
            fill: var(--muted) !important;
        }}
        html body [data-baseweb="popover"],
        html body [data-baseweb="menu"],
        html body li[data-baseweb="menu-item"] {{
            background-color: var(--surface) !important;
            color: var(--text) !important;
        }}
        html body li[data-baseweb="menu-item"]:hover {{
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

        /* Scan preview beam + Skeleton Shimmer */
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
        .ds-divider-v {{
            height: 1px;
            background: var(--border);
            margin: 24px 0;
        }}
        section[data-testid="stSidebar"] [data-testid="stTooltipHoverTarget"],
        section[data-testid="stSidebar"] [data-testid="stTooltipIcon"],
        section[data-testid="stSidebar"] button[data-testid="stWidgetLabelHelp"] {{
            display: none !important;
        }}
        @media (max-width: 1024px) {{
            .main .block-container,
            div[data-testid="stMainBlockContainer"] {{
                padding: 1.25rem 1rem !important;
            }}
            [data-testid="stVerticalBlockBorderWrapper"] {{
                padding: 16px !important;
            }}
        }}
        @media (max-width: 768px) {{
            .main .block-container,
            div[data-testid="stMainBlockContainer"] {{
                padding: 0.75rem 12px !important;
            }}
            [data-testid="stHorizontalBlock"] {{
                flex-wrap: wrap !important;
            }}
            .ds-kpi {{
                min-height: 118px;
                padding: 16px;
            }}
        }}
        </style>
        """
    )
