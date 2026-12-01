"""DocuShield AI (KAVACH) – Enterprise Document Security & Tampering Defense (Streamlit Frontend).

Modern SaaS presentation layer built over KAVACH's defensive computer vision,
PyMuPDF structural traversal, OCR extraction, and arithmetic verification pipeline.
"""

from __future__ import annotations

import html as html_lib
import os
import sys
import time
import types
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

# Ensure 'core' package resolves whether modules are in ./core or in project root (cloud deployment fallback)
if "core" not in sys.modules:
    try:
        import core  # noqa: F401
    except (ModuleNotFoundError, ImportError):
        core_pkg = types.ModuleType("core")
        core_pkg.__path__ = ["."]
        sys.modules["core"] = core_pkg

import streamlit.runtime

# Automatically bootstrap Streamlit web server if invoked directly via `python app.py`
if __name__ == "__main__" and not streamlit.runtime.exists():
    from streamlit.web import cli as stcli

    sys.argv = ["streamlit", "run", __file__] + sys.argv[1:]
    sys.exit(stcli.main())

import streamlit as st

from core.config import (
    APP_TITLE,
    APP_VERSION,
    DOCUMENT_TYPES,
    FORENSIC_DISCLAIMER,
    MAX_FILE_SIZE_MB,
    SHORT_DISCLAIMER,
)
from core.document_loader import DocumentLoadError
from core.firebase_service import FirebaseService

# -----------------------------------------------------------------------------
# Streamlit Page Configuration
# -----------------------------------------------------------------------------
_FAVICON_SVG = (
    "data:image/svg+xml,"
    "%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' "
    "stroke='%234F46E5' stroke-width='2.2' stroke-linecap='round' stroke-linejoin='round'%3E"
    "%3Cpath d='M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z'/%3E"
    "%3Cpath d='m9 12 2 2 4-4' stroke='%2306B6D4'/%3E%3C/svg%3E"
)

st.set_page_config(
    page_title="DocuShield AI | Enterprise Document Verification",
    page_icon=_FAVICON_SVG,
    layout="wide",
    initial_sidebar_state="expanded",
)


# -----------------------------------------------------------------------------
# Safe HTML & Lucide SVG Icon Helpers
# -----------------------------------------------------------------------------
def render_html(html: str) -> None:
    """Render HTML safely without markdown 4-space code block interpretation."""
    cleaned = "\n".join(line.strip() for line in html.strip().splitlines() if line.strip())
    st.markdown(cleaned, unsafe_allow_html=True)


def esc(text: Any) -> str:
    """Escape text for safe inline HTML rendering."""
    return html_lib.escape(str(text or ""))


_LUCIDE_PATHS: Dict[str, str] = {
    "shield": '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/>',
    "shield-check": '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/><path d="m9 12 2 2 4-4"/>',
    "shield-alert": '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/><path d="M12 8v4"/><path d="M12 16h.01"/>',
    "layers": '<polygon points="12 2 2 7 12 12 22 7 12 2"/><polyline points="2 17 12 22 22 17"/><polyline points="2 12 12 17 22 12"/>',
    "file-scan": '<path d="M20 10V7l-5-5H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h4"/><polyline points="14 2 14 8 20 8"/><path d="M16 14h2a2 2 0 0 1 2 2v2"/><path d="M20 22h-2a2 2 0 0 1-2-2v-2"/><path d="M12 18h10"/>',
    "file-text": '<path d="M15 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7Z"/><path d="M14 2v4a2 2 0 0 0 2 2h4"/><path d="M10 9H8"/><path d="M16 13H8"/><path d="M16 17H8"/>',
    "history": '<path d="M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8"/><path d="M3 3v5h5"/><path d="M12 7v5l4 2"/>',
    "settings": '<path d="M12.22 2h-.44a2 2 0 0 0-2 2v.18a2 2 0 0 1-1 1.73l-.43.25a2 2 0 0 1-2 0l-.15-.08a2 2 0 0 0-2.73.73l-.22.38a2 2 0 0 0 .73 2.73l.15.1a2 2 0 0 1 1 1.72v.51a2 2 0 0 1-1 1.74l-.15.09a2 2 0 0 0-.73 2.73l.22.38a2 2 0 0 0 2.73.73l.15-.08a2 2 0 0 1 2 0l.43.25a2 2 0 0 1 1 1.73V20a2 2 0 0 0 2 2h.44a2 2 0 0 0 2-2v-.18a2 2 0 0 1 1-1.73l.43-.25a2 2 0 0 1 2 0l.15.08a2 2 0 0 0 2.73-.73l.22-.39a2 2 0 0 0-.73-2.73l-.15-.08a2 2 0 0 1-1-1.74v-.5a2 2 0 0 1 1-1.74l.15-.09a2 2 0 0 0 .73-2.73l-.22-.38a2 2 0 0 0-2.73-.73l-.15.08a2 2 0 0 1-2 0l-.43-.25a2 2 0 0 1-1-1.73V4a2 2 0 0 0-2-2z"/><circle cx="12" cy="12" r="3"/>',
    "search": '<circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/>',
    "bell": '<path d="M6 8a6 6 0 0 1 12 0c0 7 3 9 3 9H3s3-2 3-9"/><path d="M10.3 21a1.94 1.94 0 0 0 3.4 0"/>',
    "sun": '<circle cx="12" cy="12" r="4"/><path d="M12 2v2"/><path d="M12 20v2"/><path d="m4.93 4.93 1.41 1.41"/><path d="m17.66 17.66 1.41 1.41"/><path d="M2 12h2"/><path d="M20 12h2"/><path d="m6.34 17.66-1.41 1.41"/><path d="m19.07 4.93-1.41 1.41"/>',
    "moon": '<path d="M12 3a6 6 0 0 0 9 9 9 9 0 1 1-9-9Z"/>',
    "user": '<path d="M19 21v-2a4 4 0 0 0-4-4H9a4 4 0 0 0-4 4v2"/><circle cx="12" cy="7" r="4"/>',
    "upload-cloud": '<path d="M4 14.899A7 7 0 1 1 15.71 8h1.79a4.5 4.5 0 0 1 2.5 8.242"/><path d="M12 12v9"/><path d="m16 16-4-4-4 4"/>',
    "check-circle-2": '<circle cx="12" cy="12" r="10"/><path d="m9 12 2 2 4-4"/>',
    "alert-triangle": '<path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3Z"/><path d="M12 9v4"/><path d="M12 17h.01"/>',
    "clock": '<circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/>',
    "download": '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="7 10 12 15 17 10"/><line x1="12" x2="12" y1="15" y2="3"/>',
    "eye": '<path d="M2 12s3-7 10-7 10 7 10 7-3 7-10 7-10-7-10-7Z"/><circle cx="12" cy="12" r="3"/>',
    "calculator": '<rect width="16" height="20" x="4" y="2" rx="2"/><line x1="8" x2="16" y1="6" y2="6"/><line x1="16" x2="16" y1="14" y2="18"/><path d="M16 10h.01"/><path d="M12 10h.01"/><path d="M8 10h.01"/><path d="M12 14h.01"/><path d="M8 14h.01"/><path d="M12 18h.01"/><path d="M8 18h.01"/>',
    "calendar": '<rect width="18" height="18" x="3" y="4" rx="2" ry="2"/><line x1="16" x2="16" y1="2" y2="6"/><line x1="8" x2="8" y1="2" y2="6"/><line x1="3" x2="21" y1="10" y2="10"/>',
    "cpu": '<rect width="16" height="16" x="4" y="4" rx="2"/><rect width="6" height="6" x="9" y="9" rx="1"/><path d="M15 2v2"/><path d="M15 20v2"/><path d="M2 15h2"/><path d="M2 9h2"/><path d="M20 15h2"/><path d="M20 9h2"/><path d="M9 2v2"/><path d="M9 20v2"/>',
    "database": '<ellipse cx="12" cy="5" rx="9" ry="3"/><path d="M3 5V19A9 3 0 0 0 21 19V5"/><path d="M3 12A9 3 0 0 0 21 12"/>',
    "lock": '<rect width="18" height="11" x="3" y="11" rx="2" ry="2"/><path d="M7 11V7a5 5 0 0 1 10 0v4"/>',
    "activity": '<path d="M22 12h-4l-3 9L9 3l-3 9H2"/>',
    "file-check": '<path d="M15 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7Z"/><path d="M14 2v4a2 2 0 0 0 2 2h4"/><path d="m9 15 2 2 4-4"/>',
}


def lucide_svg(name: str, size: int = 18, color: str = "currentColor", stroke_width: float = 2.0) -> str:
    """Return an inline Lucide vector icon SVG string."""
    paths = _LUCIDE_PATHS.get(name, _LUCIDE_PATHS["shield"])
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" '
        f'viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="{stroke_width}" '
        f'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" '
        f'style="display:inline-block; vertical-align:middle; flex-shrink:0;">{paths}</svg>'
    )


def _sparkline_svg(values: List[int], color: str = "#06B6D4") -> str:
    """Render a crisp lightweight SVG trend sparkline."""
    pts = values if values and len(values) >= 2 else [2, 3, 2, 4, 3, 5]
    max_v = max(pts) if max(pts) > 0 else 1
    min_v = min(pts)
    span = (max_v - min_v) or 1
    w, h = 84, 26
    coords = []
    for i, val in enumerate(pts):
        x = round(i * (w / max(1, len(pts) - 1)), 1)
        y = round(h - 3 - ((val - min_v) / span) * (h - 6), 1)
        coords.append(f"{x},{y}")
    poly = " ".join(coords)
    return (
        f'<svg width="{w}" height="{h}" viewBox="0 0 {w} {h}" fill="none" aria-hidden="true">'
        f'<polyline points="{poly}" stroke="{color}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>'
        f"</svg>"
    )


