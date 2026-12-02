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
    page_title="PhishGuard",
    page_icon=":material/shield:",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# ------------------------------------------------------------------------------
# "Signal" design system: one style block, injected once.
# 1) fonts + tokens  2) Streamlit overrides  3) components
# 4) landing  5) app screens  6) responsive
# ------------------------------------------------------------------------------
st.markdown(
    """
<style>
/* ===== 1. Fonts + tokens ===== */
@import url('https://fonts.googleapis.com/css2?family=Archivo:wght@400;500;600;800&family=IBM+Plex+Mono:wght@400;500&display=swap');

:root {
  --font-sans: 'Archivo', sans-serif;
  --font-mono: 'IBM Plex Mono', monospace;

  --bg: #121211;
  --surface: #1C1B19;
  --surface-2: #24221F;
  --border: #2A2925;
  --border-strong: #3A3833;
  --text: #F2EFE9;
  --muted: #A8A39A;
  --accent: #FF6B2C;
  --accent-hover: #FF7F47;
  --accent-ink: #1A0D05;

  --danger: #FF4D4D;  --danger-text: #FF8A8A;  --danger-tint: #241D1B;
  --warn: #F2B544;    --warn-text: #F2C46D;    --warn-tint: #24211A;
  --safe: #4FC48A;    --safe-text: #7DD8A8;    --safe-tint: #1A211C;

  --r-ctrl: 4px;
  --r-card: 6px;
}

/* Lane color sets (shared by landing cards, live cards and the detail card) */
.is-danger, .st-key-pg_lane_quarantined, .st-key-pg_detail_quarantined {
  --lane: var(--danger); --lane-text: var(--danger-text); --lane-tint: var(--danger-tint);
}
.is-warn, .st-key-pg_lane_review, .st-key-pg_detail_review {
  --lane: var(--warn); --lane-text: var(--warn-text); --lane-tint: var(--warn-tint);
}
.is-safe, .st-key-pg_lane_delivered, .st-key-pg_detail_delivered {
  --lane: var(--safe); --lane-text: var(--safe-text); --lane-tint: var(--safe-tint);
}

/* ===== 2. Streamlit overrides ===== */
html, body, [class*="css"], .stApp, button, input, textarea, select,
[data-testid="stMarkdownContainer"], [data-testid="stDataFrame"] {
  font-family: var(--font-sans) !important;
}
[data-testid="stIconMaterial"] {
  font-family: 'Material Symbols Rounded' !important;
}
html, body, .stApp {
  background: var(--bg) !important;
  color: var(--text) !important;
}

#MainMenu, footer, [data-testid="stToolbar"], [data-testid="stDecoration"],
[data-testid="stHeader"], [data-testid="stStatusWidget"] {
  display: none !important;
  visibility: hidden !important;
}

.block-container {
  max-width: 1240px !important;
  padding: 0 32px 40px !important;
}

a:focus-visible, button:focus-visible, [role="tab"]:focus-visible, [data-testid="stTab"]:focus-visible,
input:focus-visible, label:focus-visible {
  outline: 2px solid var(--accent) !important;
  outline-offset: 2px !important;
}

/* Buttons */
.stButton > button, .stFormSubmitButton > button, .stDownloadButton > button {
  border-radius: var(--r-ctrl) !important;
  box-shadow: none !important;
  transition: background-color 150ms ease, border-color 150ms ease, color 150ms ease !important;
}
[data-testid="stBaseButton-primary"],
[data-testid="stBaseButton-primaryFormSubmit"] {
  background: var(--accent) !important;
  color: var(--accent-ink) !important;
  border: none !important;
  height: 48px !important;
  min-height: 48px !important;
  font-family: var(--font-sans) !important;
  font-weight: 600 !important;
  font-size: 15px !important;
}
[data-testid="stBaseButton-primary"] *,
[data-testid="stBaseButton-primaryFormSubmit"] * {
  color: var(--accent-ink) !important;
  font-weight: 600 !important;
  font-size: 15px !important;
}
[data-testid="stBaseButton-primary"]:hover,
[data-testid="stBaseButton-primaryFormSubmit"]:hover {
  background: var(--accent-hover) !important;
}
[data-testid="stBaseButton-primary"]:disabled {
  background: var(--surface-2) !important;
  color: var(--muted) !important;
  opacity: 0.6;
}
[data-testid="stBaseButton-primary"]:disabled * { color: var(--muted) !important; }

[data-testid="stBaseButton-secondary"],
[data-testid="stBaseButton-secondaryFormSubmit"] {
  background: transparent !important;
  border: 1px solid var(--border-strong) !important;
  color: var(--text) !important;
  height: 48px !important;
  min-height: 48px !important;
}
[data-testid="stBaseButton-secondary"] p,
[data-testid="stBaseButton-secondaryFormSubmit"] p {
  font-family: var(--font-mono) !important;
  font-size: 13px !important;
  text-transform: uppercase;
  letter-spacing: 0.05em;
}
[data-testid="stBaseButton-secondary"]:hover {
  border-color: var(--accent) !important;
  color: var(--accent) !important;
}

[data-testid="stBaseButton-tertiary"] {
  background: transparent !important;
  border: none !important;
  color: var(--muted) !important;
  padding: 4px 0 !important;
  min-height: 32px !important;
}
[data-testid="stBaseButton-tertiary"] p {
  font-family: var(--font-mono) !important;
  font-size: 12px !important;
  text-transform: uppercase;
  letter-spacing: 0.05em;
}
[data-testid="stBaseButton-tertiary"]:hover { color: var(--accent) !important; }

/* Inputs */
[data-testid="stWidgetLabel"] p, [data-testid="stWidgetLabel"] label {
  font-family: var(--font-mono) !important;
  font-size: 12px !important;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  color: var(--muted) !important;
}
/* Streamlit >= 1.6x uses react-aria: text input root + selectbox [role=group];
   baseweb selectors kept as fallback for older runtimes. */
[data-testid="stTextInputRootElement"], [data-testid="stTextAreaRootElement"],
[data-testid="stSelectbox"] [role="group"],
[data-baseweb="input"], [data-baseweb="textarea"], [data-baseweb="select"] > div {
  background: var(--surface-2) !important;
  border: 1px solid var(--border-strong) !important;
  border-radius: var(--r-ctrl) !important;
  min-height: 48px !important;
  box-shadow: none !important;
}
[data-testid="stTextInputRootElement"] > div, [data-baseweb="input"] > div,
[data-baseweb="base-input"] {
  background: transparent !important;
  border: none !important;
}
[data-testid="stTextInputRootElement"]:focus-within, [data-testid="stTextAreaRootElement"]:focus-within,
[data-testid="stSelectbox"] [role="group"]:focus-within,
[data-baseweb="input"]:focus-within, [data-baseweb="select"] > div:focus-within {
  border-color: var(--accent) !important;
  box-shadow: 0 0 0 3px rgba(255, 107, 44, 0.2) !important;
}
input, textarea {
  background: transparent !important;
  color: var(--text) !important;
  font-size: 15px !important;
}
input:focus-visible { outline: none !important; }
input::placeholder, textarea::placeholder { color: var(--muted) !important; opacity: 0.8; }
[role="listbox"], [data-baseweb="menu"] {
  background: var(--surface) !important;
  border: 1px solid var(--border-strong) !important;
  border-radius: var(--r-ctrl) !important;
}
[role="listbox"] [role="option"] { color: var(--text) !important; font-size: 14px !important; }
[role="listbox"] [role="option"]:hover, [role="listbox"] [role="option"][data-focused="true"],
[role="listbox"] [role="option"][aria-selected="true"], [data-baseweb="menu"] li:hover {
  background: var(--surface-2) !important;
}

/* Tabs */
[data-testid="stTabs"] [role="tablist"], [data-baseweb="tab-list"] {
  background: transparent !important;
  gap: 28px !important;
  border-bottom: 1px solid var(--border) !important;
  margin-bottom: 28px !important;
}
[data-testid="stTab"], [data-baseweb="tab"] {
  background: transparent !important;
  padding: 14px 0 !important;
  border-bottom: 2px solid transparent !important;
  margin-bottom: -1px;
  color: var(--muted) !important;
}
[data-testid="stTab"] p, [data-baseweb="tab"] p {
  font-family: var(--font-mono) !important;
  font-size: 13px !important;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  color: inherit !important;
}
[data-testid="stTab"]:hover { color: var(--text) !important; }
[data-testid="stTab"][aria-selected="true"], [data-baseweb="tab"][aria-selected="true"] {
  color: var(--text) !important;
  border-bottom-color: var(--accent) !important;
}
[data-testid="stTab"] > div:not([data-testid="stMarkdownContainer"]),
[data-baseweb="tab-highlight"], [data-baseweb="tab-border"] { display: none !important; }

/* Horizontal radio -> segmented control */
[data-testid="stRadio"] [role="radiogroup"] {
  gap: 6px !important;
  flex-wrap: wrap;
}
[data-testid="stRadioOption"], [data-testid="stRadio"] [data-baseweb="radio"] {
  display: flex !important;
  margin: 0 !important;
  padding: 0 14px !important;
  height: 48px;
  align-items: center;
  border: 1px solid var(--border-strong);
  border-radius: var(--r-ctrl);
  cursor: pointer;
  transition: border-color 150ms ease, color 150ms ease;
}
[data-testid="stRadioOption"] > div > div:not([data-testid="stMarkdownContainer"]),
[data-testid="stRadio"] [data-baseweb="radio"] > div:first-child { display: none !important; }
[data-testid="stRadioOption"] p, [data-testid="stRadio"] [data-baseweb="radio"] p {
  font-family: var(--font-mono) !important;
  font-size: 12px !important;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  color: var(--muted);
}
[data-testid="stRadioOption"]:hover, [data-testid="stRadio"] [data-baseweb="radio"]:hover { border-color: var(--muted); }
[data-testid="stRadioOption"][data-selected="true"],
[data-testid="stRadio"] [data-baseweb="radio"]:has(input:checked) { border-color: var(--accent); }
[data-testid="stRadioOption"][data-selected="true"] p,
[data-testid="stRadio"] [data-baseweb="radio"]:has(input:checked) p { color: var(--accent) !important; }
[data-testid="stRadioOption"]:has(input:focus-visible),
[data-testid="stRadio"] [data-baseweb="radio"]:has(input:focus-visible) {
  outline: 2px solid var(--accent); outline-offset: 2px;
}

/* Dataframe */
[data-testid="stDataFrame"] {
  background: var(--surface) !important;
  border: 1px solid var(--border) !important;
  border-radius: var(--r-card) !important;
  overflow: hidden;
}

/* Alerts + toasts */
[data-testid="stAlertContainer"] {
  background: var(--surface) !important;
  border: 1px solid var(--border) !important;
  border-left: 3px solid var(--accent) !important;
  border-radius: var(--r-ctrl) !important;
  color: var(--text) !important;
}
[data-testid="stAlert"]:has([data-testid="stAlertContentError"]) [data-testid="stAlertContainer"] { border-left-color: var(--danger) !important; }
[data-testid="stAlert"]:has([data-testid="stAlertContentWarning"]) [data-testid="stAlertContainer"] { border-left-color: var(--warn) !important; }
[data-testid="stAlert"]:has([data-testid="stAlertContentSuccess"]) [data-testid="stAlertContainer"] { border-left-color: var(--safe) !important; }
[data-testid="stAlertContainer"] p { color: var(--text) !important; }
[data-testid="stToast"] {
  background: var(--surface) !important;
  border: 1px solid var(--border) !important;
  border-left: 3px solid var(--safe) !important;
  border-radius: var(--r-ctrl) !important;
  color: var(--text) !important;
}

/* File uploader */
[data-testid="stFileUploaderDropzone"] {
  background: transparent !important;
  border: 1px dashed var(--border-strong) !important;
  border-radius: var(--r-card) !important;
  padding: 28px 20px !important;
}
[data-testid="stFileUploaderDropzoneInstructions"] { display: none !important; }
[data-testid="stFileUploaderDropzone"]::before {
  content: "DROP CSV OR CLICK TO UPLOAD";
  font-family: var(--font-mono);
  font-size: 12px;
  letter-spacing: 0.05em;
  color: var(--muted);
  margin-right: auto;
}
[data-testid="stFileUploaderDropzone"]:hover { border-color: var(--accent) !important; }

/* Scrollbars */
* { scrollbar-width: thin; scrollbar-color: var(--border-strong) transparent; }
::-webkit-scrollbar { width: 8px; height: 8px; }
::-webkit-scrollbar-track { background: transparent; }
::-webkit-scrollbar-thumb { background: var(--border-strong); border-radius: 4px; }

/* ===== 3. Components ===== */
.sg-mono { font-family: var(--font-mono) !important; }
.sg-icon { display: inline-flex; vertical-align: middle; }

.sg-eyebrow {
  font-family: var(--font-mono);
  font-size: 13px;
  letter-spacing: 0.06em;
  text-transform: uppercase;
  color: var(--accent);
}
.sg-label {
  font-family: var(--font-mono);
  font-size: 12px;
  letter-spacing: 0.05em;
  text-transform: uppercase;
  color: var(--muted);
}
.sg-h1 {
  font-weight: 800;
  font-size: 56px;
  line-height: 1;
  letter-spacing: -0.045em;
  color: var(--text);
  margin: 18px 0 16px;
}
.sg-h2 {
  font-weight: 800;
  font-size: 44px;
  line-height: 1.02;
  letter-spacing: -0.04em;
  color: var(--text);
  margin: 0;
}
.sg-h3 {
  font-weight: 600;
  font-size: 24px;
  line-height: 1.2;
  letter-spacing: -0.02em;
  color: var(--text);
  margin: 0 0 14px;
}
.sg-lead { font-size: 18px; line-height: 1.6; color: var(--muted); margin: 0; max-width: 500px; }
.sg-step { font-family: var(--font-mono); font-size: 13px; color: var(--accent); letter-spacing: 0.04em; }

.sg-btn {
  display: inline-flex; align-items: center; justify-content: center; gap: 8px;
  padding: 16px 24px;
  border-radius: var(--r-ctrl);
  text-decoration: none !important;
  transition: background-color 150ms ease, border-color 150ms ease, color 150ms ease;
}
.sg-btn-primary {
  background: var(--accent); color: var(--accent-ink) !important;
  font-weight: 600; font-size: 15px;
}
.sg-btn-primary:hover { background: var(--accent-hover); }
.sg-btn-outline {
  border: 1px solid var(--border-strong); color: var(--text) !important;
  font-family: var(--font-mono); font-size: 13px; letter-spacing: 0.05em;
}
.sg-btn-outline:hover { border-color: var(--accent); color: var(--accent) !important; }

.sg-chip {
  display: inline-block;
  font-family: var(--font-mono);
  font-size: 12px;
  color: var(--text);
  border: 1px solid #55524A;
  border-radius: 3px;
  padding: 2px 8px;
}
.sg-chips { display: flex; flex-wrap: wrap; gap: 6px; }

/* Nav */
.sg-nav {
  display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 16px;
  padding: 22px 0;
  border-bottom: 1px solid var(--border);
  font-family: var(--font-mono); font-size: 13px; letter-spacing: 0.04em;
}
.sg-logo {
  display: inline-flex; align-items: center; gap: 12px;
  font-family: var(--font-sans); font-weight: 800; font-size: 18px; letter-spacing: -0.01em;
  color: var(--text) !important; text-decoration: none !important;
}
.sg-logo-mark { width: 14px; height: 14px; background: var(--accent); transform: rotate(45deg); flex-shrink: 0; }
.sg-nav-status { display: inline-flex; align-items: center; gap: 8px; color: var(--muted); font-size: 12px; }
.sg-cta-note { font-family: var(--font-mono); font-size: 12px; letter-spacing: 0.05em; color: var(--muted); margin-top: 16px; }

/* How it works page */
.sg-how-hero { padding: 64px 0 48px; max-width: 820px; }
.sg-back {
  display: inline-block; margin-bottom: 28px;
  font-family: var(--font-mono); font-size: 12px; letter-spacing: 0.05em;
  color: var(--muted) !important; text-decoration: none !important;
}
.sg-back:hover { color: var(--accent) !important; }
.sg-how-cta {
  display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 20px;
  padding: 0 0 72px;
}
.sg-how-cta .sg-cta-row { margin-top: 0; }

/* Metric strip */
.sg-metrics {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
  gap: 1px;
  background: var(--border);
  border: 1px solid var(--border);
  border-radius: var(--r-card);
  overflow: hidden;
  margin-bottom: 28px;
}
.sg-metric { background: var(--bg); padding: 28px; }
.sg-metric-num {
  font-weight: 800; font-size: 44px; line-height: 1; letter-spacing: -0.04em; color: var(--text);
  margin-bottom: 10px;
}
.sg-metric-num.is-accent { color: var(--accent); }

/* Lane cards */
.sg-lanes { display: grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap: 16px; }
.sg-lane, [class*="st-key-pg_lane_"] {
  background: var(--surface);
  border-radius: var(--r-card);
  border-top: 3px solid var(--lane);
  padding: 24px;
}
[class*="st-key-pg_lane_"] { gap: 6px !important; height: 100%; }
.sg-lane-head { display: flex; align-items: baseline; justify-content: space-between; margin-bottom: 12px; }
.sg-lane-name { font-family: var(--font-mono); font-size: 13px; letter-spacing: 0.05em; color: var(--lane-text); }
.sg-lane-count { font-weight: 800; font-size: 36px; line-height: 1; letter-spacing: -0.04em; color: var(--text); }
.sg-lane-row { background: var(--lane-tint); padding: 14px; border-radius: var(--r-ctrl); margin-top: 8px; }
.sg-lane-subj {
  font-size: 14px; font-weight: 500; color: var(--text);
  overflow: hidden; text-overflow: ellipsis; white-space: nowrap; margin-bottom: 4px;
}
.sg-lane-meta {
  font-family: var(--font-mono); font-size: 12px; color: var(--muted);
  overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
}
.sg-lane-row.is-empty {
  background: transparent;
  border: 1px dashed var(--border-strong);
  padding: 13px; /* 1px less than a filled row to offset the border, so heights match */
}
.sg-lane-row.is-empty .sg-lane-subj { margin-bottom: 4px; }
/* Live lane cards: equal height inside their columns */
[data-testid="stColumn"]:has(> div > [class*="st-key-pg_lane_"]),
[data-testid="stColumn"]:has([class*="st-key-pg_lane_"]) { display: flex; flex-direction: column; }
[data-testid="stColumn"]:has([class*="st-key-pg_lane_"]) > div { flex: 1; }
[data-testid="stHorizontalBlock"]:has([class*="st-key-pg_lane_"]) { align-items: stretch !important; }

/* Status pill + risk */
.sg-status-icon {
  display: inline-flex; vertical-align: -2px; margin-right: 7px;
  color: var(--lane-text);
}
.sg-pill .sg-status-icon { margin-right: 6px; color: inherit; }
.sg-pill {
  display: inline-flex; align-items: center; font-family: var(--font-mono); font-size: 12px; letter-spacing: 0.05em;
  padding: 4px 10px; border-radius: var(--r-ctrl);
  background: var(--lane-tint); color: var(--lane-text); border: 1px solid var(--lane);
}
.sg-risk { display: flex; flex-direction: column; align-items: flex-end; gap: 6px; }
.sg-risk-num { font-family: var(--font-mono); font-size: 13px; color: var(--text); }
.sg-risk-track { width: 96px; height: 4px; background: var(--surface-2); border-radius: 2px; overflow: hidden; }
.sg-risk-fill { height: 100%; background: var(--lane); }

/* ===== 4. Landing ===== */
.sg-hero {
  display: flex; flex-wrap: wrap; align-items: center; gap: 40px;
  padding: 80px 0 72px;
}
.sg-hero-text { flex: 1 1 480px; }
.sg-hero-h1 {
  font-weight: 800; font-size: 84px; line-height: 0.95; letter-spacing: -0.045em;
  color: var(--text); margin: 22px 0 24px;
}
.sg-cta-row { display: flex; flex-wrap: wrap; gap: 12px; margin-top: 36px; }

.sg-stage {
  flex: 1 1 480px; height: 560px; position: relative; perspective: 2000px;
  display: flex; align-items: center; justify-content: center;
}
.sg-legend {
  position: absolute; top: 0; right: 0; text-align: right;
  font-family: var(--font-mono); font-size: 12px; line-height: 1.8; color: var(--muted);
  letter-spacing: 0.04em;
}
.sg-float { transform-style: preserve-3d; }
.sg-stack {
  width: 340px; height: 340px; position: relative;
  transform-style: preserve-3d;
  transform: rotateX(58deg) rotateZ(-42deg);
}
.sg-layer {
  position: absolute; inset: 0; border-radius: 18px; padding: 24px;
  transition: transform 400ms ease;
}
.sg-layer .sg-label { display: block; margin-bottom: 18px; }
.sg-l1 {
  transform: translateZ(0);
  background: #1C1B19; border: 1px solid #34322D;
  box-shadow: 30px 30px 60px rgba(0, 0, 0, 0.5);
}
.sg-l2 {
  transform: translateZ(90px);
  background: rgba(36, 34, 31, 0.92); border: 1px solid #45423B;
}
.sg-l3 {
  transform: translateZ(180px);
  background: #2A1A10; border: 1px solid var(--accent);
  box-shadow: 0 0 80px rgba(255, 107, 44, 0.3);
}
.sg-l3 .sg-label { color: var(--accent); }
.sg-skel { height: 10px; background: #2F2D29; border-radius: 2px; margin-bottom: 12px; }
.sg-l2 .sg-chip { border-color: #55524A; }
.sg-l3-title { font-weight: 600; font-size: 20px; line-height: 1.25; color: var(--text); margin-bottom: 14px; }
.sg-l3-line { font-family: var(--font-mono); font-size: 13px; color: #C9A58E; }

@media (prefers-reduced-motion: no-preference) {
  .sg-float { animation: sgFloat 6s ease-in-out infinite; }
  .sg-stage:hover .sg-l2 { transform: translateZ(110px); }
  .sg-stage:hover .sg-l3 { transform: translateZ(230px); }
  @keyframes sgFloat {
    0%, 100% { transform: translateY(0); }
    50% { transform: translateY(-10px); }
  }
}

.sg-how {
  display: grid; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); gap: 40px;
  padding: 96px 0;
}
.sg-how-title { font-weight: 800; font-size: 32px; letter-spacing: -0.035em; color: var(--text); margin: 14px 0 10px; }
.sg-how p { font-size: 16px; line-height: 1.6; color: var(--muted); margin: 0; }

.sg-dash { padding-bottom: 88px; }
.sg-dash-head {
  display: flex; align-items: flex-end; justify-content: space-between; flex-wrap: wrap; gap: 12px;
  margin-bottom: 28px;
}

.sg-footer {
  display: flex; justify-content: space-between; flex-wrap: wrap; gap: 12px;
  padding: 24px 0;
  border-top: 1px solid var(--border);
  font-family: var(--font-mono); font-size: 12px; letter-spacing: 0.04em; color: var(--muted);
}

/* ===== 5. App screens ===== */
/* Login */
.sg-login-left { padding: 56px 0 24px; }
.sg-steps { margin-top: 32px; display: flex; flex-direction: column; gap: 14px; }
.sg-steps div { font-family: var(--font-mono); font-size: 13px; color: var(--muted); line-height: 1.5; }
.sg-steps span { color: var(--accent); margin-right: 10px; }
.sg-steps a { color: var(--accent) !important; }
.st-key-pg_login_card {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--r-card);
  padding: 32px;
  margin-top: 56px;
}
.st-key-pg_login_card [data-testid="stForm"] { border: none !important; padding: 0 !important; }
.sg-login-note { font-family: var(--font-mono); font-size: 12px; color: var(--muted); margin-top: 14px; }
.sg-error {
  background: var(--surface-2); border-left: 3px solid var(--danger); border-radius: var(--r-ctrl);
  padding: 12px 14px; font-size: 14px; color: var(--danger-text); margin-top: 12px;
}

/* Top bar */
.st-key-pg_topbar {
  border-bottom: 1px solid var(--border);
  padding: 14px 0;
  margin-bottom: 8px;
}
.sg-topbar-left { display: flex; align-items: center; gap: 16px; flex-wrap: wrap; }
.sg-account { font-family: var(--font-mono); font-size: 13px; color: var(--muted); }
.sg-sync {
  display: flex; align-items: center; justify-content: flex-end; gap: 8px;
  font-family: var(--font-mono); font-size: 12px; letter-spacing: 0.04em; color: var(--muted);
  white-space: nowrap;
}
.sg-dot { width: 6px; height: 6px; border-radius: 50%; background: var(--safe); }
@media (prefers-reduced-motion: no-preference) {
  .sg-dot { animation: sgPulse 2.4s ease-in-out infinite; }
  @keyframes sgPulse {
    0%, 100% { box-shadow: 0 0 0 0 rgba(79, 196, 138, 0.5); }
    50% { box-shadow: 0 0 0 5px rgba(79, 196, 138, 0); }
  }
}
.st-key-pg_sync_btn button { height: 40px !important; min-height: 40px !important; }

.sg-synced-line { font-family: var(--font-mono); font-size: 12px; letter-spacing: 0.04em; color: var(--muted); padding: 8px 0; }
.st-key-pg_attention_btn [data-testid="stBaseButton-tertiary"] { color: var(--warn-text) !important; }

/* Search icon */
.st-key-pg_inbox_search [data-testid="stTextInputRootElement"] { padding-left: 34px !important; position: relative; }
.st-key-pg_inbox_search [data-testid="stTextInputRootElement"]::before {
  content: ""; position: absolute; left: 12px; top: 50%; transform: translateY(-50%);
  width: 15px; height: 15px; background-color: var(--muted); pointer-events: none;
  -webkit-mask: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='black' stroke-width='1.8' stroke-linecap='round' stroke-linejoin='round'%3E%3Ccircle cx='11' cy='11' r='8'/%3E%3Cpath d='m21 21-4.3-4.3'/%3E%3C/svg%3E") no-repeat center / contain;
  mask: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='black' stroke-width='1.8' stroke-linecap='round' stroke-linejoin='round'%3E%3Ccircle cx='11' cy='11' r='8'/%3E%3Cpath d='m21 21-4.3-4.3'/%3E%3C/svg%3E") no-repeat center / contain;
}

/* Inspect */
.sg-section { margin: 48px 0 16px; }
.sg-section .sg-h2 { font-size: 32px; margin-bottom: 8px; }
[class*="st-key-pg_detail_"] {
  background: var(--surface);
  border-radius: var(--r-card);
  border-top: 3px solid var(--lane);
  padding: 28px;
  margin-top: 12px;
}
.sg-detail-top {
  display: flex; align-items: flex-start; justify-content: space-between; gap: 20px; flex-wrap: wrap;
  padding-bottom: 20px; border-bottom: 1px solid var(--border); margin-bottom: 20px;
}
.sg-detail-subj { font-weight: 600; font-size: 22px; line-height: 1.3; color: var(--text); flex: 1 1 320px; }
.sg-detail-status { display: flex; align-items: center; gap: 16px; }
.sg-meta { display: grid; grid-template-columns: 110px 1fr; gap: 12px 20px; margin-bottom: 20px; }
.sg-meta-val { font-size: 15px; color: var(--text); word-break: break-word; }
.sg-meta-val.sg-mono { font-size: 13px; }
.sg-body {
  background: var(--surface-2); border-radius: var(--r-ctrl);
  padding: 16px 18px; font-size: 15px; line-height: 1.6; color: var(--text);
  max-height: 280px; overflow-y: auto; white-space: pre-wrap; word-break: break-word;
  margin-bottom: 8px;
}
.sg-body-empty {
  border: 1px dashed var(--border-strong); border-radius: var(--r-ctrl);
  padding: 24px; text-align: center; margin-bottom: 8px;
}
[class*="st-key-d_"] [data-testid="stBaseButton-tertiary"] { color: var(--danger-text) !important; height: 48px; }
[class*="st-key-d_"] [data-testid="stBaseButton-tertiary"]:hover { color: var(--danger) !important; }
[class*="st-key-q_"] [data-testid="stBaseButton-secondary"] { color: var(--danger-text) !important; border-color: var(--border-strong) !important; }
[class*="st-key-q_"] [data-testid="stBaseButton-secondary"]:hover { border-color: var(--danger) !important; color: var(--danger) !important; }

/* Model tab */
.sg-model-head { padding: 32px 0 28px; }
[class*="st-key-pg_card_"] {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--r-card);
  padding: 28px;
}
.st-key-pg_reset_csv [data-testid="stBaseButton-tertiary"] { height: 40px; }
/* Row 1: confusion matrix + signals stretch to the same height */
[data-testid="stHorizontalBlock"]:has(.st-key-pg_card_cm) { align-items: stretch !important; }
[data-testid="stColumn"]:has(.st-key-pg_card_cm),
[data-testid="stColumn"]:has(.st-key-pg_card_signals) { display: flex; flex-direction: column; }
[data-testid="stColumn"]:has(.st-key-pg_card_cm) > div,
[data-testid="stColumn"]:has(.st-key-pg_card_signals) > div { flex: 1; }
[data-testid="stLayoutWrapper"]:has(> .st-key-pg_card_cm),
[data-testid="stLayoutWrapper"]:has(> .st-key-pg_card_signals) { flex: 1 1 auto !important; display: flex; }
.st-key-pg_card_cm, .st-key-pg_card_signals { flex: 1 1 auto; }
/* Row 2: full-width dataset tester */
.st-key-pg_card_dataset { margin-top: 8px; }
.sg-dataset-head {
  display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 12px 24px;
  margin-bottom: 8px;
}
.sg-dataset-head .sg-h3 { margin: 0; }
.sg-dataset-req { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; }
.st-key-pg_card_dataset [data-testid="stFileUploaderDropzone"] { padding: 14px 20px !important; }
.sg-banner {
  font-family: var(--font-mono); font-size: 12px; letter-spacing: 0.04em; color: var(--muted);
  border-left: 3px solid var(--accent); padding: 10px 14px; background: var(--surface);
  border-radius: var(--r-ctrl);
}
.sg-banner b { color: var(--text); font-weight: 500; }

.sg-cm {
  display: grid;
  grid-template-columns: 22px 96px 1fr 1fr;
  grid-template-rows: auto auto 1fr 1fr;
  gap: 8px;
}
.sg-cm-top { grid-column: 3 / 5; grid-row: 1; text-align: center; }
.sg-cm-side {
  grid-column: 1; grid-row: 3 / 5;
  writing-mode: vertical-rl; transform: rotate(180deg);
  display: flex; align-items: center; justify-content: center;
}
.sg-cm-col { grid-row: 2; text-align: center; }
.sg-cm-row { grid-column: 2; display: flex; align-items: center; justify-content: flex-end; padding-right: 4px; }
.sg-cm-cell {
  background: var(--bg);
  border: 1px solid var(--border);
  border-top: 3px solid var(--safe);
  border-radius: var(--r-card);
  padding: 20px 14px;
}
.sg-cm-cell.is-fp { border-top-color: var(--warn); }
.sg-cm-cell.is-fn { border-top-color: var(--danger); }
.sg-cm-cell.is-fp.is-zero { border-top-color: rgba(242, 181, 68, 0.3); }
.sg-cm-cell.is-fn.is-zero { border-top-color: rgba(255, 77, 77, 0.3); }
.sg-cm-num { font-weight: 800; font-size: 40px; line-height: 1; letter-spacing: -0.04em; color: var(--text); margin-bottom: 10px; }
.sg-cm-cell.is-zero .sg-cm-num { color: var(--muted); }
.sg-cm-cap { font-family: var(--font-mono); font-size: 11px; letter-spacing: 0.04em; color: var(--muted); line-height: 1.5; }

.sg-sig { display: flex; flex-direction: column; gap: 12px; }
.sg-sig-row { display: grid; grid-template-columns: 120px 1fr 56px; align-items: center; gap: 12px; }
.sg-sig-word { font-family: var(--font-mono); font-size: 13px; color: var(--text); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.sg-sig-track { height: 4px; background: var(--surface-2); border-radius: 2px; }
.sg-sig-bar { height: 100%; background: var(--accent); border-radius: 2px; }
.sg-sig-val { font-family: var(--font-mono); font-size: 12px; color: var(--muted); text-align: right; }

/* ===== 6. Responsive ===== */
@media (max-width: 900px) {
  .sg-hero { padding: 48px 0 40px; }
  .sg-hero-h1, .sg-h1 { font-size: 52px; }
  .sg-h2 { font-size: 32px; }
  .sg-stage { height: 420px; }
  .sg-stack { transform: scale(0.75) rotateX(58deg) rotateZ(-42deg); }
  .sg-metrics { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .sg-how { padding: 56px 0; }
  .sg-sync { justify-content: flex-start; }
}
@media (max-width: 600px) {
  .block-container { padding: 0 16px 32px !important; }
  .sg-hero-h1, .sg-h1 { font-size: 44px; }
  .sg-metric { padding: 20px; }
  .sg-metric-num { font-size: 34px; }
  .sg-cta-row .sg-btn { width: 100%; }
  .stButton > button, .stFormSubmitButton > button, .stDownloadButton > button { width: 100% !important; }
  .sg-legend { position: static; text-align: left; align-self: flex-start; margin-bottom: 48px; }
  .sg-stage { flex-direction: column; justify-content: flex-start; height: auto; min-height: 440px; }
  .sg-stack { transform: scale(0.6) rotateX(58deg) rotateZ(-42deg); }
  .sg-meta { grid-template-columns: 1fr; gap: 4px; }
  .sg-cm { grid-template-columns: 18px 72px 1fr 1fr; }
  .sg-cm-num { font-size: 30px; }
  .sg-sig-row { grid-template-columns: 90px 1fr 48px; }
  [class*="st-key-pg_detail_"], [class*="st-key-pg_card_"], .st-key-pg_login_card { padding: 20px; }
  [data-testid="stDataFrame"] { overflow-x: auto; }
}
@media (prefers-reduced-motion: reduce) {
  * { transition: none !important; animation: none !important; }
}
</style>
""",
    unsafe_allow_html=True,
)


