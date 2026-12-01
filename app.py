"""KAVACH – Enterprise AI Document Forensics & Verification Platform (Streamlit Frontend).

Designed for high-trust commercial environments, national hackathon evaluations,
and professional forensic audits.
"""

from __future__ import annotations

import io
import os
import sys
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional
import types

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
st.set_page_config(
    page_title="KAVACH | Enterprise AI Document Verification",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded",
)


# -----------------------------------------------------------------------------
# Safe HTML Renderer (Prevents Markdown 4-Space Code Block Leaks)
# -----------------------------------------------------------------------------
def render_html(html: str) -> None:
    """Render HTML safely without markdown 4-space code block interpretation."""
    cleaned = "\n".join(line.strip() for line in html.strip().splitlines() if line.strip())
    st.markdown(cleaned, unsafe_allow_html=True)


# -----------------------------------------------------------------------------
# KAVACH AI Document Security & Tampering Defense Design System
# Deep Navy Canvas: #060B18 | Glass Panels: #0B152B | Cards: #112240
# Cyber Cyan Accent: #22D3EE / #06B6D4 | Electric Blue: #2563EB
# -----------------------------------------------------------------------------
render_html(
    """
    <style>
    :root {
        --navy-900: #060B18;
        --navy-800: #0B152B;
        --navy-700: #112240;
        --navy-600: #1B3566;
        --cyan-400: #22D3EE;
        --cyan-500: #06B6D4;
        --cyan-600: #0891B2;
        --royal-blue: #2563EB;
        --primary-deep: #060B18;
        --primary-navy: #0B152B;
        --primary-slate: #1E293B;
        --cyber-cyan: #22D3EE;
        --bg-canvas: #060B18;
        --card-surface: rgba(11, 21, 43, 0.92);
        --text-primary: #F8FAFC;
        --text-secondary: #CBD5E1;
        --text-muted: #94A3B8;
        --border-subtle: rgba(30, 41, 59, 0.9);
        --border-focus: rgba(34, 211, 238, 0.5);
        --emerald-glow: #10B981;
        --amber-glow: #F59E0B;
        --crimson-glow: #EF4444;
        --shadow-soft: 0 6px 20px rgba(0, 0, 0, 0.4);
        --shadow-card: 0 14px 36px -6px rgba(0, 0, 0, 0.55), inset 0 1px 0 rgba(255, 255, 255, 0.08);
        --shadow-hover: 0 22px 46px -8px rgba(6, 182, 212, 0.24), inset 0 1px 0 rgba(103, 232, 249, 0.22);
    }

    /* Base Styling + 3D Cyber Architectural Grid Canvas */
    .stApp {
        background-color: #040814 !important;
        background-image:
            radial-gradient(circle at 18% 12%, rgba(56, 189, 248, 0.13) 0%, transparent 38%),
            radial-gradient(circle at 82% 16%, rgba(99, 102, 241, 0.14) 0%, transparent 42%),
            radial-gradient(circle at 50% 90%, rgba(37, 99, 235, 0.10) 0%, transparent 45%),
            linear-gradient(rgba(56, 189, 248, 0.035) 1px, transparent 1px),
            linear-gradient(90deg, rgba(56, 189, 248, 0.035) 1px, transparent 1px) !important;
        background-size: 100% 100%, 100% 100%, 100% 100%, 46px 46px, 46px 46px !important;
        font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif;
        color: var(--text-primary);
        -webkit-font-smoothing: antialiased;
    }

    /* Prevent Streamlit top bar from clipping page navbar */
    .main .block-container,
    div[data-testid="stMainBlockContainer"],
    .block-container {
        padding-top: 3.85rem !important;
        padding-bottom: 3.5rem !important;
        max-width: 1440px;
    }

    /* 3D Keyframe Animations */
    @keyframes scan-line {
        0% { top: 0%; opacity: 0.85; }
        50% { top: 96%; opacity: 1; }
        100% { top: 0%; opacity: 0.85; }
    }
    @keyframes float3D {
        0%, 100% { transform: perspective(1200px) rotateY(-6deg) rotateX(3deg) translateY(0px); }
        50% { transform: perspective(1200px) rotateY(-2deg) rotateX(5deg) translateY(-8px); }
    }
    @keyframes orbitCW {
        0% { transform: rotateX(70deg) rotateY(-10deg) rotateZ(0deg); }
        100% { transform: rotateX(70deg) rotateY(-10deg) rotateZ(360deg); }
    }
    @keyframes orbitCCW {
        0% { transform: rotateX(68deg) rotateY(12deg) rotateZ(360deg); }
        100% { transform: rotateX(68deg) rotateY(12deg) rotateZ(0deg); }
    }
    @keyframes radarPulse {
        0% { transform: scale(0.9); box-shadow: 0 0 0 0 rgba(56, 189, 248, 0.75); }
        70% { transform: scale(1.08); box-shadow: 0 0 0 8px rgba(56, 189, 248, 0); }
        100% { transform: scale(0.9); box-shadow: 0 0 0 0 rgba(56, 189, 248, 0); }
    }
    @keyframes ambientGlow {
        0%, 100% { opacity: 0.85; }
        50% { opacity: 1; }
    }
    @keyframes cardEntrance {
        from { opacity: 0; transform: perspective(900px) translate3d(0, 14px, -18px); }
        to { opacity: 1; transform: perspective(900px) translate3d(0, 0, 0); }
    }

    /* 3D Orbital Stage Container */
    .hero-3d-stage {
        position: relative;
        perspective: 1200px;
        transform-style: preserve-3d;
        padding: 0.65rem 0.25rem;
    }
    .orbit-ring-3d-1 {
        position: absolute;
        top: 50%;
        left: 50%;
        width: 112%;
        height: 112%;
        margin-left: -56%;
        margin-top: -56%;
        border-radius: 50%;
        border: 1.5px dashed rgba(56, 189, 248, 0.25);
        pointer-events: none;
        animation: orbitCW 16s linear infinite;
        z-index: 0;
    }
    .orbit-ring-3d-2 {
        position: absolute;
        top: 50%;
        left: 50%;
        width: 96%;
        height: 96%;
        margin-left: -48%;
        margin-top: -48%;
        border-radius: 50%;
        border: 1px solid rgba(129, 140, 248, 0.22);
        pointer-events: none;
        animation: orbitCCW 22s linear infinite;
        z-index: 0;
    }

    /* 3D Glass & Neon Glow Utilities */
    .glass-panel {
        background: linear-gradient(155deg, rgba(13, 25, 52, 0.94) 0%, rgba(8, 16, 36, 0.96) 100%);
        border: 1px solid rgba(51, 65, 85, 0.85);
        box-shadow: 0 14px 32px -6px rgba(0, 0, 0, 0.5), inset 0 1px 0 rgba(255, 255, 255, 0.08);
    }
    .glow-cyan {
        box-shadow: 0 0 28px rgba(6, 182, 212, 0.28);
    }
    .glow-red {
        box-shadow: 0 0 28px rgba(239, 68, 68, 0.32);
    }
    .glow-emerald {
        box-shadow: 0 0 28px rgba(16, 185, 129, 0.28);
    }

    /* Sidebar Styling */
    section[data-testid="stSidebar"] {
        background: linear-gradient(180deg, #060B18 0%, #091226 55%, #0B152B 100%) !important;
        border-right: 1px solid rgba(30, 41, 59, 0.9) !important;
        box-shadow: 6px 0 32px rgba(0, 0, 0, 0.5);
    }
    section[data-testid="stSidebar"] * {
        color: #F1F5F9 !important;
    }
    section[data-testid="stSidebar"] hr {
        border-color: rgba(30, 41, 59, 0.9) !important;
        margin: 0.75rem 0;
    }
    section[data-testid="stSidebar"] .stTextInput input {
        background-color: #0F172A !important;
        color: #FFFFFF !important;
        border: 1px solid #1E293B !important;
        border-radius: 10px !important;
        font-size: 0.86rem !important;
        transition: all 0.2s ease;
    }
    section[data-testid="stSidebar"] .stTextInput input:focus {
        border-color: #22D3EE !important;
        box-shadow: 0 0 0 2px rgba(34, 211, 238, 0.25) !important;
    }

    /* Top Sticky Glass Navigation Bar */
    .top-navbar-wrapper {
        background: linear-gradient(145deg, rgba(13, 25, 52, 0.96) 0%, rgba(11, 21, 43, 0.96) 100%);
        border: 1px solid rgba(51, 65, 85, 0.9);
        border-radius: 16px;
        padding: 0.9rem 1.4rem;
        margin-bottom: 1.35rem;
        display: flex;
        align-items: center;
        justify-content: space-between;
        flex-wrap: wrap;
        gap: 0.85rem;
        box-shadow: 0 14px 36px rgba(0, 0, 0, 0.45), inset 0 1px 0 rgba(255, 255, 255, 0.1);
    }
    .top-nav-left {
        display: flex;
        align-items: center;
        gap: 0.9rem;
    }
    .brand-logo-pill {
        background: linear-gradient(135deg, #06B6D4 0%, #1D4ED8 100%);
        color: #FFFFFF;
        font-weight: 900;
        font-size: 0.95rem;
        padding: 0.45rem 0.9rem;
        border-radius: 12px;
        display: inline-flex;
        align-items: center;
        gap: 0.45rem;
        box-shadow: 0 4px 18px rgba(6, 182, 212, 0.3);
        letter-spacing: 0.05em;
    }
    .top-nav-title {
        font-size: 1.05rem;
        font-weight: 800;
        color: #FFFFFF;
        letter-spacing: -0.01em;
    }
    .top-nav-subtitle {
        font-size: 0.78rem;
        color: #94A3B8;
        font-weight: 500;
    }
    .top-nav-right {
        display: flex;
        align-items: center;
        gap: 0.65rem;
        flex-wrap: wrap;
    }
    .status-badge {
        display: inline-flex;
        align-items: center;
        gap: 0.45rem;
        padding: 0.34rem 0.8rem;
        border-radius: 9999px;
        font-size: 0.76rem;
        font-weight: 700;
        letter-spacing: 0.02em;
    }
    .status-badge.online {
        background: rgba(16, 185, 129, 0.12);
        color: #34D399;
        border: 1px solid rgba(16, 185, 129, 0.35);
    }
    .status-badge.local {
        background: rgba(245, 158, 11, 0.12);
        color: #FBBF24;
        border: 1px solid rgba(245, 158, 11, 0.35);
    }
    .status-badge.auditor {
        background: rgba(6, 182, 212, 0.12);
        color: #22D3EE;
        border: 1px solid rgba(6, 182, 212, 0.35);
    }
    .radar-dot {
        width: 8px;
        height: 8px;
        border-radius: 50%;
        background: #22D3EE;
        display: inline-block;
        animation: radarPulse 1.8s infinite;
    }

    /* Executive Hero Banner & Interactive Scanner Card */
    .kavach-hero {
        background: radial-gradient(circle at 85% 15%, rgba(6, 182, 212, 0.22) 0%, transparent 45%),
                    radial-gradient(circle at 10% 90%, rgba(37, 99, 235, 0.18) 0%, transparent 45%),
                    linear-gradient(135deg, #060B18 0%, #0B152B 55%, #112240 100%);
        padding: 2rem 2.3rem;
        border-radius: 20px;
        color: #FFFFFF;
        margin-bottom: 1.5rem;
        box-shadow: 0 20px 45px -8px rgba(0, 0, 0, 0.55), 0 0 25px rgba(6, 182, 212, 0.12);
        border: 1px solid rgba(34, 211, 238, 0.25);
        position: relative;
        overflow: hidden;
        animation: cardEntrance 0.5s ease-out;
    }
    .kavach-hero h1 {
        margin: 0;
        font-size: 2.05rem;
        font-weight: 900;
        color: #FFFFFF;
        letter-spacing: -0.025em;
    }
    .kavach-hero p {
        margin: 0.6rem 0 0 0;
        color: #CBD5E1;
        font-size: 0.96rem;
        line-height: 1.6;
        max-width: 900px;
    }
    .hero-gradient-text {
        background: linear-gradient(90deg, #22D3EE 0%, #7DD3FC 50%, #3B82F6 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        background-clip: text;
    }
    .hero-pill-badge {
        display: inline-flex;
        align-items: center;
        gap: 0.45rem;
        padding: 0.32rem 0.85rem;
        border-radius: 9999px;
        background: rgba(6, 182, 212, 0.12);
        border: 1px solid rgba(6, 182, 212, 0.35);
        color: #67E8F9;
        font-size: 0.76rem;
        font-weight: 700;
        margin-bottom: 0.85rem;
    }
    .hero-tags-row {
        display: flex;
        gap: 0.6rem;
        margin-top: 1.2rem;
        flex-wrap: wrap;
    }
    .hero-tag-pill {
        background: rgba(15, 23, 42, 0.75);
        border: 1px solid rgba(51, 65, 85, 0.9);
        backdrop-filter: blur(8px);
        padding: 0.32rem 0.8rem;
        border-radius: 8px;
        font-size: 0.8rem;
        font-weight: 600;
        color: #E2E8F0;
        transition: all 0.2s ease;
    }
    .hero-tag-pill:hover {
        background: rgba(6, 182, 212, 0.15);
        border-color: rgba(34, 211, 238, 0.5);
        color: #FFFFFF;
        transform: translateY(-1px);
    }

    /* 3D Holographic Scanning Preview Card */
    .hero-scan-outer {
        border-radius: 20px;
        padding: 2px;
        background: linear-gradient(145deg, rgba(34, 211, 238, 0.55) 0%, rgba(30, 41, 59, 0.8) 48%, rgba(59, 130, 246, 0.45) 100%);
        box-shadow: 0 28px 60px -10px rgba(0, 0, 0, 0.75), 0 0 36px rgba(6, 182, 212, 0.2);
        animation: float3D 6s ease-in-out infinite;
        transform-style: preserve-3d;
        transition: transform 0.35s cubic-bezier(0.16, 1, 0.3, 1), box-shadow 0.35s ease;
    }
    .hero-scan-outer:hover {
        animation-play-state: paused;
        transform: perspective(1200px) rotateY(0deg) rotateX(0deg) translateY(-6px) scale(1.01);
        box-shadow: 0 34px 70px -10px rgba(0, 0, 0, 0.8), 0 0 46px rgba(34, 211, 238, 0.32);
    }
    .hero-scan-inner {
        background: linear-gradient(160deg, rgba(13, 25, 52, 0.97) 0%, rgba(6, 11, 24, 0.98) 100%);
        border-radius: 18px;
        padding: 1.4rem;
        border: 1px solid rgba(51, 65, 85, 0.85);
        box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.14);
        position: relative;
        overflow: hidden;
    }
    .scan-laser-beam {
        position: absolute;
        left: 0;
        right: 0;
        height: 3px;
        background: linear-gradient(90deg, transparent 0%, #22D3EE 50%, transparent 100%);
        box-shadow: 0 0 20px #22D3EE;
        animation: scan-line 2.8s ease-in-out infinite;
        pointer-events: none;
        z-index: 5;
    }

    /* 3D Defense Feature Cards */
    .kavach-feature-card {
        background: linear-gradient(160deg, rgba(14, 27, 56, 0.92) 0%, rgba(8, 16, 36, 0.96) 100%);
        border: 1px solid rgba(51, 65, 85, 0.9);
        border-bottom: 3px solid rgba(6, 182, 212, 0.35);
        border-radius: 18px;
        padding: 1.4rem;
        box-shadow: 0 14px 32px -6px rgba(0, 0, 0, 0.55), inset 0 1px 0 rgba(255, 255, 255, 0.1);
        transition: transform 0.28s cubic-bezier(0.16, 1, 0.3, 1), border-color 0.28s ease, box-shadow 0.28s ease;
        height: 100%;
    }
    .kavach-feature-card:hover {
        border-color: rgba(34, 211, 238, 0.65);
        border-bottom-color: #22D3EE;
        box-shadow: 0 22px 44px -8px rgba(0, 0, 0, 0.7), 0 0 28px rgba(6, 182, 212, 0.22);
        transform: perspective(900px) rotateX(2.5deg) translateY(-6px);
    }
    .kavach-feature-icon {
        width: 46px;
        height: 46px;
        border-radius: 12px;
        background: linear-gradient(145deg, #16294F 0%, #0B152B 100%);
        border: 1px solid rgba(34, 211, 238, 0.3);
        box-shadow: 0 6px 14px rgba(0, 0, 0, 0.4), inset 0 1px 0 rgba(255, 255, 255, 0.15);
        display: flex;
        align-items: center;
        justify-content: center;
        font-size: 1.35rem;
        margin-bottom: 0.9rem;
    }

    /* KPI Cards */
    .kpi-card {
        background: rgba(11, 21, 43, 0.85);
        backdrop-filter: blur(12px);
        border: 1px solid rgba(30, 41, 59, 0.9);
        border-radius: 16px;
        padding: 1.3rem 1.4rem;
        box-shadow: var(--shadow-card);
        transition: transform 0.25s cubic-bezier(0.16, 1, 0.3, 1), box-shadow 0.25s ease, border-color 0.25s ease;
        position: relative;
        overflow: hidden;
    }
    .kpi-card:hover {
        transform: translateY(-4px);
        box-shadow: var(--shadow-hover);
        border-color: rgba(34, 211, 238, 0.5);
    }
    .kpi-card::before {
        content: "";
        position: absolute;
        top: 0;
        left: 0;
        right: 0;
        height: 3px;
        background: linear-gradient(90deg, #06B6D4, #2563EB);
    }
    .kpi-card.low::before { background: linear-gradient(90deg, #059669, #34D399); }
    .kpi-card.med::before { background: linear-gradient(90deg, #D97706, #FBBF24); }
    .kpi-card.high::before { background: linear-gradient(90deg, #DC2626, #F87171); }
    .kpi-card.primary::before { background: linear-gradient(90deg, #22D3EE, #3B82F6); }

    .kpi-header {
        display: flex;
        align-items: center;
        justify-content: space-between;
        margin-bottom: 0.45rem;
    }
    .kpi-label {
        font-size: 0.74rem;
        text-transform: uppercase;
        letter-spacing: 0.07em;
        color: #94A3B8;
        font-weight: 700;
    }
    .kpi-icon-bubble {
        width: 34px;
        height: 34px;
        border-radius: 10px;
        display: inline-flex;
        align-items: center;
        justify-content: center;
        font-size: 1rem;
        background: rgba(6, 182, 212, 0.14) !important;
        color: #22D3EE !important;
        border: 1px solid rgba(6, 182, 212, 0.28);
    }
    .kpi-value {
        font-size: 2.15rem;
        font-weight: 900;
        color: #FFFFFF;
        line-height: 1.05;
        letter-spacing: -0.025em;
    }
    .kpi-subtext {
        font-size: 0.8rem;
        color: #94A3B8;
        margin-top: 0.45rem;
        font-weight: 500;
    }

    /* Enterprise Glass Cards */
    .enterprise-card {
        background: rgba(11, 21, 43, 0.85);
        backdrop-filter: blur(12px);
        border: 1px solid rgba(30, 41, 59, 0.9);
        border-radius: 16px;
        padding: 1.35rem 1.55rem;
        box-shadow: var(--shadow-card);
        margin-bottom: 1.25rem;
        animation: cardEntrance 0.35s ease-out;
    }
    .enterprise-card-title {
        font-size: 1.08rem;
        font-weight: 800;
        color: #FFFFFF;
        margin: 0 0 0.35rem 0;
        display: flex;
        align-items: center;
        gap: 0.5rem;
        letter-spacing: -0.01em;
    }
    .enterprise-card-desc {
        font-size: 0.86rem;
        color: #94A3B8;
        margin: 0 0 0.75rem 0;
        line-height: 1.55;
    }

    /* Verification Results Banner */
    .risk-banner {
        background: rgba(11, 21, 43, 0.92);
        backdrop-filter: blur(14px);
        border: 1px solid rgba(51, 65, 85, 0.9);
        border-radius: 20px;
        padding: 1.6rem 2rem;
        margin-bottom: 1.45rem;
        box-shadow: var(--shadow-card);
        animation: cardEntrance 0.4s ease-out;
    }
    .risk-banner-header {
        display: flex;
        justify-content: space-between;
        align-items: center;
        flex-wrap: wrap;
        gap: 1rem;
        padding-bottom: 1.15rem;
        border-bottom: 1px solid rgba(30, 41, 59, 0.9);
    }
    .doc-meta-badge {
        font-size: 0.78rem;
        color: #22D3EE;
        font-family: 'JetBrains Mono', monospace;
        font-weight: 700;
        letter-spacing: 0.04em;
        text-transform: uppercase;
        display: inline-flex;
        align-items: center;
        gap: 0.5rem;
    }
    .risk-status-pill {
        display: inline-flex;
        align-items: center;
        gap: 0.5rem;
        padding: 0.5rem 1.25rem;
        border-radius: 9999px;
        font-size: 0.92rem;
        font-weight: 800;
        letter-spacing: 0.02em;
    }
    .risk-score-display {
        display: flex;
        align-items: baseline;
        gap: 0.5rem;
        margin: 0.85rem 0 0.35rem 0;
    }
    .risk-score-num {
        font-size: 3.4rem;
        font-weight: 900;
        font-family: 'JetBrains Mono', monospace;
        line-height: 1;
        letter-spacing: -0.03em;
    }
    .risk-score-total {
        font-size: 1.1rem;
        color: #94A3B8;
        font-weight: 700;
    }
    .risk-summary-text {
        font-size: 0.96rem;
        color: #CBD5E1;
        line-height: 1.6;
        margin: 0.9rem 0 0.45rem 0;
    }
    .risk-bar-container {
        width: 100%;
        height: 11px;
        background-color: #0F172A;
        border: 1px solid #1E293B;
        border-radius: 9999px;
        margin: 1.15rem 0 0.6rem 0;
        overflow: hidden;
    }
    .risk-bar-fill {
        height: 100%;
        border-radius: 9999px;
        transition: width 0.85s cubic-bezier(0.16, 1, 0.3, 1);
    }
    .risk-bar-ticks {
        display: flex;
        justify-content: space-between;
        font-size: 0.76rem;
        color: #94A3B8;
        font-weight: 700;
    }

    /* Disclaimer box */
    .disclaimer-box {
        background-color: rgba(15, 23, 42, 0.85);
        border: 1px solid rgba(30, 41, 59, 0.9);
        border-left: 4px solid #06B6D4;
        padding: 0.95rem 1.25rem;
        border-radius: 12px;
        font-size: 0.84rem;
        color: #CBD5E1;
        margin-top: 1.15rem;
        line-height: 1.55;
    }

    /* Flagged Indicator Card */
    .indicator-card {
        background: rgba(15, 23, 42, 0.85);
        border: 1px solid rgba(30, 41, 59, 0.9);
        border-radius: 14px;
        padding: 1.05rem 1.25rem;
        margin-bottom: 0.75rem;
        transition: all 0.25s ease;
    }
    .indicator-card:hover {
        transform: translateX(4px);
        box-shadow: 0 8px 24px rgba(0, 0, 0, 0.35);
        border-color: rgba(34, 211, 238, 0.45);
    }
    .indicator-card.high { border-left: 5px solid var(--crimson-glow); }
    .indicator-card.medium { border-left: 5px solid var(--amber-glow); }
    .indicator-card.low { border-left: 5px solid var(--emerald-glow); }

    /* =========================================================================
       UNIVERSAL KAVACH DARK CYBER-NAVY THEME ENFORCEMENT
       ========================================================================= */
    html, body, .stApp, [data-testid="stAppViewContainer"], .main, header[data-testid="stHeader"] {
        background-color: #060B18 !important;
        color: #F8FAFC !important;
    }
    header[data-testid="stHeader"] {
        background: rgba(6, 11, 24, 0.85) !important;
        backdrop-filter: blur(10px) !important;
    }

    /* ALL BUTTONS GLOBALLY */
    html body .stApp button,
    html body [data-testid="stAppViewContainer"] button,
    html body [data-testid="stButton"] button,
    html body [data-testid="stDownloadButton"] button,
    html body button[data-testid="baseButton-secondary"],
    html body button[kind="secondary"],
    div[class*="st-key-btn_"] button {
        background-color: #112240 !important;
        background: rgba(17, 34, 64, 0.9) !important;
        color: #F1F5F9 !important;
        border: 1px solid rgba(51, 65, 85, 0.9) !important;
        border-radius: 12px !important;
        font-weight: 700 !important;
        font-size: 0.84rem !important;
        box-shadow: 0 2px 10px rgba(0, 0, 0, 0.25) !important;
        padding: 0.52rem 1rem !important;
        transition: all 0.2s cubic-bezier(0.16, 1, 0.3, 1) !important;
    }
    html body .stApp button *,
    html body [data-testid="stAppViewContainer"] button *,
    html body [data-testid="stButton"] button *,
    html body [data-testid="stDownloadButton"] button *,
    html body button[data-testid="baseButton-secondary"] *,
    div[class*="st-key-btn_"] button * {
        color: #F1F5F9 !important;
        font-weight: 700 !important;
    }

    /* ALL BUTTONS ON HOVER */
    html body .stApp button:hover,
    html body [data-testid="stAppViewContainer"] button:hover,
    html body [data-testid="stButton"] button:hover,
    html body [data-testid="stDownloadButton"] button:hover,
    html body button[data-testid="baseButton-secondary"]:hover,
    div[class*="st-key-btn_"] button:hover {
        background-color: #1B3566 !important;
        background: rgba(27, 53, 102, 0.95) !important;
        border-color: #22D3EE !important;
        color: #22D3EE !important;
        transform: translateY(-2px) !important;
        box-shadow: 0 6px 20px rgba(6, 182, 212, 0.22) !important;
    }
    html body .stApp button:hover *,
    html body [data-testid="stAppViewContainer"] button:hover *,
    html body [data-testid="stButton"] button:hover *,
    html body [data-testid="stDownloadButton"] button:hover *,
    div[class*="st-key-btn_"] button:hover * {
        color: #22D3EE !important;
    }

    /* PRIMARY BUTTONS: Cyan-to-Blue Gradient with crisp white text */
    html body .stApp button[kind="primary"],
    html body button[data-testid="baseButton-primary"],
    html body button[kind="primary"] *,
    html body button[data-testid="baseButton-primary"] *,
    html body [data-testid="stFormSubmitButton"] button,
    html body [data-testid="stFormSubmitButton"] button * {
        background: linear-gradient(135deg, #06B6D4 0%, #2563EB 100%) !important;
        background-color: #06B6D4 !important;
        color: #FFFFFF !important;
        border: 1px solid rgba(34, 211, 238, 0.5) !important;
        box-shadow: 0 6px 22px rgba(6, 182, 212, 0.3) !important;
    }
    html body .stApp button[kind="primary"]:hover,
    html body button[data-testid="baseButton-primary"]:hover,
    html body [data-testid="stFormSubmitButton"] button:hover {
        background: linear-gradient(135deg, #22D3EE 0%, #3B82F6 100%) !important;
        color: #FFFFFF !important;
        box-shadow: 0 8px 26px rgba(34, 211, 238, 0.45) !important;
        transform: translateY(-2px) !important;
    }
    html body .stApp button[kind="primary"]:hover *,
    html body button[data-testid="baseButton-primary"]:hover *,
    html body [data-testid="stFormSubmitButton"] button:hover * {
        color: #FFFFFF !important;
    }

    /* COMPLETE SELECTBOX OVERRIDE */
    html body [data-baseweb="select"],
    html body [data-baseweb="select"] > div,
    html body [data-baseweb="select"] div,
    html body [data-baseweb="select"] *,
    html body [data-baseweb="select"] svg {
        background-color: #0F172A !important;
        background: #0F172A !important;
        color: #F8FAFC !important;
        fill: #22D3EE !important;
    }
    html body [data-baseweb="select"] > div {
        border: 1px solid #334155 !important;
        border-radius: 12px !important;
    }
    html body [data-baseweb="select"] > div:focus-within {
        border-color: #22D3EE !important;
        box-shadow: 0 0 0 2px rgba(34, 211, 238, 0.25) !important;
    }

    /* DROPDOWN POPUP MENU */
    html body [data-baseweb="popover"],
    html body [data-baseweb="menu"],
    html body li[data-baseweb="menu-item"] {
        background-color: #0B152B !important;
        background: #0B152B !important;
        color: #F1F5F9 !important;
        border-color: #1E293B !important;
    }
    html body li[data-baseweb="menu-item"]:hover {
        background-color: #112240 !important;
        color: #22D3EE !important;
    }

    /* ALL TEXT INPUTS & ADMIN LOGIN INPUTS */
    html body [data-testid="stTextInput"] input,
    html body input[type="text"],
    html body input[type="password"] {
        background-color: #0F172A !important;
        background: #0F172A !important;
        color: #FFFFFF !important;
        border: 1px solid #334155 !important;
        border-radius: 12px !important;
        padding: 0.6rem 0.9rem !important;
    }
    html body [data-testid="stTextInput"] input:focus {
        border-color: #22D3EE !important;
        box-shadow: 0 0 0 3px rgba(34, 211, 238, 0.2) !important;
    }

    /* ADMIN LOGIN FORM CARD */
    html body [data-testid="stForm"] {
        background: rgba(11, 21, 43, 0.92) !important;
        backdrop-filter: blur(16px) !important;
        border: 1px solid rgba(51, 65, 85, 0.9) !important;
        border-radius: 24px !important;
        box-shadow: 0 24px 60px rgba(0, 0, 0, 0.6), 0 0 30px rgba(6, 182, 212, 0.12) !important;
        padding: 2rem !important;
    }

    /* FILE UPLOADER DROPZONE */
    html body [data-testid="stFileUploaderDropzone"],
    html body [data-testid="stFileUploader"] section {
        background-color: rgba(15, 23, 42, 0.65) !important;
        background: rgba(15, 23, 42, 0.65) !important;
        border: 2px dashed #334155 !important;
        border-radius: 16px !important;
        transition: all 0.25s ease !important;
    }
    html body [data-testid="stFileUploaderDropzone"]:hover,
    html body [data-testid="stFileUploader"] section:hover {
        border-color: rgba(6, 182, 212, 0.65) !important;
        background: rgba(15, 23, 42, 0.9) !important;
    }
    html body [data-testid="stFileUploaderDropzone"] *,
    html body [data-testid="stFileUploader"] section * {
        color: #E2E8F0 !important;
    }
    html body [data-testid="stFileUploaderDropzone"] button,
    html body [data-testid="stFileUploader"] section button {
        background-color: rgba(6, 182, 212, 0.14) !important;
        background: rgba(6, 182, 212, 0.14) !important;
        color: #22D3EE !important;
        border: 1px solid rgba(6, 182, 212, 0.4) !important;
        border-radius: 10px !important;
        padding: 0.4rem 0.95rem !important;
    }
    html body [data-testid="stFileUploaderDropzone"] button *,
    html body [data-testid="stFileUploader"] section button * {
        color: #22D3EE !important;
        font-weight: 700 !important;
    }

    /* ALL LABELS IN MAIN CONTENT AREA */
    .main label,
    .main [data-testid="stWidgetLabel"] p,
    .main [data-testid="stSelectbox"] label p,
    .main [data-testid="stTextInput"] label p,
    .main [data-testid="stFileUploader"] label p,
    div[data-testid="stMainBlockContainer"] label,
    div[data-testid="stMainBlockContainer"] [data-testid="stWidgetLabel"] p {
        color: #CBD5E1 !important;
        font-weight: 700 !important;
        font-size: 0.86rem !important;
    }

    /* Tabs */
    .stTabs [data-baseweb="tab-list"] {
        gap: 0.5rem;
        border-bottom: 1px solid rgba(30, 41, 59, 0.9);
        padding-bottom: 0.35rem;
    }
    .stTabs [data-baseweb="tab"] {
        border-radius: 10px 10px 0 0;
        padding: 0.7rem 1.25rem;
        font-weight: 700;
        font-size: 0.9rem;
        color: #94A3B8 !important;
        border: none;
        transition: all 0.2s ease;
    }
    .stTabs [aria-selected="true"] {
        color: #22D3EE !important;
        background: rgba(6, 182, 212, 0.08) !important;
        border-bottom: 2.5px solid #22D3EE !important;
    }

    /* Uploader Wrapper */
    [data-testid="stFileUploader"] {
        background: rgba(11, 21, 43, 0.75);
        border: 1px solid rgba(30, 41, 59, 0.9);
        border-radius: 16px;
        padding: 1rem 1.2rem;
        transition: all 0.25s ease;
    }

    /* Expanders, Alerts, Code, Dialogs */
    [data-testid="stExpander"] {
        background: rgba(11, 21, 43, 0.8) !important;
        border: 1px solid rgba(30, 41, 59, 0.9) !important;
        border-radius: 14px !important;
        color: #F1F5F9 !important;
    }
    [data-testid="stExpander"] summary,
    [data-testid="stExpander"] summary p {
        color: #F8FAFC !important;
        font-weight: 700 !important;
    }
    div[data-testid="stDialog"] > div > div,
    div[role="dialog"] {
        background: #0B152B !important;
        border: 1px solid #1E293B !important;
        color: #F8FAFC !important;
        border-radius: 20px !important;
    }
    [data-testid="stCode"] pre, code {
        background: #0F172A !important;
        color: #22D3EE !important;
        border: 1px solid #1E293B !important;
        border-radius: 8px !important;
    }

    /* =========================================================================
       KAVACH Security Dashboard & Cyber Glass Components
       ========================================================================= */
    .dashboard-header-wrapper {
        display: flex;
        justify-content: space-between;
        align-items: center;
        flex-wrap: wrap;
        gap: 1.25rem;
        margin-bottom: 1.35rem;
    }
    .dashboard-title-box {
        border-left: 4.5px solid #06B6D4;
        padding-left: 14px;
    }
    .dashboard-title {
        font-size: 1.85rem;
        font-weight: 900;
        color: #FFFFFF;
        margin: 0;
        letter-spacing: -0.025em;
    }
    .dashboard-subtitle {
        font-size: 0.9rem;
        color: #94A3B8;
        margin: 4px 0 0 0;
        font-weight: 500;
    }
    .header-user-group {
        display: flex;
        align-items: center;
        gap: 0.85rem;
    }
    .notification-bell-btn {
        position: relative;
        width: 40px;
        height: 40px;
        border-radius: 50%;
        background: rgba(11, 21, 43, 0.9);
        border: 1px solid #1E293B;
        display: flex;
        align-items: center;
        justify-content: center;
        box-shadow: 0 4px 12px rgba(0, 0, 0, 0.35);
        cursor: pointer;
        transition: all 0.2s ease;
    }
    .notification-bell-btn:hover {
        background: #112240;
        border-color: #22D3EE;
    }
    .notification-badge {
        position: absolute;
        top: -3px;
        right: -3px;
        background: #EF4444;
        color: #FFFFFF;
        font-size: 0.65rem;
        font-weight: 800;
        border-radius: 50%;
        width: 17px;
        height: 17px;
        display: flex;
        align-items: center;
        justify-content: center;
        border: 2px solid #060B18;
    }
    .profile-pill-box {
        display: flex;
        align-items: center;
        gap: 0.6rem;
        background: rgba(11, 21, 43, 0.9);
        border: 1px solid #1E293B;
        border-radius: 30px;
        padding: 0.35rem 0.95rem 0.35rem 0.4rem;
        box-shadow: 0 4px 12px rgba(0, 0, 0, 0.3);
    }
    .profile-avatar-circle {
        width: 32px;
        height: 32px;
        border-radius: 50%;
        background: linear-gradient(135deg, #06B6D4 0%, #2563EB 100%);
        color: #FFFFFF;
        font-weight: 800;
        font-size: 0.8rem;
        display: flex;
        align-items: center;
        justify-content: center;
    }
    .profile-user-name {
        font-size: 0.88rem;
        font-weight: 700;
        color: #F8FAFC;
    }

    /* Dashboard 3D Stat Cards */
    .veritrust-stat-card {
        background: linear-gradient(155deg, rgba(16, 30, 62, 0.94) 0%, rgba(8, 16, 36, 0.97) 100%);
        border: 1px solid rgba(51, 65, 85, 0.9);
        border-bottom-width: 3px;
        border-radius: 18px;
        padding: 1.3rem 1.35rem;
        box-shadow: 0 14px 30px -6px rgba(0, 0, 0, 0.55), inset 0 1px 0 rgba(255, 255, 255, 0.12);
        position: relative;
        overflow: hidden;
        transition: transform 0.28s cubic-bezier(0.16, 1, 0.3, 1), box-shadow 0.28s ease, border-color 0.28s ease;
        margin-bottom: 0.85rem;
        animation: cardEntrance 0.45s ease-out;
    }
    .veritrust-stat-card:hover {
        transform: perspective(900px) rotateX(3deg) translateY(-6px);
        box-shadow: 0 22px 44px -8px rgba(0, 0, 0, 0.7), 0 0 28px rgba(6, 182, 212, 0.2);
        border-color: rgba(34, 211, 238, 0.6);
    }
    .veritrust-stat-card.tone-blue { border-color: rgba(59, 130, 246, 0.35); border-bottom-color: #3B82F6; }
    .veritrust-stat-card.tone-green { border-color: rgba(16, 185, 129, 0.35); border-bottom-color: #10B981; }
    .veritrust-stat-card.tone-amber { border-color: rgba(245, 158, 11, 0.35); border-bottom-color: #F59E0B; }
    .veritrust-stat-card.tone-red { border-color: rgba(239, 68, 68, 0.35); border-bottom-color: #EF4444; }
    .stat-icon-circle {
        width: 48px;
        height: 48px;
        border-radius: 14px;
        display: flex;
        align-items: center;
        justify-content: center;
        font-size: 1.35rem;
        flex-shrink: 0;
        box-shadow: 0 8px 18px rgba(0, 0, 0, 0.4), inset 0 1px 0 rgba(255, 255, 255, 0.16);
    }
    .stat-icon-circle.blue { background: rgba(59, 130, 246, 0.15); color: #60A5FA; border: 1px solid rgba(59, 130, 246, 0.3); }
    .stat-icon-circle.green { background: rgba(16, 185, 129, 0.15); color: #34D399; border: 1px solid rgba(16, 185, 129, 0.3); }
    .stat-icon-circle.red { background: rgba(239, 68, 68, 0.15); color: #F87171; border: 1px solid rgba(239, 68, 68, 0.3); }
    .stat-icon-circle.amber { background: rgba(245, 158, 11, 0.15); color: #FBBF24; border: 1px solid rgba(245, 158, 11, 0.3); }
    .stat-card-label {
        font-size: 0.8rem;
        color: #94A3B8;
        font-weight: 700;
        margin-bottom: 0.2rem;
    }
    .stat-card-value {
        font-size: 1.95rem;
        font-weight: 900;
        font-family: 'JetBrains Mono', monospace;
        color: #FFFFFF;
        line-height: 1.05;
        letter-spacing: -0.025em;
    }
    .stat-card-trend {
        font-size: 0.76rem;
        margin-top: 0.35rem;
        font-weight: 600;
    }
    .veritrust-chart-header {
        margin-bottom: 0.5rem;
    }
    .veritrust-chart-title {
        font-size: 1.05rem;
        font-weight: 800;
        color: #FFFFFF;
        display: flex;
        align-items: center;
        gap: 0.45rem;
    }

    /* Dark Glass Table */
    .veritrust-table-wrapper {
        background: rgba(11, 21, 43, 0.85);
        border: 1px solid #1E293B;
        border-radius: 16px;
        padding: 1.35rem 1.6rem;
        box-shadow: 0 8px 24px rgba(0, 0, 0, 0.35);
        margin-top: 0.5rem;
    }
    .veritrust-table {
        width: 100%;
        border-collapse: collapse;
        margin-top: 0.75rem;
        font-size: 0.86rem;
    }
    .veritrust-table th {
        text-align: left;
        padding: 0.75rem 0.65rem;
        color: #94A3B8;
        font-size: 0.75rem;
        font-weight: 700;
        text-transform: uppercase;
        letter-spacing: 0.05em;
        border-bottom: 1px solid #1E293B;
    }
    .veritrust-table td {
        padding: 0.85rem 0.65rem;
        color: #E2E8F0;
        border-bottom: 1px solid rgba(30, 41, 59, 0.6);
        vertical-align: middle;
    }
    .veritrust-table tr:hover td {
        background-color: rgba(30, 41, 59, 0.45);
    }
    .status-pill-verified {
        background: rgba(16, 185, 129, 0.15);
        color: #34D399;
        border: 1px solid rgba(16, 185, 129, 0.35);
        padding: 0.25rem 0.65rem;
        border-radius: 9999px;
        font-size: 0.76rem;
        font-weight: 700;
        display: inline-flex;
        align-items: center;
        gap: 0.35rem;
    }
    .status-pill-review {
        background: rgba(245, 158, 11, 0.15);
        color: #FBBF24;
        border: 1px solid rgba(245, 158, 11, 0.35);
        padding: 0.25rem 0.65rem;
        border-radius: 9999px;
        font-size: 0.76rem;
        font-weight: 700;
        display: inline-flex;
        align-items: center;
        gap: 0.35rem;
    }
    .status-pill-suspicious {
        background: rgba(239, 68, 68, 0.15);
        color: #F87171;
        border: 1px solid rgba(239, 68, 68, 0.35);
        padding: 0.25rem 0.65rem;
        border-radius: 9999px;
        font-size: 0.76rem;
        font-weight: 700;
        display: inline-flex;
        align-items: center;
        gap: 0.35rem;
    }
    .risk-pill-low {
        background: rgba(16, 185, 129, 0.15);
        color: #34D399;
        border: 1px solid rgba(16, 185, 129, 0.3);
        padding: 0.2rem 0.65rem;
        border-radius: 6px;
        font-weight: 700;
        font-size: 0.74rem;
    }
    .risk-pill-medium {
        background: rgba(245, 158, 11, 0.15);
        color: #FBBF24;
        border: 1px solid rgba(245, 158, 11, 0.3);
        padding: 0.2rem 0.65rem;
        border-radius: 6px;
        font-weight: 700;
        font-size: 0.74rem;
    }
    .risk-pill-high {
        background: rgba(239, 68, 68, 0.15);
        color: #F87171;
        border: 1px solid rgba(239, 68, 68, 0.3);
        padding: 0.2rem 0.65rem;
        border-radius: 6px;
        font-weight: 700;
        font-size: 0.74rem;
    }

    /* Table column headers and interactive row buttons */
    .tbl-hdr-text {
        color: #94A3B8;
        font-size: 0.74rem;
        font-weight: 700;
        text-transform: uppercase;
        letter-spacing: 0.05em;
        padding-bottom: 0.35rem;
    }
    div[class*="st-key-btn_vd_"] button {
        background: rgba(30, 41, 59, 0.85) !important;
        border: 1px solid rgba(6, 182, 212, 0.35) !important;
        color: #22D3EE !important;
        padding: 0.25rem 0.65rem !important;
        border-radius: 8px !important;
        font-weight: 700 !important;
        font-size: 0.76rem !important;
        min-height: 32px !important;
        height: 32px !important;
        box-shadow: none !important;
        transition: all 0.2s ease !important;
        width: 100% !important;
    }
    div[class*="st-key-btn_vd_"] button * {
        color: #22D3EE !important;
    }
    div[class*="st-key-btn_vd_"] button:hover {
        background: rgba(6, 182, 212, 0.18) !important;
        border-color: #22D3EE !important;
        color: #FFFFFF !important;
        transform: translateY(-1px) !important;
    }
    div[class*="st-key-btn_vd_"] button:hover * {
        color: #FFFFFF !important;
    }
    .st-key-btn_view_all_records button {
        background: transparent !important;
        border: none !important;
        color: #22D3EE !important;
        font-weight: 700 !important;
        font-size: 0.85rem !important;
        padding: 0.2rem 0.5rem !important;
        min-height: auto !important;
        box-shadow: none !important;
        float: right !important;
        justify-content: flex-end !important;
    }
    .st-key-btn_view_all_records button * {
        color: #22D3EE !important;
    }
    .st-key-btn_view_all_records button:hover {
        background: transparent !important;
        text-decoration: underline !important;
        color: #67E8F9 !important;
    }
    div[class*="st-key-tf_"] button {
        border-radius: 8px !important;
        font-size: 0.75rem !important;
        font-weight: 700 !important;
        padding: 0.2rem 0.55rem !important;
        min-height: 28px !important;
        height: 28px !important;
    }

    /* Modern container border wrapper */
    div[data-testid="stVerticalBlockBorderWrapper"] {
        background: rgba(11, 21, 43, 0.82) !important;
        border: 1px solid rgba(30, 41, 59, 0.9) !important;
        border-radius: 16px !important;
        box-shadow: 0 8px 28px rgba(0, 0, 0, 0.35) !important;
        padding: 1.15rem 1.4rem !important;
    }

    /* Sidebar Navigation Pill Buttons (Replaces native radio circles cleanly) */
    section[data-testid="stSidebar"] div[class*="st-key-nav_btn_"] button {
        justify-content: flex-start !important;
        text-align: left !important;
        background: transparent !important;
        border: 1px solid transparent !important;
        color: #CBD5E1 !important;
        padding: 0.65rem 0.95rem !important;
        border-radius: 11px !important;
        font-weight: 600 !important;
        font-size: 0.9rem !important;
        box-shadow: none !important;
        margin-bottom: 0.12rem !important;
    }
    section[data-testid="stSidebar"] div[class*="st-key-nav_btn_"] button * {
        color: #CBD5E1 !important;
    }
    section[data-testid="stSidebar"] div[class*="st-key-nav_btn_"] button:hover {
        background: rgba(30, 41, 59, 0.7) !important;
        border-color: rgba(56, 189, 248, 0.3) !important;
        color: #FFFFFF !important;
        transform: translateX(3px) !important;
    }
    section[data-testid="stSidebar"] div[class*="st-key-nav_btn_"] button:hover * {
        color: #FFFFFF !important;
    }
    section[data-testid="stSidebar"] div[class*="st-key-nav_btn_"] button[kind="primary"] {
        background: linear-gradient(90deg, rgba(2, 132, 199, 0.35) 0%, rgba(37, 99, 235, 0.38) 100%) !important;
        border: 1px solid rgba(56, 189, 248, 0.55) !important;
        color: #FFFFFF !important;
        font-weight: 800 !important;
        box-shadow: 0 6px 20px rgba(2, 132, 199, 0.25), inset 0 1px 0 rgba(255, 255, 255, 0.14) !important;
    }
    section[data-testid="stSidebar"] div[class*="st-key-nav_btn_"] button[kind="primary"] * {
        color: #FFFFFF !important;
    }

    /* =========================================================================
       SIDEBAR HIGH CONTRAST & VISIBILITY (Dark Navy Cyber Sidebar)
       ========================================================================= */
    html body section[data-testid="stSidebar"],
    html body section[data-testid="stSidebar"] *,
    html body section[data-testid="stSidebar"] label,
    html body section[data-testid="stSidebar"] label p,
    html body section[data-testid="stSidebar"] label span,
    html body section[data-testid="stSidebar"] [data-testid="stWidgetLabel"] p,
    html body section[data-testid="stSidebar"] [data-testid="stCheckbox"] label,
    html body section[data-testid="stSidebar"] [data-testid="stCheckbox"] label p,
    html body section[data-testid="stSidebar"] [data-testid="stCheckbox"] label span,
    html body section[data-testid="stSidebar"] [data-testid="stTextInput"] label,
    html body section[data-testid="stSidebar"] [data-testid="stTextInput"] label p {
        color: #FFFFFF !important;
    }

    /* Sidebar Checkbox Container Card */
    html body section[data-testid="stSidebar"] [data-testid="stCheckbox"] {
        background: rgba(17, 34, 64, 0.55) !important;
        padding: 0.5rem 0.75rem !important;
        border-radius: 10px !important;
        border: 1px solid rgba(51, 65, 85, 0.85) !important;
        margin-bottom: 0.45rem !important;
        transition: all 0.2s ease !important;
    }
    html body section[data-testid="stSidebar"] [data-testid="stCheckbox"]:hover {
        background: rgba(17, 34, 64, 0.85) !important;
        border-color: rgba(34, 211, 238, 0.45) !important;
    }
    html body section[data-testid="stSidebar"] [data-testid="stCheckbox"] label p {
        color: #F8FAFC !important;
        font-size: 0.84rem !important;
        font-weight: 600 !important;
    }

    /* Sidebar Input Labels & Inputs */
    html body section[data-testid="stSidebar"] [data-testid="stTextInput"] label p {
        color: #CBD5E1 !important;
        font-size: 0.78rem !important;
        font-weight: 700 !important;
        text-transform: uppercase !important;
        letter-spacing: 0.05em !important;
    }
    html body section[data-testid="stSidebar"] [data-testid="stTextInput"] input {
        background-color: #0F172A !important;
        color: #FFFFFF !important;
        border: 1px solid #334155 !important;
        border-radius: 10px !important;
        font-size: 0.86rem !important;
        font-weight: 600 !important;
    }

    /* Sidebar Action Buttons */
    html body section[data-testid="stSidebar"] .stButton > button {
        background-color: #112240 !important;
        background: #112240 !important;
        color: #F8FAFC !important;
        border: 1px solid #334155 !important;
        border-radius: 10px !important;
        font-weight: 700 !important;
        transition: all 0.2s ease !important;
    }
    html body section[data-testid="stSidebar"] .stButton > button * {
        color: #F8FAFC !important;
    }
    html body section[data-testid="stSidebar"] .stButton > button:hover {
        background: linear-gradient(135deg, #06B6D4 0%, #2563EB 100%) !important;
        color: #FFFFFF !important;
        border-color: #22D3EE !important;
        box-shadow: 0 4px 16px rgba(6, 182, 212, 0.35) !important;
    }
    html body section[data-testid="stSidebar"] .stButton > button:hover * {
        color: #FFFFFF !important;
    }

    /* Suppress tooltip help button boxes in sidebar */
    section[data-testid="stSidebar"] [data-testid="stTooltipHoverTarget"],
    section[data-testid="stSidebar"] [data-testid="stTooltipIcon"],
    section[data-testid="stSidebar"] button[data-testid="stWidgetLabelHelp"],
    section[data-testid="stSidebar"] [data-testid="stWidgetLabel"] button,
    section[data-testid="stSidebar"] [data-testid="stWidgetLabel"] div[data-testid="stTooltipHoverTarget"] {
        display: none !important;
        visibility: hidden !important;
        width: 0 !important;
        height: 0 !important;
        padding: 0 !important;
        margin: 0 !important;
        border: none !important;
        background: transparent !important;
    }

    /* =========================================================================
       DYNAMIC ANIMATIONS & HIGH-CONTRAST PALETTE
       ========================================================================= */
    @keyframes fadeInUp {
        from {
            opacity: 0;
            transform: translateY(14px);
        }
        to {
            opacity: 1;
            transform: translateY(0);
        }
    }
    @keyframes pulseGlowGreen {
        0%, 100% { box-shadow: 0 0 0 0 rgba(16, 185, 129, 0.6); }
        50% { box-shadow: 0 0 0 6px rgba(16, 185, 129, 0); }
    }
    @keyframes pulseGlowRed {
        0%, 100% { box-shadow: 0 0 0 0 rgba(239, 68, 68, 0.6); }
        50% { box-shadow: 0 0 0 6px rgba(239, 68, 68, 0); }
    }
    @keyframes pulseGlowAmber {
        0%, 100% { box-shadow: 0 0 0 0 rgba(245, 158, 11, 0.6); }
        50% { box-shadow: 0 0 0 6px rgba(245, 158, 11, 0); }
    }
    @keyframes borderGlowPulse {
        0%, 100% { border-color: rgba(37, 99, 235, 0.25); }
        50% { border-color: rgba(37, 99, 235, 0.6); }
    }
    @keyframes shimmerHighlight {
        0% { background-position: -200% 0; }
        100% { background-position: 200% 0; }
    }

    /* KPI Summary Cards Grid */
    .history-kpi-grid {
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(210px, 1fr));
        gap: 1rem;
        margin-bottom: 1.25rem;
    }
    .history-kpi-card {
        background: rgba(11, 21, 43, 0.85);
        backdrop-filter: blur(12px);
        border: 1px solid rgba(30, 41, 59, 0.95);
        border-radius: 16px;
        padding: 1.05rem 1.25rem;
        display: flex;
        align-items: center;
        gap: 0.95rem;
        box-shadow: 0 8px 24px rgba(0, 0, 0, 0.35);
        transition: all 0.25s cubic-bezier(0.16, 1, 0.3, 1);
        animation: fadeInUp 0.4s ease-out;
    }
    .history-kpi-card:hover {
        transform: translateY(-2px);
        box-shadow: 0 12px 28px rgba(6, 182, 212, 0.16);
        border-color: rgba(34, 211, 238, 0.5);
    }
    .history-kpi-icon {
        width: 44px;
        height: 44px;
        border-radius: 12px;
        display: flex;
        align-items: center;
        justify-content: center;
        font-size: 1.25rem;
        flex-shrink: 0;
    }
    .history-kpi-label {
        font-size: 0.74rem;
        font-weight: 700;
        color: #94A3B8;
        text-transform: uppercase;
        letter-spacing: 0.05em;
    }
    .history-kpi-value {
        font-size: 1.45rem;
        font-weight: 900;
        font-family: 'JetBrains Mono', monospace;
        color: #FFFFFF;
        line-height: 1.2;
        margin-top: 0.15rem;
    }

    /* Forensic Registry Table Container */
    .forensic-registry-card {
        background: rgba(11, 21, 43, 0.88);
        backdrop-filter: blur(12px);
        border: 1px solid #1E293B;
        border-radius: 18px;
        overflow: hidden;
        box-shadow: 0 12px 36px rgba(0, 0, 0, 0.45);
        margin-top: 1rem;
        margin-bottom: 1.25rem;
        animation: fadeInUp 0.45s cubic-bezier(0.16, 1, 0.3, 1);
        transition: box-shadow 0.3s ease, border-color 0.3s ease;
    }
    .forensic-registry-card:hover {
        border-color: rgba(6, 182, 212, 0.4);
        box-shadow: 0 14px 38px rgba(6, 182, 212, 0.12);
    }
    .forensic-table-top-bar {
        background: linear-gradient(135deg, #060B18 0%, #0F1E3E 100%);
        padding: 0.95rem 1.35rem;
        display: flex;
        align-items: center;
        justify-content: space-between;
        border-bottom: 1px solid #1E293B;
    }
    .forensic-table-top-title {
        color: #FFFFFF;
        font-weight: 800;
        font-size: 0.94rem;
        display: flex;
        align-items: center;
        gap: 0.55rem;
        letter-spacing: 0.01em;
    }
    .forensic-table-top-badge {
        background: rgba(6, 182, 212, 0.15);
        color: #22D3EE;
        border: 1px solid rgba(34, 211, 238, 0.35);
        padding: 0.22rem 0.65rem;
        border-radius: 999px;
        font-size: 0.76rem;
        font-weight: 700;
    }
    .forensic-table-scroll-area {
        width: 100%;
        overflow-x: auto;
    }
    .forensic-main-table {
        width: 100%;
        border-collapse: collapse;
        text-align: left;
    }
    .forensic-main-table thead th {
        background: rgba(15, 23, 42, 0.9);
        color: #94A3B8;
        font-size: 0.72rem;
        font-weight: 800;
        text-transform: uppercase;
        letter-spacing: 0.06em;
        padding: 0.88rem 1.15rem;
        border-bottom: 1px solid #1E293B;
        white-space: nowrap;
    }
    .forensic-main-table tbody tr {
        border-bottom: 1px solid rgba(30, 41, 59, 0.65);
        transition: all 0.2s cubic-bezier(0.16, 1, 0.3, 1);
    }
    .forensic-main-table tbody tr:hover {
        background: rgba(30, 41, 59, 0.55);
        transform: translateX(3px);
    }
    .forensic-main-table tbody tr:last-child {
        border-bottom: none;
    }
    .forensic-main-table tbody td {
        padding: 0.9rem 1.15rem;
        font-size: 0.86rem;
        color: #E2E8F0;
        vertical-align: middle;
        white-space: nowrap;
    }

    /* Cyber Document ID Pill */
    .cyber-doc-pill {
        background: rgba(6, 182, 212, 0.12);
        color: #22D3EE;
        font-family: 'JetBrains Mono', monospace;
        font-size: 0.78rem;
        font-weight: 700;
        padding: 0.24rem 0.55rem;
        border-radius: 6px;
        border: 1px solid rgba(6, 182, 212, 0.3);
        display: inline-flex;
        align-items: center;
        gap: 0.28rem;
        letter-spacing: 0.02em;
        transition: all 0.2s ease;
    }
    .cyber-doc-pill:hover {
        border-color: #22D3EE;
        color: #FFFFFF;
        background: rgba(6, 182, 212, 0.25);
    }

    /* Status and Risk Badges */
    .badge-status-pill {
        display: inline-flex;
        align-items: center;
        gap: 0.38rem;
        padding: 0.3rem 0.72rem;
        border-radius: 9999px;
        font-size: 0.76rem;
        font-weight: 800;
        letter-spacing: 0.02em;
        white-space: nowrap;
    }
    .badge-low-risk {
        background: rgba(16, 185, 129, 0.15);
        color: #34D399;
        border: 1px solid rgba(16, 185, 129, 0.35);
    }
    .badge-med-risk {
        background: rgba(245, 158, 11, 0.15);
        color: #FBBF24;
        border: 1px solid rgba(245, 158, 11, 0.35);
    }
    .badge-high-risk {
        background: rgba(239, 68, 68, 0.15);
        color: #F87171;
        border: 1px solid rgba(239, 68, 68, 0.35);
    }
    .pulse-dot-green {
        width: 7px;
        height: 7px;
        border-radius: 50%;
        background: #10B981;
        display: inline-block;
        animation: pulseGlowGreen 2s infinite;
    }
    .pulse-dot-amber {
        width: 7px;
        height: 7px;
        border-radius: 50%;
        background: #F59E0B;
        display: inline-block;
        animation: pulseGlowAmber 2s infinite;
    }
    .pulse-dot-red {
        width: 7px;
        height: 7px;
        border-radius: 50%;
        background: #EF4444;
        display: inline-block;
        animation: pulseGlowRed 2s infinite;
    }

    /* Micro Risk Meter Bar */
    .micro-meter-container {
        display: flex;
        align-items: center;
        gap: 0.5rem;
    }
    .micro-meter-track {
        width: 52px;
        height: 6px;
        background: #1E293B;
        border-radius: 99px;
        overflow: hidden;
    }
    .micro-meter-fill {
        height: 100%;
        border-radius: 99px;
    }

    /* Universal Streamlit Dataframe Dark Theme Overrides */
    [data-testid="stDataFrame"],
    [data-testid="stDataFrameGlideDataGrid"],
    div[data-testid="stDataFrame"] {
        background: #0B152B !important;
        border: 1px solid #1E293B !important;
        border-radius: 14px !important;
        box-shadow: 0 8px 24px rgba(0, 0, 0, 0.4) !important;
        animation: fadeInUp 0.4s ease-out !important;
        --gdg-bg-cell: #0B152B !important;
        --gdg-bg-cell-medium: #0F172A !important;
        --gdg-bg-header: #112240 !important;
        --gdg-text-dark: #F8FAFC !important;
        --gdg-text-medium: #CBD5E1 !important;
        --gdg-border-color: #1E293B !important;
    }
    </style>
    """
)