# -----------------------------------------------------------------------------
# Theme & Design System CSS Injector (Dark & Light Mode via CSS Variables)
# -----------------------------------------------------------------------------
def _inject_design_system(is_dark: bool) -> None:
    """Inject modern SaaS design system CSS with light/dark tokens and GPU-friendly animations."""
    if is_dark:
        tokens = """
        --bg-app: #0B1020;
        --bg-sidebar: #080C19;
        --bg-surface: #121A2F;
        --bg-surface-hover: #17223D;
        --bg-elevated: #0F1629;
        --bg-glass: rgba(18, 26, 47, 0.82);
        --border-subtle: rgba(255, 255, 255, 0.08);
        --border-strong: rgba(255, 255, 255, 0.16);
        --text-primary: #F8FAFC;
        --text-secondary: #94A3B8;
        --text-muted: #64748B;
        --shadow-card: 0 8px 24px -4px rgba(0, 0, 0, 0.45), 0 2px 6px -1px rgba(0, 0, 0, 0.25);
        --shadow-hover: 0 16px 32px -6px rgba(0, 0, 0, 0.55), 0 0 0 1px rgba(6, 182, 212, 0.35);
        --df-bg: #121A2F;
        --df-cell-alt: #0F1629;
        --df-header: #17213B;
        --df-text: #F8FAFC;
        --df-border: rgba(255, 255, 255, 0.08);
        """
    else:
        tokens = """
        --bg-app: #F8FAFC;
        --bg-sidebar: #FFFFFF;
        --bg-surface: #FFFFFF;
        --bg-surface-hover: #F1F5F9;
        --bg-elevated: #F1F5F9;
        --bg-glass: rgba(255, 255, 255, 0.86);
        --border-subtle: rgba(15, 23, 42, 0.08);
        --border-strong: rgba(15, 23, 42, 0.16);
        --text-primary: #0F172A;
        --text-secondary: #475569;
        --text-muted: #64748B;
        --shadow-card: 0 4px 16px -2px rgba(15, 23, 42, 0.06), 0 1px 4px -1px rgba(15, 23, 42, 0.04);
        --shadow-hover: 0 12px 28px -4px rgba(79, 70, 229, 0.14), 0 0 0 1px rgba(79, 70, 229, 0.28);
        --df-bg: #FFFFFF;
        --df-cell-alt: #F8FAFC;
        --df-header: #F1F5F9;
        --df-text: #0F172A;
        --df-border: rgba(15, 23, 42, 0.08);
        """

    render_html(
        f"""
        <link rel="preconnect" href="https://fonts.googleapis.com" crossorigin>
        <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap" rel="stylesheet">
        <style>
        :root {{
            --primary-indigo: #4F46E5;
            --primary-blue: #2563EB;
            --primary-grad: linear-gradient(135deg, #4F46E5 0%, #2563EB 100%);
            --accent-cyan: #06B6D4;
            --success: #10B981;
            --warning: #F59E0B;
            --danger: #EF4444;
            {tokens}
        }}

        /* App Canvas & Typography Scale (12 / 14 / 16 / 20 / 28 / 36) */
        html, body, .stApp, [data-testid="stAppViewContainer"], .main {{
            background-color: var(--bg-app) !important;
            color: var(--text-primary) !important;
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif !important;
            -webkit-font-smoothing: antialiased;
        }}
        header[data-testid="stHeader"] {{
            background: transparent !important;
            height: 2.75rem !important;
        }}
        .main .block-container,
        div[data-testid="stMainBlockContainer"],
        .block-container {{
            padding-top: 3.25rem !important;
            padding-bottom: 3rem !important;
            max-width: 1400px;
        }}

        /* GPU-Friendly Keyframe Animations (150-300ms ease-out + subtle scan effects) */
        @keyframes fadeSlideUp {{
            from {{ opacity: 0; transform: translateY(10px); }}
            to {{ opacity: 1; transform: translateY(0); }}
        }}
        @keyframes scanLineMove {{
            0% {{ transform: translateY(0%); opacity: 0.75; }}
            50% {{ transform: translateY(260px); opacity: 1; }}
            100% {{ transform: translateY(0%); opacity: 0.75; }}
        }}
        @keyframes heroGradientShift {{
            0% {{ background-position: 0% 50%; }}
            50% {{ background-position: 100% 50%; }}
            100% {{ background-position: 0% 50%; }}
        }}
        @keyframes shieldPulse {{
            0%, 100% {{ transform: scale(1); box-shadow: 0 0 0 0 rgba(6, 182, 212, 0.45); }}
            50% {{ transform: scale(1.04); box-shadow: 0 0 0 10px rgba(6, 182, 212, 0); }}
        }}
        @keyframes shimmerWave {{
            0% {{ background-position: -200% 0; }}
            100% {{ background-position: 200% 0; }}
        }}
        @keyframes ringDraw {{
            from {{ stroke-dashoffset: 251.2; }}
        }}

        @media (prefers-reduced-motion: reduce) {{
            *, *::before, *::after {{
                animation-duration: 0.01ms !important;
                animation-iteration-count: 1 !important;
                transition-duration: 0.01ms !important;
                scroll-behavior: auto !important;
            }}
        }}

        /* Focus-visible WCAG AA Accessibility Rings */
        button:focus-visible, input:focus-visible, select:focus-visible, [tabindex]:focus-visible {{
            outline: 2px solid var(--accent-cyan) !important;
            outline-offset: 2px !important;
        }}

        /* Sidebar Styling */
        section[data-testid="stSidebar"] {{
            background-color: var(--bg-sidebar) !important;
            border-right: 1px solid var(--border-subtle) !important;
            transition: width 220ms ease-out;
        }}
        section[data-testid="stSidebar"] * {{
            color: var(--text-primary) !important;
        }}
        section[data-testid="stSidebar"] hr {{
            border-color: var(--border-subtle) !important;
            margin: 16px 0 !important;
        }}
        section[data-testid="stSidebar"] div[class*="st-key-nav_btn_"] button {{
            justify-content: flex-start !important;
            text-align: left !important;
            background: transparent !important;
            border: 1px solid transparent !important;
            color: var(--text-secondary) !important;
            padding: 10px 14px !important;
            border-radius: 12px !important;
            font-weight: 600 !important;
            font-size: 14px !important;
            box-shadow: none !important;
            transition: transform 180ms ease-out, background-color 180ms ease-out, color 180ms ease-out !important;
        }}
        section[data-testid="stSidebar"] div[class*="st-key-nav_btn_"] button * {{
            color: var(--text-secondary) !important;
        }}
        section[data-testid="stSidebar"] div[class*="st-key-nav_btn_"] button:hover {{
            background-color: var(--bg-surface-hover) !important;
            color: var(--text-primary) !important;
            transform: translateX(2px) !important;
        }}
        section[data-testid="stSidebar"] div[class*="st-key-nav_btn_"] button:hover * {{
            color: var(--text-primary) !important;
        }}
        section[data-testid="stSidebar"] div[class*="st-key-nav_btn_"] button[kind="primary"] {{
            background: var(--primary-grad) !important;
            color: #FFFFFF !important;
            border: 1px solid rgba(255, 255, 255, 0.14) !important;
            box-shadow: 0 4px 14px rgba(79, 70, 229, 0.3) !important;
        }}
        section[data-testid="stSidebar"] div[class*="st-key-nav_btn_"] button[kind="primary"] * {{
            color: #FFFFFF !important;
            font-weight: 700 !important;
        }}
        section[data-testid="stSidebar"] [data-testid="stCheckbox"] {{
            background: var(--bg-surface) !important;
            border: 1px solid var(--border-subtle) !important;
            border-radius: 12px !important;
            padding: 8px 12px !important;
            margin-bottom: 8px !important;
        }}
        section[data-testid="stSidebar"] [data-testid="stCheckbox"] label p {{
            font-size: 13px !important;
            font-weight: 600 !important;
            color: var(--text-primary) !important;
        }}
        section[data-testid="stSidebar"] [data-testid="stTextInput"] label p {{
            font-size: 12px !important;
            font-weight: 700 !important;
            text-transform: uppercase !important;
            letter-spacing: 0.05em !important;
            color: var(--text-secondary) !important;
        }}

        /* Top Glass Navbar */
        .ds-navbar {{
            background: var(--bg-glass);
            backdrop-filter: blur(12px);
            -webkit-backdrop-filter: blur(12px);
            border: 1px solid var(--border-subtle);
            border-radius: 16px;
            padding: 12px 20px;
            margin-bottom: 20px;
            display: flex;
            align-items: center;
            justify-content: space-between;
            flex-wrap: wrap;
            gap: 12px;
            box-shadow: var(--shadow-card);
            animation: fadeSlideUp 200ms ease-out;
        }}
        .ds-brand-mark {{
            width: 38px;
            height: 38px;
            border-radius: 12px;
            background: var(--primary-grad);
            color: #FFFFFF;
            display: inline-flex;
            align-items: center;
            justify-content: center;
            box-shadow: 0 4px 12px rgba(79, 70, 229, 0.35);
            flex-shrink: 0;
        }}
        .ds-nav-title {{
            font-size: 16px;
            font-weight: 700;
            color: var(--text-primary);
            margin: 0;
            line-height: 1.25;
        }}
        .ds-nav-sub {{
            font-size: 12px;
            color: var(--text-secondary);
            margin: 0;
        }}
        .ds-pill {{
            display: inline-flex;
            align-items: center;
            gap: 6px;
            padding: 5px 12px;
            border-radius: 9999px;
            font-size: 12px;
            font-weight: 600;
            border: 1px solid var(--border-subtle);
            background: var(--bg-surface);
            color: var(--text-primary);
        }}
        .ds-pill.success {{
            background: rgba(16, 185, 129, 0.12);
            color: #10B981;
            border-color: rgba(16, 185, 129, 0.28);
        }}
        .ds-pill.warning {{
            background: rgba(245, 158, 11, 0.12);
            color: #F59E0B;
            border-color: rgba(245, 158, 11, 0.28);
        }}
        .ds-pill.danger {{
            background: rgba(239, 68, 68, 0.12);
            color: #EF4444;
            border-color: rgba(239, 68, 68, 0.28);
        }}
        .ds-pill.cyan {{
            background: rgba(6, 182, 212, 0.12);
            color: #06B6D4;
            border-color: rgba(6, 182, 212, 0.3);
        }}

        /* Reusable SaaS Card Component */
        .ds-card {{
            background: var(--bg-glass);
            backdrop-filter: blur(10px);
            -webkit-backdrop-filter: blur(10px);
            border: 1px solid var(--border-subtle);
            border-radius: 16px;
            padding: 20px;
            box-shadow: var(--shadow-card);
            transition: transform 200ms ease-out, box-shadow 200ms ease-out, border-color 200ms ease-out;
            animation: fadeSlideUp 220ms ease-out both;
        }}
        .ds-card:hover {{
            transform: translateY(-2px);
            box-shadow: var(--shadow-hover);
        }}
        .ds-kpi-card {{
            background: var(--bg-surface);
            border: 1px solid var(--border-subtle);
            border-radius: 16px;
            padding: 20px;
            box-shadow: var(--shadow-card);
            transition: transform 180ms ease-out, box-shadow 180ms ease-out;
            animation: fadeSlideUp 240ms ease-out both;
        }}
        .ds-kpi-card:hover {{
            transform: translateY(-2px);
            box-shadow: var(--shadow-hover);
        }}
        .ds-kpi-label {{
            font-size: 12px;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.05em;
            color: var(--text-secondary);
        }}
        .ds-kpi-value {{
            font-size: 28px;
            font-weight: 800;
            color: var(--text-primary);
            line-height: 1.15;
            margin-top: 6px;
            font-variant-numeric: tabular-nums;
        }}
        .ds-kpi-icon {{
            width: 36px;
            height: 36px;
            border-radius: 12px;
            display: inline-flex;
            align-items: center;
            justify-content: center;
        }}

        /* Animated Skeleton Shimmer */
        .ds-skeleton {{
            height: 14px;
            border-radius: 8px;
            background: linear-gradient(90deg, var(--bg-elevated) 25%, var(--border-subtle) 50%, var(--bg-elevated) 75%);
            background-size: 200% 100%;
            animation: shimmerWave 1.4s infinite linear;
        }}

        /* Global Button System */
        html body .stApp button,
        html body [data-testid="stAppViewContainer"] button,
        html body [data-testid="stButton"] button,
        html body [data-testid="stDownloadButton"] button,
        html body button[data-testid="baseButton-secondary"],
        html body button[kind="secondary"] {{
            background: var(--bg-surface) !important;
            color: var(--text-primary) !important;
            border: 1px solid var(--border-strong) !important;
            border-radius: 12px !important;
            font-weight: 600 !important;
            font-size: 14px !important;
            padding: 8px 16px !important;
            box-shadow: none !important;
            transition: transform 160ms ease-out, border-color 160ms ease-out, background-color 160ms ease-out !important;
        }}
        html body .stApp button *,
        html body [data-testid="stButton"] button *,
        html body [data-testid="stDownloadButton"] button * {{
            color: var(--text-primary) !important;
        }}
        html body .stApp button:hover,
        html body [data-testid="stButton"] button:hover,
        html body [data-testid="stDownloadButton"] button:hover {{
            background: var(--bg-surface-hover) !important;
            border-color: var(--accent-cyan) !important;
            transform: translateY(-1px) !important;
        }}
        html body .stApp button:active {{
            transform: translateY(0px) scale(0.99) !important;
        }}

        /* Primary Gradient Buttons */
        html body .stApp button[kind="primary"],
        html body button[data-testid="baseButton-primary"],
        html body button[kind="primary"] *,
        html body button[data-testid="baseButton-primary"] *,
        html body [data-testid="stFormSubmitButton"] button,
        html body [data-testid="stFormSubmitButton"] button * {{
            background: var(--primary-grad) !important;
            color: #FFFFFF !important;
            border: 1px solid rgba(255, 255, 255, 0.16) !important;
            box-shadow: 0 4px 14px rgba(79, 70, 229, 0.35) !important;
        }}
        html body .stApp button[kind="primary"]:hover,
        html body button[data-testid="baseButton-primary"]:hover,
        html body [data-testid="stFormSubmitButton"] button:hover {{
            filter: brightness(1.08);
            box-shadow: 0 8px 20px rgba(37, 99, 235, 0.42) !important;
        }}

        /* Inputs, Selectbox, Dropzone, Tabs, Forms, Dialogs */
        html body [data-testid="stTextInput"] input,
        html body input[type="text"],
        html body input[type="password"] {{
            background-color: var(--bg-surface) !important;
            color: var(--text-primary) !important;
            border: 1px solid var(--border-strong) !important;
            border-radius: 12px !important;
            padding: 10px 14px !important;
            font-size: 14px !important;
        }}
        html body [data-baseweb="select"],
        html body [data-baseweb="select"] > div,
        html body [data-baseweb="select"] div,
        html body [data-baseweb="select"] *,
        html body [data-baseweb="select"] svg {{
            background-color: var(--bg-surface) !important;
            color: var(--text-primary) !important;
            fill: var(--text-secondary) !important;
        }}
        html body [data-baseweb="select"] > div {{
            border: 1px solid var(--border-strong) !important;
            border-radius: 12px !important;
        }}
        html body [data-baseweb="popover"],
        html body [data-baseweb="menu"],
        html body li[data-baseweb="menu-item"] {{
            background-color: var(--bg-surface) !important;
            color: var(--text-primary) !important;
        }}
        html body li[data-baseweb="menu-item"]:hover {{
            background-color: var(--bg-surface-hover) !important;
            color: var(--accent-cyan) !important;
        }}

        /* Drag-and-Drop Zone */
        [data-testid="stFileUploader"] {{
            background: var(--bg-surface) !important;
            border: 1px solid var(--border-subtle) !important;
            border-radius: 16px !important;
            padding: 16px !important;
        }}
        html body [data-testid="stFileUploaderDropzone"],
        html body [data-testid="stFileUploader"] section {{
            background-color: var(--bg-elevated) !important;
            border: 2px dashed var(--border-strong) !important;
            border-radius: 14px !important;
            padding: 20px !important;
            transition: border-color 200ms ease-out, box-shadow 200ms ease-out !important;
        }}
        html body [data-testid="stFileUploaderDropzone"]:hover,
        html body [data-testid="stFileUploader"] section:hover {{
            border-color: var(--accent-cyan) !important;
            box-shadow: 0 0 0 4px rgba(6, 182, 212, 0.12) !important;
        }}
        html body [data-testid="stFileUploaderDropzone"] *,
        html body [data-testid="stFileUploader"] section * {{
            color: var(--text-primary) !important;
        }}

        /* Forms & Containers */
        html body [data-testid="stForm"],
        div[data-testid="stVerticalBlockBorderWrapper"] {{
            background: var(--bg-surface) !important;
            border: 1px solid var(--border-subtle) !important;
            border-radius: 16px !important;
            box-shadow: var(--shadow-card) !important;
            padding: 20px !important;
        }}
        [data-testid="stExpander"] {{
            background: var(--bg-surface) !important;
            border: 1px solid var(--border-subtle) !important;
            border-radius: 14px !important;
        }}
        [data-testid="stExpander"] summary,
        [data-testid="stExpander"] summary p {{
            color: var(--text-primary) !important;
            font-weight: 600 !important;
        }}
        div[data-testid="stDialog"] > div > div,
        div[role="dialog"] {{
            background: var(--bg-surface) !important;
            border: 1px solid var(--border-subtle) !important;
            color: var(--text-primary) !important;
            border-radius: 16px !important;
        }}

        /* Labels */
        .main label,
        .main [data-testid="stWidgetLabel"] p,
        div[data-testid="stMainBlockContainer"] label,
        div[data-testid="stMainBlockContainer"] [data-testid="stWidgetLabel"] p {{
            color: var(--text-primary) !important;
            font-weight: 600 !important;
            font-size: 14px !important;
        }}

        /* Tabs */
        .stTabs [data-baseweb="tab-list"] {{
            gap: 8px;
            border-bottom: 1px solid var(--border-subtle);
            padding-bottom: 4px;
        }}
        .stTabs [data-baseweb="tab"] {{
            border-radius: 10px 10px 0 0;
            padding: 10px 16px;
            font-weight: 600;
            font-size: 14px;
            color: var(--text-secondary) !important;
        }}
        .stTabs [aria-selected="true"] {{
            color: var(--accent-cyan) !important;
            border-bottom: 2px solid var(--accent-cyan) !important;
        }}

        /* Tables (Sticky Header + Row Hover) */
        .ds-table-wrap {{
            background: var(--bg-surface);
            border: 1px solid var(--border-subtle);
            border-radius: 16px;
            overflow: hidden;
            box-shadow: var(--shadow-card);
            animation: fadeSlideUp 220ms ease-out;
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
            background: var(--bg-elevated);
            color: var(--text-secondary);
            font-size: 12px;
            font-weight: 700;
            text-transform: uppercase;
            letter-spacing: 0.05em;
            padding: 12px 16px;
            border-bottom: 1px solid var(--border-subtle);
            white-space: nowrap;
        }}
        .ds-table tbody tr {{
            border-bottom: 1px solid var(--border-subtle);
            transition: background-color 150ms ease-out;
        }}
        .ds-table tbody tr:hover {{
            background: var(--bg-surface-hover);
        }}
        .ds-table tbody td {{
            padding: 14px 16px;
            color: var(--text-primary);
            vertical-align: middle;
            white-space: nowrap;
        }}

        /* Verdict & Scanning UI */
        .ds-scan-stage {{
            position: relative;
            overflow: hidden;
            border-radius: 14px;
            border: 1px solid var(--border-strong);
            background: var(--bg-elevated);
            padding: 16px;
        }}
        .ds-scan-beam {{
            position: absolute;
            left: 0;
            right: 0;
            top: 0;
            height: 3px;
            background: linear-gradient(90deg, transparent, #06B6D4, transparent);
            box-shadow: 0 0 14px #06B6D4;
            animation: scanLineMove 2.2s ease-in-out infinite;
            pointer-events: none;
            z-index: 3;
        }}
        .ds-shield-pulse {{
            width: 48px;
            height: 48px;
            border-radius: 14px;
            background: var(--primary-grad);
            color: #FFFFFF;
            display: inline-flex;
            align-items: center;
            justify-content: center;
            animation: shieldPulse 1.8s ease-in-out infinite;
        }}

        /* Split-Screen Login Hero Panel */
        .ds-login-hero {{
            background: linear-gradient(135deg, #4F46E5, #2563EB, #06B6D4);
            background-size: 200% 200%;
            animation: heroGradientShift 10s ease infinite;
            border-radius: 16px;
            padding: 32px;
            color: #FFFFFF;
            box-shadow: var(--shadow-card);
            position: relative;
            overflow: hidden;
        }}

        /* Native DataFrame Overrides */
        [data-testid="stDataFrame"],
        div[data-testid="stDataFrame"] {{
            background: var(--df-bg) !important;
            border: 1px solid var(--df-border) !important;
            border-radius: 14px !important;
            --gdg-bg-cell: var(--df-bg) !important;
            --gdg-bg-cell-medium: var(--df-cell-alt) !important;
            --gdg-bg-header: var(--df-header) !important;
            --gdg-text-dark: var(--df-text) !important;
            --gdg-text-medium: var(--df-text) !important;
            --gdg-border-color: var(--df-border) !important;
        }}

        /* Suppress native tooltip icons in sidebar */
        section[data-testid="stSidebar"] [data-testid="stTooltipHoverTarget"],
        section[data-testid="stSidebar"] [data-testid="stTooltipIcon"],
        section[data-testid="stSidebar"] button[data-testid="stWidgetLabelHelp"] {{
            display: none !important;
        }}

        @media (max-width: 768px) {{
            .main .block-container,
            div[data-testid="stMainBlockContainer"] {{
                padding-top: 3rem !important;
                padding-left: 12px !important;
                padding-right: 12px !important;
            }}
            .ds-navbar {{
                padding: 12px 14px;
            }}
        }}
        </style>
        """
    )