# ------------------------------------------------------------------------------
# Presentation helpers
# ------------------------------------------------------------------------------
LANES = {
    "quarantined": {"name": "QUARANTINED", "cls": "is-danger"},
    "review": {"name": "REVIEW", "cls": "is-warn"},
    "delivered": {"name": "SAFE", "cls": "is-safe"},
}


def _h(markup):
    """Flatten HTML onto one line so Streamlit's markdown never treats indentation as code."""
    return " ".join(line.strip() for line in markup.strip().splitlines() if line.strip())


def _md(markup):
    st.markdown(_h(markup), unsafe_allow_html=True)


def _esc(value):
    return html_lib.escape(str(value if value is not None else ""))


def _pct(value):
    """97.5 -> '97.5%', 100.0 -> '100%'."""
    v = float(value)
    return f"{int(v)}%" if v.is_integer() else f"{v:.1f}%"


def icon(name, size=16):
    """Lucide-style inline SVG icon (stroke 1.8)."""
    paths = {
        "shield": '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/>',
        "lock": '<rect width="18" height="11" x="3" y="11" rx="2" ry="2"/><path d="M7 11V7a5 5 0 0 1 10 0v4"/>',
        "alert": '<circle cx="12" cy="12" r="10"/><line x1="12" y1="8" x2="12" y2="12"/><line x1="12" y1="16" x2="12.01" y2="16"/>',
        "octagon-alert": '<polygon points="7.86 2 16.14 2 22 7.86 22 16.14 16.14 22 7.86 22 2 16.14 2 7.86 7.86 2"/><line x1="12" y1="8" x2="12" y2="12"/><line x1="12" y1="16" x2="12.01" y2="16"/>',
        "triangle-alert": '<path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3Z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/>',
    }
    return (
        f'<span class="sg-icon" aria-hidden="true"><svg width="{size}" height="{size}" viewBox="0 0 24 24" '
        f'fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
        f'{paths.get(name, paths["shield"])}</svg></span>'
    )