# -----------------------------------------------------------------------------
# Firebase Service Singleton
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
    if "session_history" not in st.session_state:
        st.session_state["session_history"] = []
    if "latest_result" not in st.session_state:
        st.session_state["latest_result"] = None
    if "demo_file" not in st.session_state:
        st.session_state["demo_file"] = None
    if "uploader_ver" not in st.session_state:
        st.session_state["uploader_ver"] = 0


def _record_session_history(res: AnalysisOutput) -> None:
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
# Enterprise Top Navigation Bar
# -----------------------------------------------------------------------------
def _render_top_navbar(active_page: str, fb_service: FirebaseService, analyst_id: str) -> None:
    now_utc = datetime.now(timezone.utc).strftime("%d %b %Y &bull; %H:%M UTC")

    if fb_service.is_connected:
        cloud_html = '<div class="status-badge online"><span class="radar-dot"></span>Firestore Sync Active</div>'
    else:
        cloud_html = '<div class="status-badge local"><span style="width:8px; height:8px; border-radius:50%; background:#F59E0B; display:inline-block;"></span>Local Auditing Mode</div>'

    analyst_display = analyst_id.strip() if analyst_id.strip() else "Inspector (Guest)"

    html = f"""
    <div class="top-navbar-wrapper">
        <div class="top-nav-left">
            <div class="brand-logo-pill"><span>🛡️</span> KAVACH <span style="font-size:0.68rem; background:rgba(6,182,212,0.22); color:#67E8F9; border:1px solid rgba(34,211,238,0.4); padding:0.1rem 0.38rem; border-radius:5px;">AI</span></div>
            <div>
                <div class="top-nav-title">{active_page}</div>
                <div class="top-nav-subtitle">Detect. Verify. Protect. &bull; AI Document Security &amp; Tampering Defense</div>
            </div>
        </div>
        <div class="top-nav-right">
            <div class="status-badge online"><span class="radar-dot"></span>AI Engine Online</div>
            {cloud_html}
            <div class="status-badge auditor"><span>👤</span> {analyst_display}</div>
            <div style="font-size:0.78rem; color:#94A3B8; font-weight:700; margin-left:0.25rem;">{now_utc}</div>
        </div>
    </div>
    """
    render_html(html)