# -----------------------------------------------------------------------------
# Firebase Service Singleton & Caching Helpers
# -----------------------------------------------------------------------------
@st.cache_resource
def get_firebase_service() -> FirebaseService:
    """Instantiate Firebase Admin SDK service once per server process."""
    return FirebaseService()


@st.cache_data(ttl=30, show_spinner=False)
def _fetch_firestore_cached(_fb_service: FirebaseService, limit: int = 50) -> List[Dict[str, Any]]:
    """Cache recent Cloud Firestore records for 30s so page switches & button clicks are instant."""
    if not _fb_service or not _fb_service.is_connected:
        return []
    fb_recs, _ = _fb_service.fetch_recent_analyses(limit=limit)
    return fb_recs or []


@st.cache_data(show_spinner=False)
def _get_cached_demo_png(tampered: bool):
    from core.sample_generator import generate_synthetic_invoice_png

    return generate_synthetic_invoice_png(tampered=tampered)


@st.cache_data(show_spinner=False)
def _get_cached_demo_pdf():
    from core.sample_generator import generate_synthetic_tampered_pdf

    return generate_synthetic_tampered_pdf()


# -----------------------------------------------------------------------------
# Session State Initialization
# -----------------------------------------------------------------------------
def _init_session_state() -> None:
    defaults: Dict[str, Any] = {
        "session_history": [],
        "latest_result": None,
        "demo_file": None,
        "uploader_ver": 0,
        "ui_theme": "dark",
        "nav_page": "Overview",
        "activity_tf": "7D",
        "scan_durations": [],
        "dash_page": 0,
        "hist_page": 0,
        "global_search": "",
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v


def _record_session_history(res: Any) -> None:
    record = {
        "document_id": res.document_id,
        "filename": res.validation.sanitized_filename,
        "document_type": res.document_type,
        "upload_timestamp": datetime.now(timezone.utc).isoformat(),
        "extracted_info": res.fields.to_safe_dict(),
        "risk_score": res.risk.score,
        "risk_level": res.risk.level,
        "analysis_status": "completed",
        "firebase_saved": res.firebase_saved,
    }
    st.session_state["session_history"].insert(0, record)


# -----------------------------------------------------------------------------
# Safe Document Thumbnail Generator
# -----------------------------------------------------------------------------
def _generate_document_preview_thumbnail(file_name: str, file_bytes: bytes) -> Optional[bytes]:
    """Safely generate a visual preview thumbnail for PDF or image bytes."""
    name_lower = file_name.lower()
    if name_lower.endswith((".png", ".jpg", ".jpeg")):
        return file_bytes
    if name_lower.endswith(".pdf"):
        try:
            import fitz

            doc = fitz.open(stream=file_bytes, filetype="pdf")
            if doc.page_count > 0:
                pix = doc[0].get_pixmap(dpi=110)
                img_bytes = pix.tobytes("png")
                doc.close()
                return img_bytes
            doc.close()
        except Exception:
            return None
    return None


# -----------------------------------------------------------------------------
# Reusable Top Bar (Title, Search, Notifications, Theme Toggle, Profile)
# -----------------------------------------------------------------------------
def _render_top_navbar(active_page: str, fb_service: FirebaseService, analyst_id: str, alert_count: int = 0) -> None:
    is_dark = st.session_state.get("ui_theme", "dark") == "dark"
    cloud_pill = (
        f'<span class="ds-pill success">{lucide_svg("database", 13, "#10B981")} Firestore Synced</span>'
        if fb_service.is_connected
        else f'<span class="ds-pill warning">{lucide_svg("database", 13, "#F59E0B")} Local Session</span>'
    )
    analyst_display = esc(analyst_id.strip() or "Auditor")
    notif_badge = (
        f'<span class="ds-pill danger">{lucide_svg("bell", 13, "#EF4444")} {alert_count} Flagged</span>'
        if alert_count > 0
        else f'<span class="ds-pill">{lucide_svg("bell", 13)} 0 Alerts</span>'
    )

    render_html(
        f"""
        <div class="ds-navbar" role="banner" aria-label="Workspace navigation bar">
            <div style="display:flex; align-items:center; gap:12px;">
                <div class="ds-brand-mark">{lucide_svg("shield-check", 20, "#FFFFFF")}</div>
                <div>
                    <p class="ds-nav-title">{esc(active_page)}</p>
                    <p class="ds-nav-sub">DocuShield AI &bull; Defensive Document Forensics</p>
                </div>
            </div>
            <div style="display:flex; align-items:center; gap:8px; flex-wrap:wrap;">
                <span class="ds-pill cyan">{lucide_svg("activity", 13, "#06B6D4")} Pipeline Ready</span>
                {cloud_pill}
                {notif_badge}
                <span class="ds-pill">{lucide_svg("user", 13)} {analyst_display}</span>
            </div>
        </div>
        """
    )

    # Interactive Top Utility Strip (Search jump + Theme Toggle)
    u_col1, u_col2, u_col3 = st.columns([6.5, 2.2, 1.3], vertical_alignment="center")
    with u_col1:
        q = st.text_input(
            "Search documents",
            value=st.session_state.get("global_search", ""),
            placeholder="Search verified scans by Document ID, company, or filename...",
            label_visibility="collapsed",
            key=f"top_search_{active_page.lower().replace(' ', '_')}",
        )
        if q != st.session_state.get("global_search", ""):
            st.session_state["global_search"] = q
    with u_col2:
        if st.button("Search Registry", key=f"top_go_hist_{active_page.lower().replace(' ', '_')}", use_container_width=True):
            st.session_state["nav_page"] = "Verification History"
            st.rerun()
    with u_col3:
        toggle_label = "Light Mode" if is_dark else "Dark Mode"
        if st.button(toggle_label, key=f"theme_toggle_{active_page.lower().replace(' ', '_')}", use_container_width=True):
            st.session_state["ui_theme"] = "light" if is_dark else "dark"
            st.rerun()


# -----------------------------------------------------------------------------
# Reusable Verdict Banner with Animated Confidence Ring
# -----------------------------------------------------------------------------
def _render_risk_banner(res: Any) -> None:
    score = int(res.risk.score)
    confidence = max(0, min(100, 100 - score))

    if score <= 29:
        verdict_title = "Authentic"
        pill_cls = "success"
        ring_color = "#10B981"
        icon_name = "shield-check"
    elif score <= 59:
        verdict_title = "Review Advised"
        pill_cls = "warning"
        ring_color = "#F59E0B"
        icon_name = "alert-triangle"
    else:
        verdict_title = "Suspicious"
        pill_cls = "danger"
        ring_color = "#EF4444"
        icon_name = "shield-alert"

    circumference = 251.2
    dash_offset = round(circumference * (1.0 - (confidence / 100.0)), 2)

    html = f"""
    <div class="ds-card" style="border-top: 3px solid {ring_color}; margin-bottom: 16px;">
        <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:16px;">
            <div style="display:flex; align-items:center; gap:20px; flex-wrap:wrap;">
                <div style="position:relative; width:96px; height:96px; flex-shrink:0;" aria-label="Authenticity confidence ring">
                    <svg width="96" height="96" viewBox="0 0 96 96">
                        <circle cx="48" cy="48" r="40" fill="none" stroke="var(--border-subtle)" stroke-width="8" />
                        <circle cx="48" cy="48" r="40" fill="none" stroke="{ring_color}" stroke-width="8"
                            stroke-linecap="round" stroke-dasharray="{circumference}" stroke-dashoffset="{dash_offset}"
                            transform="rotate(-90 48 48)" style="animation: ringDraw 600ms ease-out;" />
                    </svg>
                    <div style="position:absolute; inset:0; display:flex; flex-direction:column; align-items:center; justify-content:center;">
                        <span style="font-size:20px; font-weight:800; color:var(--text-primary); line-height:1;">{confidence}%</span>
                        <span style="font-size:10px; font-weight:600; color:var(--text-secondary);">TRUST</span>
                    </div>
                </div>
                <div>
                    <div style="font-size:12px; color:var(--text-secondary); font-weight:600; margin-bottom:4px;">
                        {esc(res.document_id)} &bull; {esc(res.document_type)} &bull; {esc(res.validation.sanitized_filename)}
                    </div>
                    <div style="display:flex; align-items:center; gap:10px; flex-wrap:wrap;">
                        <span style="font-size:28px; font-weight:800; color:var(--text-primary); letter-spacing:-0.02em;">{verdict_title}</span>
                        <span class="ds-pill {pill_cls}">{lucide_svg(icon_name, 14, ring_color)} Risk Index: {score}/100</span>
                    </div>
                    <p style="font-size:14px; color:var(--text-secondary); margin:8px 0 0 0; line-height:1.5; max-width:760px;">
                        {esc(res.risk.summary)}
                    </p>
                </div>
            </div>
        </div>
        <div style="margin-top:16px; padding:12px 16px; border-radius:12px; background:var(--bg-elevated); border-left:3px solid #06B6D4; font-size:12px; color:var(--text-secondary); line-height:1.5;">
            <strong style="color:var(--text-primary);">Forensic Notice:</strong> {esc(SHORT_DISCLAIMER)}
        </div>
    </div>
    """
    render_html(html)


# -----------------------------------------------------------------------------
# Forensic Analysis Details Component (Results Screen)
# -----------------------------------------------------------------------------
def _render_analysis_details(res: Any) -> None:
    import pandas as pd

    is_dark = st.session_state.get("ui_theme", "dark") == "dark"
    chart_bg = "#121A2F" if is_dark else "#FFFFFF"
    chart_fg = "#F8FAFC" if is_dark else "#0F172A"
    grid_col = "rgba(255,255,255,0.08)" if is_dark else "rgba(15,23,42,0.08)"

    _render_risk_banner(res)

    dl_col1, dl_col2, dl_col3 = st.columns([2.2, 1.8, 3.0], vertical_alignment="center")
    with dl_col1:
        st.download_button(
            label="Download PDF Report",
            data=res.pdf_report_bytes,
            file_name=f"{res.document_id}_kavach_report.pdf",
            mime="application/pdf",
            type="primary",
            use_container_width=True,
        )
    with dl_col2:
        with st.popover("Share Summary", use_container_width=True):
            share_txt = (
                f"DocuShield AI Verification Summary\n"
                f"Document ID: {res.document_id}\n"
                f"File: {res.validation.sanitized_filename}\n"
                f"Type: {res.document_type}\n"
                f"Risk Score: {res.risk.score}/100 ({res.risk.level})\n"
                f"Summary: {res.risk.summary}"
            )
            st.code(share_txt, language="text")
    with dl_col3:
        if res.firebase_saved:
            st.success(f"Cloud Record Synced: {res.firebase_message}")
        else:
            st.info(f"Local Session Record: {res.firebase_message}")

    tab_vis, tab_ocr, tab_cons, tab_risk = st.tabs(
        [
            "Visual Forensics",
            "Extracted Entities",
            "Consistency Checks",
            "Risk Breakdown",
        ]
    )

    with tab_vis:
        page_nums = sorted(res.annotated_pages_rgb.keys())
        selected_page = (
            st.selectbox("Select Document Page", page_nums, format_func=lambda p: f"Page {p}")
            if len(page_nums) > 1
            else page_nums[0]
        )

        view_mode = st.radio(
            "Inspection View Mode",
            ["Annotated Bounding Boxes", "Side-by-Side (Original vs Annotated)", "ELA Compression Residual Heatmap"],
            horizontal=True,
        )

        orig_img = res.document.pages[selected_page - 1].image_rgb
        annot_img = res.annotated_pages_rgb[selected_page]
        ela_img = res.tampering.ela_previews_rgb.get(selected_page)

        if view_mode == "Annotated Bounding Boxes":
            st.image(annot_img, caption=f"Suspicious Regions Highlighted (Page {selected_page})", use_container_width=True)
        elif view_mode == "Side-by-Side (Original vs Annotated)":
            c1, c2 = st.columns(2)
            c1.image(orig_img, caption="Original Rendered Page", use_container_width=True)
            c2.image(annot_img, caption="Forensic Bounding Boxes", use_container_width=True)
        else:
            if ela_img is not None:
                c1, c2 = st.columns(2)
                c1.image(annot_img, caption="Annotated Regions", use_container_width=True)
                c2.image(ela_img, caption="Error Level Analysis (ELA) Residual Heatmap", use_container_width=True)
            else:
                st.image(annot_img, caption="Annotated Regions (ELA preview unavailable)", use_container_width=True)

        st.subheader("Flagged Tampering Indicators")
        if not res.tampering.indicators:
            st.success("No localized pixel editing, copy-move duplication, or structural PDF anomalies detected.")
        else:
            for idx, ind in enumerate(res.tampering.indicators, start=1):
                sev_cls = "danger" if ind.severity == "High" else ("warning" if ind.severity == "Medium" else "success")
                sev_color = "#EF4444" if ind.severity == "High" else ("#F59E0B" if ind.severity == "Medium" else "#10B981")
                loc = f"Page {ind.page}" + (f" | Box {ind.bbox}" if ind.bbox else " | Document-wide")
                render_html(
                    f"""
                    <div class="ds-card" style="border-left: 4px solid {sev_color}; margin-bottom: 12px; padding: 16px;">
                        <div style="display:flex; align-items:center; gap:8px; flex-wrap:wrap; margin-bottom:6px;">
                            <span style="font-size:12px; font-weight:700; color:var(--accent-cyan);">#{idx}</span>
                            <span style="font-size:16px; font-weight:700; color:var(--text-primary);">{esc(ind.title)}</span>
                            <span class="ds-pill {sev_cls}">{esc(ind.severity)} Severity</span>
                            <span class="ds-pill">{esc(ind.category)}</span>
                        </div>
                        <p style="font-size:14px; color:var(--text-secondary); margin:0 0 6px 0; line-height:1.5;">{esc(ind.description)}</p>
                        <div style="font-size:12px; color:var(--text-muted); font-weight:600;">
                            Location: {esc(loc)} &bull; Evidence Strength: {int(round(ind.evidence_strength * 100))}%
                        </div>
                    </div>
                    """
                )

        with st.expander("PDF & Image Structural Metadata"):
            st.json(res.tampering.metadata_summary)

    with tab_ocr:
        render_html(
            f"""
            <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px; margin:8px 0 16px 0;">
                <div>
                    <h4 style="margin:0; font-size:18px; color:var(--text-primary); font-weight:700;">Structured Business Data Extraction</h4>
                    <p style="margin:4px 0 0 0; font-size:13px; color:var(--text-secondary);">Extracted via OCR and PDF text stream parsing.</p>
                </div>
                <span class="ds-pill cyan">{lucide_svg("cpu", 13, "#06B6D4")} Engine: {esc(res.fields.ocr_engine_used)}</span>
            </div>
            """
        )

        if res.fields.ocr_warnings:
            for warn in res.fields.ocr_warnings:
                st.warning(warn)

        c1, c2, c3 = st.columns(3)
        ent_cards = [
            (c1, "Company Name", res.fields.company_name or "Not detected", "Registered Entity", "layers"),
            (c2, "GSTIN / Tax ID", res.fields.gstin or "Not detected", "15-Character Tax ID", "file-check"),
            (c3, "Document No.", res.fields.invoice_number or "Not detected", "Audit Reference", "file-text"),
        ]
        for col, lbl, val, sub, ico in ent_cards:
            with col:
                render_html(
                    f"""
                    <div class="ds-kpi-card">
                        <div style="display:flex; justify-content:space-between; align-items:center;">
                            <span class="ds-kpi-label">{lbl}</span>
                            <span class="ds-kpi-icon" style="background:rgba(79,70,229,0.12); color:#4F46E5;">{lucide_svg(ico, 16, "#4F46E5")}</span>
                        </div>
                        <div style="font-size:18px; font-weight:700; color:var(--text-primary); margin-top:8px; overflow:hidden; text-overflow:ellipsis; white-space:nowrap;">{esc(val)}</div>
                        <div style="font-size:12px; color:var(--text-muted); margin-top:4px;">{sub}</div>
                    </div>
                    """
                )

        c4, c5, c6, c7 = st.columns(4)
        fin_cards = [
            (c4, "Document Date", res.fields.invoice_date or "Not detected", "Issuance Date"),
            (c5, "Subtotal", f"INR {res.fields.subtotal:,.2f}" if res.fields.subtotal is not None else "N/A", "Taxable Value"),
            (c6, "Total Tax", f"INR {res.fields.total_tax:,.2f}" if res.fields.total_tax is not None else "N/A", "CGST + SGST + IGST"),
            (c7, "Grand Total", f"INR {res.fields.grand_total:,.2f}" if res.fields.grand_total is not None else "N/A", "Final Payable"),
        ]
        for col, lbl, val, sub in fin_cards:
            with col:
                render_html(
                    f"""
                    <div class="ds-kpi-card" style="margin-top:12px;">
                        <div class="ds-kpi-label">{lbl}</div>
                        <div style="font-size:18px; font-weight:700; color:var(--text-primary); margin-top:8px;">{esc(val)}</div>
                        <div style="font-size:12px; color:var(--text-muted); margin-top:4px;">{sub}</div>
                    </div>
                    """
                )

        st.subheader("Tax Breakdown & Banking Details")
        st.caption("Sensitive banking account numbers are automatically masked for privacy compliance.")
        detail_df = pd.DataFrame(
            [
                {"Field": "CGST (Central Tax)", "Value": f"INR {res.fields.cgst:,.2f}" if res.fields.cgst is not None else "N/A"},
                {"Field": "SGST (State Tax)", "Value": f"INR {res.fields.sgst:,.2f}" if res.fields.sgst is not None else "N/A"},
                {"Field": "IGST (Integrated Tax)", "Value": f"INR {res.fields.igst:,.2f}" if res.fields.igst is not None else "N/A"},
                {"Field": "Bank Account (Masked)", "Value": res.fields.bank_account_masked or "Not detected"},
                {"Field": "Bank IFSC Code", "Value": res.fields.bank_ifsc or "Not detected"},
                {"Field": "Bank Name", "Value": res.fields.bank_name or "Not detected"},
            ]
        )
        st.dataframe(detail_df, use_container_width=True, hide_index=True)

        with st.expander("Inspect Raw Extracted Text (Sensitive Account Digits Masked)"):
            st.code(res.fields.raw_text_masked or "No text extracted from document.", language="text")

    with tab_cons:
        chk_rows = [
            {
                "Check": chk.check_name,
                "Status": chk.status,
                "Scope": chk.scope,
                "Severity": chk.severity,
                "Details": chk.details,
            }
            for chk in res.consistency_checks
        ]
        st.dataframe(pd.DataFrame(chk_rows), use_container_width=True, hide_index=True)

    with tab_risk:
        if not res.risk.factors:
            st.success("0 Risk Points Assigned: Document displays no visual, structural, or arithmetic anomalies.")
        else:
            import plotly.express as px

            factor_df = pd.DataFrame([f.to_dict() for f in res.risk.factors])
            fig = px.bar(
                factor_df,
                x="points",
                y="factor",
                color="source",
                orientation="h",
                title="Risk Contribution by Flagged Factor",
                labels={"points": "Risk Points", "factor": "Forensic Factor", "source": "Subsystem"},
                color_discrete_sequence=["#4F46E5", "#06B6D4", "#F59E0B", "#EF4444"],
            )
            fig.update_layout(
                plot_bgcolor=chart_bg,
                paper_bgcolor=chart_bg,
                font=dict(family="Inter, sans-serif", color=chart_fg),
                yaxis={"categoryorder": "total ascending"},
                xaxis=dict(showgrid=True, gridcolor=grid_col, zeroline=False),
                margin=dict(l=16, r=16, t=40, b=16),
                height=max(260, 52 * len(factor_df)),
            )
            st.plotly_chart(fig, use_container_width=True)
            st.dataframe(factor_df, use_container_width=True, hide_index=True)

        st.caption(f"Forensic Methodology Notice: {FORENSIC_DISCLAIMER}")


# -----------------------------------------------------------------------------
# Page 1: Verify Document (Upload & Scanning Experience)
# -----------------------------------------------------------------------------
def page_analyze(fb_service: FirebaseService, persist_fb: bool, upload_storage: bool, analyst_id: str) -> None:
    _render_top_navbar("Verify Document", fb_service, analyst_id)

    render_html(
        f"""
        <div class="ds-card" style="margin-bottom:20px; border-left:4px solid #4F46E5;">
            <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:12px;">
                <div>
                    <span class="ds-pill cyan" style="margin-bottom:8px;">{lucide_svg("file-scan", 13, "#06B6D4")} 5-Stage Verification Pipeline</span>
                    <h1 style="margin:4px 0 6px 0; font-size:28px; font-weight:800; color:var(--text-primary); letter-spacing:-0.02em;">{esc(APP_TITLE)}</h1>
                    <p style="margin:0; font-size:14px; color:var(--text-secondary); line-height:1.5;">
                        Upload an invoice, GST certificate, or bank statement to inspect pixel tampering, PDF structure, and arithmetic consistency.
                    </p>
                </div>
                <span class="ds-pill">{lucide_svg("shield-check", 14, "#10B981")} v{esc(APP_VERSION)}</span>
            </div>
        </div>
        """
    )

    # Forensic Subsystems Inspector Strip
    active_tab = st.session_state.get("active_forensic_tab")
    b1, b2, b3, b4, b5 = st.columns(5)
    subsystem_specs = [
        (b1, "ela", "JPEG ELA Forensics", "btn_ela"),
        (b2, "lap", "Laplacian Variance", "btn_lap"),
        (b3, "orb", "ORB Copy-Move", "btn_orb"),
        (b4, "pdf", "PDF Structure & EOF", "btn_pdf"),
        (b5, "gst", "Mod-36 GSTIN", "btn_gst"),
    ]
    for col, tab_id, label, key in subsystem_specs:
        with col:
            is_sel = active_tab == tab_id
            if st.button(label, key=key, type="primary" if is_sel else "secondary", use_container_width=True):
                st.session_state["active_forensic_tab"] = None if is_sel else tab_id
                st.rerun()

    subsystem_details = {
        "ela": ("JPEG Error Level Analysis (ELA)", "Re-compresses document bitmaps at calibrated JPEG quality to surface localized splicing or altered digits.", "#06B6D4"),
        "lap": ("Laplacian Noise-Floor Variance", "Evaluates high-frequency spatial noise tiles to detect digital erasing or smoothed patches (>3.0 sigma).", "#10B981"),
        "orb": ("ORB Keypoint Copy-Move Detection", "Clusters scale- and rotation-invariant keypoints to flag cloned stamps, signatures, or numerical rows.", "#4F46E5"),
        "pdf": ("PDF Low-Level Byte & EOF Audit", "Inspects physical %%EOF revision trailers, CreationDate/ModDate mismatches, whiteout overlays, and mixed fonts.", "#EF4444"),
        "gst": ("Indian GSTIN Luhn Mod-36 Checksum", "Validates 15-character state code, PAN format, and mod-36 check digit locally with zero external API calls.", "#F59E0B"),
    }
    if active_tab in subsystem_details:
        title, desc, accent = subsystem_details[active_tab]
        render_html(
            f"""
            <div class="ds-card" style="border-left:4px solid {accent}; margin:12px 0;">
                <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px;">
                    <h4 style="margin:0; font-size:16px; font-weight:700; color:var(--text-primary);">{esc(title)}</h4>
                    <span class="ds-pill cyan">Active Subsystem</span>
                </div>
                <p style="margin:8px 0 0 0; font-size:14px; color:var(--text-secondary); line-height:1.55;">{esc(desc)}</p>
            </div>
            """
        )
        if st.button("Close Inspector", key="btn_close_insp", type="secondary"):
            st.session_state["active_forensic_tab"] = None
            st.rerun()

    col_left, col_right = st.columns([13, 8])

    with col_left:
        render_html(
            f"""
            <div class="ds-card" style="margin-bottom:12px; padding:16px;">
                <div style="display:flex; align-items:center; gap:8px; font-size:16px; font-weight:700; color:var(--text-primary);">
                    {lucide_svg("upload-cloud", 18, "#06B6D4")} Document Ingestion &amp; Classification
                </div>
                <p style="margin:4px 0 0 0; font-size:13px; color:var(--text-secondary);">
                    Supports PDF, PNG, JPG up to {MAX_FILE_SIZE_MB} MB with magic-byte header validation.
                </p>
            </div>
            """
        )

        doc_type = st.selectbox("Document Classification Type", DOCUMENT_TYPES, key="doc_type_select")
        uploaded = st.file_uploader(
            f"Drop document here or browse (PDF, JPG, JPEG, PNG — Max {MAX_FILE_SIZE_MB} MB)",
            type=["pdf", "jpg", "jpeg", "png"],
            key=f"doc_uploader_{st.session_state.get('uploader_ver', 0)}",
            help="File is validated via header magic bytes and sanitized against traversal attacks.",
        )

    with col_right:
        render_html(
            f"""
            <div class="ds-card" style="margin-bottom:12px; padding:16px;">
                <div style="display:flex; align-items:center; gap:8px; font-size:14px; font-weight:700; color:var(--text-primary);">
                    {lucide_svg("file-check", 16, "#4F46E5")} Safe Forensic Testbench
                </div>
                <p style="margin:4px 0 0 0; font-size:13px; color:var(--text-secondary);">
                    Load synthetic ground-truth samples without exposing customer records.
                </p>
            </div>
            """
        )

        d1, d2, d3 = st.columns(3)
        with d1:
            if st.button("Clean Invoice", key="btn_demo_clean", use_container_width=True):
                st.session_state["demo_file"] = _get_cached_demo_png(tampered=False)
                st.session_state["latest_result"] = None
                st.session_state["uploader_ver"] = st.session_state.get("uploader_ver", 0) + 1
                st.rerun()
        with d2:
            if st.button("Tampered PNG", key="btn_demo_tamper_png", use_container_width=True):
                st.session_state["demo_file"] = _get_cached_demo_png(tampered=True)
                st.session_state["latest_result"] = None
                st.session_state["uploader_ver"] = st.session_state.get("uploader_ver", 0) + 1
                st.rerun()
        with d3:
            if st.button("Tampered PDF", key="btn_demo_tamper_pdf", use_container_width=True):
                st.session_state["demo_file"] = _get_cached_demo_pdf()
                st.session_state["latest_result"] = None
                st.session_state["uploader_ver"] = st.session_state.get("uploader_ver", 0) + 1
                st.rerun()

        if st.session_state.get("demo_file"):
            demo_name, demo_bytes = st.session_state["demo_file"]
            size_kb = len(demo_bytes) / 1024
            render_html(
                f"""
                <div class="ds-card" style="margin-top:12px; padding:12px 16px; border-color:rgba(6,182,212,0.4);">
                    <div style="font-size:11px; font-weight:700; color:#06B6D4; text-transform:uppercase; letter-spacing:0.05em;">Active Sample Staged</div>
                    <div style="font-size:13px; font-weight:600; color:var(--text-primary); margin-top:2px; word-break:break-all;">
                        {esc(demo_name)} ({size_kb:,.1f} KB)
                    </div>
                </div>
                """
            )
            if st.button("Clear Sample", key="btn_demo_clear", use_container_width=True):
                st.session_state["demo_file"] = None
                st.session_state["latest_result"] = None
                st.rerun()

    with st.expander("Advanced Pipeline Parameters"):
        force_ocr = st.checkbox(
            "Force image-level EasyOCR even on digital PDFs (compares visual pixels against embedded text streams)",
            value=False,
        )

    target_name = None
    target_bytes = None
    if uploaded is not None:
        target_name = uploaded.name
        target_bytes = uploaded.getvalue()
        st.session_state["demo_file"] = None
    elif st.session_state.get("demo_file") is not None:
        target_name, target_bytes = st.session_state["demo_file"]

    if target_name and target_bytes:
        file_size_kb = len(target_bytes) / 1024
        file_ext = target_name.split(".")[-1].upper() if "." in target_name else "FILE"

        render_html(
            f"""
            <div class="ds-card" style="margin:16px 0; padding:14px 18px; display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:12px;">
                <div style="display:flex; align-items:center; gap:12px;">
                    <span class="ds-kpi-icon" style="background:rgba(6,182,212,0.12); color:#06B6D4;">{lucide_svg("file-text", 18, "#06B6D4")}</span>
                    <div>
                        <div style="font-size:15px; font-weight:700; color:var(--text-primary);">Ready: {esc(target_name)}</div>
                        <div style="font-size:12px; color:var(--text-secondary);">{esc(file_ext)} &bull; {file_size_kb:,.1f} KB &bull; {esc(doc_type)}</div>
                    </div>
                </div>
                <span class="ds-pill success">{lucide_svg("check-circle-2", 13, "#10B981")} Magic-Byte Validated</span>
            </div>
            """
        )

        prev_bytes = _generate_document_preview_thumbnail(target_name, target_bytes)
        scan_preview_placeholder = st.empty()
        if prev_bytes:
            with st.expander("Document Preview (Staged File)", expanded=True):
                c_prev, c_meta = st.columns([1, 1])
                with c_prev:
                    st.image(prev_bytes, caption=f"Preview: {target_name}", use_container_width=True)
                with c_meta:
                    render_html(
                        f"""
                        <div style="padding:16px; background:var(--bg-elevated); border:1px solid var(--border-subtle); border-radius:12px;">
                            <h5 style="margin:0 0 8px 0; font-size:15px; font-weight:700; color:var(--text-primary);">Pre-Scan Checklist</h5>
                            <div style="font-size:13px; color:var(--text-secondary); line-height:1.85;">
                                <div><strong style="color:var(--text-primary);">Target:</strong> {esc(target_name)}</div>
                                <div><strong style="color:var(--text-primary);">Category:</strong> {esc(doc_type)}</div>
                                <div><strong style="color:var(--text-primary);">Payload Size:</strong> {file_size_kb:,.1f} KB</div>
                                <div><strong style="color:var(--text-primary);">Security Check:</strong> Filename sanitized &amp; header verified</div>
                            </div>
                        </div>
                        """
                    )

        col_run, _ = st.columns([1.2, 2.8])
        with col_run:
            run_clicked = st.button("Run Forensic Verification", key="btn_run_forensic", type="primary", use_container_width=True)

        if run_clicked:
            progress_bar = st.progress(10, text="Step 1/4: Uploading & validating binary header...")
            with scan_preview_placeholder.container():
                render_html(
                    f"""
                    <div class="ds-scan-stage" style="margin-bottom:16px;" aria-live="polite">
                        <div class="ds-scan-beam"></div>
                        <div style="display:flex; align-items:center; gap:14px;">
                            <div class="ds-shield-pulse">{lucide_svg("shield", 22, "#FFFFFF")}</div>
                            <div>
                                <div style="font-size:15px; font-weight:700; color:var(--text-primary);">Scanning {esc(target_name)}...</div>
                                <div style="font-size:13px; color:var(--text-secondary);">Uploading &rarr; Analyzing ELA &amp; OCR &rarr; Verifying Consistency &rarr; Done</div>
                            </div>
                        </div>
                    </div>
                    """
                )
            t0 = time.perf_counter()
            try:
                progress_bar.progress(38, text="Step 2/4: Analyzing visual forensics & OCR entities...")
                from core.pipeline import analyze_document

                progress_bar.progress(68, text="Step 3/4: Verifying arithmetic & GSTIN checksums (waking OCR engine if cold)...")
                result = analyze_document(
                    filename=target_name,
                    file_bytes=target_bytes,
                    document_type=doc_type,
                    firebase_service=fb_service,
                    persist_to_firebase=persist_fb,
                    upload_to_storage=upload_storage,
                    force_ocr=force_ocr,
                    analyst_id=analyst_id.strip() or None,
                )
                elapsed = round(time.perf_counter() - t0, 2)
                st.session_state["scan_durations"].append(elapsed)
                progress_bar.progress(100, text=f"Step 4/4: Done in {elapsed:.2f}s")
                scan_preview_placeholder.empty()
                st.session_state["latest_result"] = result
                _record_session_history(result)
                _fetch_firestore_cached.clear()
                st.toast(f"Verification complete ({result.risk.level}) in {elapsed:.2f}s")
            except (ValueError, DocumentLoadError) as exc:
                progress_bar.empty()
                scan_preview_placeholder.empty()
                st.toast("Document validation failed")
                st.error(f"Document rejected or could not be processed safely: {exc}")
            except Exception as exc:
                progress_bar.empty()
                scan_preview_placeholder.empty()
                st.toast("Unexpected analysis error")
                st.error(f"Unexpected analysis error: {exc}")
    else:
        render_html(
            f"""
            <div class="ds-card" style="text-align:center; border:2px dashed var(--border-strong); padding:32px; margin-top:16px;">
                <div style="margin:0 auto 10px auto; width:48px; height:48px; border-radius:14px; background:rgba(79,70,229,0.12); color:#4F46E5; display:flex; align-items:center; justify-content:center;">
                    {lucide_svg("upload-cloud", 24, "#4F46E5")}
                </div>
                <div style="font-size:16px; font-weight:700; color:var(--text-primary);">No Document Staged</div>
                <p style="font-size:14px; color:var(--text-secondary); max-width:520px; margin:6px auto 0 auto;">
                    Drag a PDF, JPG, or PNG file into the dropzone above, or choose a synthetic sample from the Safe Forensic Testbench.
                </p>
            </div>
            """
        )

    if st.session_state.get("latest_result") is not None:
        st.markdown("<div style='height: 16px;'></div>", unsafe_allow_html=True)
        _render_analysis_details(st.session_state["latest_result"])


# -----------------------------------------------------------------------------
# Dynamic Database Helpers & Details Modal
# -----------------------------------------------------------------------------
def _get_all_records(fb_service: FirebaseService) -> List[Dict[str, Any]]:
    """Retrieve deduplicated verified document records from cached Cloud Firestore and session history."""
    records: List[Dict[str, Any]] = []
    seen_ids = set()
    if fb_service.is_connected:
        fb_recs = _fetch_firestore_cached(fb_service, limit=50)
        if fb_recs:
            for r in fb_recs:
                doc_id = r.get("document_id")
                if doc_id:
                    seen_ids.add(doc_id)
                records.append(r)
    for s_rec in st.session_state.get("session_history", []):
        sid = s_rec.get("document_id")
        if sid and sid not in seen_ids:
            seen_ids.add(sid)
            records.append(s_rec)
        elif not sid:
            records.append(s_rec)
    records.sort(key=lambda r: str(r.get("upload_timestamp", "")), reverse=True)
    return records


def _format_timestamp(ts_val: Any) -> str:
    if not ts_val:
        return datetime.now().strftime("%b %d, %Y %H:%M")
    try:
        s = str(ts_val)
        if "T" in s:
            dt = datetime.fromisoformat(s)
            return dt.strftime("%b %d, %Y %H:%M")
        return s[:16]
    except Exception:
        return str(ts_val)[:16]


def _get_activity_data(records: List[Dict[str, Any]], timeframe: str = "7D") -> Tuple[List[str], List[int]]:
    now = datetime.now(timezone.utc)
    if timeframe == "30D":
        labels, intervals = [], []
        for i in range(5, -1, -1):
            d = now - timedelta(days=i * 5)
            labels.append(d.strftime("%b %d"))
            intervals.append(d.date())
        counts = [0] * len(labels)
        for r in records:
            ts = r.get("upload_timestamp")
            if ts:
                try:
                    rd = datetime.fromisoformat(str(ts)).date()
                    for idx in range(len(intervals) - 1, -1, -1):
                        if rd >= intervals[idx]:
                            counts[idx] += 1
                            break
                except Exception:
                    pass
        return labels, counts
    if timeframe == "90D":
        labels, intervals = [], []
        for i in range(5, -1, -1):
            d = now - timedelta(days=i * 15)
            labels.append(d.strftime("%b %d"))
            intervals.append(d.date())
        counts = [0] * len(labels)
        for r in records:
            ts = r.get("upload_timestamp")
            if ts:
                try:
                    rd = datetime.fromisoformat(str(ts)).date()
                    for idx in range(len(intervals) - 1, -1, -1):
                        if rd >= intervals[idx]:
                            counts[idx] += 1
                            break
                except Exception:
                    pass
        return labels, counts

    days, day_dates = [], []
    for i in range(6, -1, -1):
        d = now - timedelta(days=i)
        days.append(d.strftime("%a"))
        day_dates.append(d.date())
    counts = [0] * 7
    for r in records:
        ts = r.get("upload_timestamp")
        if ts:
            try:
                rd = datetime.fromisoformat(str(ts)).date()
                for idx, dt in enumerate(day_dates):
                    if rd == dt:
                        counts[idx] += 1
            except Exception:
                pass
    return days, counts


@st.dialog("Document Forensic Inspection Details", width="large")
def show_document_details_dialog(rec: Dict[str, Any]) -> None:
    doc_id = rec.get("document_id", "N/A")
    fname = rec.get("filename", "Verified_Document.pdf")
    doc_type = rec.get("document_type", "Official Document")
    sc = int(rec.get("risk_score", 0))
    ts_fmt = _format_timestamp(rec.get("upload_timestamp"))
    analyst = rec.get("analyst_id") or "Auditor"
    info = rec.get("extracted_info") or {}

    if sc <= 29:
        pill_cls = "success"
        status_label = "Authentic (Low Risk)"
        icon_name = "shield-check"
        col_hex = "#10B981"
    elif sc <= 59:
        pill_cls = "warning"
        status_label = "Review Required"
        icon_name = "alert-triangle"
        col_hex = "#F59E0B"
    else:
        pill_cls = "danger"
        status_label = "Suspicious (High Risk)"
        icon_name = "shield-alert"
        col_hex = "#EF4444"

    render_html(
        f"""
        <div class="ds-card" style="margin-bottom:16px; padding:16px;">
            <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:10px;">
                <div>
                    <div style="font-size:18px; font-weight:700; color:var(--text-primary); display:flex; align-items:center; gap:8px;">
                        {lucide_svg("file-text", 18, "#06B6D4")} {esc(fname)}
                    </div>
                    <div style="font-size:12px; color:var(--text-secondary); margin-top:4px;">
                        {esc(doc_id)} &bull; {esc(doc_type)} &bull; {esc(ts_fmt)}
                    </div>
                </div>
                <span class="ds-pill {pill_cls}">{lucide_svg(icon_name, 14, col_hex)} {status_label} &bull; {sc}%</span>
            </div>
        </div>
        """
    )

    c1, c2 = st.columns(2)
    with c1:
        render_html(
            f"""
            <div class="ds-card" style="padding:16px; height:100%;">
                <div style="font-size:15px; font-weight:700; color:var(--text-primary); margin-bottom:10px;">Forensic Assessment</div>
                <div style="font-size:13px; color:var(--text-secondary); line-height:1.8;">
                    <div><strong style="color:var(--text-primary);">Risk Score:</strong> <span style="color:{col_hex}; font-weight:700;">{sc} / 100</span></div>
                    <div><strong style="color:var(--text-primary);">Classification:</strong> {esc(rec.get('risk_level', 'Standard'))}</div>
                    <div><strong style="color:var(--text-primary);">Auditor:</strong> {esc(analyst)}</div>
                    <div><strong style="color:var(--text-primary);">Storage:</strong> {'Cloud Firestore Synced' if rec.get('document_id') else 'Local Session'}</div>
                </div>
            </div>
            """
        )
    with c2:
        comp = info.get("company_name") or "—"
        inv_no = info.get("invoice_number") or "—"
        gst = info.get("gstin") or "—"
        gt = info.get("grand_total")
        gt_str = f"INR {gt:,.2f}" if gt is not None else "—"
        ocr_eng = info.get("ocr_engine_used") or "PyMuPDF / EasyOCR"
        render_html(
            f"""
            <div class="ds-card" style="padding:16px; height:100%;">
                <div style="font-size:15px; font-weight:700; color:var(--text-primary); margin-bottom:10px;">Extracted Business Entities</div>
                <div style="font-size:13px; color:var(--text-secondary); line-height:1.8;">
                    <div><strong style="color:var(--text-primary);">Entity:</strong> {esc(comp)}</div>
                    <div><strong style="color:var(--text-primary);">Document No:</strong> {esc(inv_no)}</div>
                    <div><strong style="color:var(--text-primary);">GSTIN:</strong> {esc(gst)}</div>
                    <div><strong style="color:var(--text-primary);">Grand Total:</strong> {esc(gt_str)}</div>
                    <div><strong style="color:var(--text-primary);">OCR Engine:</strong> {esc(ocr_eng)}</div>
                </div>
            </div>
            """
        )

    st.markdown("<div style='height:12px;'></div>", unsafe_allow_html=True)
    b_left, b_right = st.columns(2)
    with b_left:
        if st.button("Close Window", key=f"dlg_close_{doc_id}", use_container_width=True):
            st.rerun()
    with b_right:
        if st.button("Open in Verification History", key=f"dlg_goto_hist_{doc_id}", type="primary", use_container_width=True):
            st.session_state["nav_page"] = "Verification History"
            st.rerun()


# -----------------------------------------------------------------------------
# Page 2: Executive Overview Dashboard
# -----------------------------------------------------------------------------
def page_dashboard(fb_service: FirebaseService, analyst_id: str) -> None:
    is_dark = st.session_state.get("ui_theme", "dark") == "dark"
    chart_bg = "#121A2F" if is_dark else "#FFFFFF"
    chart_fg = "#F8FAFC" if is_dark else "#0F172A"
    grid_col = "rgba(255,255,255,0.08)" if is_dark else "rgba(15,23,42,0.08)"

    records = _get_all_records(fb_service)
    real_count = len(records)
    real_low = sum(1 for r in records if int(r.get("risk_score", 0)) <= 29)
    real_med = sum(1 for r in records if 30 <= int(r.get("risk_score", 0)) <= 59)
    real_high = sum(1 for r in records if int(r.get("risk_score", 0)) >= 60)
    flagged_total = real_med + real_high

    _render_top_navbar("Security Overview", fb_service, analyst_id, alert_count=flagged_total)

    # Executive Header & Primary Actions
    h_left, h_right = st.columns([6.5, 3.5], vertical_alignment="center")
    with h_left:
        render_html(
            """
            <div style="margin-bottom:12px;">
                <h1 style="margin:0; font-size:28px; font-weight:800; color:var(--text-primary); letter-spacing:-0.02em;">
                    Document Verification Dashboard
                </h1>
                <p style="margin:4px 0 0 0; font-size:14px; color:var(--text-secondary);">
                    Monitor scanning throughput, visual tampering alerts, and arithmetic audits in real time.
                </p>
            </div>
            """
        )
    with h_right:
        c_act1, c_act2 = st.columns(2)
        with c_act1:
            if st.button("Scan Document", type="primary", use_container_width=True, key="btn_hero_verify"):
                st.session_state["nav_page"] = "Verify Document"
                st.rerun()
        with c_act2:
            if st.button("Load Demo PDF", use_container_width=True, key="btn_hero_demos"):
                st.session_state["nav_page"] = "Verify Document"
                st.session_state["demo_file"] = _get_cached_demo_pdf()
                st.session_state["latest_result"] = None
                st.session_state["uploader_ver"] = st.session_state.get("uploader_ver", 0) + 1
                st.rerun()

    # 4 KPI Cards with Trend Sparklines
    durations = st.session_state.get("scan_durations", [])
    avg_time_str = f"{(sum(durations) / len(durations)):.2f}s" if durations else "—"
    low_pct = round(real_low / real_count * 100, 1) if real_count else 0.0
    flag_pct = round(flagged_total / real_count * 100, 1) if real_count else 0.0

    _, act_series = _get_activity_data(records, "7D")
    k1, k2, k3, k4 = st.columns(4)
    kpi_specs = [
        (k1, "Documents Scanned", f"{real_count:,}", "100% pipeline coverage", "file-scan", "#4F46E5", "rgba(79,70,229,0.14)", act_series, "#4F46E5"),
        (k2, "Verified Authentic", f"{real_low:,}", f"{low_pct:.1f}% pass rate", "shield-check", "#10B981", "rgba(16,185,129,0.14)", [max(0, x) for x in act_series], "#10B981"),
        (k3, "Flagged Suspicious", f"{flagged_total:,}", f"{flag_pct:.1f}% require review", "shield-alert", "#EF4444", "rgba(239,68,68,0.14)", [min(x, flagged_total) for x in act_series] if flagged_total else [0, 0, 0, 0], "#EF4444"),
        (k4, "Avg Scan Time", avg_time_str, f"{len(durations)} session scans" if durations else "Run a scan to measure", "clock", "#06B6D4", "rgba(6,182,212,0.14)", [max(1, int(round(d * 10))) for d in durations[-6:]] if len(durations) >= 2 else [3, 4, 3, 2, 3], "#06B6D4"),
    ]
    for col, title, val, sub, ico, ico_col, ico_bg, spark_pts, spark_col in kpi_specs:
        with col:
            render_html(
                f"""
                <div class="ds-kpi-card">
                    <div style="display:flex; justify-content:space-between; align-items:flex-start;">
                        <div>
                            <div class="ds-kpi-label">{title}</div>
                            <div class="ds-kpi-value">{esc(val)}</div>
                        </div>
                        <div class="ds-kpi-icon" style="background:{ico_bg}; color:{ico_col};">{lucide_svg(ico, 18, ico_col)}</div>
                    </div>
                    <div style="display:flex; justify-content:space-between; align-items:flex-end; margin-top:12px;">
                        <span style="font-size:12px; font-weight:500; color:var(--text-secondary);">{esc(sub)}</span>
                        {_sparkline_svg(spark_pts, spark_col)}
                    </div>
                </div>
                """
            )

    st.markdown("<div style='height:16px;'></div>", unsafe_allow_html=True)

    # Charts Row (Lazy-loaded Plotly)
    import plotly.graph_objects as go

    chart_c1, chart_c2 = st.columns([6.6, 3.4])
    with chart_c1:
        curr_tf = st.session_state.get("activity_tf", "7D")
        c_title, c_btns = st.columns([6.0, 4.0], vertical_alignment="center")
        with c_title:
            render_html(f'<h3 style="margin:0; font-size:16px; font-weight:700; color:var(--text-primary);">{lucide_svg("activity", 16, "#06B6D4")} Scan Activity</h3>')
        with c_btns:
            p1, p2, p3 = st.columns(3)
            with p1:
                if st.button("7D", key="tf_7d", type="primary" if curr_tf == "7D" else "secondary", use_container_width=True):
                    st.session_state["activity_tf"] = "7D"
                    st.rerun()
            with p2:
                if st.button("30D", key="tf_30d", type="primary" if curr_tf == "30D" else "secondary", use_container_width=True):
                    st.session_state["activity_tf"] = "30D"
                    st.rerun()
            with p3:
                if st.button("90D", key="tf_90d", type="primary" if curr_tf == "90D" else "secondary", use_container_width=True):
                    st.session_state["activity_tf"] = "90D"
                    st.rerun()

        act_labels, act_counts = _get_activity_data(records, curr_tf)
        max_c = max(act_counts) if act_counts else 0
        y_max = max(5, max_c + 2) if max_c <= 10 else int(max_c * 1.35) + 1

        fig_activity = go.Figure()
        fig_activity.add_trace(
            go.Scatter(
                x=act_labels,
                y=act_counts,
                mode="lines+markers",
                line=dict(color="#06B6D4", width=3, shape="spline"),
                marker=dict(size=7, color="#4F46E5", line=dict(color="#06B6D4", width=2)),
                fill="tozeroy",
                fillcolor="rgba(6, 182, 212, 0.14)",
                name="Scans",
            )
        )
        fig_activity.update_layout(
            paper_bgcolor=chart_bg,
            plot_bgcolor=chart_bg,
            font=dict(family="Inter, sans-serif", color=chart_fg, size=12),
            margin=dict(l=30, r=12, t=10, b=26),
            yaxis=dict(range=[0, y_max], gridcolor=grid_col, zeroline=False),
            xaxis=dict(showgrid=False),
            height=260,
        )
        st.plotly_chart(fig_activity, use_container_width=True)

    with chart_c2:
        render_html(f'<h3 style="margin:0 0 8px 0; font-size:16px; font-weight:700; color:var(--text-primary);">{lucide_svg("shield-check", 16, "#10B981")} Verification Status</h3>')
        if real_count > 0:
            donut_labels = [f"Verified ({low_pct}%)", f"Review ({round(real_med / real_count * 100, 1)}%)", f"Flagged ({round(real_high / real_count * 100, 1)}%)"]
            donut_vals = [real_low, real_med, real_high]
            donut_colors = ["#10B981", "#F59E0B", "#EF4444"]
            center_text = f"<b>{real_count}</b><br><span style='font-size:11px; color:#94A3B8;'>Total</span>"
        else:
            donut_labels = ["No Data"]
            donut_vals = [1]
            donut_colors = [grid_col]
            center_text = "<b>0</b><br><span style='font-size:11px; color:#94A3B8;'>No Scans</span>"

        fig_donut = go.Figure(
            data=[
                go.Pie(
                    labels=donut_labels,
                    values=donut_vals,
                    hole=0.72,
                    marker=dict(colors=donut_colors, line=dict(color=chart_bg, width=3)),
                    textinfo="none",
                    sort=False,
                )
            ]
        )
        fig_donut.add_annotation(text=center_text, showarrow=False, font=dict(size=20, family="Inter, sans-serif", color=chart_fg))
        fig_donut.update_layout(
            paper_bgcolor=chart_bg,
            plot_bgcolor=chart_bg,
            font=dict(family="Inter, sans-serif", color=chart_fg, size=11),
            margin=dict(l=8, r=8, t=10, b=10),
            height=260,
            legend=dict(orientation="h", yanchor="top", y=-0.05, xanchor="center", x=0.5),
        )
        st.plotly_chart(fig_donut, use_container_width=True)

    # Recent Scans Table with Search, Sort, Pagination & Empty State
    st.markdown("<div style='height:12px;'></div>", unsafe_allow_html=True)
    rt_l, rt_sort, rt_all = st.columns([5.8, 2.4, 1.8], vertical_alignment="center")
    with rt_l:
        render_html(f'<h3 style="margin:0; font-size:18px; font-weight:700; color:var(--text-primary);">{lucide_svg("clock", 18, "#4F46E5")} Recent Scans</h3>')
    with rt_sort:
        sort_choice = st.selectbox("Sort recent", ["Newest First", "Highest Risk", "Lowest Risk"], label_visibility="collapsed", key="dash_sort_sel")
    with rt_all:
        if st.button("View All History", key="btn_view_all_records", use_container_width=True):
            st.session_state["nav_page"] = "Verification History"
            st.rerun()

    if not records:
        render_html(
            f"""
            <div class="ds-card" style="text-align:center; padding:36px 24px; margin-top:8px;">
                <div style="width:52px; height:52px; border-radius:16px; margin:0 auto 12px auto; background:rgba(79,70,229,0.12); color:#4F46E5; display:flex; align-items:center; justify-content:center;">
                    {lucide_svg("shield-check", 26, "#4F46E5")}
                </div>
                <div style="font-size:18px; font-weight:700; color:var(--text-primary);">No Verified Documents Yet</div>
                <p style="font-size:14px; color:var(--text-secondary); max-width:460px; margin:6px auto 16px auto;">
                    Upload an invoice, GST certificate, or bank statement to populate your verification registry.
                </p>
            </div>
            """
        )
        if st.button("Verify Your First Document", type="primary", key="btn_empty_cta"):
            st.session_state["nav_page"] = "Verify Document"
            st.rerun()
    else:
        filtered_recs = list(records)
        g_q = st.session_state.get("global_search", "").strip().lower()
        if g_q:
            filtered_recs = [
                r for r in filtered_recs
                if g_q in str(r.get("filename", "")).lower()
                or g_q in str(r.get("document_id", "")).lower()
                or g_q in str((r.get("extracted_info") or {}).get("company_name", "")).lower()
            ]
        if sort_choice == "Highest Risk":
            filtered_recs.sort(key=lambda r: int(r.get("risk_score", 0)), reverse=True)
        elif sort_choice == "Lowest Risk":
            filtered_recs.sort(key=lambda r: int(r.get("risk_score", 0)))

        page_size = 8
        total_pages = max(1, (len(filtered_recs) + page_size - 1) // page_size)
        cur_p = min(st.session_state.get("dash_page", 0), total_pages - 1)
        page_slice = filtered_recs[cur_p * page_size : (cur_p + 1) * page_size]

        with st.container(border=True):
            h_cols = st.columns([0.5, 3.1, 2.0, 1.4, 2.2, 1.6], vertical_alignment="center")
            for idx_h, lbl in enumerate(["#", "Document", "Status", "Risk Score", "Timestamp", "Action"]):
                h_cols[idx_h].markdown(f"<div style='font-size:12px; font-weight:700; text-transform:uppercase; color:var(--text-secondary);'>{lbl}</div>", unsafe_allow_html=True)
            render_html("<div style='border-bottom:1px solid var(--border-subtle); margin:6px 0 8px 0;'></div>")

            for idx, rec in enumerate(page_slice, start=cur_p * page_size + 1):
                sc = int(rec.get("risk_score", 0))
                if sc <= 29:
                    st_pill = f'<span class="ds-pill success">{lucide_svg("check-circle-2", 12, "#10B981")} Verified</span>'
                elif sc <= 59:
                    st_pill = f'<span class="ds-pill warning">{lucide_svg("alert-triangle", 12, "#F59E0B")} Review</span>'
                else:
                    st_pill = f'<span class="ds-pill danger">{lucide_svg("shield-alert", 12, "#EF4444")} Suspicious</span>'

                doc_name = rec.get("filename", "Document.pdf")
                ts_str = _format_timestamp(rec.get("upload_timestamp"))
                r_cols = st.columns([0.5, 3.1, 2.0, 1.4, 2.2, 1.6], vertical_alignment="center")
                r_cols[0].markdown(f"<span style='font-size:13px; font-weight:600; color:var(--text-secondary);'>{idx}</span>", unsafe_allow_html=True)
                r_cols[1].markdown(f"<span style='font-size:14px; font-weight:600; color:var(--text-primary);'>{lucide_svg('file-text', 14, '#06B6D4')} {esc(doc_name)}</span>", unsafe_allow_html=True)
                r_cols[2].markdown(st_pill, unsafe_allow_html=True)
                r_cols[3].markdown(f"<span style='font-size:14px; font-weight:700; color:var(--text-primary);'>{sc}%</span>", unsafe_allow_html=True)
                r_cols[4].markdown(f"<span style='font-size:12px; color:var(--text-secondary);'>{esc(ts_str)}</span>", unsafe_allow_html=True)
                with r_cols[5]:
                    if st.button("Inspect", key=f"btn_vd_{idx}", use_container_width=True):
                        show_document_details_dialog(rec)

        if total_pages > 1:
            pg1, pg2, pg3 = st.columns([1.2, 7.6, 1.2], vertical_alignment="center")
            with pg1:
                if st.button("Previous", key="dash_prev", disabled=(cur_p == 0), use_container_width=True):
                    st.session_state["dash_page"] = max(0, cur_p - 1)
                    st.rerun()
            with pg2:
                render_html(f"<div style='text-align:center; font-size:12px; color:var(--text-secondary);'>Page {cur_p + 1} of {total_pages}</div>")
            with pg3:
                if st.button("Next", key="dash_next", disabled=(cur_p >= total_pages - 1), use_container_width=True):
                    st.session_state["dash_page"] = min(total_pages - 1, cur_p + 1)
                    st.rerun()

    # Defense-in-Depth Subsystems Summary
    st.markdown("<div style='height:20px;'></div>", unsafe_allow_html=True)
    render_html('<h3 style="margin:0 0 12px 0; font-size:18px; font-weight:700; color:var(--text-primary);">Verification Subsystems</h3>')
    layer_cards = [
        ("Error Level Analysis", "Detects localized JPEG compression disparity and pasted blocks.", "eye", "btn_layer_ela", "ela"),
        ("Arithmetic Reconciliation", "Verifies line items, GST slabs, and grand total sums.", "calculator", "btn_layer_calc", "pdf"),
        ("GSTIN Mod-36 Audit", "Validates 15-character Indian GSTIN check digits locally.", "shield-check", "btn_layer_gst", "gst"),
        ("Date Chronology", "Checks issuance and due date plausibility across records.", "calendar", "btn_layer_date", None),
        ("ORB & Noise Floor", "Isolates cloned signatures and smoothed background patches.", "cpu", "btn_layer_orb", "orb"),
        ("PDF Audit Dossier", "Generates signed forensic PDF reports with evidence crops.", "file-text", "btn_layer_hist", "history"),
    ]
    row_a = st.columns(3)
    row_b = st.columns(3)
    for i, (title, desc, ico, bkey, target_tab) in enumerate(layer_cards):
        col = row_a[i] if i < 3 else row_b[i - 3]
        with col:
            render_html(
                f"""
                <div class="ds-card" style="margin-bottom:8px; padding:16px;">
                    <div style="display:flex; align-items:center; gap:10px; margin-bottom:6px;">
                        <span class="ds-kpi-icon" style="background:rgba(6,182,212,0.12); color:#06B6D4;">{lucide_svg(ico, 17, "#06B6D4")}</span>
                        <span style="font-size:15px; font-weight:700; color:var(--text-primary);">{title}</span>
                    </div>
                    <p style="margin:0; font-size:13px; color:var(--text-secondary); line-height:1.5;">{desc}</p>
                </div>
                """
            )
            if st.button("Open Module", key=bkey, use_container_width=True):
                if target_tab == "history":
                    st.session_state["nav_page"] = "Verification History"
                else:
                    st.session_state["nav_page"] = "Verify Document"
                    if target_tab:
                        st.session_state["active_forensic_tab"] = target_tab
                st.rerun()


# -----------------------------------------------------------------------------
# Page 3: Verification History Module
# -----------------------------------------------------------------------------
def page_history(fb_service: FirebaseService, analyst_id: str) -> None:
    import pandas as pd

    records = _get_all_records(fb_service)
    flagged_total = sum(1 for r in records if int(r.get("risk_score", 0)) >= 30)
    _render_top_navbar("Verification History", fb_service, analyst_id, alert_count=flagged_total)

    render_html(
        """
        <div style="margin-bottom:16px;">
            <h1 style="margin:0; font-size:28px; font-weight:800; color:var(--text-primary); letter-spacing:-0.02em;">Institutional Verification History</h1>
            <p style="margin:4px 0 0 0; font-size:14px; color:var(--text-secondary);">Searchable registry, sortable audit trail, and CSV export.</p>
        </div>
        """
    )

    if not records:
        render_html(
            f"""
            <div class="ds-card" style="text-align:center; padding:36px;">
                <div style="margin:0 auto 12px auto; width:48px; height:48px; border-radius:14px; background:rgba(79,70,229,0.12); color:#4F46E5; display:flex; align-items:center; justify-content:center;">
                    {lucide_svg("history", 22, "#4F46E5")}
                </div>
                <div style="font-size:16px; font-weight:700; color:var(--text-primary);">No Audit Records Found</div>
                <p style="font-size:14px; color:var(--text-secondary); margin:6px 0 0 0;">Verify a document to start logging forensic records.</p>
            </div>
            """
        )
        if st.button("Go to Verify Document", type="primary", key="btn_hist_empty_go"):
            st.session_state["nav_page"] = "Verify Document"
            st.rerun()
        return

    table_rows = []
    for rec in records:
        info = rec.get("extracted_info") or {}
        score = int(rec.get("risk_score", 0))
        classification = rec.get("risk_level") or ("High Risk" if score >= 60 else ("Medium Risk" if score >= 30 else "Low Risk"))
        table_rows.append(
            {
                "Document ID": rec.get("document_id") or "N/A",
                "Filename": rec.get("filename") or "Document.pdf",
                "Type": rec.get("document_type") or "Official Document",
                "Company": info.get("company_name") or "—",
                "Invoice No": info.get("invoice_number") or "—",
                "GSTIN": info.get("gstin") or "—",
                "Grand Total": f"INR {info.get('grand_total'):,.2f}" if info.get("grand_total") is not None else "—",
                "Risk Score": f"{score}%",
                "Classification": classification,
                "Timestamp": str(rec.get("upload_timestamp", ""))[:19].replace("T", " "),
                "_raw_score": score,
            }
        )

    f1, f2, f3, f4 = st.columns([3.4, 2.0, 1.8, 1.4], vertical_alignment="bottom")
    with f1:
        search_q = st.text_input(
            "Search registry",
            value=st.session_state.get("global_search", ""),
            placeholder="Filter by Document ID, Company, GSTIN, or Filename...",
            label_visibility="collapsed",
        )
    with f2:
        filter_risk = st.selectbox(
            "Filter Risk",
            ["All Risk Levels", "Low Risk (Authentic)", "Medium Risk (Review)", "High Risk (Flagged)"],
            label_visibility="collapsed",
        )
    with f3:
        sort_by = st.selectbox(
            "Sort order",
            ["Newest First", "Highest Risk", "Lowest Risk", "Filename (A-Z)"],
            label_visibility="collapsed",
        )
    with f4:
        export_df = pd.DataFrame([{k: v for k, v in r.items() if not k.startswith("_")} for r in table_rows])
        csv_data = export_df.to_csv(index=False).encode("utf-8")
        st.download_button("Export CSV", data=csv_data, file_name="kavach_audit_trail.csv", mime="text/csv", use_container_width=True)

    filtered = list(table_rows)
    if search_q.strip():
        sq = search_q.strip().lower()
        filtered = [
            r for r in filtered
            if sq in r["Document ID"].lower()
            or sq in r["Filename"].lower()
            or sq in r["Company"].lower()
            or sq in r["GSTIN"].lower()
        ]
    if filter_risk == "Low Risk (Authentic)":
        filtered = [r for r in filtered if r["_raw_score"] <= 29]
    elif filter_risk == "Medium Risk (Review)":
        filtered = [r for r in filtered if 30 <= r["_raw_score"] <= 59]
    elif filter_risk == "High Risk (Flagged)":
        filtered = [r for r in filtered if r["_raw_score"] >= 60]

    if sort_by == "Highest Risk":
        filtered.sort(key=lambda r: r["_raw_score"], reverse=True)
    elif sort_by == "Lowest Risk":
        filtered.sort(key=lambda r: r["_raw_score"])
    elif sort_by == "Filename (A-Z)":
        filtered.sort(key=lambda r: r["Filename"].lower())

    if not filtered:
        st.info("No documents match your filter criteria.")
        return

    page_size = 10
    total_pages = max(1, (len(filtered) + page_size - 1) // page_size)
    cur_p = min(st.session_state.get("hist_page", 0), total_pages - 1)
    page_items = filtered[cur_p * page_size : (cur_p + 1) * page_size]

    rows_html = []
    for r in page_items:
        sc = r["_raw_score"]
        if sc <= 29:
            badge_html = f'<span class="ds-pill success">{lucide_svg("check-circle-2", 12, "#10B981")} Low Risk</span>'
        elif sc <= 59:
            badge_html = f'<span class="ds-pill warning">{lucide_svg("alert-triangle", 12, "#F59E0B")} Medium Risk</span>'
        else:
            badge_html = f'<span class="ds-pill danger">{lucide_svg("shield-alert", 12, "#EF4444")} High Risk</span>'

        rows_html.append(
            f"""
            <tr>
                <td><span class="ds-pill cyan">{esc(r['Document ID'])}</span></td>
                <td>
                    <div style="font-weight:600;">{lucide_svg("file-text", 14, "#06B6D4")} {esc(r['Filename'])}</div>
                    <div style="font-size:12px; color:var(--text-secondary);">{esc(r['Type'])}</div>
                </td>
                <td>
                    <div style="font-weight:600;">{esc(r['Company'])}</div>
                    <div style="font-size:12px; color:var(--text-muted);">GSTIN: {esc(r['GSTIN'])}</div>
                </td>
                <td>
                    <div style="font-weight:600;">{esc(r['Grand Total'])}</div>
                    <div style="font-size:12px; color:var(--text-secondary);">Inv: {esc(r['Invoice No'])}</div>
                </td>
                <td style="font-weight:700;">{sc}%</td>
                <td>{badge_html}</td>
                <td style="font-size:12px; color:var(--text-secondary);">{esc(r['Timestamp'])}</td>
            </tr>
            """
        )

    render_html(
        f"""
        <div class="ds-table-wrap" style="margin-top:12px;">
            <div class="ds-table-scroll">
                <table class="ds-table">
                    <thead>
                        <tr>
                            <th>Document ID</th>
                            <th>File &amp; Type</th>
                            <th>Entity &amp; GSTIN</th>
                            <th>Financial Total</th>
                            <th>Score</th>
                            <th>Status</th>
                            <th>Timestamp</th>
                        </tr>
                    </thead>
                    <tbody>
                        {''.join(rows_html)}
                    </tbody>
                </table>
            </div>
        </div>
        """
    )

    if total_pages > 1:
        p1, p2, p3 = st.columns([1.2, 7.6, 1.2], vertical_alignment="center")
        with p1:
            if st.button("Previous", key="hist_prev", disabled=(cur_p == 0), use_container_width=True):
                st.session_state["hist_page"] = max(0, cur_p - 1)
                st.rerun()
        with p2:
            render_html(f"<div style='text-align:center; font-size:12px; color:var(--text-secondary); margin-top:8px;'>Page {cur_p + 1} of {total_pages} ({len(filtered)} total records)</div>")
        with p3:
            if st.button("Next", key="hist_next", disabled=(cur_p >= total_pages - 1), use_container_width=True):
                st.session_state["hist_page"] = min(total_pages - 1, cur_p + 1)
                st.rerun()


# -----------------------------------------------------------------------------
# Page 4: Official Forensic Reports Module
# -----------------------------------------------------------------------------
def page_reports(fb_service: FirebaseService, analyst_id: str) -> None:
    _render_top_navbar("Forensic Reports", fb_service, analyst_id)

    render_html(
        """
        <div style="margin-bottom:16px;">
            <h1 style="margin:0; font-size:28px; font-weight:800; color:var(--text-primary); letter-spacing:-0.02em;">Generated Forensic Reports</h1>
            <p style="margin:4px 0 0 0; font-size:14px; color:var(--text-secondary);">Download certified PDF audit certificates generated during your session.</p>
        </div>
        """
    )

    latest = st.session_state.get("latest_result")
    if latest and latest.pdf_report_bytes:
        render_html(
            f"""
            <div class="ds-card" style="margin-bottom:16px;">
                <div style="display:flex; align-items:center; gap:10px; font-size:18px; font-weight:700; color:var(--text-primary);">
                    {lucide_svg("file-text", 20, "#06B6D4")} Latest Certified PDF Audit Report
                </div>
                <p style="font-size:14px; color:var(--text-secondary); margin:6px 0 0 0;">
                    Document ID: <code>{esc(latest.document_id)}</code> &bull; File: {esc(latest.validation.sanitized_filename)}
                </p>
            </div>
            """
        )
        st.download_button(
            label=f"Download PDF Report ({latest.document_id})",
            data=latest.pdf_report_bytes,
            file_name=f"{latest.document_id}_forensic_report.pdf",
            mime="application/pdf",
            type="primary",
        )
    else:
        render_html(
            f"""
            <div class="ds-card" style="text-align:center; padding:32px;">
                <div style="margin:0 auto 10px auto; width:48px; height:48px; border-radius:14px; background:rgba(6,182,212,0.12); color:#06B6D4; display:flex; align-items:center; justify-content:center;">
                    {lucide_svg("download", 22, "#06B6D4")}
                </div>
                <div style="font-size:16px; font-weight:700; color:var(--text-primary);">No Session PDF Generated Yet</div>
                <p style="font-size:14px; color:var(--text-secondary); margin:6px 0 0 0;">Run an analysis under Verify Document to generate a downloadable forensic PDF certificate.</p>
            </div>
            """
        )


# -----------------------------------------------------------------------------
# Page 5: System Architecture, Security & Limitations (Settings)
# -----------------------------------------------------------------------------
def page_about(fb_service: FirebaseService, analyst_id: str) -> None:
    _render_top_navbar("System Settings & Architecture", fb_service, analyst_id)

    render_html(
        """
        <div class="ds-card" style="margin-bottom:20px; border-left:4px solid #4F46E5;">
            <h1 style="margin:0 0 6px 0; font-size:28px; font-weight:800; color:var(--text-primary);">System Architecture &amp; Security Policy</h1>
            <p style="margin:0; font-size:14px; color:var(--text-secondary);">
                Transparent review of multi-modal tampering heuristics, data security controls, and evaluation boundaries.
            </p>
        </div>
        """
    )

    c1, c2 = st.columns(2)
    with c1:
        render_html(
            """
            <div class="ds-card" style="height:100%;">
                <h3 style="margin:0 0 8px 0; font-size:18px; font-weight:700; color:var(--text-primary);">Defensive Computer Vision Pipeline</h3>
                <ul style="font-size:14px; color:var(--text-secondary); line-height:1.7; padding-left:18px; margin:0;">
                    <li><strong style="color:var(--text-primary);">Error Level Analysis (ELA):</strong> Surfaces JPEG compression disparity from localized splicing.</li>
                    <li><strong style="color:var(--text-primary);">Laplacian Noise Variance:</strong> Analyzes spatial block noise floors for patched fields.</li>
                    <li><strong style="color:var(--text-primary);">ORB Copy-Move Matching:</strong> Detects duplicated stamps, signatures, or numerical rows.</li>
                    <li><strong style="color:var(--text-primary);">Font &amp; Baseline Consistency:</strong> Flags mixed font families in digital PDF streams.</li>
                    <li><strong style="color:var(--text-primary);">PDF Structure &amp; Revision Audit:</strong> Inspects multiple %%EOF trailers and whiteout overlays.</li>
                </ul>
            </div>
            """
        )
    with c2:
        render_html(
            f"""
            <div class="ds-card" style="height:100%;">
                <h3 style="margin:0 0 8px 0; font-size:18px; font-weight:700; color:var(--text-primary);">Enterprise Security &amp; Compliance</h3>
                <ul style="font-size:14px; color:var(--text-secondary); line-height:1.7; padding-left:18px; margin:0;">
                    <li><strong style="color:var(--text-primary);">Ingestion Validation:</strong> Magic-byte header verification and {MAX_FILE_SIZE_MB} MB limit.</li>
                    <li><strong style="color:var(--text-primary);">Sensitive Digit Masking:</strong> Bank account numbers masked across UI, logs, and PDFs.</li>
                    <li><strong style="color:var(--text-primary);">Path Traversal Immunity:</strong> Cryptographic hashing and basename sanitization.</li>
                    <li><strong style="color:var(--text-primary);">Local GSTIN Checksum:</strong> Mod-36 validation runs locally with zero external API leakage.</li>
                    <li><strong style="color:var(--text-primary);">Cloud Persistence:</strong> Configured purely via server environment variables.</li>
                </ul>
            </div>
            """
        )

    render_html(
        f"""
        <div class="ds-card" style="margin-top:16px;">
            <h3 style="margin:0 0 8px 0; font-size:16px; font-weight:700; color:var(--text-primary);">Heuristic Limitations &amp; Ethical Policy</h3>
            <p style="font-size:14px; color:var(--text-secondary); line-height:1.6; margin:0;">{esc(FORENSIC_DISCLAIMER)}</p>
        </div>
        """
    )


# -----------------------------------------------------------------------------
# Split-Screen Login Gate
# -----------------------------------------------------------------------------
def _render_login_gate(expected_user: str, expected_pass: str) -> None:
    """Render a split-screen SaaS authentication gateway."""
    col_brand, col_auth = st.columns([1.15, 1.0], vertical_alignment="center")

    with col_brand:
        render_html(
            f"""
            <div class="ds-login-hero">
                <div style="display:flex; align-items:center; gap:10px; margin-bottom:24px;">
                    <div style="width:40px; height:40px; border-radius:12px; background:rgba(255,255,255,0.18); display:flex; align-items:center; justify-content:center;">
                        {lucide_svg("shield-check", 22, "#FFFFFF")}
                    </div>
                    <span style="font-size:20px; font-weight:800; letter-spacing:-0.01em;">DocuShield AI</span>
                </div>
                <h1 style="font-size:36px; font-weight:800; line-height:1.15; margin:0 0 12px 0;">
                    Detect Forgery Before Disbursement.
                </h1>
                <p style="font-size:16px; color:rgba(255,255,255,0.88); line-height:1.6; margin:0 0 24px 0;">
                    Multi-modal pixel forensics, PDF structural audits, and deterministic GSTIN verification for enterprise auditing teams.
                </p>
                <div class="ds-scan-stage" style="background:rgba(11,16,32,0.55); border-color:rgba(255,255,255,0.2);">
                    <div class="ds-scan-beam"></div>
                    <div style="display:flex; align-items:center; gap:12px;">
                        <div class="ds-shield-pulse" style="width:40px; height:40px;">{lucide_svg("file-scan", 18, "#FFFFFF")}</div>
                        <div>
                            <div style="font-size:14px; font-weight:700;">Automated Integrity Pipeline</div>
                            <div style="font-size:12px; color:rgba(255,255,255,0.75);">ELA &bull; Laplacian Noise &bull; ORB &bull; Mod-36</div>
                        </div>
                    </div>
                </div>
            </div>
            """
        )

    with col_auth:
        render_html(
            """
            <div style="margin-bottom:16px;">
                <h2 style="margin:0; font-size:24px; font-weight:800; color:var(--text-primary);">Sign in to Workspace</h2>
                <p style="margin:4px 0 0 0; font-size:14px; color:var(--text-secondary);">Enter administrator credentials to access the verification portal.</p>
            </div>
            """
        )
        with st.form("admin_login_form"):
            st.markdown("<div style='font-size:13px; font-weight:600; color:var(--text-primary); margin-bottom:4px;'>Administrator Username</div>", unsafe_allow_html=True)
            input_user = st.text_input("Username", value=expected_user, label_visibility="collapsed")

            st.markdown("<div style='font-size:13px; font-weight:600; color:var(--text-primary); margin-top:12px; margin-bottom:4px;'>Administrator Password</div>", unsafe_allow_html=True)
            input_pass = st.text_input("Password", type="password", placeholder="Enter password", label_visibility="collapsed")

            st.markdown("<div style='height:12px;'></div>", unsafe_allow_html=True)
            submit = st.form_submit_button("Sign In & Launch Portal", use_container_width=True)

            if submit:
                if not input_user.strip() or not input_pass:
                    st.warning("Please enter both username and password.")
                elif input_user.strip() == expected_user.strip() and input_pass == expected_pass:
                    st.session_state["authenticated"] = True
                    st.session_state["analyst_id"] = input_user.strip() or "Admin Auditor"
                    st.toast("Authenticated successfully")
                    st.rerun()
                else:
                    st.error("Authentication failed: Invalid administrator username or password.")


# -----------------------------------------------------------------------------
# Main Application Entrypoint
# -----------------------------------------------------------------------------
def main() -> None:
    _init_session_state()
    _inject_design_system(st.session_state.get("ui_theme", "dark") == "dark")
    fb_service = get_firebase_service()

    admin_user_env = os.getenv("ADMIN_USERNAME", "").strip()
    admin_pass_env = os.getenv("ADMIN_PASSWORD", "").strip()

    if admin_pass_env and not st.session_state.get("authenticated", False):
        _render_login_gate(admin_user_env or "admin", admin_pass_env)
        return

    with st.sidebar:
        render_html(
            f"""
            <div style="padding:8px 4px 12px 4px; display:flex; align-items:center; gap:12px;">
                <div class="ds-brand-mark">{lucide_svg("shield-check", 20, "#FFFFFF")}</div>
                <div>
                    <div style="font-size:16px; font-weight:800; color:var(--text-primary); letter-spacing:-0.01em;">DocuShield AI</div>
                    <div style="font-size:12px; color:var(--text-secondary);">Detect. Verify. Protect.</div>
                </div>
            </div>
            """
        )

        st.divider()

        nav_items = [
            ("Overview", "Overview"),
            ("Verify Document", "Verify Document"),
            ("Verification History", "Verification History"),
            ("Reports", "Reports"),
            ("Settings", "Settings"),
        ]
        for key_name, display_label in nav_items:
            is_active = st.session_state["nav_page"] == key_name
            if st.button(
                display_label,
                key=f"nav_btn_{key_name.lower().replace(' ', '_')}",
                type="primary" if is_active else "secondary",
                use_container_width=True,
            ):
                if not is_active:
                    st.session_state["nav_page"] = key_name
                    st.rerun()

        st.divider()

        render_html("<div style='font-size:11px; text-transform:uppercase; letter-spacing:0.06em; color:var(--text-secondary); font-weight:700; margin-bottom:8px;'>Infrastructure</div>")

        if fb_service.is_connected:
            render_html(
                f"""
                <div class="ds-card" style="padding:12px; margin-bottom:10px; border-color:rgba(16,185,129,0.3);">
                    <div style="display:flex; align-items:center; gap:6px; font-size:13px; font-weight:700; color:#10B981;">
                        {lucide_svg("database", 14, "#10B981")} Firestore Connected
                    </div>
                    <div style="font-size:12px; color:var(--text-secondary); margin-top:4px;">
                        {esc(fb_service.status.project_id or 'Cloud Active')}
                    </div>
                </div>
                """
            )
        else:
            err_msg = fb_service.status.message or "In-memory auditing active."
            render_html(
                f"""
                <div class="ds-card" style="padding:12px; margin-bottom:10px; border-color:rgba(245,158,11,0.3);">
                    <div style="display:flex; align-items:center; gap:6px; font-size:13px; font-weight:700; color:#F59E0B;">
                        {lucide_svg("database", 14, "#F59E0B")} Local Session Mode
                    </div>
                    <div style="font-size:12px; color:var(--text-secondary); margin-top:4px;">{esc(err_msg)}</div>
                </div>
                """
            )
            if st.button("Reconnect Database", key="reconnect_db_btn", use_container_width=True):
                st.cache_resource.clear()
                _fetch_firestore_cached.clear()
                st.rerun()

        persist_fb = st.checkbox(
            "Sync Records to Cloud Firestore",
            value=fb_service.is_connected,
            disabled=not fb_service.is_connected,
        )
        upload_storage = st.checkbox(
            "Archive Artifacts to Cloud Storage",
            value=False,
            disabled=not (fb_service.is_connected and fb_service.status.storage_enabled),
        )

        st.markdown("<div style='height:4px;'></div>", unsafe_allow_html=True)
        analyst_id = st.text_input(
            "Auditor / Session ID",
            value=st.session_state.get("analyst_id", "Arpit Patil"),
            placeholder="e.g. Arpit Patil",
        )
        st.session_state["analyst_id"] = analyst_id

        if admin_pass_env and st.session_state.get("authenticated", False):
            st.markdown("<div style='height:8px;'></div>", unsafe_allow_html=True)
            if st.button("Sign Out", key="admin_signout_btn", use_container_width=True):
                st.session_state["authenticated"] = False
                st.rerun()

    if st.session_state["nav_page"] == "Overview":
        page_dashboard(fb_service, analyst_id)
    elif st.session_state["nav_page"] == "Verify Document":
        page_analyze(fb_service, persist_fb, upload_storage, analyst_id)
    elif st.session_state["nav_page"] == "Verification History":
        page_history(fb_service, analyst_id)
    elif st.session_state["nav_page"] == "Reports":
        page_reports(fb_service, analyst_id)
    else:
        page_about(fb_service, analyst_id)


if __name__ == "__main__":
    import streamlit.runtime

    if not streamlit.runtime.exists():
        import sys
        from streamlit.web import cli as stcli

        sys.argv = ["streamlit", "run", sys.argv[0]]
        sys.exit(stcli.main())
    else:
        main()