def logo_html(href="./"):
    return (
        f'<a class="sg-logo" href="{href}" target="_self" aria-label="PhishGuard home">'
        f'<span class="sg-logo-mark" aria-hidden="true"></span>PHISHGUARD</a>'
    )


def nav_html():
    """Logo + a read-only model status label. No links: the landing page is a
    single scroll with one call to action (Connect Gmail), and the logo already
    returns home from the login page."""
    m = get_model_metrics() or {}
    acc = _pct(m.get("accuracy", 0))
    return _h(f"""
    <nav class="sg-nav" aria-label="Primary">
      {logo_html()}
      <span class="sg-nav-status"><span class="sg-dot" aria-hidden="true"></span>MODEL ONLINE · {acc} ACCURACY</span>
    </nav>
    """)


def metrics_strip_html(cells, anchor_id=None):
    """cells: list of (value, caption, accent_bool)."""
    id_attr = f' id="{anchor_id}"' if anchor_id else ""
    inner = "".join(
        f'<div class="sg-metric"><div class="sg-metric-num{" is-accent" if accent else ""}">{_esc(val)}</div>'
        f'<div class="sg-label">{_esc(cap)}</div></div>'
        for val, cap, accent in cells
    )
    return f'<div class="sg-metrics"{id_attr}>{inner}</div>'