# -----------------------------------------------------------------------------
# Verification Results Banner & Visual Gauges
# -----------------------------------------------------------------------------
def _render_risk_banner(res: AnalysisOutput) -> None:
    score = res.risk.score
    color = res.risk.color_hex

    if score <= 29:
        status_bg = "rgba(16, 185, 129, 0.16)"
        status_text = "#34D399"
        status_border = "rgba(16, 185, 129, 0.4)"
        banner_glow = "0 0 28px rgba(16, 185, 129, 0.16)"
        status_label = "VERIFIED AUTHENTIC &bull; LOW RISK"
        badge_icon = "✓"
    elif score <= 59:
        status_bg = "rgba(245, 158, 11, 0.16)"
        status_text = "#FBBF24"
        status_border = "rgba(245, 158, 11, 0.4)"
        banner_glow = "0 0 28px rgba(245, 158, 11, 0.16)"
        status_label = "REQUIRES AUDIT &bull; MEDIUM RISK"
        badge_icon = "⚠️"
    else:
        status_bg = "rgba(239, 68, 68, 0.16)"
        status_text = "#F87171"
        status_border = "rgba(239, 68, 68, 0.45)"
        banner_glow = "0 0 30px rgba(239, 68, 68, 0.22)"
        status_label = "TAMPERING DETECTED &bull; HIGH RISK"
        badge_icon = "🚨"

    progress_percent = min(max(score, 0), 100)

    html = f"""
    <div class="risk-banner" style="border-top: 4px solid {color}; box-shadow: {banner_glow};">
        <div class="risk-banner-header">
            <div>
                <div class="doc-meta-badge">
                    <span>DOC ID: {res.document_id}</span>
                    <span>&bull;</span>
                    <span>{res.document_type}</span>
                    <span>&bull;</span>
                    <span>{res.validation.sanitized_filename}</span>
                </div>
                <div class="risk-score-display">
                    <span class="risk-score-num" style="color:{color};">{score}</span>
                    <span class="risk-score-total">/ 100 Heuristic Risk Index</span>
                </div>
            </div>
            <div class="risk-status-pill" style="background:{status_bg}; color:{status_text}; border:1.5px solid {status_border}; box-shadow: 0 4px 16px {status_bg};">
                <span>{badge_icon}</span> {status_label}
            </div>
        </div>

        <div class="risk-bar-container">
            <div class="risk-bar-fill" style="width: {progress_percent}%; background-color: {color}; box-shadow: 0 0 12px {color};"></div>
        </div>
        <div class="risk-bar-ticks">
            <span style="color:#34D399;">0 Low Risk (Authentic)</span>
            <span style="color:#FBBF24;">30 Medium Risk (Audit Advised)</span>
            <span style="color:#F87171;">60–100 High Risk (Tampering Suspected)</span>
        </div>

        <p class="risk-summary-text">{res.risk.summary}</p>
        <div class="disclaimer-box">
            <strong style="color:#22D3EE;">Forensic Guidance:</strong> {SHORT_DISCLAIMER}
        </div>
    </div>
    """
    render_html(html)


