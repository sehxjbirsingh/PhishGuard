import io
import csv
import re
import html as html_lib
import datetime
from email.utils import parseaddr
import pandas as pd
import streamlit as st

from detector import analyze, get_model_metrics
from gmail_sync import (
    get_connection,
    verify_gmail_credentials,
    fetch_live_gmail,
    replace_inbox_with_top_50,
    get_inbox_stats_and_rows,
    save_account_standalone,
    get_saved_account_standalone,
    clear_account_standalone,
)

st.set_page_config(
    page_title="PhishGuard — Gmail Security Console",
    page_icon=":material/shield:",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# ------------------------------------------------------------------------------
# Design System CSS (Tokens, Base, Layout, Components, Screens, Responsive)
# ------------------------------------------------------------------------------
st.markdown(
    """
    <style>
      @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500;600&display=swap');

      /* 1. Tokens */
      :root {
        /* Isometric Graphite: layered graphite slabs, steel-teal accent */
        --bg: #14161A;
        --surface: #1E2126;
        --subtle: #262A30;
        --border: #31363D;
        --border-strong: #434951;
        --text: #E8EAED;
        --text-secondary: #AEB4BD;
        --text-muted: #8A919B;
        --text-dim: #5F666F;
        --accent: #5FD4C4;
        --accent-hover: #46BFAE;
        --accent-soft: rgba(95, 212, 196, 0.10);
        --accent-border: rgba(95, 212, 196, 0.32);
        --on-accent: #0E1714;

        --danger: #F87171;
        --danger-bg: rgba(248, 113, 113, 0.10);
        --danger-border: rgba(248, 113, 113, 0.34);
        --warning: #FBBF24;
        --warning-bg: rgba(251, 191, 36, 0.10);
        --warning-border: rgba(251, 191, 36, 0.34);
        --safe: #4ADE80;
        --safe-bg: rgba(74, 222, 128, 0.09);
        --safe-border: rgba(74, 222, 128, 0.30);

        --font-sans: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
        --font-mono: 'JetBrains Mono', ui-monospace, SFMono-Regular, Menlo, monospace;

        --radius-ctrl: 6px;
        --radius-card: 8px;
        /* Isometric extrusion: hard, unblurred offset = slab thickness */
        --iso-depth: #0A0B0D;
        --iso-edge: #2B3037;
        --shadow-sm: 4px 4px 0 var(--iso-depth);
        --shadow-iso: 1px 1px 0 var(--iso-edge), 2px 2px 0 var(--iso-edge), 6px 6px 0 var(--iso-depth);
        --shadow-iso-sm: 1px 1px 0 var(--iso-edge), 3px 3px 0 var(--iso-depth);

        --sp-1: 8px;
        --sp-2: 16px;
        --sp-3: 24px;
        --sp-4: 32px;
      }

      /* 2. Base */
      html, body, .stApp {
        background-color: var(--bg) !important;
        color: var(--text) !important;
        font-family: var(--font-sans) !important;
      }

      .stApp * {
        font-variant-numeric: tabular-nums;
      }

      code, pre, .pg-mono {
        font-family: var(--font-mono) !important;
      }

      /* Hide Streamlit chrome */
      #MainMenu,
      footer,
      header[data-testid="stHeader"] [data-testid="stToolbar"],
      [data-testid="stDecoration"],
      [data-testid="stStatusWidget"] {
        display: none !important;
        visibility: hidden !important;
      }

      header[data-testid="stHeader"] {
        background: transparent !important;
        height: 0 !important;
        min-height: 0 !important;
      }

      /* 3. Layout */
      .block-container {
        max-width: 1200px !important;
        margin: 0 auto !important;
        padding: 24px 32px 48px 32px !important;
      }

      /* 4. Components */
      /* Tabs: text tabs with 2px accent underline, no pill fill */
      [data-baseweb="tab-list"] {
        gap: 24px !important;
        border-bottom: 1px solid var(--border) !important;
        background: transparent !important;
        padding-bottom: 0 !important;
        margin-bottom: 24px !important;
      }

      [data-baseweb="tab"] {
        background: transparent !important;
        border: none !important;
        border-bottom: 2px solid transparent !important;
        padding: 10px 2px !important;
        margin-bottom: -1px !important;
        color: var(--text-secondary) !important;
        font-size: 14px !important;
        font-weight: 500 !important;
        border-radius: 0 !important;
        transition: color 150ms ease, border-color 150ms ease !important;
      }

      [data-baseweb="tab"]:hover {
        color: var(--text) !important;
      }

      [data-baseweb="tab"][aria-selected="true"] {
        color: var(--accent) !important;
        font-weight: 600 !important;
        border-bottom: 2px solid var(--accent) !important;
      }

      [data-baseweb="tab-highlight"],
      [data-baseweb="tab-border"] {
        display: none !important;
      }

      /* Buttons: 40px height, 8px radius, no transforms */
      .stButton > button,
      .stFormSubmitButton > button,
      .stDownloadButton > button {
        min-height: 40px !important;
        height: 40px !important;
        border-radius: var(--radius-ctrl) !important;
        font-family: var(--font-sans) !important;
        font-size: 14px !important;
        font-weight: 500 !important;
        padding: 0 16px !important;
        box-shadow: none !important;
        transform: none !important;
        transition: background-color 150ms ease, border-color 150ms ease, color 150ms ease !important;
      }

      .stButton > button:focus-visible,
      .stFormSubmitButton > button:focus-visible,
      .stDownloadButton > button:focus-visible {
        outline: 2px solid var(--accent) !important;
        outline-offset: 2px !important;
      }

      .stButton > button[kind="primary"],
      .stFormSubmitButton > button[kind="primary"],
      .stFormSubmitButton > button[kind="primaryFormSubmit"],
      [data-testid="stBaseButton-primaryFormSubmit"] {
        background-color: var(--accent) !important;
        border: 1px solid var(--accent) !important;
        color: var(--on-accent) !important;
      }

      .stButton > button[kind="primary"]:hover,
      .stButton > button[kind="primary"]:active,
      .stButton > button[kind="primary"]:focus,
      .stFormSubmitButton > button[kind="primary"]:hover,
      .stFormSubmitButton > button[kind="primary"]:active,
      .stFormSubmitButton > button[kind="primary"]:focus,
      .stFormSubmitButton > button[kind="primaryFormSubmit"]:hover,
      .stFormSubmitButton > button[kind="primaryFormSubmit"]:active,
      .stFormSubmitButton > button[kind="primaryFormSubmit"]:focus,
      [data-testid="stBaseButton-primaryFormSubmit"]:hover,
      [data-testid="stBaseButton-primaryFormSubmit"]:active,
      [data-testid="stBaseButton-primaryFormSubmit"]:focus {
        background-color: var(--accent-hover) !important;
        border-color: var(--accent-hover) !important;
        color: var(--on-accent) !important;
      }

      .stButton > button[kind="primary"]:disabled,
      .stFormSubmitButton > button[kind="primary"]:disabled {
        background-color: var(--subtle) !important;
        border: 1px solid var(--border) !important;
        color: var(--text-dim) !important;
        cursor: not-allowed !important;
      }

      .stButton > button[kind="secondary"],
      .stDownloadButton > button {
        background-color: var(--surface) !important;
        border: 1px solid var(--border-strong) !important;
        color: var(--text) !important;
      }

      .stButton > button[kind="secondary"]:hover,
      .stDownloadButton > button:hover {
        background-color: var(--subtle) !important;
        border-color: var(--border-strong) !important;
      }

      .stButton > button[kind="tertiary"] {
        background: transparent !important;
        border: 1px solid transparent !important;
        color: var(--text-secondary) !important;
        padding: 0 10px !important;
      }

      .stButton > button[kind="tertiary"]:hover {
        background-color: var(--subtle) !important;
        color: var(--text) !important;
      }

      /* Inputs & Selectbox */
      .stTextInput input {
        min-height: 40px !important;
      }

      [data-testid="stTextInputRootElement"],
      [data-baseweb="input"],
      [data-baseweb="base-input"],
      [data-baseweb="select"] > div {
        min-height: 40px !important;
        border-radius: var(--radius-ctrl) !important;
        border: 1px solid var(--border-strong) !important;
        background-color: var(--surface) !important;
        box-shadow: none !important;
        font-size: 14px !important;
        transition: border-color 150ms ease, box-shadow 150ms ease !important;
      }

      [data-testid="stTextInputRootElement"] > div,
      [data-baseweb="input"] > div {
        border: none !important;
        background: transparent !important;
      }

      [data-testid="stTextInputRootElement"]:focus-within,
      [data-baseweb="input"]:focus-within,
      [data-baseweb="base-input"]:focus-within,
      [data-baseweb="select"] > div:focus-within {
        border-color: var(--accent) !important;
        box-shadow: 0 0 0 3px rgba(95, 212, 196, 0.18) !important;
      }

      /* Segmented control polish */
      [data-testid="stButtonGroup"] > div,
      [data-baseweb="button-group"] {
        background-color: var(--subtle) !important;
        border: 1px solid var(--border) !important;
        border-radius: 9999px !important;
        padding: 3px !important;
        gap: 2px !important;
      }

      [data-testid="stButtonGroup"] button,
      [data-baseweb="button-group"] button {
        border-radius: 9999px !important;
        min-height: 32px !important;
        height: 32px !important;
        font-size: 13px !important;
        font-weight: 500 !important;
        border: none !important;
        background: transparent !important;
        color: var(--text-secondary) !important;
        padding: 0 12px !important;
        transition: background-color 150ms ease, color 150ms ease !important;
      }

      [data-testid="stButtonGroup"] button[aria-pressed="true"],
      [data-testid="stButtonGroup"] button[kind="segmented_controlActive"],
      [data-testid="stButtonGroup"] button[kind="pillsActive"],
      [data-baseweb="button-group"] button[aria-pressed="true"] {
        background-color: var(--surface) !important;
        color: var(--text) !important;
        font-weight: 600 !important;
        box-shadow: var(--shadow-sm) !important;
      }

      /* Styled container borders */
      [data-testid="stVerticalBlockBorderWrapper"] {
        background-color: var(--surface) !important;
        border-color: var(--border) !important;
        border-radius: var(--radius-card) !important;
        box-shadow: var(--shadow-sm) !important;
      }

      /* Dataframe clean table look */
      [data-testid="stDataFrame"] {
        border: 1px solid var(--border) !important;
        border-radius: var(--radius-card) !important;
        background-color: var(--surface) !important;
        box-shadow: var(--shadow-sm) !important;
        overflow: hidden !important;
      }

      /* Reusable Badges & Icons */
      .pg-icon {
        display: inline-flex;
        align-items: center;
        justify-content: center;
        vertical-align: middle;
        flex-shrink: 0;
      }

      .pg-badge {
        display: inline-flex;
        align-items: center;
        gap: 5px;
        padding: 3px 9px;
        border-radius: 6px;
        font-size: 12px;
        font-weight: 600;
        line-height: 1.2;
        letter-spacing: 0.01em;
      }

      .pg-badge-danger {
        color: var(--danger);
        background-color: var(--danger-bg);
        border: 1px solid var(--danger-border);
      }

      .pg-badge-warning {
        color: var(--warning);
        background-color: var(--warning-bg);
        border: 1px solid var(--warning-border);
      }

      .pg-badge-safe {
        color: var(--safe);
        background-color: var(--safe-bg);
        border: 1px solid var(--safe-border);
      }

      .pg-badge-neutral {
        color: var(--text-secondary);
        background-color: var(--subtle);
        border: 1px solid var(--border);
      }

      /* Stat Strip (single horizontal card split into 4 segments) */
      .pg-stat-strip {
        display: grid;
        grid-template-columns: repeat(4, minmax(0, 1fr));
        background-color: var(--surface);
        border: 1px solid var(--border);
        border-radius: var(--radius-card);
        box-shadow: var(--shadow-sm);
        overflow: hidden;
        margin: 8px 0 24px 0;
      }

      .pg-stat-cell {
        padding: 20px 24px;
        border-right: 1px solid var(--border);
        display: flex;
        flex-direction: column;
        gap: 4px;
      }

      .pg-stat-cell:last-child {
        border-right: none;
      }

      .pg-stat-cell.is-highlight {
        background-color: var(--subtle);
      }

      .pg-stat-cell.is-danger-tint {
        background-color: var(--danger-bg);
      }

      .pg-stat-cell.is-warning-tint {
        background-color: var(--warning-bg);
      }

      .pg-stat-label {
        font-size: 12px;
        font-weight: 500;
        text-transform: uppercase;
        letter-spacing: 0.04em;
        color: var(--text-muted);
      }

      .pg-stat-value {
        font-size: 40px;
        font-weight: 600;
        line-height: 1.08;
        letter-spacing: -0.02em;
        color: var(--text);
        margin: 4px 0 2px 0;
      }

      .pg-stat-value.is-danger { color: var(--danger); }
      .pg-stat-value.is-warning { color: var(--warning); }
      .pg-stat-value.is-safe { color: var(--safe); }
      .pg-stat-value.is-accent { color: var(--accent); }

      .pg-stat-caption {
        font-size: 12px;
        color: var(--text-muted);
        line-height: 1.35;
      }

      .pg-stat-caption.is-mono {
        font-family: var(--font-mono);
      }

      /* 5. Screens */
      /* Screen 1: Login */
      .st-key-pg_login_wrap {
        max-width: 420px !important;
        margin: 32px auto 0 auto !important;
      }

      .st-key-pg_login_wrap [data-baseweb="base-input"],
      .st-key-pg_login_wrap [data-baseweb="input"],
      .st-key-pg_login_wrap .stTextInput input {
        min-height: 44px !important;
        height: 44px !important;
      }

      .pg-login-brand {
        display: flex;
        flex-direction: column;
        align-items: center;
        text-align: center;
        margin-bottom: 16px;
      }

      .pg-shield-mark {
        width: 36px;
        height: 36px;
        border-radius: 9px;
        background-color: var(--accent);
        color: var(--on-accent);
        display: inline-flex;
        align-items: center;
        justify-content: center;
        margin-bottom: 10px;
      }

      .pg-login-wordmark {
        font-size: 20px;
        font-weight: 600;
        color: var(--text);
        letter-spacing: -0.02em;
        line-height: 1.25;
        margin: 0 0 6px 0;
      }

      .pg-login-prop {
        font-size: 14px;
        color: var(--text-secondary);
        margin: 0;
        line-height: 1.45;
      }

      .pg-helper-text {
        font-size: 12px;
        color: var(--text-muted);
        margin: -4px 0 12px 0;
        line-height: 1.45;
      }

      .pg-helper-text a {
        color: var(--accent);
        font-weight: 500;
        text-decoration: underline;
        text-underline-offset: 2px;
      }

      .pg-inline-error {
        display: flex;
        align-items: flex-start;
        gap: 8px;
        margin: 8px 0 4px 0;
        padding: 10px 12px;
        border-radius: var(--radius-ctrl);
        background-color: var(--danger-bg);
        border: 1px solid var(--danger-border);
        color: var(--danger);
        font-size: 13px;
        line-height: 1.4;
      }

      .pg-trust-note {
        text-align: center;
        font-size: 12px;
        color: var(--text-muted);
        margin-top: 10px;
        display: flex;
        align-items: center;
        justify-content: center;
        gap: 6px;
      }

      /* Screen 2: Inbox Header Bar */
      .pg-topbar-left {
        display: flex;
        align-items: center;
        gap: 10px;
        min-height: 44px;
        flex-wrap: wrap;
      }

      .pg-logo-sm {
        width: 28px;
        height: 28px;
        border-radius: 7px;
        background-color: var(--accent);
        color: var(--on-accent);
        display: inline-flex;
        align-items: center;
        justify-content: center;
      }

      .pg-brand-name {
        font-size: 16px;
        font-weight: 600;
        color: var(--text);
        letter-spacing: -0.01em;
      }

      .pg-account-mono {
        font-family: var(--font-mono);
        font-size: 13px;
        color: var(--text-muted);
        padding-left: 8px;
        border-left: 1px solid var(--border);
      }

      .pg-sync-status {
        display: inline-flex;
        align-items: center;
        justify-content: flex-end;
        gap: 7px;
        font-size: 12px;
        color: var(--text-secondary);
        min-height: 40px;
        width: 100%;
        white-space: nowrap;
      }

      .pg-sync-dot {
        width: 6px;
        height: 6px;
        border-radius: 50%;
        background-color: var(--safe);
        display: inline-block;
        animation: pgPulse 2.4s ease-in-out infinite;
      }

      @keyframes pgPulse {
        0%, 100% { opacity: 1; box-shadow: 0 0 0 0 rgba(74, 222, 128, 0.45); }
        50% { opacity: 0.7; box-shadow: 0 0 0 4px rgba(74, 222, 128, 0); }
      }

      /* Attention bar button */
      .st-key-pg_attention_btn .stButton > button,
      .st-key-pg_attention_btn button[kind="secondary"] {
        width: 100% !important;
        min-height: 36px !important;
        height: 36px !important;
        background-color: var(--warning-bg) !important;
        border: 1px solid var(--warning-border) !important;
        color: var(--warning) !important;
        justify-content: space-between !important;
        font-size: 13px !important;
        font-weight: 600 !important;
        padding: 0 16px !important;
        margin-bottom: 4px !important;
      }

      .st-key-pg_attention_btn .stButton > button:hover,
      .st-key-pg_attention_btn button[kind="secondary"]:hover {
        background-color: rgba(251, 191, 36, 0.16) !important;
        border-color: var(--warning-border) !important;
      }

      /* Search input icon padding */
      .st-key-pg_inbox_search [data-testid="stTextInputRootElement"],
      .st-key-pg_inbox_search [data-baseweb="input"] {
        padding-left: 34px !important;
        position: relative !important;
      }

      .st-key-pg_inbox_search [data-testid="stTextInputRootElement"]::before,
      .st-key-pg_inbox_search [data-baseweb="input"]::before {
        content: "";
        position: absolute;
        left: 11px;
        top: 50%;
        transform: translateY(-50%);
        width: 15px;
        height: 15px;
        background-color: var(--text-muted);
        -webkit-mask: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='black' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'%3E%3Ccircle cx='11' cy='11' r='8'/%3E%3Cpath d='m21 21-4.3-4.3'/%3E%3C/svg%3E") no-repeat center / contain;
        mask: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='black' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'%3E%3Ccircle cx='11' cy='11' r='8'/%3E%3Cpath d='m21 21-4.3-4.3'/%3E%3C/svg%3E") no-repeat center / contain;
        pointer-events: none;
        z-index: 2;
      }

      .st-key-pg_sync_btn button,
      .st-key-pg_logout_btn button {
        white-space: nowrap !important;
      }

      /* Inspect Section */
      .pg-section-head {
        margin: 24px 0 12px 0;
      }

      .pg-section-head .pg-section-title {
        font-size: 20px !important;
        font-weight: 600 !important;
        color: var(--text) !important;
        letter-spacing: -0.01em !important;
        line-height: 1.3 !important;
        margin: 0 0 4px 0 !important;
      }

      .pg-section-head p {
        font-size: 13px;
        color: var(--text-muted);
        margin: 0;
      }

      .pg-detail-top {
        display: flex;
        align-items: flex-start;
        justify-content: space-between;
        gap: 16px;
        padding-bottom: 16px;
        border-bottom: 1px solid var(--border);
        margin-bottom: 16px;
        flex-wrap: wrap;
      }

      .pg-detail-subject {
        font-size: 18px;
        font-weight: 600;
        color: var(--text);
        line-height: 1.35;
        margin: 0;
        flex: 1 1 320px;
      }

      .pg-detail-status-wrap {
        display: flex;
        align-items: center;
        gap: 12px;
      }

      .pg-risk-meter-box {
        display: flex;
        flex-direction: column;
        align-items: flex-end;
        gap: 4px;
        min-width: 96px;
      }

      .pg-risk-score-txt {
        font-family: var(--font-mono);
        font-size: 12px;
        font-weight: 600;
        color: var(--text-secondary);
      }

      .pg-risk-track {
        width: 96px;
        height: 5px;
        background-color: var(--subtle);
        border-radius: 9999px;
        overflow: hidden;
      }

      .pg-risk-fill {
        height: 100%;
        border-radius: 9999px;
      }

      .pg-meta-grid {
        display: grid;
        grid-template-columns: repeat(2, minmax(0, 1fr));
        gap: 12px 24px;
        margin-bottom: 16px;
      }

      .pg-meta-item-full {
        grid-column: 1 / -1;
      }

      .pg-meta-lbl {
        font-size: 12px;
        font-weight: 500;
        text-transform: uppercase;
        letter-spacing: 0.04em;
        color: var(--text-muted);
        margin-bottom: 3px;
      }

      .pg-meta-val {
        font-size: 14px;
        color: var(--text);
        word-break: break-word;
      }

      .pg-chip-row {
        display: flex;
        flex-wrap: wrap;
        gap: 6px;
        margin-top: 6px;
      }

      .pg-chip {
        display: inline-block;
        font-family: var(--font-mono);
        font-size: 12px;
        color: var(--text-secondary);
        background-color: var(--subtle);
        border: 1px solid var(--border);
        border-radius: 6px;
        padding: 2px 8px;
      }

      .pg-body-panel {
        background-color: var(--subtle);
        border: 1px solid var(--border);
        border-radius: var(--radius-ctrl);
        padding: 14px 16px;
        font-size: 14px;
        line-height: 1.6;
        color: var(--text);
        max-height: 220px;
        overflow-y: auto;
        white-space: pre-wrap;
        word-break: break-word;
        margin-bottom: 16px;
      }

      .pg-empty-body {
        background-color: var(--subtle);
        border: 1px dashed var(--border-strong);
        border-radius: var(--radius-ctrl);
        padding: 24px 16px;
        text-align: center;
        font-size: 13px;
        color: var(--text-muted);
        margin-bottom: 16px;
      }

      /* Inspect Action Buttons */
      [class*="st-key-d_"] .stButton > button,
      [class*="st-key-d_"] button[kind="tertiary"] {
        background: transparent !important;
        border: 1px solid transparent !important;
        color: var(--danger) !important;
        padding: 0 10px !important;
      }

      [class*="st-key-d_"] .stButton > button:hover,
      [class*="st-key-d_"] button[kind="tertiary"]:hover {
        background-color: var(--danger-bg) !important;
        color: var(--danger) !important;
      }

      [class*="st-key-q_"] .stButton > button,
      [class*="st-key-q_"] button[kind="secondary"] {
        background-color: var(--surface) !important;
        border: 1px solid var(--danger-border) !important;
        color: var(--danger) !important;
      }

      [class*="st-key-q_"] .stButton > button:hover,
      [class*="st-key-q_"] button[kind="secondary"]:hover {
        background-color: var(--danger-bg) !important;
        border-color: var(--danger-border) !important;
      }

      /* Screen 3: Model Accuracy */
      .pg-eval-header {
        margin-bottom: 16px;
      }

      .pg-eyebrow-row {
        display: flex;
        align-items: center;
        gap: 6px;
        margin-bottom: 8px;
      }

      .pg-eyebrow {
        font-size: 11px;
        font-weight: 600;
        text-transform: uppercase;
        letter-spacing: 0.06em;
        color: var(--accent);
        background-color: var(--accent-soft);
        border: 1px solid var(--accent-border);
        padding: 2px 8px;
        border-radius: 5px;
      }

      .pg-eval-title {
        font-size: 28px;
        font-weight: 600;
        letter-spacing: -0.02em;
        color: var(--text);
        margin: 0 0 4px 0;
        line-height: 1.2;
      }

      .pg-eval-sub {
        font-size: 14px;
        color: var(--text-secondary);
        margin: 0;
      }

      .pg-panel-title {
        font-size: 16px;
        font-weight: 600;
        color: var(--text);
        margin: 0 0 12px 0;
      }

      /* 2x2 Confusion Matrix (CSS Grid, zero stray table borders) */
      .pg-cm-grid {
        display: grid;
        grid-template-columns: 20px 74px repeat(2, minmax(0, 1fr));
        gap: 8px;
        align-items: center;
      }

      .pg-cm-axis-top {
        grid-column: 3 / 5;
        font-size: 11px;
        font-weight: 600;
        text-transform: uppercase;
        letter-spacing: 0.05em;
        color: var(--text-muted);
        text-align: center;
      }

      .pg-cm-axis-side {
        grid-column: 1;
        grid-row: 3 / 5;
        display: flex;
        align-items: center;
        justify-content: center;
        height: 100%;
        font-size: 11px;
        font-weight: 600;
        text-transform: uppercase;
        letter-spacing: 0.05em;
        color: var(--text-muted);
        writing-mode: vertical-rl;
        transform: rotate(180deg);
      }

      .pg-cm-col-lbl {
        font-size: 12px;
        font-weight: 500;
        color: var(--text-secondary);
        text-align: center;
        padding-bottom: 2px;
      }

      .pg-cm-row-lbl {
        font-size: 12px;
        font-weight: 500;
        color: var(--text-secondary);
        text-align: right;
        padding-right: 6px;
        white-space: nowrap;
      }

      .pg-cm-cell {
        border-radius: 10px;
        padding: 18px 12px;
        text-align: center;
        border: 1px solid var(--border);
        background-color: var(--subtle);
      }

      .pg-cm-cell.is-correct {
        background-color: var(--safe-bg);
        border-color: var(--safe-border);
      }

      .pg-cm-cell.is-warn {
        background-color: var(--warning-bg);
        border-color: var(--warning-border);
      }

      .pg-cm-cell.is-err {
        background-color: var(--danger-bg);
        border-color: var(--danger-border);
      }

      .pg-cm-num {
        font-size: 28px;
        font-weight: 600;
        line-height: 1.1;
        color: var(--text);
        letter-spacing: -0.02em;
      }

      .pg-cm-lbl {
        font-size: 12px;
        color: var(--text-secondary);
        margin-top: 4px;
      }

      /* Dropzone & Custom CSV Banner */
      .pg-csv-banner {
        display: flex;
        align-items: center;
        justify-content: space-between;
        padding: 10px 14px;
        border-radius: var(--radius-ctrl);
        background-color: var(--accent-soft);
        border: 1px solid var(--accent-border);
        color: var(--accent);
        font-size: 13px;
        font-weight: 500;
        margin-bottom: 12px;
      }

      .pg-dropzone-head {
        display: flex;
        align-items: center;
        justify-content: space-between;
        flex-wrap: wrap;
        gap: 8px;
        margin-bottom: 10px;
      }

      .pg-dropzone-title {
        display: inline-flex;
        align-items: center;
        gap: 6px;
        font-size: 13px;
        font-weight: 500;
        color: var(--text-secondary);
        margin: 0;
      }

      [data-testid="stFileUploaderDropzone"] {
        background-color: var(--subtle) !important;
        border: 1px dashed var(--border-strong) !important;
        border-radius: var(--radius-ctrl) !important;
      }

      /* Horizontal Signal Bars */
      .pg-signal-list {
        display: flex;
        flex-direction: column;
        gap: 8px;
        margin-top: 8px;
      }

      .pg-signal-row {
        display: grid;
        grid-template-columns: 112px 1fr 56px;
        align-items: center;
        gap: 10px;
      }

      .pg-signal-word {
        font-family: var(--font-mono);
        font-size: 12px;
        color: var(--text);
        overflow: hidden;
        text-overflow: ellipsis;
        white-space: nowrap;
      }

      .pg-signal-track {
        height: 6px;
        background-color: var(--subtle);
        border-radius: 9999px;
        overflow: hidden;
      }

      .pg-signal-bar {
        height: 100%;
        background-color: var(--accent);
        border-radius: 9999px;
      }

      .pg-signal-val {
        font-family: var(--font-mono);
        font-size: 12px;
        color: var(--text-muted);
        text-align: right;
      }


      /* 7. Isometric Graphite layer */
      .stApp {
        background-color: var(--bg) !important;
        background-image:
          repeating-linear-gradient(30deg, transparent 0 27px, rgba(255, 255, 255, 0.022) 27px 28px),
          repeating-linear-gradient(150deg, transparent 0 27px, rgba(255, 255, 255, 0.022) 27px 28px),
          radial-gradient(ellipse at 50% -10%, rgba(95, 212, 196, 0.06), transparent 60%) !important;
        background-attachment: fixed !important;
      }

      [data-testid="stWidgetLabel"] p,
      .stTextInput label, .stSelectbox label {
        color: var(--text-secondary) !important;
      }

      .stTextInput input,
      [data-baseweb="select"] * {
        color: var(--text) !important;
      }

      .stTextInput input::placeholder {
        color: var(--text-dim) !important;
      }

      [data-baseweb="popover"] ul,
      [data-baseweb="menu"] {
        background-color: var(--surface) !important;
        border: 1px solid var(--border-strong) !important;
      }

      [data-baseweb="menu"] li:hover,
      [data-baseweb="menu"] [aria-selected="true"] {
        background-color: var(--subtle) !important;
      }

      /* Extruded slabs: cards, stat strip, tables */
      [data-testid="stVerticalBlockBorderWrapper"],
      .pg-stat-strip,
      [data-testid="stDataFrame"] {
        box-shadow: var(--shadow-iso) !important;
        border-top-color: var(--border-strong) !important;
        border-left-color: var(--border-strong) !important;
      }

      .pg-stat-cell {
        position: relative;
      }

      .pg-stat-cell::before {
        content: "";
        position: absolute;
        top: 16px;
        right: 16px;
        width: 9px;
        height: 9px;
        transform: rotate(45deg) skew(-12deg, -12deg);
        border: 1px solid var(--border-strong);
        background: linear-gradient(135deg, var(--subtle), transparent);
        opacity: 0.8;
      }

      .pg-stat-value {
        font-family: var(--font-mono);
        letter-spacing: -0.03em;
      }

      .pg-stat-value.is-accent {
        text-shadow: 2px 2px 0 var(--iso-depth);
      }

      /* Buttons press into the surface */
      .stButton > button[kind="primary"],
      .stButton > button[kind="secondary"],
      .stFormSubmitButton > button,
      .stDownloadButton > button,
      [data-testid="stBaseButton-primaryFormSubmit"] {
        box-shadow: var(--shadow-iso-sm) !important;
        transition: background-color 150ms ease, border-color 150ms ease, color 150ms ease,
                    transform 90ms ease, box-shadow 90ms ease !important;
      }

      .stButton > button[kind="primary"],
      .stFormSubmitButton > button,
      [data-testid="stBaseButton-primaryFormSubmit"] {
        box-shadow: 1px 1px 0 #2E8F82, 3px 3px 0 #1B5A52 !important;
      }

      .stButton > button[kind="primary"]:active,
      .stButton > button[kind="secondary"]:active,
      .stFormSubmitButton > button:active,
      .stDownloadButton > button:active,
      [data-testid="stBaseButton-primaryFormSubmit"]:active {
        transform: translate(3px, 3px) !important;
        box-shadow: 0 0 0 transparent !important;
      }

      /* Logo marks as isometric blocks */
      .pg-shield-mark,
      .pg-logo-sm {
        box-shadow: 1px 1px 0 #2E8F82, 2px 2px 0 #2E8F82, 4px 4px 0 #1B5A52;
      }

      .pg-shield-mark { border-radius: 6px; }
      .pg-logo-sm { border-radius: 5px; }

      /* Tabs: slab underline */
      [data-baseweb="tab"][aria-selected="true"] {
        border-bottom: 3px solid var(--accent) !important;
        text-shadow: 0 0 12px rgba(95, 212, 196, 0.25);
      }

      /* Segmented control: raised active tile */
      [data-testid="stButtonGroup"] button[aria-pressed="true"],
      [data-testid="stButtonGroup"] button[kind="segmented_controlActive"],
      [data-testid="stButtonGroup"] button[kind="pillsActive"],
      [data-baseweb="button-group"] button[aria-pressed="true"] {
        background-color: var(--border-strong) !important;
        box-shadow: 2px 2px 0 var(--iso-depth) !important;
      }

      /* Confusion matrix cells as raised tiles */
      .pg-cm-cell {
        box-shadow: 3px 3px 0 var(--iso-depth);
        border-radius: 6px;
      }

      .pg-cm-num { font-family: var(--font-mono); }

      /* Bars as flat isometric beams */
      .pg-signal-track,
      .pg-risk-track {
        border-radius: 2px;
        box-shadow: inset 1px 1px 0 var(--iso-depth);
      }

      .pg-signal-bar,
      .pg-risk-fill {
        border-radius: 2px;
        background-image: linear-gradient(180deg, rgba(255, 255, 255, 0.18), transparent 55%);
      }

      .pg-chip,
      .pg-badge {
        box-shadow: 2px 2px 0 var(--iso-depth);
      }

      .pg-body-panel {
        box-shadow: inset 2px 2px 0 var(--iso-depth);
      }

      ::-webkit-scrollbar { width: 10px; height: 10px; }
      ::-webkit-scrollbar-track { background: var(--bg); }
      ::-webkit-scrollbar-thumb { background: var(--border-strong); border-radius: 2px; }

      /* 6. Responsive */
      @media (max-width: 768px) {
        .block-container {
          padding: 16px 16px 36px 16px !important;
        }
        .pg-stat-strip {
          grid-template-columns: repeat(2, minmax(0, 1fr));
        }
        .pg-stat-cell {
          border-bottom: 1px solid var(--border);
          padding: 16px;
        }
        .pg-stat-cell:nth-child(2n) {
          border-right: none;
        }
        .pg-stat-cell:nth-last-child(-n+2) {
          border-bottom: none;
        }
        .pg-stat-value {
          font-size: 30px;
        }
        .pg-meta-grid {
          grid-template-columns: 1fr;
        }
        .pg-sync-status {
          justify-content: flex-start;
        }
        .pg-account-mono {
          border-left: none;
          padding-left: 0;
        }
        .pg-signal-row {
          grid-template-columns: 92px 1fr 48px;
        }
      }

      @media (prefers-reduced-motion: reduce) {
        .pg-sync-dot {
          animation: none !important;
        }
        * {
          transition: none !important;
        }
        .stButton > button:active,
        .stFormSubmitButton > button:active {
          transform: none !important;
        }
      }
    </style>
    """,
    unsafe_allow_html=True,
)


# ------------------------------------------------------------------------------
# UI Helper Functions (Icons, Badges, Stat Strip)
# ------------------------------------------------------------------------------
def icon(name, size=16):
    """Return a clean Lucide-style inline SVG icon."""
    paths = {
        "shield": '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/>',
        "shield-check": '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/><path d="m9 12 2 2 4-4"/>',
        "alert": '<circle cx="12" cy="12" r="10"/><line x1="12" y1="8" x2="12" y2="12"/><line x1="12" y1="16" x2="12.01" y2="16"/>',
        "triangle": '<path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3Z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/>',
        "check": '<path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"/><polyline points="22 4 12 14.01 9 11.01"/>',
        "lock": '<rect width="18" height="11" x="3" y="11" rx="2" ry="2"/><path d="M7 11V7a5 5 0 0 1 10 0v4"/>',
        "upload": '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="17 8 12 3 7 8"/><line x1="12" y1="3" x2="12" y2="15"/>',
    }
    svg_inner = paths.get(name, paths["shield"])
    return (
        f'<span class="pg-icon" aria-hidden="true">'
        f'<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" '
        f'stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">'
        f'{svg_inner}</svg></span>'
    )


def status_badge(status):
    """Return an accessible HTML status badge with text label and icon."""
    if status == "quarantined":
        return f'<span class="pg-badge pg-badge-danger">{icon("alert", 13)}Quarantined</span>'
    if status == "review":
        return f'<span class="pg-badge pg-badge-warning">{icon("triangle", 13)}Review</span>'
    return f'<span class="pg-badge pg-badge-safe">{icon("check", 13)}Safe</span>'


def render_stat_strip(segments):
    """Render a 4-segment horizontal card divided by thin vertical dividers."""
    cells_html = []
    for seg in segments:
        val_cls = f"pg-stat-value {seg.get('value_class', '')}".strip()
        cell_cls = f"pg-stat-cell {seg.get('cell_class', '')}".strip()
        cap_cls = "pg-stat-caption is-mono" if seg.get("mono_caption") else "pg-stat-caption"
        cells_html.append(
            f'<div class="{cell_cls}">'
            f'<div class="pg-stat-label">{html_lib.escape(str(seg["label"]))}</div>'
            f'<div class="{val_cls}">{html_lib.escape(str(seg["value"]))}</div>'
            f'<div class="{cap_cls}">{html_lib.escape(str(seg["caption"]))}</div>'
            f'</div>'
        )
    st.markdown(f'<div class="pg-stat-strip">{"".join(cells_html)}</div>', unsafe_allow_html=True)


def _format_sync_hhmm(raw_ts):
    if not raw_ts or raw_ts == "Active":
        return datetime.datetime.now().strftime("%I:%M %p")
    for fmt in ("%I:%M:%S %p", "%I:%M %p"):
        try:
            return datetime.datetime.strptime(raw_ts, fmt).strftime("%I:%M %p")
        except ValueError:
            continue
    return raw_ts


def _split_sender(sender_str):
    name, addr = parseaddr(sender_str or "")
    name = (name or "").strip().strip('"')
    addr = (addr or sender_str or "").strip()
    if not name:
        name = addr.split("@")[0] if "@" in addr else addr
    return name, addr


def _format_reason_and_chips(reason_str):
    """Extract learned ML feature chips when present."""
    raw = (reason_str or "").strip()
    match = re.search(r"Supervised ML Features:\s*\[([^\]]+)\]", raw)
    if match:
        chips = [c.strip() for c in match.group(1).split(",") if c.strip()]
        detected_by = "TF-IDF + Logistic Regression"
        clean_reason = "High-weight phishing keywords identified in message"
        return detected_by, clean_reason, chips
    if "PhishTank Feed Match" in raw:
        return "PhishTank Threat Feed", raw, []
    if "Verified Authentic Platform" in raw:
        return "Verified Domain Check", raw, []
    return "TF-IDF + Logistic Regression", raw, []


# ------------------------------------------------------------------------------
# Backend Session & Sync Functions (Preserved Names & Session State Keys)
# ------------------------------------------------------------------------------
def restore_gmail_session():
    """Restore one-time Gmail session from local DB or Streamlit secrets."""
    if st.session_state.get("gmail") and st.session_state.get("gmail_password"):
        return True

    saved = get_saved_account_standalone()
    if saved:
        st.session_state["gmail"] = saved["email"]
        st.session_state["gmail_password"] = saved["app_password"]
        return True

    try:
        if "gmail" in st.secrets:
            sec_email = st.secrets["gmail"].get("address", "")
            sec_pass = st.secrets["gmail"].get("app_password", "")
            if sec_email and sec_pass:
                st.session_state["gmail"] = sec_email
                st.session_state["gmail_password"] = sec_pass.replace(" ", "")
                return True
    except Exception:
        pass

    return False


def perform_top_50_sync(email_addr, app_pass):
    live_messages = fetch_live_gmail(email_addr, app_pass, max_emails=50)
    with get_connection() as conn:
        count, threats = replace_inbox_with_top_50(conn, live_messages)
    st.session_state["last_sync_time"] = datetime.datetime.now().strftime("%I:%M:%S %p")
    return count, threats


# ------------------------------------------------------------------------------
# Screen 1: Login
# ------------------------------------------------------------------------------
def render_login_screen():
    with st.container(key="pg_login_wrap"):
        st.markdown(
            f"""
            <div class="pg-login-brand">
              <div class="pg-shield-mark">{icon("shield-check", 18)}</div>
              <div class="pg-login-wordmark" role="heading" aria-level="1">PhishGuard</div>
              <p class="pg-login-prop">Screen your latest Gmail for phishing with a supervised ML model.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )

        inline_error = None
        with st.container(border=True):
            with st.form("gmail_login_form", clear_on_submit=False, border=False):
                gmail_addr = st.text_input("Gmail address", placeholder="name@gmail.com")
                app_pass = st.text_input("Google app password", type="password", placeholder="16-character password")
                st.markdown(
                    '<p class="pg-helper-text">Create a 16-character password in '
                    '<a href="https://myaccount.google.com/apppasswords" target="_blank" rel="noopener">Google App Passwords</a> '
                    '(requires 2-Step Verification).</p>',
                    unsafe_allow_html=True,
                )
                submitted = st.form_submit_button("Connect Gmail & sync inbox", type="primary", width="stretch")

                if submitted:
                    if not gmail_addr.strip() or not app_pass.strip():
                        inline_error = "Enter both your Gmail address and 16-character Google app password."
                    else:
                        with st.spinner("Connecting to Gmail over IMAP..."):
                            try:
                                clean_pass = verify_gmail_credentials(gmail_addr.strip(), app_pass.strip())
                                save_account_standalone(gmail_addr.strip(), clean_pass)
                                st.session_state["gmail"] = gmail_addr.strip()
                                st.session_state["gmail_password"] = clean_pass
                                count, threats = perform_top_50_sync(gmail_addr.strip(), clean_pass)
                                st.session_state["_pending_toast"] = f"Connected and synced {count} messages ({threats} quarantined)."
                                st.rerun()
                            except Exception as exc:
                                err_msg = str(exc)
                                if "AUTHENTICATIONFAILED" in err_msg or "Invalid credentials" in err_msg:
                                    inline_error = "Authentication failed. Verify your 16-character Google app password."
                                else:
                                    inline_error = f"Could not connect: {err_msg}"

                if inline_error:
                    st.markdown(
                        f'<div class="pg-inline-error" role="alert">{icon("alert", 16)}<span>{html_lib.escape(inline_error)}</span></div>',
                        unsafe_allow_html=True,
                    )

        st.markdown(
            f'<div class="pg-trust-note">{icon("lock", 13)}<span>Your password is only used to read your inbox over IMAP.</span></div>',
            unsafe_allow_html=True,
        )


# ------------------------------------------------------------------------------
# Background Auto-Sync
# ------------------------------------------------------------------------------
def background_auto_sync_check():
    gmail_addr = st.session_state.get("gmail")
    app_pass = st.session_state.get("gmail_password")
    if not gmail_addr or not app_pass:
        return

    try:
        live_messages = fetch_live_gmail(gmail_addr, app_pass, max_emails=50)
        new_count = 0
        with get_connection() as conn:
            for item in live_messages[-50:]:
                existing = conn.execute(
                    "SELECT id FROM messages WHERE label IS NULL AND sender = ? AND subject = ?",
                    (item["sender"], item["subject"]),
                ).fetchone()
                if existing:
                    continue
                a = analyze(item["sender"], item["subject"], item["body"])
                status = "quarantined" if a["verdict"] == "phishing" else ("review" if a["score"] >= 0.35 else "delivered")
                conn.execute(
                    "INSERT INTO messages (sender, subject, body, score, verdict, reason, status) VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (item["sender"], item["subject"], item["body"], a["score"], a["verdict"], a["reason"], status),
                )
                new_count += 1

            if new_count > 0:
                conn.execute(
                    "DELETE FROM messages WHERE label IS NULL AND id NOT IN (SELECT id FROM messages WHERE label IS NULL ORDER BY id DESC LIMIT 50)"
                )
                conn.commit()
        st.session_state["last_sync_time"] = datetime.datetime.now().strftime("%I:%M:%S %p")
        if new_count > 0:
            st.session_state["_pending_toast"] = f"Auto-sync screened {new_count} new email(s)."
            st.rerun()
    except Exception:
        pass


@st.fragment(run_every="30s")
def auto_sync_watcher():
    if st.session_state.get("auto_sync_enabled", True):
        background_auto_sync_check()


# ------------------------------------------------------------------------------
# Screen 2: Top 50 Mails (Inbox)
# ------------------------------------------------------------------------------
def render_top_50_tab(gmail_addr, app_pass):
    pending_toast = st.session_state.pop("_pending_toast", None)
    if pending_toast:
        st.toast(pending_toast, icon=":material/check_circle:")

    with get_connection() as conn:
        data = get_inbox_stats_and_rows(conn)

    if data["stats"]["total"] == 0:
        with st.spinner("Syncing your latest 50 Gmail messages..."):
            try:
                perform_top_50_sync(gmail_addr, app_pass)
                with get_connection() as conn:
                    data = get_inbox_stats_and_rows(conn)
            except Exception as exc:
                st.warning(f"Could not sync live emails automatically: {exc}")

    rows = data["rows"]
    stats = data["stats"]
    sync_hhmm = _format_sync_hhmm(st.session_state.get("last_sync_time", "Active"))

    # Compact Header Bar (56-64px single row)
    h_left, h_status, h_sync, h_logout = st.columns([3.0, 1.4, 0.9, 0.85], vertical_alignment="center")
    with h_left:
        st.markdown(
            f"""
            <div class="pg-topbar-left">
              <div class="pg-logo-sm">{icon("shield-check", 16)}</div>
              <span class="pg-brand-name">PhishGuard</span>
              <span class="pg-account-mono">{html_lib.escape(gmail_addr)}</span>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with h_status:
        st.markdown(
            f'<div class="pg-sync-status"><span class="pg-sync-dot" aria-hidden="true"></span><span>Auto-sync · {html_lib.escape(sync_hhmm)}</span></div>',
            unsafe_allow_html=True,
        )
    with h_sync:
        if st.button("Sync", icon=":material/sync:", type="secondary", width="stretch", key="pg_sync_btn"):
            with st.spinner("Syncing top 50 messages..."):
                try:
                    count, threats = perform_top_50_sync(gmail_addr, app_pass)
                    st.session_state["_pending_toast"] = f"Synced {count} messages ({threats} quarantined)."
                    st.rerun()
                except Exception as exc:
                    st.error(f"Sync failed: {exc}")
    with h_logout:
        if st.button("Log out", type="tertiary", width="stretch", key="pg_logout_btn"):
            clear_account_standalone()
            st.session_state.pop("gmail", None)
            st.session_state.pop("gmail_password", None)
            st.rerun()

    # Slim Attention Bar
    attention_count = stats["quarantined"] + stats["review"]
    if attention_count > 0:
        noun = "email needs" if attention_count == 1 else "emails need"
        if st.button(f"{attention_count} {noun} your attention →", key="pg_attention_btn", width="stretch"):
            st.session_state["_attention_only"] = True
            st.rerun()

    # Summary Strip (ordered by urgency)
    render_stat_strip([
        {
            "label": "Quarantined",
            "value": stats["quarantined"],
            "caption": "High-risk threats blocked",
            "value_class": "is-danger" if stats["quarantined"] > 0 else "",
            "cell_class": "is-danger-tint" if stats["quarantined"] > 0 else "",
        },
        {
            "label": "Needs review",
            "value": stats["review"],
            "caption": "Borderline suspicious signals",
            "value_class": "is-warning" if stats["review"] > 0 else "",
            "cell_class": "is-warning-tint" if stats["review"] > 0 else "",
        },
        {
            "label": "Delivered safe",
            "value": stats["delivered"],
            "caption": "Cleared for inbox",
        },
        {
            "label": "Total synced",
            "value": stats["total"],
            "caption": "Latest 50 Gmail window",
        },
    ])

    # Search & Segmented Filter Controls
    f_search, f_seg = st.columns([1.8, 2.2], vertical_alignment="center")
    with f_search:
        query = st.text_input(
            "Search emails",
            placeholder="Search sender, subject, or reason...",
            label_visibility="collapsed",
            key="pg_inbox_search",
        )

    seg_labels = {
        "All": f"All {stats['total']}",
        "Quarantined": f"Quarantined {stats['quarantined']}",
        "Review": f"Review {stats['review']}",
        "Safe": f"Safe {stats['delivered']}",
    }

    with f_seg:
        status_choice = st.segmented_control(
            "Filter status",
            options=list(seg_labels.keys()),
            default="All",
            format_func=lambda k: seg_labels[k],
            label_visibility="collapsed",
            key="pg_status_seg",
        )

    if status_choice is None:
        status_choice = "All"

    # Clicking any explicit segment exits attention-only mode
    if st.session_state.get("_last_seg_choice") != status_choice:
        st.session_state["_last_seg_choice"] = status_choice
        st.session_state["_attention_only"] = False

    attention_only = st.session_state.get("_attention_only", False)
    if attention_only:
        b1, b2 = st.columns([4, 1], vertical_alignment="center")
        b1.caption(f"Showing {attention_count} emails requiring attention (Quarantined + Needs review).")
        if b2.button("Show all", type="tertiary", key="pg_clear_attention"):
            st.session_state["_attention_only"] = False
            st.rerun()

    status_map = {
        "All": None,
        "Quarantined": "quarantined",
        "Review": "review",
        "Safe": "delivered",
    }
    target_status = status_map[status_choice]
    q_lower = (query or "").strip().lower()

    filtered = [
        r for r in rows
        if (
            (r["status"] in ("quarantined", "review") if attention_only else (target_status is None or r["status"] == target_status))
        )
        and (
            not q_lower
            or q_lower in r["sender"].lower()
            or q_lower in r["subject"].lower()
            or q_lower in r["reason"].lower()
        )
    ]

    # Sort by risk descending by default
    filtered.sort(key=lambda r: r["score"], reverse=True)

    if not filtered:
        st.info("No messages match the current search or filter.")
        auto_sync_watcher()
        return

    # Email Table (no ID column, comfortable rows, ProgressColumn risk)
    table_rows = []
    status_display_map = {
        "quarantined": "Quarantined",
        "review": "Review",
        "delivered": "Safe",
    }
    for r in filtered:
        sender_name, sender_addr = _split_sender(r["sender"])
        table_rows.append({
            "Status": status_display_map.get(r["status"], "Safe"),
            "Risk": int(round(r["score"] * 100)),
            "Sender": sender_name,
            "Address": sender_addr,
            "Subject": r["subject"],
            "Reason": r["reason"],
        })

    st.dataframe(
        pd.DataFrame(table_rows),
        width="stretch",
        hide_index=True,
        row_height=44,
        column_config={
            "Status": st.column_config.TextColumn("Status", width=116),
            "Risk": st.column_config.ProgressColumn(
                "Risk",
                min_value=0,
                max_value=100,
                format="%d%%",
                width=96,
            ),
            "Sender": st.column_config.TextColumn("Sender", width="medium"),
            "Address": st.column_config.TextColumn(
                "Address",
                width="medium",
                help="Sender email address",
            ),
            "Subject": st.column_config.TextColumn("Subject", width="large"),
            "Reason": st.column_config.TextColumn(
                "Reason",
                width="medium",
                help="Primary detection signal from the ML model or PhishTank feed",
            ),
        },
    )

    # Inspect Panel
    st.markdown(
        """
        <div class="pg-section-head">
          <div class="pg-section-title" role="heading" aria-level="2">Inspect email</div>
          <p>Review message signals, inspect the content, or override the automated verdict.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    def _format_option(r):
        s_lbl = status_display_map.get(r["status"], "Safe")
        s_name, _ = _split_sender(r["sender"])
        return f"{s_lbl} · {r['subject'][:65]} · {s_name[:32]}"

    options = {_format_option(r): r for r in filtered}
    selected_label = st.selectbox(
        "Select message to inspect",
        list(options.keys()),
        label_visibility="collapsed",
        key="pg_inspect_select",
    )

    if selected_label:
        msg = options[selected_label]
        score_pct = int(round(msg["score"] * 100))
        meter_color = "#F87171" if score_pct >= 55 else ("#FBBF24" if score_pct >= 35 else "#4ADE80")
        detected_by, clean_reason, ml_chips = _format_reason_and_chips(msg["reason"])
        body_text = (msg["body"] or "").strip()
        is_empty_body = (len(body_text) < 12) or (body_text == (msg["subject"] or "").strip())

        with st.container(border=True):
            # Top row: Subject + Status badge + Risk meter
            st.markdown(
                f"""
                <div class="pg-detail-top">
                  <div class="pg-detail-subject" role="heading" aria-level="3">{html_lib.escape(msg["subject"])}</div>
                  <div class="pg-detail-status-wrap">
                    {status_badge(msg["status"])}
                    <div class="pg-risk-meter-box">
                      <span class="pg-risk-score-txt">{score_pct}% risk</span>
                      <div class="pg-risk-track">
                        <div class="pg-risk-fill" style="width:{score_pct}%; background-color:{meter_color};"></div>
                      </div>
                    </div>
                  </div>
                </div>
                """,
                unsafe_allow_html=True,
            )

            # Metadata grid
            chips_html = ""
            if ml_chips:
                chips = "".join(f'<span class="pg-chip">{html_lib.escape(c)}</span>' for c in ml_chips)
                chips_html = f'<div class="pg-chip-row">{chips}</div>'

            st.markdown(
                f"""
                <div class="pg-meta-grid">
                  <div>
                    <div class="pg-meta-lbl">From</div>
                    <div class="pg-meta-val pg-mono">{html_lib.escape(msg["sender"])}</div>
                  </div>
                  <div>
                    <div class="pg-meta-lbl">Detected by</div>
                    <div class="pg-meta-val">{html_lib.escape(detected_by)}</div>
                  </div>
                  <div class="pg-meta-item-full">
                    <div class="pg-meta-lbl">Reason</div>
                    <div class="pg-meta-val">{html_lib.escape(clean_reason)}</div>
                    {chips_html}
                  </div>
                </div>
                """,
                unsafe_allow_html=True,
            )

            # Read-only body preview
            if is_empty_body:
                st.markdown('<div class="pg-empty-body">No preview text available</div>', unsafe_allow_html=True)
            else:
                st.markdown(
                    f'<div class="pg-body-panel">{html_lib.escape(body_text)}</div>',
                    unsafe_allow_html=True,
                )

            # Action row: Delete separated far left; Quarantine & Mark as safe right-aligned
            col_del, col_sp, col_quar, col_safe = st.columns([0.9, 2.5, 1.05, 1.15])
            with col_del:
                if st.button("Delete", type="tertiary", key=f"d_{msg['id']}", width="stretch"):
                    with get_connection() as conn:
                        conn.execute("DELETE FROM messages WHERE id=?", (msg["id"],))
                        conn.commit()
                    st.session_state["_pending_toast"] = "Message removed from console."
                    st.rerun()
            with col_quar:
                if st.button("Quarantine", type="secondary", key=f"q_{msg['id']}", width="stretch"):
                    with get_connection() as conn:
                        conn.execute(
                            "UPDATE messages SET reviewed_verdict='phishing', status='quarantined' WHERE id=?",
                            (msg["id"],),
                        )
                        conn.commit()
                    st.session_state["_pending_toast"] = "Message moved to Quarantined."
                    st.rerun()
            with col_safe:
                if st.button("Mark as safe", type="primary", key=f"s_{msg['id']}", width="stretch"):
                    with get_connection() as conn:
                        conn.execute(
                            "UPDATE messages SET reviewed_verdict='legitimate', status='delivered' WHERE id=?",
                            (msg["id"],),
                        )
                        conn.commit()
                    st.session_state["_pending_toast"] = "Message marked as safe."
                    st.rerun()

    auto_sync_watcher()


# ------------------------------------------------------------------------------
# Screen 3: Model Accuracy
# ------------------------------------------------------------------------------
def render_model_accuracy_tab():
    metrics = get_model_metrics()
    with get_connection() as conn:
        labeled_rows = [
            dict(r) for r in conn.execute("SELECT * FROM messages WHERE label IS NOT NULL ORDER BY id DESC").fetchall()
        ]

    if labeled_rows:
        tp = sum(1 for r in labeled_rows if r["label"] == 1 and r["verdict"] == "phishing")
        tn = sum(1 for r in labeled_rows if r["label"] == 0 and r["verdict"] == "legitimate")
        fp = sum(1 for r in labeled_rows if r["label"] == 0 and r["verdict"] == "phishing")
        fn = sum(1 for r in labeled_rows if r["label"] == 1 and r["verdict"] == "legitimate")
        total = len(labeled_rows)
        accuracy = round((tp + tn) / total * 100, 1) if total else 0.0
        precision = round(tp / (tp + fp) * 100, 1) if (tp + fp) else 0.0
        recall = round(tp / (tp + fn) * 100, 1) if (tp + fn) else 0.0
        f1 = round(2 * (precision * recall) / (precision + recall), 1) if (precision + recall) else 0.0
    else:
        tp = metrics.get("tp", 43)
        tn = metrics.get("tn", 34)
        fp = metrics.get("fp", 2)
        fn = metrics.get("fn", 0)
        total = metrics.get("test_samples", 79)
        accuracy = metrics.get("accuracy", 97.5)
        precision = metrics.get("precision", 95.6)
        recall = metrics.get("recall", 100.0)
        f1 = metrics.get("f1", 97.7)

    # Compact Header
    st.markdown(
        f"""
        <div class="pg-eval-header">
          <div class="pg-eyebrow-row">
            <span class="pg-eyebrow">SUPERVISED</span>
            <span class="pg-eyebrow">PHISHTANK</span>
          </div>
          <div class="pg-eval-title" role="heading" aria-level="1">Model performance</div>
          <p class="pg-eval-sub">
            TF-IDF + Logistic Regression (L2) · {metrics.get("total_samples", 315)} labeled samples ·
            {metrics.get("train_samples", 236)} train / {metrics.get("test_samples", 79)} holdout
          </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if labeled_rows:
        csv_name = st.session_state.get("uploaded_csv_name", "custom_dataset.csv")
        b_col1, b_col2 = st.columns([3.5, 1.3], vertical_alignment="center")
        with b_col1:
            st.markdown(
                f'<div class="pg-csv-banner"><span>Showing results for <span class="pg-mono">{html_lib.escape(csv_name)}</span> ({total} rows)</span></div>',
                unsafe_allow_html=True,
            )
        with b_col2:
            if st.button("Reset to holdout benchmark", type="tertiary", key="pg_reset_csv", width="stretch"):
                with get_connection() as conn:
                    conn.execute("DELETE FROM messages WHERE label IS NOT NULL")
                    conn.commit()
                st.session_state.pop("uploaded_csv_name", None)
                st.rerun()

    # 4-Segment Metrics Strip
    recall_caption = f"{tp} / {tp + fn} · {fn} phishing emails missed" if fn == 0 else f"{tp} / {tp + fn} · {fn} missed"
    render_stat_strip([
        {
            "label": "Accuracy",
            "value": f"{accuracy}%",
            "caption": f"{tp + tn} / {total}",
            "mono_caption": True,
        },
        {
            "label": "Precision",
            "value": f"{precision}%",
            "caption": f"{tp} / {tp + fp}",
            "mono_caption": True,
        },
        {
            "label": "Recall",
            "value": f"{recall}%",
            "caption": recall_caption,
            "value_class": "is-accent",
            "cell_class": "is-highlight",
            "mono_caption": True,
        },
        {
            "label": "F1",
            "value": f"{f1}%",
            "caption": f"{total} evaluated",
            "mono_caption": True,
        },
    ])

    left, right = st.columns(2, gap="large")

    # Confusion Matrix (Actual down side, Predicted across top)
    with left:
        with st.container(border=True):
            st.markdown('<div class="pg-panel-title" role="heading" aria-level="3">Confusion matrix</div>', unsafe_allow_html=True)
            fp_cls = "pg-cm-cell is-warn" if fp > 0 else "pg-cm-cell"
            fn_cls = "pg-cm-cell is-err" if fn > 0 else "pg-cm-cell"
            st.markdown(
                f"""
                <div class="pg-cm-grid">
                  <div class="pg-cm-axis-top">Predicted</div>
                  <div style="grid-column:3;" class="pg-cm-col-lbl">Phishing</div>
                  <div style="grid-column:4;" class="pg-cm-col-lbl">Legitimate</div>
                  <div class="pg-cm-axis-side">Actual</div>
                  <div style="grid-column:2; grid-row:3;" class="pg-cm-row-lbl">Phishing</div>
                  <div style="grid-column:3; grid-row:3;" class="pg-cm-cell is-correct">
                    <div class="pg-cm-num">{tp}</div>
                    <div class="pg-cm-lbl">True Positive</div>
                  </div>
                  <div style="grid-column:4; grid-row:3;" class="{fn_cls}">
                    <div class="pg-cm-num">{fn}</div>
                    <div class="pg-cm-lbl">False Negative</div>
                  </div>
                  <div style="grid-column:2; grid-row:4;" class="pg-cm-row-lbl">Legitimate</div>
                  <div style="grid-column:3; grid-row:4;" class="{fp_cls}">
                    <div class="pg-cm-num">{fp}</div>
                    <div class="pg-cm-lbl">False Positive</div>
                  </div>
                  <div style="grid-column:4; grid-row:4;" class="pg-cm-cell is-correct">
                    <div class="pg-cm-num">{tn}</div>
                    <div class="pg-cm-lbl">True Negative</div>
                  </div>
                </div>
                """,
                unsafe_allow_html=True,
            )

        # Top Phishing Signals (Horizontal Proportional Bars, Top 10)
        if metrics and metrics.get("top_features"):
            with st.container(border=True):
                st.markdown('<div class="pg-panel-title" role="heading" aria-level="3">Top phishing signals</div>', unsafe_allow_html=True)
                top_10 = metrics["top_features"][:10]
                max_w = max((float(w) for _, w in top_10), default=1.0) or 1.0
                bars_html = []
                for word, weight in top_10:
                    pct = min(max(int(round(float(weight) / max_w * 100)), 8), 100)
                    bars_html.append(
                        f'<div class="pg-signal-row">'
                        f'<span class="pg-signal-word">{html_lib.escape(str(word))}</span>'
                        f'<div class="pg-signal-track"><div class="pg-signal-bar" style="width:{pct}%;"></div></div>'
                        f'<span class="pg-signal-val">+{weight}</span>'
                        f'</div>'
                    )
                st.markdown(f'<div class="pg-signal-list">{"".join(bars_html)}</div>', unsafe_allow_html=True)

    # Test Your Own Dataset Card
    with right:
        with st.container(border=True):
            st.markdown('<div class="pg-panel-title" role="heading" aria-level="3">Test your own dataset</div>', unsafe_allow_html=True)
            st.markdown(
                f"""
                <div class="pg-dropzone-head">
                  <div class="pg-dropzone-title">{icon("upload", 15)}<span>Drop a CSV or click below to upload</span></div>
                  <div class="pg-chip-row" style="margin-top:0;">
                    <span class="pg-chip">sender</span>
                    <span class="pg-chip">subject</span>
                    <span class="pg-chip">body</span>
                    <span class="pg-chip">label</span>
                  </div>
                </div>
                """,
                unsafe_allow_html=True,
            )

            uploaded = st.file_uploader(
                "Upload CSV file",
                type=["csv"],
                label_visibility="collapsed",
                key="pg_csv_uploader",
            )

            sample_csv = (
                "sender,subject,body,label\n"
                "security@paypal-auth.xyz,Account suspended,Verify your password immediately at http://paypal-auth.xyz/login,1\n"
                "team@company.com,Weekly sync notes,Here are the notes from our engineering meeting today.,0\n"
            )

            u_col1, u_col2 = st.columns([0.95, 1.3])
            with u_col1:
                run_bench = st.button(
                    "Run benchmark",
                    type="primary",
                    disabled=(uploaded is None),
                    width="stretch",
                    key="pg_run_csv_btn",
                )
            with u_col2:
                st.download_button(
                    "Download sample CSV",
                    data=sample_csv,
                    file_name="phishguard_sample.csv",
                    mime="text/csv",
                    width="stretch",
                    key="pg_dl_sample_csv",
                )

            if uploaded is not None and run_bench:
                content = uploaded.getvalue().decode("utf-8-sig")
                reader = csv.DictReader(io.StringIO(content))
                count = 0
                with get_connection() as conn:
                    conn.execute("DELETE FROM messages WHERE label IS NOT NULL")
                    for row in reader:
                        sender = (row.get("sender") or "dataset@example.com").strip()
                        subject = (row.get("subject") or "Imported Email/URL").strip()
                        body = (row.get("body") or row.get("url") or "").strip()
                        raw_label = row.get("label") or row.get("phish_id") or row.get("phishing") or "0"
                        label = 1 if str(raw_label).strip().lower() in ("1", "true", "yes", "phish", "phishing") else 0
                        if not body:
                            continue
                        a = analyze(sender, subject, body)
                        status = "quarantined" if a["verdict"] == "phishing" else "delivered"
                        conn.execute(
                            "INSERT INTO messages (sender, subject, body, score, verdict, reason, status, label) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                            (sender, subject, body, a["score"], a["verdict"], a["reason"], status, label),
                        )
                        count += 1
                    conn.commit()
                st.session_state["uploaded_csv_name"] = uploaded.name
                st.toast(f"Evaluated {count} records from {uploaded.name}.", icon=":material/check_circle:")
                st.rerun()


# ------------------------------------------------------------------------------
# Main Entrypoint
# ------------------------------------------------------------------------------
def main():
    if not restore_gmail_session():
        render_login_screen()
        return

    gmail_addr = st.session_state["gmail"]
    app_pass = st.session_state["gmail_password"]

    tab_inbox, tab_eval = st.tabs([":material/mail: Top 50 Mails", ":material/analytics: Model Accuracy"])
    with tab_inbox:
        render_top_50_tab(gmail_addr, app_pass)
    with tab_eval:
        render_model_accuracy_tab()


if __name__ == "__main__":
    main()