LANE_SLOTS = 1


# Status symbols: quarantined = octagon alert (danger), review = warning triangle.
STATUS_ICON = {"quarantined": "octagon-alert", "review": "triangle-alert"}


def status_icon(status, size=15):
    name = STATUS_ICON.get(status)
    return f'<span class="sg-status-icon">{icon(name, size)}</span>' if name else ""


# Plain-text symbols for places that can't render SVG (the canvas dataframe and
# the selectbox). Geometric/math glyphs, not emoji, so they stay monochrome and
# take the cell's text color: ⊘ blocked, ▲ warning, ✓ safe.
STATUS_GLYPH = {"quarantined": "⊘", "review": "▲", "delivered": "✓"}
_STATUS_CELL_COLORS = {
    "quarantined": ("#FF8A8A", "#2A1C1A"),
    "review": ("#F2C46D", "#2A2519"),
    "delivered": ("#7DD8A8", ""),
}


def status_text(status):
    status = status if status in LANES else "delivered"
    return f"{STATUS_GLYPH[status]}  {LANES[status]['name']}"


def _status_cell_style(value):
    for status, (fg, bg) in _STATUS_CELL_COLORS.items():
        if str(value).endswith(LANES[status]["name"]):
            css = f"color: {fg}; font-weight: 600;"
            return css + (f" background-color: {bg};" if bg else "")
    return ""