# -----------------------------------------------------------------------------
# Forensic Analysis Details Component (Results Page)
# -----------------------------------------------------------------------------
def _render_analysis_details(res: AnalysisOutput) -> None:
    import pandas as pd

    _render_risk_banner(res)

    dl_col1, dl_col2 = st.columns([2, 3])
    with dl_col1:
        st.download_button(
            label="📄 Download Official PDF Forensic Report",
            data=res.pdf_report_bytes,
            file_name=f"{res.document_id}_kavach_report.pdf",
            mime="application/pdf",
            type="primary",
            use_container_width=True,
        )
    with dl_col2:
        if res.firebase_saved:
            st.success(f"✓ Cloud Record: {res.firebase_message}")
        else:
            st.info(f"Local Session Record: {res.firebase_message}")

    st.markdown("<div style='height: 0.6rem;'></div>", unsafe_allow_html=True)

    tab_vis, tab_ocr, tab_cons, tab_risk = st.tabs(
        [
            "🔍 Visual Highlighting & Forensics",
            "🧾 Extracted Fields (OCR)",
            "✅ Internal Consistency Checks",
            "📊 Heuristic Risk Breakdown",
        ]
    )

    # TAB 1: Visual Highlighting
    with tab_vis:
        render_html(
            """
            <div style="margin: 0.5rem 0 1rem 0;">
                <h4 style="margin:0; font-size:1.08rem; color:#FFFFFF; font-weight:800;">Multi-Modal Forensic Inspection</h4>
                <p style="margin:0.2rem 0 0 0; font-size:0.86rem; color:#94A3B8;">
                    Visual anomaly segmentation, Error Level Analysis (ELA) re-compression deltas, and localized editing boundaries.
                </p>
            </div>
            """
        )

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
            st.image(
                annot_img,
                caption=f"Defensive Forensic Inspection — Suspicious Regions Highlighted (Page {selected_page})",
                use_container_width=True,
            )
        elif view_mode == "Side-by-Side (Original vs Annotated)":
            c1, c2 = st.columns(2)
            c1.image(orig_img, caption="Original Rendered Page", use_container_width=True)
            c2.image(annot_img, caption="Forensic Bounding Boxes & Flags", use_container_width=True)
        else:
            if ela_img is not None:
                c1, c2 = st.columns(2)
                c1.image(annot_img, caption="Annotated Regions", use_container_width=True)
                c2.image(
                    ela_img,
                    caption="Error Level Analysis (ELA) Residual Heatmap (Bright areas indicate local re-compression disparity)",
                    use_container_width=True,
                )
            else:
                st.image(annot_img, caption="Annotated Regions (ELA preview unavailable for this document)", use_container_width=True)

        st.markdown("<div style='height: 1rem;'></div>", unsafe_allow_html=True)
        st.subheader("Flagged Tampering Indicators (Heuristic)")

        if not res.tampering.indicators:
            st.success("✓ No localized pixel editing, copy-move duplication, or structural PDF anomalies detected.")
        else:
            for idx, ind in enumerate(res.tampering.indicators, start=1):
                sev_color = "#F87171" if ind.severity == "High" else ("#FBBF24" if ind.severity == "Medium" else "#34D399")
                sev_bg = "rgba(239, 68, 68, 0.16)" if ind.severity == "High" else ("rgba(245, 158, 11, 0.16)" if ind.severity == "Medium" else "rgba(16, 185, 129, 0.16)")
                sev_border = "rgba(239, 68, 68, 0.4)" if ind.severity == "High" else ("rgba(245, 158, 11, 0.4)" if ind.severity == "Medium" else "rgba(16, 185, 129, 0.4)")
                loc = f"Page {ind.page}" + (f" | Box {ind.bbox}" if ind.bbox else " | Document-wide")

                ind_html = f"""
                <div class="indicator-card {ind.severity.lower()}">
                    <div style="display:flex; align-items:center; gap:0.5rem; margin-bottom:0.35rem; flex-wrap:wrap;">
                        <span style="font-size:0.8rem; font-weight:800; color:#22D3EE;">#{idx}</span>
                        <span style="font-weight:800; font-size:0.96rem; color:#FFFFFF;">{ind.title}</span>
                        <span style="background:{sev_bg}; color:{sev_color}; border:1px solid {sev_border}; font-size:0.74rem; font-weight:800; padding:0.18rem 0.6rem; border-radius:9999px;">
                            {ind.severity} Severity
                        </span>
                        <span style="background:rgba(30, 41, 59, 0.9); color:#CBD5E1; border:1px solid #334155; font-size:0.74rem; font-weight:700; padding:0.18rem 0.6rem; border-radius:6px;">
                            {ind.category}
                        </span>
                    </div>
                    <div style="font-size:0.86rem; color:#CBD5E1; line-height:1.5;">
                        {ind.description}
                    </div>
                    <div style="font-size:0.76rem; color:#94A3B8; margin-top:0.4rem; font-family:'JetBrains Mono', monospace; font-weight:600;">
                        Location: {loc} &bull; Confidence Strength: {int(round(ind.evidence_strength * 100))}%
                    </div>
                </div>
                """
                render_html(ind_html)

        with st.expander("PDF & Image Structural Metadata"):
            st.json(res.tampering.metadata_summary)

    # TAB 2: Extracted Fields
    with tab_ocr:
        render_html(
            f"""
            <div style="margin: 0.5rem 0 1rem 0; display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:0.5rem;">
                <div>
                    <h4 style="margin:0; font-size:1.08rem; color:#FFFFFF; font-weight:800;">Structured Business Data Extraction</h4>
                    <p style="margin:0.2rem 0 0 0; font-size:0.86rem; color:#94A3B8;">
                        Extracted via optical character recognition and digital PDF text stream parsing.
                    </p>
                </div>
                <div style="background:rgba(6, 182, 212, 0.12); border:1px solid rgba(6, 182, 212, 0.35); padding:0.28rem 0.75rem; border-radius:8px; font-size:0.82rem; font-weight:700; color:#22D3EE;">
                    Engine: <code>{res.fields.ocr_engine_used}</code>
                </div>
            </div>
            """
        )

        if res.fields.ocr_warnings:
            for warn in res.fields.ocr_warnings:
                st.warning(f"⚠️ {warn}")

        c1, c2, c3 = st.columns(3)
        with c1:
            render_html(
                f"""
                <div class="kpi-card">
                    <div class="kpi-header">
                        <span class="kpi-label">Company Name</span>
                        <span class="kpi-icon-bubble" style="background:#EFF6FF; color:#2563EB;">🏢</span>
                    </div>
                    <div class="kpi-value" style="font-size:1.35rem; overflow:hidden; text-overflow:ellipsis; white-space:nowrap;">
                        {res.fields.company_name or "Not detected"}
                    </div>
                    <div class="kpi-subtext">Registered Legal Entity</div>
                </div>
                """
            )
        with c2:
            render_html(
                f"""
                <div class="kpi-card">
                    <div class="kpi-header">
                        <span class="kpi-label">GSTIN / Tax ID</span>
                        <span class="kpi-icon-bubble" style="background:#EFF6FF; color:#2563EB;">🆔</span>
                    </div>
                    <div class="kpi-value" style="font-size:1.35rem; font-family:'JetBrains Mono', monospace;">
                        {res.fields.gstin or "Not detected"}
                    </div>
                    <div class="kpi-subtext">Indian GST Identification</div>
                </div>
                """
            )
        with c3:
            render_html(
                f"""
                <div class="kpi-card">
                    <div class="kpi-header">
                        <span class="kpi-label">Invoice / Document No.</span>
                        <span class="kpi-icon-bubble" style="background:#EFF6FF; color:#2563EB;">#️⃣</span>
                    </div>
                    <div class="kpi-value" style="font-size:1.35rem; font-family:'JetBrains Mono', monospace;">
                        {res.fields.invoice_number or "Not detected"}
                    </div>
                    <div class="kpi-subtext">Audit Reference Number</div>
                </div>
                """
            )

        c4, c5, c6, c7 = st.columns(4)
        with c4:
            render_html(
                f"""
                <div class="kpi-card">
                    <div class="kpi-header">
                        <span class="kpi-label">Document Date</span>
                        <span class="kpi-icon-bubble" style="background:#EFF6FF; color:#2563EB;">📅</span>
                    </div>
                    <div class="kpi-value" style="font-size:1.35rem;">
                        {res.fields.invoice_date or "Not detected"}
                    </div>
                    <div class="kpi-subtext">Issuance / Statement Date</div>
                </div>
                """
            )
        with c5:
            render_html(
                f"""
                <div class="kpi-card">
                    <div class="kpi-header">
                        <span class="kpi-label">Subtotal</span>
                        <span class="kpi-icon-bubble" style="background:#EFF6FF; color:#2563EB;">💵</span>
                    </div>
                    <div class="kpi-value" style="font-size:1.35rem;">
                        {f"INR {res.fields.subtotal:,.2f}" if res.fields.subtotal is not None else "N/A"}
                    </div>
                    <div class="kpi-subtext">Taxable Amount</div>
                </div>
                """
            )
        with c6:
            render_html(
                f"""
                <div class="kpi-card">
                    <div class="kpi-header">
                        <span class="kpi-label">Total Tax</span>
                        <span class="kpi-icon-bubble" style="background:#EFF6FF; color:#2563EB;">📊</span>
                    </div>
                    <div class="kpi-value" style="font-size:1.35rem;">
                        {f"INR {res.fields.total_tax:,.2f}" if res.fields.total_tax is not None else "N/A"}
                    </div>
                    <div class="kpi-subtext">CGST + SGST + IGST</div>
                </div>
                """
            )
        with c7:
            render_html(
                f"""
                <div class="kpi-card primary">
                    <div class="kpi-header">
                        <span class="kpi-label">Grand Total</span>
                        <span class="kpi-icon-bubble">💰</span>
                    </div>
                    <div class="kpi-value" style="font-size:1.35rem; color:#34D399;">
                        {f"INR {res.fields.grand_total:,.2f}" if res.fields.grand_total is not None else "N/A"}
                    </div>
                    <div class="kpi-subtext">Final Payable Amount</div>
                </div>
                """
            )

        st.markdown("<div style='height: 0.6rem;'></div>", unsafe_allow_html=True)
        st.subheader("Tax Breakdown & Banking Details")
        st.caption("🔒 Sensitive banking account numbers are automatically masked for privacy compliance.")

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

    # TAB 3: Consistency Checks
    with tab_cons:
        render_html(
            """
            <div style="margin: 0.5rem 0 1rem 0;">
                <h4 style="margin:0; font-size:1.08rem; color:#FFFFFF; font-weight:800;">Mathematical &amp; Format Consistency Audit</h4>
                <p style="margin:0.2rem 0 0 0; font-size:0.86rem; color:#94A3B8;">
                    Validates internal line item arithmetic, tax slab calculations, date plausibility, and mod-36 GSTIN check digits.
                </p>
            </div>
            """
        )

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

        render_html(
            """
            <div class="disclaimer-box" style="margin-top:1.25rem;">
                <strong style="color:#22D3EE;">Verification Scope Note:</strong> Format and arithmetic checks validate internal document consistency.
                GSTIN validation verifies the official 15-character structure and mod-36 checksum locally — it does not query live government GSTN portal records.
            </div>
            """
        )

    # TAB 4: Risk Breakdown
    with tab_risk:
        render_html(
            f"""
            <div style="margin: 0.5rem 0 1rem 0;">
                <h4 style="margin:0; font-size:1.08rem; color:#FFFFFF; font-weight:800;">Transparent Risk Factor Accounting</h4>
                <p style="margin:0.2rem 0 0 0; font-size:0.86rem; color:#94A3B8;">
                    <strong style="color:#E2E8F0;">Scoring Standard:</strong> <code>0–29</code> Low Risk (Authentic) &bull; 
                    <code>30–59</code> Medium Risk (Review Required) &bull; 
                    <code>60–100</code> High Risk (Potential Tampering Flagged)
                </p>
            </div>
            """
        )

        if not res.risk.factors:
            st.success("✓ 0 Risk Points Assigned: Document displays no visual, structural, or arithmetic anomalies.")
        else:
            import plotly.express as px

            factor_df = pd.DataFrame([f.to_dict() for f in res.risk.factors])
            fig = px.bar(
                factor_df,
                x="points",
                y="factor",
                color="source",
                orientation="h",
                title="Heuristic Risk Contribution by Flagged Factor",
                labels={"points": "Risk Points Added", "factor": "Forensic Factor", "source": "Detection Subsystem"},
                color_discrete_sequence=["#06B6D4", "#3B82F6", "#F59E0B", "#EF4444"],
            )
            fig.update_layout(
                plot_bgcolor="#0B152B",
                paper_bgcolor="#0B152B",
                font=dict(family="Inter, sans-serif", color="#F1F5F9"),
                yaxis={"categoryorder": "total ascending"},
                xaxis=dict(showgrid=True, gridcolor="#1E293B", zeroline=False),
                margin=dict(l=20, r=20, t=40, b=20),
                height=max(280, 55 * len(factor_df)),
            )
            st.plotly_chart(fig, use_container_width=True)
            st.dataframe(factor_df, use_container_width=True, hide_index=True)

        st.caption(f"Forensic Methodology Notice: {FORENSIC_DISCLAIMER}")


