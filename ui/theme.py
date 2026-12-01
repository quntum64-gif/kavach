"""Unified design system theme tokens and CSS injector for DocuShield AI."""

from __future__ import annotations

import streamlit as st


def render_html(html: str) -> None:
    """Render HTML safely without markdown 4-space code block interpretation."""
    cleaned = "\n".join(line.strip() for line in html.strip().splitlines() if line.strip())
    st.markdown(cleaned, unsafe_allow_html=True)


def inject_theme_css(is_dark: bool) -> None:
    """Inject enterprise dark/light design tokens and clean component styles."""
    if is_dark:
        tokens = """
        --bg-app: #0A0F1C;
        --bg-sidebar: #080D18;
        --bg-surface: #111827;
        --bg-surface-2: #1A2234;
        --border-subtle: rgba(148, 163, 184, 0.12);
        --border-strong: rgba(148, 163, 184, 0.24);
        --text-primary: #E5E7EB;
        --text-heading: #F8FAFC;
        --text-muted: #94A3B8;
        --shadow-sm: 0 2px 8px rgba(0, 0, 0, 0.28);
        --shadow-md: 0 8px 24px -4px rgba(0, 0, 0, 0.36);
        --df-bg: #111827;
        --df-alt: #1A2234;
        --df-header: #1A2234;
        --df-text: #E5E7EB;
        --df-border: rgba(148, 163, 184, 0.14);
        --ds-text: var(--text-primary);
        --ds-muted: var(--text-muted);
        --ds-surface: var(--bg-surface);
        --ds-surface-2: var(--bg-surface-2);
        --ds-border: var(--border-subtle);
        """
    else:
        tokens = """
        --bg-app: #F5F7FB;
        --bg-sidebar: #FFFFFF;
        --bg-surface: #FFFFFF;
        --bg-surface-2: #F1F5F9;
        --border-subtle: rgba(15, 23, 42, 0.08);
        --border-strong: rgba(15, 23, 42, 0.16);
        --text-primary: #0F172A;
        --text-heading: #0F172A;
        --text-muted: #64748B;
        --shadow-sm: 0 1px 4px rgba(15, 23, 42, 0.05);
        --shadow-md: 0 6px 20px -4px rgba(15, 23, 42, 0.08);
        --df-bg: #FFFFFF;
        --df-alt: #F8FAFC;
        --df-header: #F1F5F9;
        --df-text: #0F172A;
        --df-border: rgba(15, 23, 42, 0.08);
        --ds-text: var(--text-primary);
        --ds-muted: var(--text-muted);
        --ds-surface: var(--bg-surface);
        --ds-surface-2: var(--bg-surface-2);
        --ds-border: var(--border-subtle);
        """

    render_html(
        f"""
        <link rel="preconnect" href="https://fonts.googleapis.com" crossorigin>
        <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap" rel="stylesheet">
        <style>
        :root {{
            --primary: #3B82F6;
            --primary-cta: linear-gradient(135deg, #3B82F6 0%, #2563EB 100%);
            --accent: #14B8A6;
            --success: #22C55E;
            --warning: #F59E0B;
            --danger: #EF4444;
            {tokens}
        }}

        /* Typography & 8px Spacing Grid */
        html, body, .stApp, [data-testid="stAppViewContainer"], .main {{
            background-color: var(--bg-app) !important;
            color: var(--text-primary) !important;
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif !important;
            -webkit-font-smoothing: antialiased;
        }}

        /* Hide Streamlit default chrome (Deploy, Menu, Footer) cleanly */
        #MainMenu, footer, [data-testid="stDeployButton"], [data-testid="stToolbarActions"] {{
            display: none !important;
        }}
        header[data-testid="stHeader"] {{
            background: transparent !important;
            height: 2.25rem !important;
        }}
        .main .block-container,
        div[data-testid="stMainBlockContainer"],
        .block-container {{
            padding-top: 2.5rem !important;
            padding-bottom: 3rem !important;
            max-width: 1380px;
        }}

        /* Subtle CSS-only Motion */
        @keyframes dsFadeUp {{
            from {{ opacity: 0; transform: translateY(8px); }}
            to {{ opacity: 1; transform: translateY(0); }}
        }}
        @keyframes dsScanBeam {{
            0% {{ transform: translateY(0%); opacity: 0.7; }}
            50% {{ transform: translateY(220px); opacity: 1; }}
            100% {{ transform: translateY(0%); opacity: 0.7; }}
        }}
        @keyframes dsShimmer {{
            0% {{ background-position: -200% 0; }}
            100% {{ background-position: 200% 0; }}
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

        /* Sidebar */
        section[data-testid="stSidebar"] {{
            background-color: var(--bg-sidebar) !important;
            border-right: 1px solid var(--border-subtle) !important;
        }}
        section[data-testid="stSidebar"] * {{
            color: var(--text-primary) !important;
        }}
        section[data-testid="stSidebar"] hr {{
            border-color: var(--border-subtle) !important;
            margin: 12px 0 !important;
        }}
        section[data-testid="stSidebar"] div[class*="st-key-nav_btn_"] button {{
            justify-content: flex-start !important;
            text-align: left !important;
            background: transparent !important;
            border: 1px solid transparent !important;
            border-left: 3px solid transparent !important;
            color: var(--text-muted) !important;
            padding: 8px 12px !important;
            border-radius: 10px !important;
            font-weight: 500 !important;
            font-size: 14px !important;
            box-shadow: none !important;
            transition: background-color 150ms ease, color 150ms ease !important;
        }}
        section[data-testid="stSidebar"] div[class*="st-key-nav_btn_"] button * {{
            color: var(--text-muted) !important;
        }}
        section[data-testid="stSidebar"] div[class*="st-key-nav_btn_"] button:hover {{
            background-color: var(--bg-surface-2) !important;
            color: var(--text-heading) !important;
        }}
        section[data-testid="stSidebar"] div[class*="st-key-nav_btn_"] button:hover * {{
            color: var(--text-heading) !important;
        }}
        section[data-testid="stSidebar"] div[class*="st-key-nav_btn_"] button[kind="primary"] {{
            background: rgba(59, 130, 246, 0.12) !important;
            border-color: transparent !important;
            border-left: 3px solid var(--primary) !important;
            color: var(--text-heading) !important;
            box-shadow: none !important;
        }}
        section[data-testid="stSidebar"] div[class*="st-key-nav_btn_"] button[kind="primary"] * {{
            color: var(--primary) !important;
            font-weight: 600 !important;
        }}
        section[data-testid="stSidebar"] [data-testid="stCheckbox"] {{
            padding: 4px 0 !important;
            border: none !important;
            background: transparent !important;
        }}
        section[data-testid="stSidebar"] [data-testid="stCheckbox"] label p {{
            font-size: 13px !important;
            color: var(--text-primary) !important;
        }}
        section[data-testid="stSidebar"] [data-testid="stTextInput"] label p {{
            font-size: 12px !important;
            font-weight: 600 !important;
            color: var(--text-muted) !important;
        }}

        /* Top Bar */
        .ds-topbar {{
            background: var(--bg-surface);
            border: 1px solid var(--border-subtle);
            border-radius: 12px;
            padding: 12px 20px;
            margin-bottom: 20px;
            display: flex;
            align-items: center;
            justify-content: space-between;
            flex-wrap: wrap;
            gap: 12px;
            box-shadow: var(--shadow-sm);
            animation: dsFadeUp 180ms ease-out;
        }}
        .ds-card {{
            background: var(--bg-surface);
            border: 1px solid var(--border-subtle);
            border-radius: 12px;
            padding: 16px 20px;
            box-shadow: var(--shadow-sm);
            transition: transform 160ms ease, box-shadow 160ms ease, border-color 160ms ease;
            animation: dsFadeUp 220ms ease-out both;
        }}
        .ds-card:hover {{
            transform: translateY(-1px);
            box-shadow: var(--shadow-md);
            border-color: var(--border-strong);
        }}
        .ds-kpi {{
            background: var(--bg-surface);
            border: 1px solid var(--border-subtle);
            border-radius: 12px;
            padding: 16px;
            height: 100%;
            min-height: 124px;
            display: flex;
            flex-direction: column;
            justify-content: space-between;
            box-shadow: var(--shadow-sm);
            transition: transform 160ms ease, box-shadow 160ms ease;
            animation: dsFadeUp 220ms ease-out both;
        }}
        .ds-kpi:hover {{
            transform: translateY(-2px);
            box-shadow: var(--shadow-md);
        }}
        .ds-kpi-label {{
            font-size: 12px;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.04em;
            color: var(--text-muted);
        }}
        .ds-kpi-val {{
            font-size: 28px;
            font-weight: 700;
            color: var(--text-heading);
            line-height: 1.15;
            margin-top: 6px;
            font-variant-numeric: tabular-nums;
        }}
        .ds-badge {{
            display: inline-flex;
            align-items: center;
            gap: 5px;
            padding: 3px 10px;
            border-radius: 9999px;
            font-size: 12px;
            font-weight: 600;
            border: 1px solid var(--border-subtle);
            background: var(--bg-surface-2);
            color: var(--text-primary);
            white-space: nowrap;
        }}
        .ds-badge.success {{
            background: rgba(34, 197, 94, 0.12);
            color: #22C55E;
            border-color: rgba(34, 197, 94, 0.28);
        }}
        .ds-badge.warning {{
            background: rgba(245, 158, 11, 0.12);
            color: #F59E0B;
            border-color: rgba(245, 158, 11, 0.28);
        }}
        .ds-badge.danger {{
            background: rgba(239, 68, 68, 0.12);
            color: #EF4444;
            border-color: rgba(239, 68, 68, 0.28);
        }}
        .ds-badge.teal {{
            background: rgba(20, 184, 166, 0.12);
            color: #14B8A6;
            border-color: rgba(20, 184, 166, 0.28);
        }}
        .ds-badge.blue {{
            background: rgba(59, 130, 246, 0.12);
            color: #3B82F6;
            border-color: rgba(59, 130, 246, 0.28);
        }}

        /* Buttons */
        html body .stApp button,
        html body [data-testid="stButton"] button,
        html body [data-testid="stDownloadButton"] button {{
            background: var(--bg-surface) !important;
            color: var(--text-primary) !important;
            border: 1px solid var(--border-strong) !important;
            border-radius: 10px !important;
            font-weight: 600 !important;
            font-size: 14px !important;
            padding: 8px 14px !important;
            box-shadow: none !important;
            transition: background-color 150ms ease, border-color 150ms ease, transform 150ms ease !important;
        }}
        html body .stApp button *,
        html body [data-testid="stButton"] button *,
        html body [data-testid="stDownloadButton"] button * {{
            color: var(--text-primary) !important;
        }}
        html body .stApp button:hover,
        html body [data-testid="stButton"] button:hover,
        html body [data-testid="stDownloadButton"] button:hover {{
            background: var(--bg-surface-2) !important;
            border-color: var(--primary) !important;
        }}
        html body .stApp button[kind="primary"],
        html body button[data-testid="baseButton-primary"],
        html body button[kind="primary"] *,
        html body button[data-testid="baseButton-primary"] *,
        html body [data-testid="stFormSubmitButton"] button,
        html body [data-testid="stFormSubmitButton"] button * {{
            background: var(--primary-cta) !important;
            color: #FFFFFF !important;
            border: 1px solid rgba(255, 255, 255, 0.12) !important;
            box-shadow: 0 2px 8px rgba(59, 130, 246, 0.25) !important;
        }}

        /* Inputs, Selects, Uploader, Forms, Tables */
        html body [data-testid="stTextInput"] input,
        html body input[type="text"],
        html body input[type="password"] {{
            background-color: var(--bg-surface) !important;
            color: var(--text-primary) !important;
            border: 1px solid var(--border-strong) !important;
            border-radius: 10px !important;
            padding: 8px 12px !important;
            font-size: 14px !important;
        }}
        html body [data-baseweb="select"],
        html body [data-baseweb="select"] > div,
        html body [data-baseweb="select"] div,
        html body [data-baseweb="select"] *,
        html body [data-baseweb="select"] svg {{
            background-color: var(--bg-surface) !important;
            color: var(--text-primary) !important;
            fill: var(--text-muted) !important;
        }}
        html body [data-baseweb="select"] > div {{
            border: 1px solid var(--border-strong) !important;
            border-radius: 10px !important;
        }}
        html body [data-baseweb="popover"],
        html body [data-baseweb="menu"],
        html body li[data-baseweb="menu-item"] {{
            background-color: var(--bg-surface) !important;
            color: var(--text-primary) !important;
        }}
        html body li[data-baseweb="menu-item"]:hover {{
            background-color: var(--bg-surface-2) !important;
            color: var(--primary) !important;
        }}
        [data-testid="stFileUploader"] {{
            background: var(--bg-surface) !important;
            border: 1px solid var(--border-subtle) !important;
            border-radius: 12px !important;
            padding: 12px !important;
        }}
        html body [data-testid="stFileUploaderDropzone"],
        html body [data-testid="stFileUploader"] section {{
            background: var(--bg-surface-2) !important;
            border: 1.5px dashed var(--border-strong) !important;
            border-radius: 10px !important;
        }}
        html body [data-testid="stFileUploaderDropzone"]:hover,
        html body [data-testid="stFileUploader"] section:hover {{
            border-color: var(--accent) !important;
        }}
        html body [data-testid="stFileUploaderDropzone"] *,
        html body [data-testid="stFileUploader"] section * {{
            color: var(--text-primary) !important;
        }}
        html body [data-testid="stForm"],
        div[data-testid="stVerticalBlockBorderWrapper"] {{
            background: var(--bg-surface) !important;
            border: 1px solid var(--border-subtle) !important;
            border-radius: 12px !important;
            box-shadow: var(--shadow-sm) !important;
            padding: 16px !important;
        }}
        [data-testid="stExpander"] {{
            background: var(--bg-surface) !important;
            border: 1px solid var(--border-subtle) !important;
            border-radius: 12px !important;
        }}
        [data-testid="stExpander"] summary,
        [data-testid="stExpander"] summary p {{
            color: var(--text-heading) !important;
            font-weight: 600 !important;
        }}
        div[data-testid="stDialog"] > div > div,
        div[role="dialog"] {{
            background: var(--bg-surface) !important;
            border: 1px solid var(--border-subtle) !important;
            color: var(--text-primary) !important;
            border-radius: 12px !important;
        }}
        .main label,
        .main [data-testid="stWidgetLabel"] p,
        div[data-testid="stMainBlockContainer"] label,
        div[data-testid="stMainBlockContainer"] [data-testid="stWidgetLabel"] p {{
            color: var(--text-primary) !important;
            font-weight: 600 !important;
            font-size: 14px !important;
        }}
        .stTabs [data-baseweb="tab-list"] {{
            gap: 8px;
            border-bottom: 1px solid var(--border-subtle);
        }}
        .stTabs [data-baseweb="tab"] {{
            padding: 8px 14px;
            font-weight: 600;
            font-size: 14px;
            color: var(--text-muted) !important;
        }}
        .stTabs [aria-selected="true"] {{
            color: var(--primary) !important;
            border-bottom: 2px solid var(--primary) !important;
        }}

        /* Tables & Risk Bars */
        .ds-table-wrap {{
            background: var(--bg-surface);
            border: 1px solid var(--border-subtle);
            border-radius: 12px;
            overflow: hidden;
            box-shadow: var(--shadow-sm);
        }}
        .ds-table-scroll {{
            max-height: 520px;
            overflow: auto;
        }}
        .ds-table {{
            width: 100%;
            border-collapse: collapse;
            text-align: left;
            font-size: 14px;
        }}
        .ds-table thead th {{
            position: sticky;
            top: 0;
            z-index: 2;
            background: var(--bg-surface-2);
            color: var(--text-muted);
            font-size: 12px;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.04em;
            padding: 10px 14px;
            border-bottom: 1px solid var(--border-subtle);
            white-space: nowrap;
        }}
        .ds-table tbody tr {{
            border-bottom: 1px solid var(--border-subtle);
            transition: background-color 140ms ease;
        }}
        .ds-table tbody tr:hover {{
            background: var(--bg-surface-2);
        }}
        .ds-table tbody td {{
            padding: 12px 14px;
            color: var(--text-primary);
            vertical-align: middle;
            white-space: nowrap;
        }}

        .ds-scan-stage,
        .ds-scan-box {{
            position: relative;
            overflow: hidden;
            border-radius: 12px;
            border: 1px solid var(--border-strong);
            background: var(--bg-surface-2);
            padding: 16px;
        }}
        .ds-scan-beam,
        .ds-scan-line {{
            position: absolute;
            left: 0;
            right: 0;
            top: 0;
            height: 2px;
            background: linear-gradient(90deg, transparent, #14B8A6, transparent);
            box-shadow: 0 0 10px #14B8A6;
            animation: dsScanBeam 2.0s ease-in-out infinite;
            pointer-events: none;
        }}
        .ds-hero-banner {{
            background: var(--bg-surface);
            border: 1px solid var(--border-subtle);
            border-radius: 12px;
            box-shadow: var(--shadow-md);
        }}
        .ds-chip {{
            display: inline-flex;
            align-items: center;
            padding: 2px 9px;
            border-radius: 9999px;
            font-size: 11px;
            font-weight: 600;
            background: var(--bg-surface-2);
            border: 1px solid var(--border-subtle);
            color: var(--text-muted);
        }}
        .ds-nav-active {{
            background: rgba(59, 130, 246, 0.14);
            border-left: 3px solid #3B82F6;
        }}
        .ds-nav-idle {{
            background: transparent;
        }}
        .ds-fade-up {{
            animation: dsFadeUp 220ms ease-out both;
        }}
        .ds-skeleton {{
            height: 14px;
            border-radius: 6px;
            background: linear-gradient(90deg, var(--bg-surface-2) 25%, var(--border-subtle) 50%, var(--bg-surface-2) 75%);
            background-size: 200% 100%;
            animation: dsShimmer 1.4s infinite linear;
        }}

        [data-testid="stDataFrame"],
        div[data-testid="stDataFrame"] {{
            background: var(--df-bg) !important;
            border: 1px solid var(--df-border) !important;
            border-radius: 12px !important;
            --gdg-bg-cell: var(--df-bg) !important;
            --gdg-bg-cell-medium: var(--df-alt) !important;
            --gdg-bg-header: var(--df-header) !important;
            --gdg-text-dark: var(--df-text) !important;
            --gdg-text-medium: var(--df-text) !important;
            --gdg-border-color: var(--df-border) !important;
        }}
        section[data-testid="stSidebar"] [data-testid="stTooltipHoverTarget"],
        section[data-testid="stSidebar"] [data-testid="stTooltipIcon"],
        section[data-testid="stSidebar"] button[data-testid="stWidgetLabelHelp"] {{
            display: none !important;
        }}
        @media (max-width: 768px) {{
            .main .block-container,
            div[data-testid="stMainBlockContainer"] {{
                padding-top: 2rem !important;
                padding-left: 12px !important;
                padding-right: 12px !important;
            }}
        }}
        </style>
        """
    )