def _inspect_select_status_css(option_rows, selected_row):
    """Color the inspect dropdown by status. The selectbox only takes plain text,
    but its options carry data-key = option index, so we emit per-index rules
    for the open list and color the closed box from the selected email."""
    groups = {"quarantined": [], "review": [], "delivered": []}
    for idx, r in enumerate(option_rows):
        groups.get(r["status"], groups["delivered"]).append(
            f'[role="listbox"] [role="option"][data-key="{idx}"]'
        )
    rules = []
    for status, selectors in groups.items():
        if not selectors:
            continue
        fg, bg = _STATUS_CELL_COLORS[status]
        lane = {"quarantined": "var(--danger)", "review": "var(--warn)", "delivered": "var(--safe)"}[status]
        rules.append(
            f'{",".join(selectors)} {{ color: {fg} !important; border-left: 3px solid {lane}; '
            f'{"background-color: " + bg + ";" if bg else ""} }}'
        )
    if selected_row is not None:
        status = selected_row["status"] if selected_row["status"] in LANES else "delivered"
        fg, _bg = _STATUS_CELL_COLORS[status]
        lane = {"quarantined": "var(--danger)", "review": "var(--warn)", "delivered": "var(--safe)"}[status]
        rules.append(
            f'.st-key-pg_inspect_select input {{ color: {fg} !important; font-weight: 600; }}'
            f'.st-key-pg_inspect_select [role="group"] {{ border-left: 3px solid {lane} !important; }}'
        )
    st.markdown(f"<style>{''.join(rules)}</style>", unsafe_allow_html=True)