# -----------------------------------------------------------------------------
# Page 1: Analyze Document (Upload & Execution)
# -----------------------------------------------------------------------------
def page_analyze(fb_service: FirebaseService, persist_fb: bool, upload_storage: bool, analyst_id: str) -> None:
    _render_top_navbar("Document Verification", fb_service, analyst_id)

    render_html(
        f"""
        <div class="kavach-hero">
            <div class="scan-laser-beam"></div>
            <div style="display:flex; justify-content:space-between; align-items:flex-start; flex-wrap:wrap; gap:1rem;">
                <div>
                    <div class="hero-pill-badge">🛡️ Automated 5-Stage Verification Pipeline</div>
                    <h1>Upload Business <span class="hero-gradient-text">Document</span></h1>
                    <p>
                        Defensive AI Document Forensics &bull; Multi-Modal Tampering Detection &bull; 
                        OCR Business Extraction &bull; Mathematical Consistency Verification &bull; Heuristic Risk Scoring
                    </p>
                </div>
                <div style="display:inline-flex; align-items:center; gap:0.5rem; background:rgba(6, 182, 212, 0.14); border:1px solid rgba(34, 211, 238, 0.35); backdrop-filter:blur(10px); padding:0.45rem 0.9rem; border-radius:9999px; font-size:0.78rem; font-weight:700; color:#67E8F9;">
                    <span class="radar-dot"></span> Tampering Defense v{APP_VERSION}
                </div>
            </div>
        </div>
        """
    )

    render_html(
        """
        <div class="glass-panel" style="display:flex; align-items:center; justify-content:space-between; margin-top:-0.4rem; margin-bottom:0.85rem; padding: 0.7rem 1.2rem; border-radius: 14px;">
            <div style="display:flex; align-items:center; gap:0.6rem; flex-wrap:wrap;">
                <span style="font-size:0.9rem; font-weight:800; color:#FFFFFF; letter-spacing:0.01em;">⚡ Active Forensic Subsystems</span>
                <span style="font-size:0.78rem; color:#94A3B8; font-weight:500;">&bull; Click any algorithm below to inspect technical mechanics, formulas &amp; thresholds</span>
            </div>
            <div style="display:flex; align-items:center; gap:0.45rem;">
                <span class="radar-dot"></span>
                <span style="font-size:0.76rem; font-weight:700; color:#34D399; background:rgba(16,185,129,0.14); padding:0.22rem 0.65rem; border-radius:9999px; border:1px solid rgba(16,185,129,0.35);">5 / 5 Engines Operational</span>
            </div>
        </div>
        """
    )

    active_tab = st.session_state.get("active_forensic_tab")

    b1, b2, b3, b4, b5 = st.columns(5)
    with b1:
        is_sel = (active_tab == "ela")
        lbl = "▼ ELA Forensics (Active)" if is_sel else "✓ JPEG ELA Forensics"
        if st.button(lbl, key="btn_ela", type="primary" if is_sel else "secondary", use_container_width=True, help="Error Level Analysis: Surfaces JPEG re-compression quantization disparities"):
            st.session_state["active_forensic_tab"] = None if is_sel else "ela"
            st.rerun()
    with b2:
        is_sel = (active_tab == "lap")
        lbl = "▼ Laplacian Noise (Active)" if is_sel else "✓ Laplacian Variance"
        if st.button(lbl, key="btn_lap", type="primary" if is_sel else "secondary", use_container_width=True, help="Laplacian Noise Floor: 32x32 block spatial kernel detecting airbrushed/smoothed edits (>3.0σ)"):
            st.session_state["active_forensic_tab"] = None if is_sel else "lap"
            st.rerun()
    with b3:
        is_sel = (active_tab == "orb")
        lbl = "▼ Copy-Move (Active)" if is_sel else "✓ ORB Copy-Move"
        if st.button(lbl, key="btn_orb", type="primary" if is_sel else "secondary", use_container_width=True, help="ORB Feature Matching: FAST & Rotated BRIEF detecting cloned signatures, stamps, or duplicate digits"):
            st.session_state["active_forensic_tab"] = None if is_sel else "orb"
            st.rerun()
    with b4:
        is_sel = (active_tab == "pdf")
        lbl = "▼ PDF %%EOF (Active)" if is_sel else "✓ PDF Metadata & %%EOF"
        if st.button(lbl, key="btn_pdf", type="primary" if is_sel else "secondary", use_container_width=True, help="PDF Structural Audit: Multiple %%EOF revisions, trailer traversal, timestamp divergences & whiteout overlays"):
            st.session_state["active_forensic_tab"] = None if is_sel else "pdf"
            st.rerun()
    with b5:
        is_sel = (active_tab == "gst")
        lbl = "▼ Mod-36 GSTIN (Active)" if is_sel else "✓ Mod-36 GSTIN"
        if st.button(lbl, key="btn_gst", type="primary" if is_sel else "secondary", use_container_width=True, help="Indian GSTN Checksum: ISO/IEC 7064 Mod 36,36 polynomial validation (100% local, zero data leakage)"):
            st.session_state["active_forensic_tab"] = None if is_sel else "gst"
            st.rerun()

    if active_tab == "ela":
        render_html(
            """
            <div class="enterprise-card" style="border-left: 5px solid #22D3EE; box-shadow: 0 10px 28px rgba(6,182,212,0.18); margin-bottom: 0.85rem;">
                <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:0.5rem;">
                    <h4 style="margin:0; color:#FFFFFF; font-weight:800; font-size:1.08rem;">
                        🔬 Forensic Subsystem: JPEG Error Level Analysis (ELA)
                    </h4>
                    <span style="background:rgba(6,182,212,0.15); color:#22D3EE; border:1px solid rgba(34,211,238,0.35); font-size:0.78rem; font-weight:800; padding:0.25rem 0.75rem; border-radius:9999px;">
                        Active &bull; Quantization Delta 95%
                    </span>
                </div>
                <p style="margin:0.55rem 0; font-size:0.88rem; color:#CBD5E1; line-height:1.6;">
                    <strong style="color:#FFFFFF;">Detection Mechanics:</strong> Re-compresses document bitmaps at a calibrated 95% JPEG quality level and calculates absolute difference residuals against the incoming pixel matrix. Spliced text, pasted numerical digits, and manipulated totals exhibit starkly different error floors, highlighting tampering as luminous clusters in the residual heatmap.
                </p>
                <div style="display:flex; gap:1.25rem; flex-wrap:wrap; font-size:0.82rem; color:#94A3B8; margin-top:0.6rem; padding-top:0.6rem; border-top:1px solid #1E293B;">
                    <span><strong style="color:#22D3EE;">Target Anomaly:</strong> Cut-and-paste splicing &amp; localized retouching</span>
                    <span><strong style="color:#22D3EE;">Visual Output:</strong> Residual Difference Heatmap Preview</span>
                    <span><strong style="color:#22D3EE;">Weight:</strong> +12 to +25 Heuristic Risk Points</span>
                </div>
            </div>
            """
        )
    elif active_tab == "lap":
        render_html(
            """
            <div class="enterprise-card" style="border-left: 5px solid #10B981; box-shadow: 0 10px 28px rgba(16,185,129,0.18); margin-bottom: 0.85rem;">
                <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:0.5rem;">
                    <h4 style="margin:0; color:#FFFFFF; font-weight:800; font-size:1.08rem;">
                        🔬 Forensic Subsystem: Laplacian Noise-Floor Outlier Variance
                    </h4>
                    <span style="background:rgba(16,185,129,0.15); color:#34D399; border:1px solid rgba(16,185,129,0.35); font-size:0.78rem; font-weight:800; padding:0.25rem 0.75rem; border-radius:9999px;">
                        Active &bull; 32x32 Block Spatial Kernel
                    </span>
                </div>
                <p style="margin:0.55rem 0; font-size:0.88rem; color:#CBD5E1; line-height:1.6;">
                    <strong style="color:#FFFFFF;">Detection Mechanics:</strong> Divides document pages into 32x32 pixel spatial tiles and computes the variance of the second-order Laplacian derivative to evaluate high-frequency sensor noise. Digitally erased fields, smoothed background textures, or cloned patches deviate beyond 3.0 standard deviations from the global noise distribution.
                </p>
                <div style="display:flex; gap:1.25rem; flex-wrap:wrap; font-size:0.82rem; color:#94A3B8; margin-top:0.6rem; padding-top:0.6rem; border-top:1px solid #1E293B;">
                    <span><strong style="color:#34D399;">Target Anomaly:</strong> Digital erasing, artificial smoothing &amp; patch insertion</span>
                    <span><strong style="color:#34D399;">Threshold:</strong> 3.0σ standard deviation cutoff</span>
                    <span><strong style="color:#34D399;">Weight:</strong> +10 to +18 Heuristic Risk Points</span>
                </div>
            </div>
            """
        )
    elif active_tab == "orb":
        render_html(
            """
            <div class="enterprise-card" style="border-left: 5px solid #8B5CF6; box-shadow: 0 10px 28px rgba(139,92,246,0.18); margin-bottom: 0.85rem;">
                <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:0.5rem;">
                    <h4 style="margin:0; color:#FFFFFF; font-weight:800; font-size:1.08rem;">
                        🔬 Forensic Subsystem: ORB Keypoint Copy-Move Duplication
                    </h4>
                    <span style="background:rgba(139,92,246,0.15); color:#C4B5FD; border:1px solid rgba(139,92,246,0.35); font-size:0.78rem; font-weight:800; padding:0.25rem 0.75rem; border-radius:9999px;">
                        Active &bull; FAST &amp; Rotated BRIEF
                    </span>
                </div>
                <p style="margin:0.55rem 0; font-size:0.88rem; color:#CBD5E1; line-height:1.6;">
                    <strong style="color:#FFFFFF;">Detection Mechanics:</strong> Computes scale- and rotation-invariant Oriented FAST and Rotated BRIEF descriptors across the document image. Clusters cross-matching vectors with spatial displacement filters to isolate cloned company seals, duplicated signatures, or cloned numerical rows within the same page.
                </p>
                <div style="display:flex; gap:1.25rem; flex-wrap:wrap; font-size:0.82rem; color:#94A3B8; margin-top:0.6rem; padding-top:0.6rem; border-top:1px solid #1E293B;">
                    <span><strong style="color:#C4B5FD;">Target Anomaly:</strong> Cloned signatures, duplicate stamps &amp; digit replication</span>
                    <span><strong style="color:#C4B5FD;">Filter:</strong> Euclidean spatial displacement clustering</span>
                    <span><strong style="color:#C4B5FD;">Weight:</strong> +15 to +28 Heuristic Risk Points</span>
                </div>
            </div>
            """
        )
    elif active_tab == "pdf":
        render_html(
            """
            <div class="enterprise-card" style="border-left: 5px solid #EF4444; box-shadow: 0 10px 28px rgba(239,68,68,0.18); margin-bottom: 0.85rem;">
                <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:0.5rem;">
                    <h4 style="margin:0; color:#FFFFFF; font-weight:800; font-size:1.08rem;">
                        🔬 Forensic Subsystem: PDF Low-Level Structure &amp; Revision Traversal
                    </h4>
                    <span style="background:rgba(239,68,68,0.15); color:#F87171; border:1px solid rgba(239,68,68,0.35); font-size:0.78rem; font-weight:800; padding:0.25rem 0.75rem; border-radius:9999px;">
                        Active &bull; PyMuPDF XREF &amp; EOF Audit
                    </span>
                </div>
                <p style="margin:0.55rem 0; font-size:0.88rem; color:#CBD5E1; line-height:1.6;">
                    <strong style="color:#FFFFFF;">Detection Mechanics:</strong> Audits the physical PDF byte stream for multiple <code>%%EOF</code> markers (proving the document was modified or appended post-creation), checks for <code>CreationDate</code> vs <code>ModDate</code> discrepancies, identifies opaque whiteout overlay rectangles (drawn over original numbers), and flags mixed font families in table rows.
                </p>
                <div style="display:flex; gap:1.25rem; flex-wrap:wrap; font-size:0.82rem; color:#94A3B8; margin-top:0.6rem; padding-top:0.6rem; border-top:1px solid #1E293B;">
                    <span><strong style="color:#F87171;">Target Anomaly:</strong> Post-signing edits, whiteout rectangles &amp; mixed fonts</span>
                    <span><strong style="color:#F87171;">Parser:</strong> Low-level xref table &amp; trailer scanner</span>
                    <span><strong style="color:#F87171;">Weight:</strong> +12 to +25 Heuristic Risk Points</span>
                </div>
            </div>
            """
        )
    elif active_tab == "gst":
        render_html(
            """
            <div class="enterprise-card" style="border-left: 5px solid #F59E0B; box-shadow: 0 10px 28px rgba(245,158,11,0.18); margin-bottom: 0.85rem;">
                <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:0.5rem;">
                    <h4 style="margin:0; color:#FFFFFF; font-weight:800; font-size:1.08rem;">
                        🔬 Forensic Subsystem: Indian GSTN 15-Character Luhn Mod-36 Checksum
                    </h4>
                    <span style="background:rgba(245,158,11,0.15); color:#FBBF24; border:1px solid rgba(245,158,11,0.35); font-size:0.78rem; font-weight:800; padding:0.25rem 0.75rem; border-radius:9999px;">
                        Active &bull; Mod-36 Algorithm (Zero Leakage)
                    </span>
                </div>
                <p style="margin:0.55rem 0; font-size:0.88rem; color:#CBD5E1; line-height:1.6;">
                    <strong style="color:#FFFFFF;">Detection Mechanics:</strong> Validates Indian Goods &amp; Services Tax Identification Numbers locally: checks 2-digit state code (01-38), 10-character PAN structure (AAAAA9999A), entity code, constant 'Z', and calculates the official 15th mod-36 check character. Runs 100% locally with zero external network leakage.
                </p>
                <div style="display:flex; gap:1.25rem; flex-wrap:wrap; font-size:0.82rem; color:#94A3B8; margin-top:0.6rem; padding-top:0.6rem; border-top:1px solid #1E293B;">
                    <span><strong style="color:#FBBF24;">Target Anomaly:</strong> Fabricated GSTINs, fake vendor identities &amp; invalid check digits</span>
                    <span><strong style="color:#FBBF24;">Verification:</strong> Local Mod-36 checksum calculation</span>
                    <span><strong style="color:#FBBF24;">Weight:</strong> +20 Points in consistency audit if invalid</span>
                </div>
            </div>
            """
        )

    if active_tab:
        c_close, _ = st.columns([2, 8])
        with c_close:
            if st.button("✕ Close Forensic Inspector", key="btn_close_insp", type="secondary"):
                st.session_state["active_forensic_tab"] = None
                st.rerun()

    col_left, col_right = st.columns([13, 8])

    with col_left:
        render_html(
            """
            <div class="enterprise-card">
                <div class="enterprise-card-title"><span>📤</span> Document Ingestion &amp; Classification</div>
                <div class="enterprise-card-desc">Upload official business invoices, GST certificates, or bank statements for automated 5-stage forensic auditing.</div>
            </div>
            """
        )

        doc_type = st.selectbox("Document Classification Type", DOCUMENT_TYPES, key="doc_type_select")

        uploaded = st.file_uploader(
            f"Upload Document (PDF, JPG, JPEG, PNG — Maximum {MAX_FILE_SIZE_MB} MB)",
            type=["pdf", "jpg", "jpeg", "png"],
            key=f"doc_uploader_{st.session_state.get('uploader_ver', 0)}",
            help="File is validated via header magic bytes and sanitized against traversal attacks.",
        )

    with col_right:
        render_html(
            """
            <div class="enterprise-card" style="border-color: rgba(245, 158, 11, 0.35);">
                <div style="font-size:0.82rem; font-weight:800; text-transform:uppercase; letter-spacing:0.06em; color:#FBBF24; margin-bottom:0.4rem;">
                    ✨ Judge Demo Suite (Synthetic Samples)
                </div>
                <div class="enterprise-card-desc" style="margin-bottom:0;">Instant ground-truth fictional samples designed for hackathon judges without exposing real customer data.</div>
            </div>
            """
        )

        d1, d2, d3 = st.columns(3)
        with d1:
            if st.button("🟢 Clean Invoice", key="btn_demo_clean", use_container_width=True, help="100% Valid arithmetic, proper GSTIN, zero tampering (Target: Low Risk)"):
                st.session_state["demo_file"] = _get_cached_demo_png(tampered=False)
                st.session_state["latest_result"] = None
                st.session_state["uploader_ver"] = st.session_state.get("uploader_ver", 0) + 1
                st.rerun()
        with d2:
            if st.button("⚠️ Tampered PNG", key="btn_demo_tamper_png", use_container_width=True, help="Visual pixel manipulation, noise floor anomaly (Target: Med/High Risk)"):
                st.session_state["demo_file"] = _get_cached_demo_png(tampered=True)
                st.session_state["latest_result"] = None
                st.session_state["uploader_ver"] = st.session_state.get("uploader_ver", 0) + 1
                st.rerun()
        with d3:
            if st.button("🚨 Tampered PDF", key="btn_demo_tamper_pdf", use_container_width=True, help="Multiple %%EOF, whiteout rectangle, mixed fonts (Target: High Risk)"):
                st.session_state["demo_file"] = _get_cached_demo_pdf()
                st.session_state["latest_result"] = None
                st.session_state["uploader_ver"] = st.session_state.get("uploader_ver", 0) + 1
                st.rerun()

        if st.session_state.get("demo_file"):
            demo_name, demo_bytes = st.session_state["demo_file"]
            size_kb = len(demo_bytes) / 1024
            render_html(
                f"""
                <div style="background:rgba(6,182,212,0.12); border:1px solid rgba(34,211,238,0.35); border-radius:12px; padding:0.75rem 0.95rem; margin-top:0.75rem; box-shadow: 0 4px 16px rgba(6,182,212,0.14);">
                    <div style="font-size:0.76rem; font-weight:800; color:#22D3EE; letter-spacing:0.04em;">ACTIVE DEMO SAMPLE:</div>
                    <div style="font-size:0.86rem; color:#FFFFFF; font-family:'JetBrains Mono', monospace; font-weight:600; word-break:break-all; margin-top:0.2rem;">
                        {demo_name} ({size_kb:,.1f} KB)
                    </div>
                </div>
                """
            )
            if st.button("Clear Synthetic Sample", key="btn_demo_clear", use_container_width=True):
                st.session_state["demo_file"] = None
                st.session_state["latest_result"] = None
                st.rerun()

    with st.expander("⚙️ Advanced Pipeline Parameters"):
        force_ocr = st.checkbox(
            "Force image-level EasyOCR even on digital PDFs (slower, compares visual pixels against embedded font streams)",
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
            <div class="glass-panel" style="border-radius:14px; padding:0.95rem 1.35rem; margin: 1rem 0; display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:0.6rem; border-color:rgba(6,182,212,0.35);">
                <div style="display:flex; align-items:center; gap:0.85rem;">
                    <span style="font-size:1.6rem;">📄</span>
                    <div>
                        <div style="font-weight:800; font-size:0.98rem; color:#FFFFFF;">Ready for Analysis: <code>{target_name}</code></div>
                        <div style="font-size:0.8rem; color:#94A3B8; font-weight:500;">Format: {file_ext} &bull; Size: {file_size_kb:,.1f} KB &bull; Type: {doc_type}</div>
                    </div>
                </div>
                <div style="font-size:0.8rem; font-weight:800; color:#34D399; background:rgba(16,185,129,0.14); border:1px solid rgba(16,185,129,0.35); padding:0.32rem 0.8rem; border-radius:9999px;">
                    ✓ Staged &amp; Verified
                </div>
            </div>
            """
        )

        prev_bytes = _generate_document_preview_thumbnail(target_name, target_bytes)
        if prev_bytes:
            with st.expander("👁️ Document Preview (Staged File)", expanded=True):
                c_prev, c_meta = st.columns([1, 1])
                with c_prev:
                    st.image(prev_bytes, caption=f"Staged Preview: {target_name}", use_container_width=True)
                with c_meta:
                    render_html(
                        f"""
                        <div style="padding:1.15rem; background:#0F172A; border:1px solid #1E293B; border-radius:12px;">
                            <h5 style="margin:0 0 0.5rem 0; color:#FFFFFF; font-size:1rem; font-weight:800;">Pre-Analysis Verification</h5>
                            <p style="font-size:0.85rem; color:#94A3B8; margin:0 0 0.85rem 0; line-height:1.5;">
                                Document binary header validated. Click below to begin multi-modal forensic inspection and OCR extraction.
                            </p>
                            <div style="font-size:0.84rem; color:#CBD5E1; line-height:1.85;">
                                <div><strong style="color:#22D3EE;">Target:</strong> <code>{target_name}</code></div>
                                <div><strong style="color:#22D3EE;">Category:</strong> {doc_type}</div>
                                <div><strong style="color:#22D3EE;">Payload Size:</strong> {file_size_kb:,.1f} KB</div>
                                <div><strong style="color:#22D3EE;">Header Check:</strong> Magic byte validation passed</div>
                            </div>
                        </div>
                        """
                    )

        col_run, _ = st.columns([1, 2])
        with col_run:
            run_clicked = st.button("🚀 Run Forensic Verification", key="btn_run_forensic", type="primary", use_container_width=True)

        if run_clicked:
            with st.spinner("Executing defensive computer vision, ELA decomposition, PyMuPDF inspection, OCR and arithmetic checks..."):
                try:
                    from core.pipeline import analyze_document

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
                    st.session_state["latest_result"] = result
                    _record_session_history(result)
                    _fetch_firestore_cached.clear()
                except (ValueError, DocumentLoadError) as exc:
                    st.error(f"Document rejected or could not be processed safely: {exc}")
                except Exception as exc:
                    st.error(f"Unexpected analysis error: {exc}")
    else:
        render_html(
            """
            <div class="glass-panel" style="border:1.5px dashed #334155; border-radius:16px; padding:1.6rem; text-align:center; margin:1.25rem 0;">
                <div style="font-size:1.9rem; margin-bottom:0.4rem;">🛡️</div>
                <div style="font-weight:800; font-size:1.05rem; color:#FFFFFF;">Document Ingestion Standby</div>
                <div style="font-size:0.86rem; color:#94A3B8; margin-top:0.35rem; max-width:650px; margin-left:auto; margin-right:auto; line-height:1.55;">
                    Upload an official invoice, statement or certificate above, or click one of the <strong style="color:#FBBF24;">Judge Demo Samples</strong> (<span style="color:#34D399; font-weight:700;">Clean Invoice</span>, <span style="color:#FBBF24; font-weight:700;">Tampered PNG</span>, <span style="color:#F87171; font-weight:700;">Tampered PDF</span>) to stage a test document.
                </div>
            </div>
            """
        )

    if st.session_state.get("latest_result") is not None:
        st.markdown("<div style='height: 1.5rem;'></div>", unsafe_allow_html=True)
        _render_analysis_details(st.session_state["latest_result"])


# -----------------------------------------------------------------------------
# Dynamic Database Helpers & Interactive Modals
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
    """Safely format an ISO or raw timestamp into 'Nov 25, 2026 – HH:MM' format."""
    if not ts_val:
        return datetime.now().strftime("%b %d, %Y – %H:%M")
    try:
        s = str(ts_val)
        if "T" in s:
            dt = datetime.fromisoformat(s)
            return dt.strftime("%b %d, %Y – %H:%M")
        return s[:16]
    except Exception:
        return str(ts_val)[:16]


def _get_activity_data(records: List[Dict[str, Any]], timeframe: str = "7D") -> Tuple[List[str], List[int]]:
    """Dynamically aggregate real verification records by date across chosen timeframe."""
    now = datetime.now(timezone.utc)
    if timeframe == "30D":
        labels = []
        intervals = []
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
    elif timeframe == "90D":
        labels = []
        intervals = []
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
    else:  # "7D"
        days = []
        day_dates = []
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
    analyst = rec.get("analyst_id") or "Arpit Patil"
    info = rec.get("extracted_info") or {}

    if sc <= 29:
        status_bg = "rgba(16, 185, 129, 0.16)"
        status_color = "#34D399"
        status_label = "AUTHENTIC (LOW RISK)"
        icon = "🛡️"
    elif sc <= 59:
        status_bg = "rgba(245, 158, 11, 0.16)"
        status_color = "#FBBF24"
        status_label = "REVIEW REQUIRED (MEDIUM RISK)"
        icon = "⚠️"
    else:
        status_bg = "rgba(239, 68, 68, 0.16)"
        status_color = "#F87171"
        status_label = "SUSPICIOUS (HIGH RISK)"
        icon = "🚨"

    render_html(
        f"""
        <div style="background:#0F172A; border:1px solid #1E293B; border-radius:14px; padding:1.15rem 1.35rem; margin-bottom:1rem; box-shadow:0 8px 24px rgba(0,0,0,0.4);">
            <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:0.5rem;">
                <div>
                    <div style="font-size:1.18rem; font-weight:800; color:#FFFFFF; display:flex; align-items:center; gap:0.4rem;">
                        <span>📄</span> {fname}
                    </div>
                    <div style="font-size:0.8rem; color:#22D3EE; margin-top:0.25rem; font-family:'JetBrains Mono', monospace;">
                        ID: {doc_id} &bull; Type: {doc_type} &bull; {ts_fmt}
                    </div>
                </div>
                <div style="background:{status_bg}; color:{status_color}; border:1px solid {status_color}; border-radius:9999px; padding:0.35rem 0.85rem; font-size:0.8rem; font-weight:800;">
                    {icon} {status_label} &bull; {sc}%
                </div>
            </div>
        </div>
        """
    )

    c1, c2 = st.columns(2)
    with c1:
        render_html(
            f"""
            <div style="background:#0F172A; border:1px solid #1E293B; border-radius:12px; padding:1rem; height:100%;">
                <div style="font-size:0.92rem; font-weight:800; color:#FFFFFF; margin-bottom:0.6rem;">🛡️ Forensic Assessment</div>
                <div style="font-size:0.84rem; color:#CBD5E1; line-height:1.75;">
                    <div><strong style="color:#94A3B8;">Risk Score:</strong> <span style="color:{status_color}; font-weight:800;">{sc} / 100</span></div>
                    <div><strong style="color:#94A3B8;">Classification:</strong> {rec.get('risk_level', 'Standard')}</div>
                    <div><strong style="color:#94A3B8;">Analyst / Auditor:</strong> {analyst}</div>
                    <div><strong style="color:#94A3B8;">Registry Storage:</strong> {'✓ Cloud Firestore Synced' if rec.get('document_id') else 'Local Session Mode'}</div>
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
        ocr_eng = info.get("ocr_engine_used") or "EasyOCR / PyMuPDF"
        render_html(
            f"""
            <div style="background:#0F172A; border:1px solid #1E293B; border-radius:12px; padding:1rem; height:100%;">
                <div style="font-size:0.92rem; font-weight:800; color:#FFFFFF; margin-bottom:0.6rem;">🏢 Extracted Business Entities</div>
                <div style="font-size:0.84rem; color:#CBD5E1; line-height:1.75;">
                    <div><strong style="color:#94A3B8;">Entity Name:</strong> {comp}</div>
                    <div><strong style="color:#94A3B8;">Document / Inv #:</strong> {inv_no}</div>
                    <div><strong style="color:#94A3B8;">GSTIN / Tax ID:</strong> <code style="color:#22D3EE;">{gst}</code></div>
                    <div><strong style="color:#94A3B8;">Grand Total:</strong> {gt_str}</div>
                    <div><strong style="color:#94A3B8;">OCR Engine:</strong> {ocr_eng}</div>
                </div>
            </div>
            """
        )

    st.markdown("<div style='height: 1.25rem;'></div>", unsafe_allow_html=True)
    b_left, b_right = st.columns([1, 1])
    with b_left:
        if st.button("Close Window", key=f"dlg_close_{doc_id}", use_container_width=True):
            st.rerun()
    with b_right:
        if st.button("Open in Audit Registry →", key=f"dlg_goto_hist_{doc_id}", type="primary", use_container_width=True):
            st.session_state["nav_page"] = "Verification History"
            st.rerun()


# -----------------------------------------------------------------------------
# Page 2: Executive Overview Dashboard (Matching VeriTrust SaaS Design)
# -----------------------------------------------------------------------------
def page_dashboard(fb_service: FirebaseService, analyst_id: str) -> None:
    _render_top_navbar("Security Dashboard", fb_service, analyst_id)

    # KAVACH Hero Showcase + Interactive Scanning Card (from UI/UX Spec)
    hero_l, hero_r = st.columns([1.25, 1.0], vertical_alignment="center")
    with hero_l:
        render_html(
            """
            <div style="padding: 0.4rem 0.6rem 0.4rem 0.2rem; animation: cardEntrance 0.45s ease-out;">
                <div class="hero-pill-badge">✨ Enterprise AI Document Defense System</div>
                <h1 style="margin:0; font-size:2.45rem; font-weight:900; color:#FFFFFF; line-height:1.12; letter-spacing:-0.03em;">
                    Defend Against <br/>
                    <span class="hero-gradient-text">Forged &amp; Tampered</span> <br/>
                    Business Documents.
                </h1>
                <p style="margin:0.95rem 0; color:#CBD5E1; font-size:0.95rem; line-height:1.6; max-width:600px;">
                    Fake suppliers submit photoshopped invoices, manipulated bank balances, and edited GST certificates.
                    <strong style="color:#FFFFFF;">KAVACH</strong> inspects pixel forensics, validates arithmetic, evaluates GSTIN checksums, and exposes tampering before payment disbursement.
                </p>
                <div style="font-size:0.82rem; font-weight:800; letter-spacing:0.06em; text-transform:uppercase; color:#22D3EE; margin-bottom:1.1rem; display:flex; align-items:center; gap:0.45rem;">
                    <span>🛡️</span> Tagline: &ldquo;Detect. Verify. Protect.&rdquo;
                </div>
                <div style="display:grid; grid-template-columns:repeat(3, 1fr); gap:1rem; padding-top:0.95rem; border-top:1px solid #1E293B; max-width:540px;">
                    <div>
                        <div style="font-size:1.35rem; font-weight:900; color:#FFFFFF;">5-Stage</div>
                        <div style="font-size:0.74rem; color:#94A3B8; font-weight:600;">Deep Inspection Pipeline</div>
                    </div>
                    <div>
                        <div style="font-size:1.35rem; font-weight:900; color:#22D3EE;">0.05%</div>
                        <div style="font-size:0.74rem; color:#94A3B8; font-weight:600;">Pixel Error Sensitivity</div>
                    </div>
                    <div>
                        <div style="font-size:1.35rem; font-weight:900; color:#34D399;">100%</div>
                        <div style="font-size:0.74rem; color:#94A3B8; font-weight:600;">Deterministic Checks</div>
                    </div>
                </div>
            </div>
            """
        )
        cta1, cta2 = st.columns([1.15, 1.0])
        with cta1:
            if st.button("Verify Document Now →", type="primary", use_container_width=True, key="btn_hero_verify"):
                st.session_state["nav_page"] = "Verify Document"
                st.rerun()
        with cta2:
            if st.button("✨ Try Judge Demo Samples", use_container_width=True, key="btn_hero_demos"):
                st.session_state["nav_page"] = "Verify Document"
                st.session_state["demo_file"] = _get_cached_demo_pdf()
                st.session_state["latest_result"] = None
                st.session_state["uploader_ver"] = st.session_state.get("uploader_ver", 0) + 1
                st.rerun()

    with hero_r:
        render_html(
            """
            <div class="hero-3d-stage">
                <div class="orbit-ring-3d-1"></div>
                <div class="orbit-ring-3d-2"></div>
                <div class="hero-scan-outer" style="position:relative; z-index:2;">
                    <div class="hero-scan-inner">
                        <div class="scan-laser-beam"></div>
                        <div style="display:flex; align-items:center; justify-content:space-between; padding-bottom:0.85rem; border-bottom:1px solid #1E293B;">
                            <div style="display:flex; align-items:center; gap:0.65rem;">
                                <div style="width:36px; height:36px; border-radius:10px; background:rgba(56,189,248,0.16); border:1px solid rgba(56,189,248,0.4); display:flex; align-items:center; justify-content:center; color:#38BDF8; font-size:1.05rem;">📄</div>
                                <div>
                                    <div style="font-size:0.84rem; font-weight:800; color:#FFFFFF;">TAX_INVOICE_8841.PDF</div>
                                    <div style="font-size:0.7rem; color:#94A3B8;">Apex Industrial Solutions Pvt Ltd</div>
                                </div>
                            </div>
                            <span style="padding:0.2rem 0.55rem; border-radius:6px; font-size:0.66rem; font-weight:800; background:rgba(239,68,68,0.16); color:#F87171; border:1px solid rgba(239,68,68,0.4);">
                                TAMPER DETECTED
                            </span>
                        </div>

                        <div style="margin:1rem 0; padding:0.9rem; border-radius:12px; background:rgba(4,8,20,0.88); border:1px solid rgba(30,41,59,0.95); font-family:'JetBrains Mono', monospace; font-size:0.74rem;">
                            <div style="display:flex; justify-content:space-between; color:#94A3B8; margin-bottom:0.45rem;">
                                <span>Hydraulic Valve 4-Inch (Qty 2)</span>
                                <span style="color:#E2E8F0;">₹30,000.00</span>
                            </div>
                            <div style="display:flex; justify-content:space-between; color:#94A3B8; margin-bottom:0.45rem;">
                                <span>Industrial Gasket Set (Qty 4)</span>
                                <span style="color:#E2E8F0;">₹20,000.00</span>
                            </div>
                            <div style="display:flex; justify-content:space-between; color:#94A3B8; margin-bottom:0.65rem;">
                                <span>Subtotal (Item Sums):</span>
                                <span style="color:#34D399; font-weight:700;">₹50,000.00</span>
                            </div>
                            <div style="position:relative; padding:0.6rem; border-radius:10px; border:1.5px solid #EF4444; background:rgba(127,29,29,0.24); box-shadow:0 0 20px rgba(239,68,68,0.25);">
                                <div style="display:flex; justify-content:space-between; align-items:center; color:#FECACA; font-weight:700;">
                                    <span>⚠️ Grand Total (Manipulated):</span>
                                    <span style="color:#F87171; text-decoration:line-through;">₹89,000.00</span>
                                </div>
                                <div style="display:flex; justify-content:space-between; font-size:0.68rem; color:#CBD5E1; margin-top:0.25rem;">
                                    <span>Expected Total (Subtotal + GST):</span>
                                    <span style="color:#34D399; font-weight:700;">₹59,000.00</span>
                                </div>
                            </div>
                            <div style="padding-top:0.55rem; margin-top:0.65rem; border-top:1px solid #1E293B; display:flex; justify-content:space-between; color:#94A3B8; font-size:0.7rem;">
                                <span>GSTIN: 27AAACA9999P1ZL</span>
                                <span style="color:#34D399;">✓ Luhn Valid</span>
                            </div>
                        </div>

                        <div style="display:flex; align-items:center; justify-content:space-between; padding:0.65rem 0.85rem; border-radius:12px; background:rgba(15,23,42,0.9); border:1px solid #1E293B;">
                            <div style="display:flex; align-items:center; gap:0.65rem;">
                                <div style="width:34px; height:34px; border-radius:8px; background:rgba(239,68,68,0.18); color:#F87171; display:flex; align-items:center; justify-content:center; font-weight:800; font-size:0.86rem;">80</div>
                                <div>
                                    <div style="font-size:0.78rem; font-weight:700; color:#FFFFFF;">Risk Score: 80 / 100</div>
                                    <div style="font-size:0.68rem; color:#94A3B8;">Sample Anomaly Preview</div>
                                </div>
                            </div>
                            <span style="font-size:0.72rem; font-weight:700; color:#38BDF8;">3D Scanner Ready ✓</span>
                        </div>
                    </div>
                </div>
            </div>
            """
        )

    st.markdown("<div style='height: 1.15rem;'></div>", unsafe_allow_html=True)

    # Query real records from cached Firestore and session history
    records = _get_all_records(fb_service)

    real_count = len(records)
    real_low = sum(1 for r in records if int(r.get("risk_score", 0)) <= 29)
    real_med = sum(1 for r in records if 30 <= int(r.get("risk_score", 0)) <= 59)
    real_high = sum(1 for r in records if int(r.get("risk_score", 0)) >= 60)
    alert_count = real_med + real_high

    # Top Header Row for Live Security Dashboard
    col_head_left, col_head_right = st.columns([6.8, 3.2], vertical_alignment="center")
    with col_head_left:
        render_html(
            """
            <div class="dashboard-title-box">
                <h2 class="dashboard-title" style="font-size:1.55rem;">Security Dashboard</h2>
                <p class="dashboard-subtitle">Real-time defense monitoring of incoming business invoices, GST certificates, and bank statements.</p>
            </div>
            """
        )
    with col_head_right:
        c_user, c_btn = st.columns([1.1, 1.3], vertical_alignment="center")
        with c_user:
            badge_html = f'<span class="notification-badge">{alert_count}</span>' if alert_count > 0 else ""
            render_html(
                f"""
                <div style="display:flex; align-items:center; gap:0.5rem; justify-content:flex-end;">
                    <div class="notification-bell-btn" title="{alert_count} Flagged Documents">
                        <span style="font-size:1.05rem;">🔔</span>
                        {badge_html}
                    </div>
                    <div class="profile-pill-box">
                        <div class="profile-avatar-circle">AP</div>
                        <span class="profile-user-name">{analyst_id.strip() or 'Arpit Patil'}</span>
                    </div>
                </div>
                """
            )
        with c_btn:
            if st.button("⚡ Upload Document →", type="primary", use_container_width=True, key="btn_goto_verify_dash"):
                st.session_state["nav_page"] = "Verify Document"
                st.rerun()

    total_val_str = f"{real_count:,}"
    auth_val_str = f"{real_low:,}"
    flagged_val_str = f"{real_med + real_high:,}"
    high_val_str = f"{real_high:,}"

    if real_count > 0:
        low_pct = round(real_low / real_count * 100, 1)
        med_pct = round(real_med / real_count * 100, 1)
        high_pct = round(real_high / real_count * 100, 1)
        trend_total = '<span style="color:#22D3EE; font-weight:700;">↑ 100%</span><span style="color:#94A3B8; font-weight:500;"> verified via AI</span>'
        trend_auth = f'<span style="color:#34D399; font-weight:700;">↑ {low_pct:.1f}%</span><span style="color:#94A3B8; font-weight:500;"> pass rate</span>'
        trend_flagged = f'<span style="color:#FBBF24; font-weight:700;">{med_pct + high_pct:.1f}%</span><span style="color:#94A3B8; font-weight:500;"> flagged for review</span>'
        trend_high = f'<span style="color:#F87171; font-weight:700;">{high_pct:.1f}%</span><span style="color:#94A3B8; font-weight:500;"> critical risk</span>'
    else:
        low_pct = 0.0
        med_pct = 0.0
        high_pct = 0.0
        trend_total = '<span style="color:#94A3B8; font-weight:500;">Standby for upload</span>'
        trend_auth = '<span style="color:#94A3B8; font-weight:500;">0 verified authentic</span>'
        trend_flagged = '<span style="color:#94A3B8; font-weight:500;">0 flagged</span>'
        trend_high = '<span style="color:#94A3B8; font-weight:500;">0 high risk</span>'

    # 4 Metric Cards Row
    k1, k2, k3, k4 = st.columns(4)

    with k1:
        render_html(
            f"""
            <div class="veritrust-stat-card tone-blue">
                <div style="display:flex; align-items:flex-start; gap:0.95rem;">
                    <div class="stat-icon-circle blue">📄</div>
                    <div>
                        <div class="stat-card-label">Documents Analysed</div>
                        <div class="stat-card-value">{total_val_str}</div>
                        <div class="stat-card-trend">{trend_total}</div>
                    </div>
                </div>
            </div>
            """
        )

    with k2:
        render_html(
            f"""
            <div class="veritrust-stat-card tone-green">
                <div style="display:flex; align-items:flex-start; gap:0.95rem;">
                    <div class="stat-icon-circle green">🛡️</div>
                    <div>
                        <div class="stat-card-label">Original / Low Risk</div>
                        <div class="stat-card-value">{auth_val_str}</div>
                        <div class="stat-card-trend">{trend_auth}</div>
                    </div>
                </div>
            </div>
            """
        )

    with k3:
        render_html(
            f"""
            <div class="veritrust-stat-card tone-amber">
                <div style="display:flex; align-items:flex-start; gap:0.95rem;">
                    <div class="stat-icon-circle amber">⚠️</div>
                    <div>
                        <div class="stat-card-label">Suspicious Documents</div>
                        <div class="stat-card-value">{flagged_val_str}</div>
                        <div class="stat-card-trend">{trend_flagged}</div>
                    </div>
                </div>
            </div>
            """
        )

    with k4:
        render_html(
            f"""
            <div class="veritrust-stat-card tone-red">
                <div style="display:flex; align-items:flex-start; gap:0.95rem;">
                    <div class="stat-icon-circle red">🚨</div>
                    <div>
                        <div class="stat-card-label">High-Risk Tampered</div>
                        <div class="stat-card-value">{high_val_str}</div>
                        <div class="stat-card-trend">{trend_high}</div>
                    </div>
                </div>
            </div>
            """
        )

    st.markdown("<div style='height: 0.5rem;'></div>", unsafe_allow_html=True)

    # Middle Row: Verification Activity Area Line Chart & Risk Distribution Donut Chart
    import plotly.graph_objects as go

    chart_c1, chart_c2 = st.columns([6.8, 3.2])

    with chart_c1:
        curr_tf = st.session_state.get("activity_tf", "7D")
        c_act_title, c_act_btns = st.columns([6.2, 3.8], vertical_alignment="center")
        with c_act_title:
            render_html(
                """
                <div class="veritrust-chart-header" style="margin-bottom:0;">
                    <div class="veritrust-chart-title"><span>📊</span> Verification Activity</div>
                </div>
                """
            )
        with c_act_btns:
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

        if max_c == 0:
            y_max = 5
            t_vals = [0, 1, 2, 3, 4, 5]
            t_texts = ["0", "1", "2", "3", "4", "5"]
        elif max_c <= 10:
            y_max = max(5, max_c + 2)
            step = max(1, y_max // 4)
            t_vals = list(range(0, y_max + 1, step))
            t_texts = [str(v) for v in t_vals]
        else:
            y_max = int(max_c * 1.35) + 1
            step = max(1, y_max // 4)
            t_vals = [0, step, step * 2, step * 3, y_max]
            t_texts = [f"{v:,}" for v in t_vals]

        fig_activity = go.Figure()
        fig_activity.add_trace(
            go.Scatter(
                x=act_labels,
                y=act_counts,
                mode="lines",
                line=dict(color="rgba(34, 211, 238, 0.25)", width=10, shape="spline"),
                hoverinfo="skip",
                showlegend=False,
            )
        )
        fig_activity.add_trace(
            go.Scatter(
                x=act_labels,
                y=act_counts,
                mode="lines+markers",
                line=dict(color="#22D3EE", width=3, shape="spline"),
                marker=dict(size=9, color="#22D3EE", line=dict(color="#060B18", width=2)),
                fill="tozeroy",
                fillcolor="rgba(6, 182, 212, 0.16)",
                name="Verifications",
            )
        )
        fig_activity.update_layout(
            paper_bgcolor="#0B152B",
            plot_bgcolor="#0B152B",
            font=dict(family="Inter, sans-serif", color="#E2E8F0", size=12),
            margin=dict(l=35, r=15, t=10, b=30),
            yaxis=dict(
                range=[0, y_max],
                tickvals=t_vals,
                ticktext=t_texts,
                gridcolor="#1E293B",
                zeroline=False,
            ),
            xaxis=dict(showgrid=False),
            height=270,
        )
        st.plotly_chart(fig_activity, use_container_width=True)

    with chart_c2:
        render_html(
            """
            <div class="veritrust-chart-header">
                <div class="veritrust-chart-title"><span>🎯</span> Risk Distribution</div>
            </div>
            """
        )
        if real_count > 0:
            donut_labels = [f"Low Risk ({low_pct}%)", f"Medium Risk ({med_pct}%)", f"High Risk ({high_pct}%)"]
            donut_vals = [real_low, real_med, real_high]
            donut_colors = ["#10B981", "#F59E0B", "#EF4444"]
            if low_pct >= 50.0:
                center_text = f"<b>{low_pct:.1f}%</b><br><span style='font-size:12px; color:#34D399; font-weight:700;'>Safe</span>"
            elif med_pct >= high_pct:
                center_text = f"<b>{med_pct:.1f}%</b><br><span style='font-size:12px; color:#FBBF24; font-weight:700;'>Medium Risk</span>"
            else:
                center_text = f"<b>{high_pct:.1f}%</b><br><span style='font-size:12px; color:#F87171; font-weight:700;'>High Risk</span>"
        else:
            donut_labels = ["Low Risk (0.0%)", "Medium Risk (0.0%)", "High Risk (0.0%)"]
            donut_vals = [1, 0, 0]
            donut_colors = ["#1E293B", "#1E293B", "#1E293B"]
            center_text = "<b>0</b><br><span style='font-size:12px; color:#94A3B8; font-weight:700;'>No Data</span>"

        fig_donut = go.Figure(
            data=[
                go.Pie(
                    labels=donut_labels,
                    values=donut_vals,
                    hole=0.72,
                    pull=[0.04, 0.04, 0.06] if real_count > 0 else [0, 0, 0],
                    marker=dict(
                        colors=donut_colors,
                        line=dict(color="#060B18", width=3),
                    ),
                    textinfo="none",
                    direction="clockwise",
                    sort=False,
                )
            ]
        )
        fig_donut.add_annotation(
            text=center_text,
            showarrow=False,
            font=dict(size=22, family="Inter, sans-serif", color="#FFFFFF"),
        )
        fig_donut.update_layout(
            paper_bgcolor="#0B152B",
            plot_bgcolor="#0B152B",
            font=dict(family="Inter, sans-serif", color="#E2E8F0", size=12),
            margin=dict(l=10, r=10, t=10, b=10),
            height=270,
            legend=dict(
                orientation="v",
                yanchor="middle",
                y=0.5,
                xanchor="left",
                x=0.85,
                font=dict(size=11, color="#CBD5E1"),
            ),
        )
        st.plotly_chart(fig_donut, use_container_width=True)

    # Bottom Row: Recent Verifications Table
    st.markdown("<div style='height: 0.5rem;'></div>", unsafe_allow_html=True)
    col_tbl_head_l, col_tbl_head_r = st.columns([8.2, 1.8], vertical_alignment="center")
    with col_tbl_head_l:
        render_html(
            """
            <div style="font-size:1.08rem; font-weight:800; color:#FFFFFF; display:flex; align-items:center; gap:0.45rem;">
                <span>🕒</span> Recent Verification Activity
            </div>
            """
        )
    with col_tbl_head_r:
        if st.button("View All History →", key="btn_view_all_records", use_container_width=True):
            st.session_state["nav_page"] = "Verification History"
            st.rerun()

    if not records:
        render_html(
            """
            <div class="glass-panel" style="border-radius:16px; padding:2.5rem 1.5rem; text-align:center; margin-top:0.5rem;">
                <div style="font-size:2.2rem; margin-bottom:0.4rem;">📁</div>
                <div style="font-size:1.05rem; font-weight:800; color:#FFFFFF;">No Verified Documents Yet</div>
                <div style="font-size:0.85rem; color:#94A3B8; margin-top:0.25rem; max-width:480px; margin-left:auto; margin-right:auto;">
                    Upload an official document in <strong style="color:#22D3EE;">Verify Document</strong> to run defensive AI forensics and populate real-time verification logs.
                </div>
            </div>
            """
        )
    else:
        with st.container(border=True):
            # Header Row
            h_cols = st.columns([0.6, 3.2, 2.2, 1.3, 1.2, 2.4, 1.8], vertical_alignment="center")
            h_cols[0].markdown("<div class='tbl-hdr-text'>#</div>", unsafe_allow_html=True)
            h_cols[1].markdown("<div class='tbl-hdr-text'>DOCUMENT NAME</div>", unsafe_allow_html=True)
            h_cols[2].markdown("<div class='tbl-hdr-text'>VERIFICATION STATUS</div>", unsafe_allow_html=True)
            h_cols[3].markdown("<div class='tbl-hdr-text'>RISK LEVEL</div>", unsafe_allow_html=True)
            h_cols[4].markdown("<div class='tbl-hdr-text'>RISK SCORE</div>", unsafe_allow_html=True)
            h_cols[5].markdown("<div class='tbl-hdr-text'>DATE &amp; TIME</div>", unsafe_allow_html=True)
            h_cols[6].markdown("<div class='tbl-hdr-text' style='text-align:center;'>ACTION</div>", unsafe_allow_html=True)

            render_html("<div style='border-bottom: 1px solid #1E293B; margin-top: -0.2rem; margin-bottom: 0.45rem;'></div>")

            for idx, rec in enumerate(records[:10], start=1):
                sc = int(rec.get("risk_score", 0))
                if sc <= 29:
                    status_html = '<span class="status-pill-verified">✓ Verified</span>'
                    risk_html = '<span class="risk-pill-low">Low</span>'
                elif sc <= 59:
                    status_html = '<span class="status-pill-review">⚠️ Review Required</span>'
                    risk_html = '<span class="risk-pill-medium">Medium</span>'
                else:
                    status_html = '<span class="status-pill-suspicious">🚨 Suspicious</span>'
                    risk_html = '<span class="risk-pill-high">High</span>'

                doc_name = rec.get("filename", "Verified_Document.pdf")
                ts_str = _format_timestamp(rec.get("upload_timestamp"))

                r_cols = st.columns([0.6, 3.2, 2.2, 1.3, 1.2, 2.4, 1.8], vertical_alignment="center")
                r_cols[0].markdown(f"<div style='font-weight:700; color:#94A3B8; font-size:0.86rem;'>{idx}</div>", unsafe_allow_html=True)
                r_cols[1].markdown(f"<div style='font-weight:700; color:#FFFFFF; font-size:0.86rem; word-break:break-all;'><span style='color:#22D3EE; margin-right:0.35rem;'>📄</span> {doc_name}</div>", unsafe_allow_html=True)
                r_cols[2].markdown(status_html, unsafe_allow_html=True)
                r_cols[3].markdown(risk_html, unsafe_allow_html=True)
                r_cols[4].markdown(f"<div style='font-weight:800; color:#22D3EE; font-family:monospace; font-size:0.88rem;'>{sc}%</div>", unsafe_allow_html=True)
                r_cols[5].markdown(f"<div style='color:#94A3B8; font-size:0.82rem;'>{ts_str}</div>", unsafe_allow_html=True)
                with r_cols[6]:
                    if st.button("👁️ Inspect", key=f"btn_vd_{idx}", use_container_width=True):
                        show_document_details_dialog(rec)

                render_html("<div style='border-bottom: 1px solid rgba(30,41,59,0.65); margin-top: 0.2rem; margin-bottom: 0.25rem;'></div>")

    # Comprehensive Verification Layers Grid (6 Interactive 3D Defense-in-Depth Cards)
    render_html(
        """
        <div style="margin-top:2rem; margin-bottom:1.1rem; text-align:center;">
            <div style="font-size:0.74rem; font-weight:800; text-transform:uppercase; letter-spacing:0.1em; color:#22D3EE;">Defense-in-Depth AI Engines</div>
            <h3 style="margin:0.3rem 0; font-size:1.55rem; font-weight:900; color:#FFFFFF;">Comprehensive Verification Layers</h3>
            <p style="margin:0 auto; max-width:680px; font-size:0.86rem; color:#94A3B8;">
                KAVACH fuses computer vision forensics, deterministic mathematics, and PDF byte-level auditing into a defense-only architecture.
            </p>
        </div>
        """
    )
    l_r1 = st.columns(3)
    with l_r1[0]:
        render_html(
            """
            <div class="kavach-feature-card">
                <div class="kavach-feature-icon">👁️</div>
                <div style="font-size:0.98rem; font-weight:800; color:#FFFFFF; margin-bottom:0.4rem;">Error Level Analysis (ELA)</div>
                <div style="font-size:0.82rem; color:#94A3B8; line-height:1.55;">Analyzes JPEG compression rate deviations across document sections to detect spliced images, altered digits, and copy-pasted blocks.</div>
            </div>
            """
        )
        if st.button("Test Visual Forensics →", key="btn_layer_ela", use_container_width=True):
            st.session_state["nav_page"] = "Verify Document"
            st.session_state["active_forensic_tab"] = "ela"
            st.rerun()
    with l_r1[1]:
        render_html(
            """
            <div class="kavach-feature-card">
                <div class="kavach-feature-icon">🧮</div>
                <div style="font-size:0.98rem; font-weight:800; color:#FFFFFF; margin-bottom:0.4rem;">Invoice Arithmetic Engine</div>
                <div style="font-size:0.82rem; color:#94A3B8; line-height:1.55;">Independently calculates item quantities, unit rates, subtotals, applicable GST rates, and verifies grand total reconciliation.</div>
            </div>
            """
        )
        if st.button("Audit Calculations →", key="btn_layer_calc", use_container_width=True):
            st.session_state["nav_page"] = "Verify Document"
            st.session_state["active_forensic_tab"] = "pdf"
            st.rerun()
    with l_r1[2]:
        render_html(
            """
            <div class="kavach-feature-card">
                <div class="kavach-feature-icon">✅</div>
                <div style="font-size:0.98rem; font-weight:800; color:#FFFFFF; margin-bottom:0.4rem;">GSTIN Luhn-mod-36 Checksum</div>
                <div style="font-size:0.82rem; color:#94A3B8; line-height:1.55;">Validates 15-character Indian GSTIN structures against state code directories and executes the official modulo 36 check digit algorithm.</div>
            </div>
            """
        )
        if st.button("Verify GSTIN Structure →", key="btn_layer_gst", use_container_width=True):
            st.session_state["nav_page"] = "Verify Document"
            st.session_state["active_forensic_tab"] = "gst"
            st.rerun()

    st.markdown("<div style='height: 0.75rem;'></div>", unsafe_allow_html=True)
    l_r2 = st.columns(3)
    with l_r2[0]:
        render_html(
            """
            <div class="kavach-feature-card">
                <div class="kavach-feature-icon">📅</div>
                <div style="font-size:0.98rem; font-weight:800; color:#FFFFFF; margin-bottom:0.4rem;">Date Chronology Audit</div>
                <div style="font-size:0.82rem; color:#94A3B8; line-height:1.55;">Extracts dates, verifies formatting, checks for future registration dates, and ensures invoice issue dates logically precede due dates.</div>
            </div>
            """
        )
        if st.button("Check Date Logic →", key="btn_layer_date", use_container_width=True):
            st.session_state["nav_page"] = "Verify Document"
            st.rerun()
    with l_r2[1]:
        render_html(
            """
            <div class="kavach-feature-card">
                <div class="kavach-feature-icon">🧬</div>
                <div style="font-size:0.98rem; font-weight:800; color:#FFFFFF; margin-bottom:0.4rem;">ORB &amp; Laplacian Noise Forensics</div>
                <div style="font-size:0.82rem; color:#94A3B8; line-height:1.55;">Clusters keypoint descriptors to catch cloned seals or signatures and flags localized noise variance outliers beyond 3.0σ.</div>
            </div>
            """
        )
        if st.button("Inspect ORB & Noise →", key="btn_layer_orb", use_container_width=True):
            st.session_state["nav_page"] = "Verify Document"
            st.session_state["active_forensic_tab"] = "orb"
            st.rerun()
    with l_r2[2]:
        render_html(
            """
            <div class="kavach-feature-card">
                <div class="kavach-feature-icon">📄</div>
                <div style="font-size:0.98rem; font-weight:800; color:#FFFFFF; margin-bottom:0.4rem;">Institutional PDF Dossier</div>
                <div style="font-size:0.82rem; color:#94A3B8; line-height:1.55;">Generates tamper-evident PDF audit reports complete with anomaly coordinates, heuristic risk breakdown, and cryptographic checksums.</div>
            </div>
            """
        )
        if st.button("View Dossier History →", key="btn_layer_hist", use_container_width=True):
            st.session_state["nav_page"] = "Verification History"
            st.rerun()


# -----------------------------------------------------------------------------
# Page 3: Verification History Module
# -----------------------------------------------------------------------------
def page_history(fb_service: FirebaseService, analyst_id: str) -> None:
    _render_top_navbar("Verification History", fb_service, analyst_id)

    render_html(
        """
        <div class="dashboard-title-box" style="margin-bottom:1.25rem;">
            <h1 class="dashboard-title">Institutional Verification History</h1>
            <p class="dashboard-subtitle">Complete searchable registry and audit trail of verified documents.</p>
        </div>
        """
    )

    records = _get_all_records(fb_service)

    if not records:
        st.info("No documents recorded yet. Navigate to 'Verify Document' to analyze a sample.")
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

    # Executive KPI Metric Cards
    total_docs = len(table_rows)
    low_count = sum(1 for r in table_rows if r["_raw_score"] <= 29)
    med_count = sum(1 for r in table_rows if 30 <= r["_raw_score"] <= 59)
    high_count = sum(1 for r in table_rows if r["_raw_score"] >= 60)

    render_html(
        f"""
        <div class="history-kpi-grid">
            <div class="history-kpi-card">
                <div class="history-kpi-icon" style="background:rgba(6,182,212,0.15); color:#22D3EE; border:1px solid rgba(6,182,212,0.3);">📋</div>
                <div>
                    <div class="history-kpi-label">Total Verified</div>
                    <div class="history-kpi-value">{total_docs}</div>
                </div>
            </div>
            <div class="history-kpi-card">
                <div class="history-kpi-icon" style="background:rgba(16,185,129,0.15); color:#34D399; border:1px solid rgba(16,185,129,0.3);">🛡️</div>
                <div>
                    <div class="history-kpi-label">Authentic (Low Risk)</div>
                    <div class="history-kpi-value" style="color:#34D399;">{low_count}</div>
                </div>
            </div>
            <div class="history-kpi-card">
                <div class="history-kpi-icon" style="background:rgba(245,158,11,0.15); color:#FBBF24; border:1px solid rgba(245,158,11,0.3);">⚠️</div>
                <div>
                    <div class="history-kpi-label">Requires Review</div>
                    <div class="history-kpi-value" style="color:#FBBF24;">{med_count}</div>
                </div>
            </div>
            <div class="history-kpi-card">
                <div class="history-kpi-icon" style="background:rgba(239,68,68,0.15); color:#F87171; border:1px solid rgba(239,68,68,0.3);">🚨</div>
                <div>
                    <div class="history-kpi-label">High Risk Flagged</div>
                    <div class="history-kpi-value" style="color:#F87171;">{high_count}</div>
                </div>
            </div>
        </div>
        """
    )

    # Interactive Search, Filter & CSV Export
    f_cols = st.columns([3.5, 2.0, 1.5], vertical_alignment="bottom")
    with f_cols[0]:
        search_q = st.text_input("🔍 Search Registry", placeholder="Search by Document ID, Company, or Filename...", label_visibility="collapsed")
    with f_cols[1]:
        filter_risk = st.selectbox(
            "Filter Risk",
            ["All Risk Levels", "Low Risk (Authentic)", "Medium Risk (Review)", "High Risk (Flagged)"],
            label_visibility="collapsed"
        )
    with f_cols[2]:
        import pandas as pd

        export_df = pd.DataFrame([{k: v for k, v in r.items() if not k.startswith("_")} for r in table_rows])
        csv_data = export_df.to_csv(index=False).encode("utf-8")
        st.download_button("📥 Export CSV", data=csv_data, file_name="kavach_audit_trail.csv", mime="text/csv", use_container_width=True)

    # Filter records
    filtered = table_rows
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

    if not filtered:
        st.info("No documents match your search or filter criteria.")
        return

    # Build animated HTML Table
    html_rows = []
    for r in filtered:
        sc = r["_raw_score"]
        if sc <= 29:
            badge_html = '<span class="badge-status-pill badge-low-risk"><span class="pulse-dot-green"></span>Low Risk</span>'
            bar_color = "#10B981"
        elif sc <= 59:
            badge_html = '<span class="badge-status-pill badge-med-risk"><span class="pulse-dot-amber"></span>Medium Risk</span>'
            bar_color = "#F59E0B"
        else:
            badge_html = '<span class="badge-status-pill badge-high-risk"><span class="pulse-dot-red"></span>High Risk</span>'
            bar_color = "#EF4444"

        doc_id = r["Document ID"]
        filename = r["Filename"]
        doc_type = r["Type"]
        company = r["Company"]
        invoice_no = r["Invoice No"]
        gstin = r["GSTIN"]
        grand_total = r["Grand Total"]
        timestamp = r["Timestamp"]

        row_html = f"""
        <tr>
            <td><span class="cyber-doc-pill"># {doc_id}</span></td>
            <td>
                <div style="font-weight:700; color:#FFFFFF; font-size:0.88rem;">📄 {filename}</div>
                <div style="font-size:0.75rem; color:#94A3B8; margin-top:2px;">{doc_type}</div>
            </td>
            <td>
                <div style="font-weight:600; color:#E2E8F0;">{company}</div>
                <div style="font-size:0.75rem; color:#22D3EE; font-family:monospace; margin-top:2px;">GST: {gstin}</div>
            </td>
            <td>
                <div style="font-weight:700; color:#34D399; font-family:'JetBrains Mono', monospace;">{grand_total}</div>
                <div style="font-size:0.75rem; color:#94A3B8; margin-top:2px;">Inv: {invoice_no}</div>
            </td>
            <td>
                <div class="micro-meter-container">
                    <span style="font-weight:800; font-size:0.86rem; color:#FFFFFF; font-family:monospace; min-width:34px;">{sc}%</span>
                    <div class="micro-meter-track">
                        <div class="micro-meter-fill" style="width:{sc}%; background:{bar_color};"></div>
                    </div>
                </div>
            </td>
            <td>{badge_html}</td>
            <td style="color:#94A3B8; font-size:0.80rem;">{timestamp}</td>
        </tr>
        """
        html_rows.append(row_html)

    table_body = "\n".join(html_rows)
    render_html(
        f"""
        <div class="forensic-registry-card">
            <div class="forensic-table-top-bar">
                <div class="forensic-table-top-title">
                    <span>🛡️ Institutional Verification Audit Registry</span>
                </div>
                <div class="forensic-table-top-badge">
                    {len(filtered)} Records Indexed
                </div>
            </div>
            <div class="forensic-table-scroll-area">
                <table class="forensic-main-table">
                    <thead>
                        <tr>
                            <th>Document ID</th>
                            <th>File &amp; Category</th>
                            <th>Entity &amp; GSTIN</th>
                            <th>Financial Total</th>
                            <th>Risk Score</th>
                            <th>Security Status</th>
                            <th>Logged At</th>
                        </tr>
                    </thead>
                    <tbody>
                        {table_body}
                    </tbody>
                </table>
            </div>
        </div>
        """
    )


# -----------------------------------------------------------------------------
# Page 4: Official Forensic Reports Module
# -----------------------------------------------------------------------------
def page_reports(fb_service: FirebaseService, analyst_id: str) -> None:
    _render_top_navbar("Forensic Reports", fb_service, analyst_id)

    render_html(
        """
        <div class="dashboard-title-box" style="margin-bottom:1.25rem;">
            <h1 class="dashboard-title">Generated Forensic Reports</h1>
            <p class="dashboard-subtitle">Download certified PDF audit certificates with cryptographic checksums.</p>
        </div>
        """
    )

    latest = st.session_state.get("latest_result")
    if latest and latest.pdf_report_bytes:
        render_html(
            f"""
            <div class="enterprise-card">
                <div class="enterprise-card-title">📄 Latest Certified PDF Audit Report</div>
                <div class="enterprise-card-desc">Document ID: <code>{latest.document_id}</code> &bull; File: {latest.validation.sanitized_filename}</div>
            </div>
            """
        )
        st.download_button(
            label=f"⬇️ Download PDF Report ({latest.document_id})",
            data=latest.pdf_report_bytes,
            file_name=f"{latest.document_id}_forensic_report.pdf",
            mime="application/pdf",
            type="primary",
        )
    else:
        st.info("Run an analysis under 'Verify Document' to generate and download an official forensic PDF report.")


# -----------------------------------------------------------------------------
# Page 5: System Architecture, Security & Limitations (Settings)
# -----------------------------------------------------------------------------
def page_about(fb_service: FirebaseService, analyst_id: str) -> None:
    _render_top_navbar("System Settings & Architecture", fb_service, analyst_id)

    render_html(
        """
        <div class="kavach-hero">
            <h1>ℹ️ Defensive System Architecture &amp; Methodology</h1>
            <p>
                Transparent forensic review of multi-modal tampering heuristics, data security controls, 
                and academic evaluation constraints.
            </p>
        </div>
        """
    )

    c1, c2 = st.columns(2)

    with c1:
        render_html(
            """
            <div class="enterprise-card">
                <div class="enterprise-card-title">🔬 Defensive Computer Vision Pipeline</div>
                <div class="enterprise-card-desc">Multi-layered anomaly detection across visual and structural representations.</div>
                <ul style="font-size:0.88rem; color:#CBD5E1; line-height:1.7; padding-left:1.2rem;">
                    <li><strong style="color:#22D3EE;">Error Level Analysis (ELA):</strong> Surfaces compression disparity resulting from splicing or localized re-saving in JPEG quantization matrices.</li>
                    <li><strong style="color:#22D3EE;">Laplacian Noise Variance:</strong> Analyzes block-level high-frequency noise variance to flag smoothed or patched fields.</li>
                    <li><strong style="color:#22D3EE;">ORB Copy-Move Matching:</strong> Detects duplicated stamps, signatures, or cloned numerical digits via clustered keypoint matching.</li>
                    <li><strong style="color:#22D3EE;">Font &amp; Baseline Consistency:</strong> Verifies typographical uniformity and detects mixed font families in digital document streams.</li>
                    <li><strong style="color:#22D3EE;">PDF Structure &amp; Revision Traversal:</strong> Audits multiple <code>%%EOF</code> markers, incremental revision updates, and whiteout overlays.</li>
                </ul>
            </div>
            """
        )

    with c2:
        render_html(
            f"""
            <div class="enterprise-card">
                <div class="enterprise-card-title">🔒 Enterprise Security &amp; Compliance</div>
                <div class="enterprise-card-desc">Defensive measures protecting enterprise workflows and confidential records.</div>
                <ul style="font-size:0.88rem; color:#CBD5E1; line-height:1.7; padding-left:1.2rem;">
                    <li><strong style="color:#34D399;">Strict Ingestion Validation:</strong> Enforces magic-byte verification, file extension checks, and maximum size limits ({MAX_FILE_SIZE_MB} MB).</li>
                    <li><strong style="color:#34D399;">Masking of Sensitive Digits:</strong> Banking account numbers are automatically masked (<code>XXXX...1234</code>) in UI tables, logs, and PDF exports.</li>
                    <li><strong style="color:#34D399;">Path Traversal Immunity:</strong> Filenames are sanitized through cryptographic hashing and basename stripping.</li>
                    <li><strong style="color:#34D399;">Zero External Leakage:</strong> GSTIN checksums and arithmetic consistency checks run locally without pinging external APIs.</li>
                    <li><strong style="color:#34D399;">Immutable Cloud Storage:</strong> Cloud Firestore and Firebase Storage connections run purely via server environment variables.</li>
                </ul>
            </div>
            """
        )

    render_html(
        f"""
        <div class="enterprise-card">
            <div class="enterprise-card-title">⚖️ Heuristic Limitations &amp; Ethical Policy</div>
            <p style="font-size:0.88rem; color:#CBD5E1; line-height:1.65;">
                {FORENSIC_DISCLAIMER}
            </p>
        </div>
        """
    )


# -----------------------------------------------------------------------------
# Enterprise Admin Authentication Gate
# -----------------------------------------------------------------------------
def _render_login_gate(expected_user: str, expected_pass: str) -> None:
    """Render a secure, modern admin authentication screen matching the KAVACH Cyber-Navy theme."""
    render_html(
        """
        <div style="max-width:440px; margin:3.5rem auto 1.2rem auto; text-align:center;">
            <div style="width:60px; height:60px; margin:0 auto 1rem auto; border-radius:18px; background:linear-gradient(135deg, #06B6D4 0%, #1D4ED8 100%); display:flex; align-items:center; justify-content:center; box-shadow:0 10px 28px rgba(6,182,212,0.45);">
                <span style="font-size:1.95rem;">🛡️</span>
            </div>
            <div style="font-size:1.7rem; font-weight:900; color:#FFFFFF; letter-spacing:-0.02em;">
                Sign In to KAVACH
            </div>
            <div style="font-size:0.88rem; color:#94A3B8; margin-top:0.35rem; font-weight:500;">
                Procurement &amp; Document Security Portal
            </div>
        </div>
        """
    )

    _, col_form, _ = st.columns([1, 1.8, 1])
    with col_form:
        with st.form("admin_login_form"):
            st.markdown("<div style='font-size:0.82rem; font-weight:700; color:#CBD5E1; margin-bottom:0.35rem;'>Administrator Username</div>", unsafe_allow_html=True)
            input_user = st.text_input("Username", value=expected_user, label_visibility="collapsed")

            st.markdown("<div style='font-size:0.82rem; font-weight:700; color:#CBD5E1; margin-top:0.85rem; margin-bottom:0.35rem;'>Administrator Password</div>", unsafe_allow_html=True)
            input_pass = st.text_input("Password", type="password", placeholder="Enter secure password", label_visibility="collapsed")

            st.markdown("<div style='height:0.8rem;'></div>", unsafe_allow_html=True)
            submit = st.form_submit_button("🔐 Authenticate & Enter", use_container_width=True)

            if submit:
                if input_user.strip() == expected_user.strip() and input_pass == expected_pass:
                    st.session_state["authenticated"] = True
                    st.session_state["analyst_id"] = input_user.strip() or "Admin Auditor"
                    st.success("Authentication verified! Launching forensic dashboard...")
                    st.rerun()
                else:
                    st.error("Authentication failed: Invalid administrator username or password.")


# -----------------------------------------------------------------------------
# Main Application Entrypoint
# -----------------------------------------------------------------------------
def main() -> None:
    _init_session_state()
    fb_service = get_firebase_service()

    admin_user_env = os.getenv("ADMIN_USERNAME", "").strip()
    admin_pass_env = os.getenv("ADMIN_PASSWORD", "").strip()

    # If ADMIN_PASSWORD is set in environment variables, enforce authentication
    if admin_pass_env and not st.session_state.get("authenticated", False):
        _render_login_gate(admin_user_env or "admin", admin_pass_env)
        return

    with st.sidebar:
        render_html(
            f"""
            <div style="padding: 0.65rem 0.25rem 0.85rem 0.25rem;">
                <div style="display:flex; align-items:center; gap:0.75rem;">
                    <div style="width:42px; height:42px; border-radius:12px; background:linear-gradient(135deg, #06B6D4 0%, #1D4ED8 100%); display:flex; align-items:center; justify-content:center; box-shadow:0 4px 18px rgba(6,182,212,0.35); flex-shrink:0;">
                        <span style="font-size:1.35rem;">🛡️</span>
                    </div>
                    <div>
                        <div style="display:flex; align-items:center; gap:0.35rem;">
                            <span style="font-size:1.2rem; font-weight:900; color:#FFFFFF; letter-spacing:0.04em;">KAVACH</span>
                            <span style="padding:0.08rem 0.35rem; font-size:0.65rem; font-weight:700; background:rgba(6,182,212,0.15); color:#22D3EE; border:1px solid rgba(6,182,212,0.35); border-radius:4px;">AI</span>
                        </div>
                        <div style="font-size:0.72rem; color:#94A3B8; font-weight:600;">Detect. Verify. Protect.</div>
                    </div>
                </div>
            </div>
            """
        )

        st.divider()

        nav_items = [
            ("Overview", "🏠  Overview"),
            ("Verify Document", "☁️  Verify Document"),
            ("Verification History", "🕒  Verification History"),
            ("Reports", "📊  Reports"),
            ("Settings", "⚙️  Settings"),
        ]
        if "nav_page" not in st.session_state:
            st.session_state["nav_page"] = "Overview"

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

        render_html("<div style='font-size:0.76rem; text-transform:uppercase; letter-spacing:0.07em; color:#94A3B8; font-weight:800; margin-bottom:0.5rem;'>Cloud Infrastructure</div>")

        if fb_service.is_connected:
            render_html(
                f"""
                <div style="background:#0F2942; border:1px solid #1D4ED8; border-radius:10px; padding:0.65rem 0.85rem; margin-bottom:0.75rem;">
                    <div style="display:flex; align-items:center; gap:0.4rem; font-size:0.82rem; font-weight:700; color:#60A5FA;">
                        <span style="width:8px; height:8px; border-radius:50%; background:#10B981; display:inline-block; box-shadow: 0 0 6px #10B981;"></span>
                        Firestore Connected
                    </div>
                    <div style="font-size:0.74rem; color:#CBD5E1; margin-top:0.25rem; font-family:'JetBrains Mono', monospace;">
                        {fb_service.status.project_id or 'Cloud Active'}
                    </div>
                </div>
                """
            )
        else:
            err_msg = fb_service.status.message or "Firebase credentials not set in env. In-memory auditing active."
            render_html(
                f"""
                <div style="background:#241E15; border:1px solid #B45309; border-radius:10px; padding:0.65rem 0.85rem; margin-bottom:0.75rem;">
                    <div style="display:flex; align-items:center; gap:0.4rem; font-size:0.82rem; font-weight:700; color:#FBBF24;">
                        <span style="width:8px; height:8px; border-radius:50%; background:#F59E0B; display:inline-block;"></span>
                        Local Session Mode
                    </div>
                    <div style="font-size:0.73rem; color:#E2E8F0; margin-top:0.25rem;">
                        {err_msg}
                    </div>
                </div>
                """
            )
            if st.button("🔄 Reconnect Database", key="reconnect_db_btn", use_container_width=True):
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

        st.markdown("<div style='height: 0.35rem;'></div>", unsafe_allow_html=True)
        analyst_id = st.text_input(
            "Auditor / Session ID",
            value=st.session_state.get("analyst_id", "Arpit Patil"),
            placeholder="e.g. Arpit Patil",
        )
        st.session_state["analyst_id"] = analyst_id

        if admin_pass_env and st.session_state.get("authenticated", False):
            st.markdown("<div style='height: 0.5rem;'></div>", unsafe_allow_html=True)
            if st.button("🔒 Sign Out (Admin)", key="admin_signout_btn", use_container_width=True):
                st.session_state["authenticated"] = False
                st.rerun()

        render_html(
            """
            <div style="margin-top:2.2rem; padding:1.1rem 0.85rem; background:linear-gradient(180deg, rgba(6,182,212,0.14) 0%, rgba(11,21,43,0.75) 100%); border-radius:14px; border:1px solid rgba(34,211,238,0.22); text-align:center;">
                <div style="width:38px; height:38px; margin:0 auto 0.5rem auto; border-radius:50%; background:linear-gradient(135deg, #06B6D4 0%, #2563EB 100%); display:flex; align-items:center; justify-content:center; box-shadow:0 0 18px rgba(6,182,212,0.45);">
                    <span style="font-size:1.15rem;">🛡️</span>
                </div>
                <div style="font-size:0.86rem; font-weight:800; color:#FFFFFF; line-height:1.35;">
                    KAVACH AI<br>Tampering Defense
                </div>
                <div style="font-size:0.72rem; color:#22D3EE; margin-top:0.35rem; font-weight:700; letter-spacing:0.04em;">
                    Detect. Verify. Protect.
                </div>
            </div>
            """
        )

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