def lane_rows_html(items, slots=LANE_SLOTS, status=None):
    """items: list of (subject, meta) tuples. Always renders `slots` rows so every
    lane card has the same height; missing rows become dashed placeholders."""
    sym = status_icon(status)
    rows = [
        f'<div class="sg-lane-row"><div class="sg-lane-subj">{sym}{_esc(subj)}</div>'
        f'<div class="sg-lane-meta">{_esc(meta)}</div></div>'
        for subj, meta in items[:slots]
    ]
    for i in range(len(rows), slots):
        text = "NO MESSAGES IN THIS LANE" if i == 0 else "NOTHING ELSE TO SHOW"
        rows.append(
            f'<div class="sg-lane-row is-empty" aria-hidden="{str(i > 0).lower()}">'
            f'<div class="sg-lane-subj">&nbsp;</div><div class="sg-lane-meta">{text}</div></div>'
        )
    return "".join(rows)


def lane_head_html(status, count):
    return (
        f'<div class="sg-lane-head"><span class="sg-lane-name">{LANES[status]["name"]}</span>'
        f'<span class="sg-lane-count">{_esc(count)}</span></div>'
    )


def status_pill(status):
    lane = LANES.get(status, LANES["delivered"])
    return f'<span class="sg-pill {lane["cls"]}">{status_icon(status, 13)}{lane["name"]}</span>'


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


def _table_reason(reason_str):
    """Short, scannable version of detector.analyze()'s reason string for the table."""
    parts = []
    for part in (reason_str or "").split(";"):
        part = part.strip()
        if not part:
            continue
        m = re.match(r"Supervised ML Features:\s*\[([^\]]*)\]", part)
        if m:
            parts.append("Keywords: " + m.group(1).strip())
            continue
        m = re.match(r"Verified Authentic Platform:\s*(\S+)", part)
        if m:
            parts.append("Verified sender: " + m.group(1))
            continue
        m = re.match(r"PhishTank Feed Match:.*?\((.+)\)\s*$", part)
        if m:
            parts.append("PhishTank match: " + m.group(1))
            continue
        if part.startswith("High TF-IDF Threat Probability"):
            parts.append("High model threat score")
            continue
        if part.startswith("Supervised Model:"):
            parts.append(part.split(":", 1)[1].strip())
            continue
        parts.append(part)
    return " · ".join(parts)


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
# Landing page
# ------------------------------------------------------------------------------
def render_landing_page():
    """Landing hero: one primary action (Connect Gmail) and a link to How it works."""
    _md(f"""
    {nav_html()}
    <section class="sg-hero">
      <div class="sg-hero-text">
        <div class="sg-eyebrow">[ EMAIL THREAT SCREENING ]</div>
        <div class="sg-hero-h1" role="heading" aria-level="1">Read every email. Trust only the safe ones.</div>
        <p class="sg-lead">PhishGuard runs your 50 most recent Gmail messages through a trained classifier and sorts them into three clear lanes: quarantined, review, and safe.</p>
        <div class="sg-cta-row">
          <a class="sg-btn sg-btn-primary" href="?view=login" target="_self">Connect Gmail →</a>
          <a class="sg-btn sg-btn-outline" href="?view=how" target="_self">HOW IT WORKS</a>
        </div>
        <div class="sg-cta-note">READ-ONLY IMAP · NO EMAIL SENT</div>
      </div>
      <div class="sg-stage" role="img" aria-label="Three stacked layers: incoming email, TF-IDF features, verdict">
        <div class="sg-legend">SCORE ≥ 0.55 · QUARANTINE<br>0.35 – 0.55 · REVIEW<br>&lt; 0.35 · DELIVER</div>
        <div class="sg-float">
          <div class="sg-stack">
            <div class="sg-layer sg-l1">
              <span class="sg-label">03 / VERDICT</span>
              <div class="sg-skel" style="width:70%"></div>
              <div class="sg-skel" style="width:50%"></div>
            </div>
            <div class="sg-layer sg-l2">
              <span class="sg-label">02 / TF-IDF FEATURES</span>
              <div class="sg-chips"><span class="sg-chip">verify</span><span class="sg-chip">urgent</span><span class="sg-chip">http</span><span class="sg-chip">suspicious</span></div>
            </div>
            <div class="sg-layer sg-l3">
              <span class="sg-label">01 / INCOMING</span>
              <div class="sg-l3-title">Verify your account immediately</div>
              <div class="sg-l3-line">risk 0.91 → QUARANTINE</div>
            </div>
          </div>
        </div>
      </div>
    </section>
    <footer class="sg-footer"><span>PHISHGUARD © 2026</span><span>APP PASSWORD USED FOR READ-ONLY IMAP</span></footer>
    """)


def render_how_page():
    """?view=how: live model metrics, the three steps, and demo lanes."""
    m = get_model_metrics() or {}
    tp, tn, fp, fn = m.get("tp", 0), m.get("tn", 0), m.get("fp", 0), m.get("fn", 0)
    test_n = m.get("test_samples", tp + tn + fp + fn)

    metrics = metrics_strip_html(
        [
            (_pct(m.get("accuracy", 0)), f"ACCURACY · {tp + tn}/{test_n}", False),
            (_pct(m.get("recall", 0)), f"RECALL · {fn} MISSED", True),
            (_pct(m.get("precision", 0)), f"PRECISION · {tp}/{tp + fp}", False),
            (str(m.get("total_samples", 0)), "LABELED TRAINING EMAILS", False),
        ],
        anchor_id="model",
    )

    demo = {
        "quarantined": (12, [
            ("Verify your account immediately", "security@paypa1-auth.xyz · 0.91"),
            ("Your mailbox storage is full", "it-desk@mail-quota.top · 0.78"),
        ]),
        "review": (6, [
            ("Invoice #4471 attached for approval", "billing@vendor-portal.co · 0.47"),
            ("Unusual sign-in to your profile", "alerts@acct-notice.net · 0.39"),
        ]),
        "delivered": (32, [
            ("Weekly engineering sync notes", "team@company.com · 0.04"),
            ("Your order has shipped", "orders@shop.example · 0.08"),
        ]),
    }
    lanes = "".join(
        f'<div class="sg-lane {LANES[s]["cls"]}">{lane_head_html(s, cnt)}{lane_rows_html(items, status=s)}</div>'
        for s, (cnt, items) in demo.items()
    )

    _md(f"""
    {nav_html()}
    <section class="sg-how-hero">
      <a class="sg-back" href="./" target="_self">← BACK</a>
      <div class="sg-eyebrow">[ HOW IT WORKS ]</div>
      <div class="sg-h1" role="heading" aria-level="1">From inbox to verdict in three steps.</div>
      <p class="sg-lead">A supervised TF-IDF + logistic regression model scores every message. Here is how it performs and what it does with your mail.</p>
    </section>
    {metrics}
    <section class="sg-how" id="how">
      <div><div class="sg-step">→ 01</div><div class="sg-how-title">Connect</div><p>Add a Google App Password once. PhishGuard pulls your 50 newest emails over IMAP.</p></div>
      <div><div class="sg-step">→ 02</div><div class="sg-how-title">Classify</div><p>Each email is vectorized and scored by an L2 logistic regression model.</p></div>
      <div><div class="sg-step">→ 03</div><div class="sg-how-title">Decide</div><p>Threats are held back. Anything borderline waits for you to quarantine, approve or delete.</p></div>
    </section>
    <section class="sg-dash" id="dash">
      <div class="sg-dash-head">
        <div class="sg-h2" role="heading" aria-level="2">Three lanes. Zero guesswork.</div>
        <span class="sg-label">AUTO-SYNC EVERY 30S</span>
      </div>
      <div class="sg-lanes">{lanes}</div>
    </section>
    <section class="sg-how-cta">
      <div class="sg-h2" role="heading" aria-level="2">Ready to screen your inbox?</div>
      <div class="sg-cta-row">
        <a class="sg-btn sg-btn-primary" href="?view=login" target="_self">Connect Gmail →</a>
      </div>
    </section>
    <footer class="sg-footer"><span>PHISHGUARD © 2026</span><span>APP PASSWORD USED FOR READ-ONLY IMAP</span></footer>
    """)


# ------------------------------------------------------------------------------
# Screen 1: Login
# ------------------------------------------------------------------------------
def render_login_screen():
    st.markdown(nav_html(), unsafe_allow_html=True)

    left, right = st.columns([1.1, 1], gap="large")
    with left:
        _md("""
        <div class="sg-login-left">
          <div class="sg-eyebrow">[ STEP 01 / CONNECT ]</div>
          <div class="sg-h1" role="heading" aria-level="1">Connect your Gmail.</div>
          <p class="sg-lead">PhishGuard signs in once with a Google App Password, reads your 50 newest messages and sorts them into quarantined, review and safe.</p>
          <div class="sg-steps">
            <div><span>→ 01</span>Open <a href="https://myaccount.google.com/apppasswords" target="_blank" rel="noopener">myaccount.google.com/apppasswords</a></div>
            <div><span>→ 02</span>Name it PhishGuard and click Create</div>
            <div><span>→ 03</span>Paste the 16-character code here (needs 2-Step Verification)</div>
          </div>
        </div>
        """)

    with right:
        inline_error = None
        with st.container(key="pg_login_card"):
            with st.form("gmail_login_form", clear_on_submit=False, border=False):
                gmail_addr = st.text_input("Gmail address", placeholder="name@gmail.com")
                app_pass = st.text_input("App password", type="password", placeholder="16-character code")
                submitted = st.form_submit_button("Connect & screen inbox →", type="primary", width="stretch")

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
                                st.query_params.clear()
                                st.rerun()
                            except Exception as exc:
                                err_msg = str(exc)
                                if "AUTHENTICATIONFAILED" in err_msg or "Invalid credentials" in err_msg:
                                    inline_error = "Authentication failed. Verify your 16-character Google app password."
                                else:
                                    inline_error = f"Could not connect: {err_msg}"

                if inline_error:
                    st.markdown(
                        f'<div class="sg-error" role="alert">{_esc(inline_error)}</div>',
                        unsafe_allow_html=True,
                    )
            st.markdown(
                '<div class="sg-login-note">Read-only IMAP. PhishGuard never sends email.</div>',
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
# Screen 2: Inbox
# ------------------------------------------------------------------------------
_SEG_FROM_STATUS = {"quarantined": "Quarantined", "review": "Review", "delivered": "Safe"}


def _set_status_filter(seg_value):
    st.session_state["pg_status_seg"] = seg_value
    st.session_state["_attention_only"] = False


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

    # Lane summary: live counts, top 2 emails per lane
    lane_cols = st.columns(3, gap="small")
    for col, status in zip(lane_cols, ("quarantined", "review", "delivered")):
        lane_rows = sorted((r for r in rows if r["status"] == status), key=lambda r: r["score"], reverse=True)[:LANE_SLOTS]
        items = [
            (r["subject"], f"{_split_sender(r['sender'])[1]} · {r['score']:.2f}")
            for r in lane_rows
        ]
        with col:
            with st.container(key=f"pg_lane_{status}"):
                st.markdown(
                    lane_head_html(status, stats[status]) + lane_rows_html(items, status=status),
                    unsafe_allow_html=True,
                )
                st.button(
                    "View all →",
                    type="tertiary",
                    key=f"pg_view_{status}",
                    on_click=_set_status_filter,
                    args=(_SEG_FROM_STATUS[status],),
                )

    attention_count = stats["quarantined"] + stats["review"]
    s_left, s_right = st.columns([3, 1.2], vertical_alignment="center")
    with s_left:
        st.markdown(
            f'<div class="sg-synced-line">{stats["total"]} SYNCED · LATEST 50 GMAIL WINDOW</div>',
            unsafe_allow_html=True,
        )
    with s_right:
        if attention_count > 0:
            noun = "needs" if attention_count == 1 else "need"
            if st.button(f"{attention_count} {noun} attention →", type="tertiary", key="pg_attention_btn", width="stretch"):
                st.session_state["_attention_only"] = True
                st.rerun()

    # Search + segmented filter
    f_search, f_seg = st.columns([1.5, 2.5], vertical_alignment="bottom")
    with f_search:
        query = st.text_input(
            "Search emails",
            placeholder="Search sender, subject or reason",
            label_visibility="collapsed",
            key="pg_inbox_search",
        )

    seg_labels = {
        "All": f"ALL {stats['total']}",
        "Quarantined": f"QUARANTINED {stats['quarantined']}",
        "Review": f"REVIEW {stats['review']}",
        "Safe": f"SAFE {stats['delivered']}",
    }
    with f_seg:
        status_choice = st.radio(
            "Filter status",
            options=list(seg_labels.keys()),
            format_func=lambda k: seg_labels[k],
            horizontal=True,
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
        b1.markdown(
            f'<div class="sg-label">SHOWING {attention_count} EMAILS THAT NEED ATTENTION (QUARANTINED + REVIEW)</div>',
            unsafe_allow_html=True,
        )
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

    table_rows = [
        {
            "Status": status_text(r["status"]),
            "Risk": int(round(r["score"] * 100)),
            "Sender": _split_sender(r["sender"])[0],
            "Subject": r["subject"],
            "Reason": _table_reason(r["reason"]),
        }
        for r in filtered
    ]
    # Fixed pixel widths that sum to less than the 1176px content width, so the
    # table never needs a horizontal scrollbar and REASON stays fully visible.
    table_df = pd.DataFrame(table_rows)
    st.dataframe(
        table_df.style.map(_status_cell_style, subset=["Status"]),
        width="stretch",
        hide_index=True,
        row_height=44,
        column_config={
            "Status": st.column_config.TextColumn("STATUS", width=146),
            "Risk": st.column_config.ProgressColumn("RISK", min_value=0, max_value=100, format="%d%%", width=130),
            "Sender": st.column_config.TextColumn("SENDER", width=130),
            "Subject": st.column_config.TextColumn("SUBJECT", width=372),
            "Reason": st.column_config.TextColumn(
                "REASON",
                width=360,
                help="Why the model scored this email. Select the email below to see full detail.",
            ),
        },
    )

    # Inspect panel
    _md("""
    <div class="sg-section">
      <div class="sg-h2" role="heading" aria-level="2">Inspect email</div>
      <div class="sg-label">SELECT A MESSAGE TO VIEW OR OVERRIDE</div>
    </div>
    """)

    by_id = {r["id"]: r for r in filtered}

    def _format_option(rid):
        r = by_id[rid]
        s_name, _ = _split_sender(r["sender"])
        return f"{status_text(r['status'])} · {r['subject'][:70]} — {s_name[:32]}"

    selected_id = st.selectbox(
        "Select message to inspect",
        list(by_id.keys()),
        format_func=_format_option,
        label_visibility="collapsed",
        key="pg_inspect_select",
    )
    _inspect_select_status_css(list(by_id.values()), by_id.get(selected_id))

    if selected_id is not None and selected_id in by_id:
        msg = by_id[selected_id]
        status = msg["status"] if msg["status"] in LANES else "delivered"
        score_pct = int(round(msg["score"] * 100))
        _detected_by, clean_reason, ml_chips = _format_reason_and_chips(msg["reason"])
        body_text = (msg["body"] or "").strip()
        is_empty_body = (len(body_text) < 20) or (body_text == (msg["subject"] or "").strip())

        with st.container(key=f"pg_detail_{status}"):
            chips_html = ""
            if ml_chips:
                chips_html = '<div class="sg-chips" style="margin-top:8px">' + "".join(
                    f'<span class="sg-chip">{_esc(c)}</span>' for c in ml_chips
                ) + "</div>"

            if is_empty_body:
                body_html = '<div class="sg-body-empty"><span class="sg-label">NO PREVIEW TEXT AVAILABLE</span></div>'
            else:
                safe_body = _esc(body_text).replace("\r\n", "\n").replace("\r", "\n").replace("\n", "&#10;")
                body_html = f'<div class="sg-body" tabindex="0" aria-label="Email body">{safe_body}</div>'

            _md(f"""
            <div class="sg-detail-top">
              <div class="sg-detail-subj" role="heading" aria-level="3">{_esc(msg["subject"])}</div>
              <div class="sg-detail-status">
                {status_pill(status)}
                <div class="sg-risk">
                  <span class="sg-risk-num">{score_pct}%</span>
                  <div class="sg-risk-track" role="meter" aria-valuemin="0" aria-valuemax="100" aria-valuenow="{score_pct}" aria-label="Risk score">
                    <div class="sg-risk-fill" style="width:{score_pct}%"></div>
                  </div>
                </div>
              </div>
            </div>
            <div class="sg-meta">
              <div class="sg-label">FROM</div>
              <div class="sg-meta-val sg-mono">{_esc(msg["sender"])}</div>
              <div class="sg-label">REASON</div>
              <div class="sg-meta-val">{_esc(clean_reason)}{chips_html}</div>
            </div>
            {body_html}
            """)

            # Actions: Delete far left, Quarantine + Mark safe on the right
            col_del, _col_sp, col_quar, col_safe = st.columns([0.9, 2.3, 1.1, 1.1], vertical_alignment="center")
            with col_del:
                if st.button("Delete", type="tertiary", key=f"d_{msg['id']}"):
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
                if st.button("MARK SAFE", type="primary", key=f"s_{msg['id']}", width="stretch"):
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
# Screen 3: Model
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

    _md(f"""
    <div class="sg-model-head">
      <div class="sg-eyebrow">[ SUPERVISED LEARNING · PHISHTANK ]</div>
      <div class="sg-h1" role="heading" aria-level="1">Model performance</div>
      <div class="sg-label">TF-IDF + LOGISTIC REGRESSION (L2) · {metrics.get("total_samples", 315)} SAMPLES · {metrics.get("train_samples", 236)} TRAIN / {metrics.get("test_samples", 79)} HOLDOUT</div>
    </div>
    """)

    if labeled_rows:
        csv_name = st.session_state.get("uploaded_csv_name", "custom_dataset.csv")
        b_col1, b_col2 = st.columns([3.5, 1.3], vertical_alignment="center")
        with b_col1:
            st.markdown(
                f'<div class="sg-banner">SHOWING RESULTS FOR <b>{_esc(csv_name)}</b> · {total} ROWS</div>',
                unsafe_allow_html=True,
            )
        with b_col2:
            if st.button("Reset to holdout benchmark", type="tertiary", key="pg_reset_csv", width="stretch"):
                with get_connection() as conn:
                    conn.execute("DELETE FROM messages WHERE label IS NOT NULL")
                    conn.commit()
                st.session_state.pop("uploaded_csv_name", None)
                st.rerun()

    st.markdown(
        metrics_strip_html([
            (_pct(accuracy), f"ACCURACY · {tp + tn}/{total}", False),
            (_pct(precision), f"PRECISION · {tp}/{tp + fp}", False),
            (_pct(recall), f"RECALL · {tp}/{tp + fn} · {fn} MISSED", True),
            (_pct(f1), f"F1 · {total} EVALUATED", False),
        ]),
        unsafe_allow_html=True,
    )

    left, right = st.columns(2, gap="large")

    with left:
        with st.container(key="pg_card_cm"):
            fp_cls = "sg-cm-cell is-fp" + (" is-zero" if fp == 0 else "")
            fn_cls = "sg-cm-cell is-fn" + (" is-zero" if fn == 0 else "")
            _md(f"""
            <div class="sg-h3" role="heading" aria-level="3">Confusion matrix</div>
            <div class="sg-cm">
              <div class="sg-label sg-cm-top">PREDICTED →</div>
              <div class="sg-label sg-cm-col" style="grid-column:3">PHISHING</div>
              <div class="sg-label sg-cm-col" style="grid-column:4">LEGITIMATE</div>
              <div class="sg-label sg-cm-side">ACTUAL ↓</div>
              <div class="sg-label sg-cm-row" style="grid-row:3">PHISHING</div>
              <div class="sg-cm-cell" style="grid-column:3;grid-row:3">
                <div class="sg-cm-num">{tp}</div><div class="sg-cm-cap">TRUE POSITIVE · PHISHING BLOCKED</div>
              </div>
              <div class="{fn_cls}" style="grid-column:4;grid-row:3">
                <div class="sg-cm-num">{fn}</div><div class="sg-cm-cap">FALSE NEGATIVE · PHISHING MISSED</div>
              </div>
              <div class="sg-label sg-cm-row" style="grid-row:4">LEGITIMATE</div>
              <div class="{fp_cls}" style="grid-column:3;grid-row:4">
                <div class="sg-cm-num">{fp}</div><div class="sg-cm-cap">FALSE POSITIVE · SAFE MAIL FLAGGED</div>
              </div>
              <div class="sg-cm-cell" style="grid-column:4;grid-row:4">
                <div class="sg-cm-num">{tn}</div><div class="sg-cm-cap">TRUE NEGATIVE · SAFE MAIL DELIVERED</div>
              </div>
            </div>
            """)

    with right:
        if metrics and metrics.get("top_features"):
            with st.container(key="pg_card_signals"):
                top_10 = metrics["top_features"][:10]
                max_w = max((float(w) for _, w in top_10), default=1.0) or 1.0
                bars = "".join(
                    f'<div class="sg-sig-row"><span class="sg-sig-word">{_esc(word)}</span>'
                    f'<div class="sg-sig-track"><div class="sg-sig-bar" style="width:{min(max(int(round(float(weight) / max_w * 100)), 4), 100)}%"></div></div>'
                    f'<span class="sg-sig-val">{float(weight):.2f}</span></div>'
                    for word, weight in top_10
                )
                st.markdown(
                    f'<div class="sg-h3" role="heading" aria-level="3">Top phishing signals</div><div class="sg-sig">{bars}</div>',
                    unsafe_allow_html=True,
                )

    # Full-width row: dataset tester spans the page so no column is left half-empty.
    with st.container():
        with st.container(key="pg_card_dataset"):
            _md("""
            <div class="sg-dataset-head">
              <div class="sg-h3" role="heading" aria-level="3">Test your own dataset</div>
              <div class="sg-dataset-req">
                <span class="sg-label">REQUIRED COLUMNS</span>
                <div class="sg-chips">
                  <span class="sg-chip">sender</span><span class="sg-chip">subject</span><span class="sg-chip">body</span><span class="sg-chip">label</span>
                </div>
              </div>
            </div>
            """)

            u_drop, u_col1, u_col2 = st.columns([2.2, 1, 1], vertical_alignment="center")
            with u_drop:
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
                    "Sample CSV",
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
# App shell
# ------------------------------------------------------------------------------
def render_app_topbar(gmail_addr, app_pass):
    sync_hhmm = _format_sync_hhmm(st.session_state.get("last_sync_time", "Active"))
    with st.container(key="pg_topbar"):
        h_left, h_status, h_sync, h_logout = st.columns([2.6, 1.6, 0.9, 0.7], vertical_alignment="center")
        with h_left:
            st.markdown(
                f'<div class="sg-topbar-left">{logo_html()}<span class="sg-account">{_esc(gmail_addr)}</span></div>',
                unsafe_allow_html=True,
            )
        with h_status:
            st.markdown(
                f'<div class="sg-sync"><span class="sg-dot" aria-hidden="true"></span>AUTO-SYNC · {_esc(sync_hhmm)}</div>',
                unsafe_allow_html=True,
            )
        with h_sync:
            if st.button("Sync now", type="secondary", width="stretch", key="pg_sync_btn"):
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
                st.query_params.clear()
                st.rerun()


def main():
    if not restore_gmail_session():
        view = st.query_params.get("view")
        if view == "login":
            render_login_screen()
        elif view == "how":
            render_how_page()
        else:
            render_landing_page()
        return

    gmail_addr = st.session_state["gmail"]
    app_pass = st.session_state["gmail_password"]

    render_app_topbar(gmail_addr, app_pass)
    tab_inbox, tab_eval = st.tabs([":material/inbox: INBOX", ":material/monitoring: MODEL"])
    # Fill the Model tab first: it only reads cached metrics and is instant.
    # The Inbox ends with the auto-sync check (a live IMAP fetch), which would
    # otherwise leave the Model tab blank until Gmail responds. Tab order on
    # screen is unchanged; only the order the script fills them in.
    with tab_eval:
        render_model_accuracy_tab()
    with tab_inbox:
        render_top_50_tab(gmail_addr, app_pass)


if __name__ == "__main__":
    main()
