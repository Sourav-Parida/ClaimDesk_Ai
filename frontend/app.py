"""Modern local UI for chat, claim-officer, and claim-reviewer workflows."""

import ast
import html
import json
import os
from datetime import datetime
from uuid import uuid4

import requests
import streamlit as st

st.set_page_config(
    page_title="ClaimDesk AI - Motor Claims",
    page_icon=":material/shield:",
    layout="wide",
    initial_sidebar_state="expanded",
)

api = os.getenv("CLAIMDESK_AI_API_URL", "http://127.0.0.1:8000")

# ---------------------------------------------------------------------------
# Design System & Custom CSS
# ---------------------------------------------------------------------------

CUSTOM_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');

:root {
    --kh-bg: #F8FAFC;
    --kh-surface: #FFFFFF;
    --kh-surface-subtle: #F1F5F9;
    --kh-border: #E2E8F0;
    --kh-border-strong: #CBD5E1;
    --kh-text: #0F172A;
    --kh-text-secondary: #475569;
    --kh-text-muted: #64748B;
    --kh-primary: #2563EB;
    --kh-primary-hover: #1D4ED8;
    --kh-primary-soft: #EFF6FF;
    --kh-primary-border: #BFDBFE;
    --kh-success: #059669;
    --kh-success-soft: #ECFDF5;
    --kh-success-border: #A7F3D0;
    --kh-warning: #D97706;
    --kh-warning-soft: #FFFBEB;
    --kh-warning-border: #FDE68A;
    --kh-danger: #DC2626;
    --kh-danger-soft: #FEF2F2;
    --kh-danger-border: #FECACA;
    --kh-info: #0284C7;
    --kh-info-soft: #F0F9FF;
    --kh-info-border: #BAE6FD;
    --kh-violet: #6D28D9;
    --kh-violet-soft: #F5F3FF;
    --kh-violet-border: #DDD6FE;
    --kh-radius-sm: 8px;
    --kh-radius-md: 12px;
    --kh-radius-lg: 16px;
    --kh-shadow-xs: 0 1px 2px rgba(15, 23, 42, 0.04);
    --kh-shadow-sm: 0 1px 3px rgba(15, 23, 42, 0.05), 0 1px 2px rgba(15, 23, 42, 0.03);
    --kh-shadow-md: 0 4px 12px rgba(15, 23, 42, 0.06), 0 1px 3px rgba(15, 23, 42, 0.04);
}

/* Global typography & canvas */
html, body, [class*="css"], .stApp {
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
    color: var(--kh-text);
    background-color: var(--kh-bg);
}

/* Minimal chrome: hide footer & rainbow decoration, keep sidebar toggle intact */
#MainMenu, footer, [data-testid="stDecoration"] {
    visibility: hidden;
    display: none;
}

header[data-testid="stHeader"] {
    background: rgba(248, 250, 252, 0.82);
    backdrop-filter: blur(8px);
}

.block-container {
    max-width: 1180px;
    padding-top: 2.25rem;
    padding-bottom: 3rem;
    padding-left: 2rem;
    padding-right: 2rem;
}

/* Sidebar refinement */
section[data-testid="stSidebar"] {
    background-color: var(--kh-surface);
    border-right: 1px solid var(--kh-border);
}

section[data-testid="stSidebar"] > div:first-child {
    padding-top: 1.5rem;
    padding-left: 1rem;
    padding-right: 1rem;
}

.kh-brand {
    display: flex;
    align-items: center;
    gap: 0.7rem;
    padding: 0.25rem 0.25rem 1.15rem 0.25rem;
    margin-bottom: 0.75rem;
    border-bottom: 1px solid var(--kh-border);
}

.kh-brand-icon {
    width: 36px;
    height: 36px;
    border-radius: 10px;
    background: linear-gradient(135deg, #2563EB 0%, #1D4ED8 100%);
    color: #FFFFFF;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    flex-shrink: 0;
    box-shadow: 0 2px 6px rgba(37, 99, 235, 0.28);
}

.kh-brand-title {
    font-size: 1.02rem;
    font-weight: 700;
    letter-spacing: -0.02em;
    color: var(--kh-text);
    line-height: 1.15;
}

.kh-brand-sub {
    font-size: 0.73rem;
    font-weight: 500;
    color: var(--kh-text-muted);
    margin-top: 2px;
}

.kh-nav-label {
    font-size: 0.68rem;
    font-weight: 600;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: var(--kh-text-muted);
    padding: 0.4rem 0.35rem 0.35rem 0.35rem;
    margin-top: 0.25rem;
}

/* Sidebar radio as clean navigation pills */
section[data-testid="stSidebar"] div[role="radiogroup"] {
    gap: 0.3rem;
}

section[data-testid="stSidebar"] div[role="radiogroup"] > label {
    display: flex;
    align-items: center;
    padding: 0.62rem 0.85rem;
    border-radius: var(--kh-radius-sm);
    border: 1px solid transparent;
    cursor: pointer;
    transition: background-color 0.15s ease, border-color 0.15s ease, color 0.15s ease;
    margin-bottom: 0;
}

section[data-testid="stSidebar"] div[role="radiogroup"] > label:hover {
    background-color: var(--kh-surface-subtle);
}

section[data-testid="stSidebar"] div[role="radiogroup"] > label[data-checked="true"],
section[data-testid="stSidebar"] div[role="radiogroup"] > label:has(input:checked) {
    background-color: var(--kh-primary-soft);
    border-color: var(--kh-primary-border);
    color: var(--kh-primary-hover);
}

section[data-testid="stSidebar"] div[role="radiogroup"] > label > div:first-child {
    display: none;
}

section[data-testid="stSidebar"] div[role="radiogroup"] > label p {
    font-size: 0.9rem;
    font-weight: 500;
    color: inherit;
    margin: 0;
}

section[data-testid="stSidebar"] div[role="radiogroup"] > label:has(input:checked) p {
    font-weight: 600;
    color: var(--kh-primary-hover);
}

.kh-sidebar-divider {
    height: 1px;
    background: var(--kh-border);
    margin: 1.25rem 0 0.85rem 0;
}

.kh-sidebar-meta {
    font-size: 0.72rem;
    color: var(--kh-text-muted);
    padding: 0.5rem 0.35rem 0 0.35rem;
    line-height: 1.45;
}

/* Health status pill in sidebar */
.kh-health-card {
    display: flex;
    align-items: flex-start;
    gap: 0.55rem;
    background: var(--kh-success-soft);
    border: 1px solid var(--kh-success-border);
    border-radius: var(--kh-radius-sm);
    padding: 0.65rem 0.75rem;
    margin-top: 0.5rem;
    font-size: 0.8rem;
    color: #065F46;
}

.kh-health-dot {
    width: 8px;
    height: 8px;
    border-radius: 50%;
    background: var(--kh-success);
    margin-top: 5px;
    flex-shrink: 0;
}

/* Page header */
.kh-page-header {
    display: flex;
    align-items: flex-start;
    justify-content: space-between;
    gap: 1rem;
    margin-bottom: 1.15rem;
    flex-wrap: wrap;
}

.kh-page-title {
    font-size: 1.65rem;
    font-weight: 700;
    letter-spacing: -0.025em;
    color: var(--kh-text);
    margin: 0;
    line-height: 1.2;
}

.kh-page-subtitle {
    font-size: 0.92rem;
    color: var(--kh-text-muted);
    margin: 0.3rem 0 0 0;
    line-height: 1.45;
}

.kh-section-bar {
    margin: 0.35rem 0 0.85rem 0;
}

.kh-section-title {
    font-size: 1.1rem;
    font-weight: 600;
    letter-spacing: -0.015em;
    color: var(--kh-text);
    margin: 0;
}

.kh-section-desc {
    font-size: 0.84rem;
    color: var(--kh-text-muted);
    margin: 0.18rem 0 0 0;
}

/* Status badges & pills */
.kh-badge {
    display: inline-flex;
    align-items: center;
    gap: 0.35rem;
    padding: 0.24rem 0.65rem;
    border-radius: 999px;
    font-size: 0.76rem;
    font-weight: 600;
    line-height: 1.3;
    border: 1px solid transparent;
    white-space: nowrap;
}

.kh-badge-dot {
    width: 6px;
    height: 6px;
    border-radius: 50%;
    flex-shrink: 0;
}

.kh-badge--blue { background: var(--kh-primary-soft); color: var(--kh-primary-hover); border-color: var(--kh-primary-border); }
.kh-badge--blue .kh-badge-dot { background: var(--kh-primary); }

.kh-badge--green { background: var(--kh-success-soft); color: #047857; border-color: var(--kh-success-border); }
.kh-badge--green .kh-badge-dot { background: var(--kh-success); }

.kh-badge--amber { background: var(--kh-warning-soft); color: #B45309; border-color: var(--kh-warning-border); }
.kh-badge--amber .kh-badge-dot { background: var(--kh-warning); }

.kh-badge--red { background: var(--kh-danger-soft); color: #B91C1C; border-color: var(--kh-danger-border); }
.kh-badge--red .kh-badge-dot { background: var(--kh-danger); }

.kh-badge--violet { background: var(--kh-violet-soft); color: var(--kh-violet); border-color: var(--kh-violet-border); }
.kh-badge--violet .kh-badge-dot { background: var(--kh-violet); }

.kh-badge--slate { background: var(--kh-surface-subtle); color: var(--kh-text-secondary); border-color: var(--kh-border); }
.kh-badge--slate .kh-badge-dot { background: var(--kh-text-muted); }

/* Tabs refinement */
div[data-testid="stTabs"] [role="tablist"] {
    gap: 0.75rem;
    border-bottom: 1px solid var(--kh-border);
    margin-bottom: 1.1rem;
}

div[data-testid="stTabs"] button[role="tab"] {
    padding: 0.55rem 0.95rem 0.7rem 0.95rem;
    border-radius: var(--kh-radius-sm) var(--kh-radius-sm) 0 0;
    font-size: 0.9rem;
    font-weight: 500;
    color: var(--kh-text-muted);
    transition: color 0.15s ease, background-color 0.15s ease;
}

div[data-testid="stTabs"] button[role="tab"]:hover {
    color: var(--kh-text);
    background-color: rgba(226, 232, 240, 0.35);
}

div[data-testid="stTabs"] button[role="tab"][aria-selected="true"] {
    color: var(--kh-primary);
    font-weight: 600;
}

div[data-testid="stTabs"] [data-baseweb="tab-highlight"] {
    background-color: var(--kh-primary);
    height: 2px;
    border-radius: 2px;
}

/* Stateful workspace selectors styled as tabs; their selected value survives reruns. */
div[class*="st-key-kh_"] [role="radiogroup"] {
    gap: 0.75rem;
    border-bottom: 1px solid var(--kh-border);
    margin-bottom: 1.1rem;
}
div[class*="st-key-kh_"] [role="radiogroup"] > label {
    padding: 0.55rem 0.95rem 0.7rem;
    border-bottom: 2px solid transparent;
    color: var(--kh-text-muted);
    font-size: 0.9rem;
    font-weight: 500;
}
div[class*="st-key-kh_"] [role="radiogroup"] > label:has(input:checked) {
    border-bottom-color: var(--kh-primary);
    color: var(--kh-primary);
    font-weight: 600;
}
div[class*="st-key-kh_"] [role="radiogroup"] > label > div:first-child {
    display: none;
}

/* Native bordered containers as elevated white cards */
div[data-testid="stVerticalBlockBorderWrapper"] {
    background-color: var(--kh-surface);
    border: 1px solid var(--kh-border) !important;
    border-radius: var(--kh-radius-md) !important;
    box-shadow: var(--kh-shadow-xs);
}

/* Form container polish */
div[data-testid="stForm"] {
    background-color: var(--kh-surface);
    border: 1px solid var(--kh-border);
    border-radius: var(--kh-radius-md);
    padding: 1.15rem 1.25rem;
    box-shadow: var(--kh-shadow-xs);
}

/* Buttons */
.stButton > button,
.stFormSubmitButton > button,
.stDownloadButton > button {
    border-radius: var(--kh-radius-sm);
    font-weight: 500;
    font-size: 0.87rem;
    padding: 0.48rem 0.95rem;
    transition: background-color 0.15s ease, border-color 0.15s ease, box-shadow 0.15s ease;
}

.stButton > button[kind="primary"],
.stFormSubmitButton > button[kind="primary"] {
    background-color: var(--kh-primary);
    border-color: var(--kh-primary);
    color: #FFFFFF;
    box-shadow: 0 1px 2px rgba(37, 99, 235, 0.25);
}

.stButton > button[kind="primary"]:hover,
.stFormSubmitButton > button[kind="primary"]:hover {
    background-color: var(--kh-primary-hover);
    border-color: var(--kh-primary-hover);
    box-shadow: 0 2px 6px rgba(37, 99, 235, 0.3);
}

.stButton > button[kind="secondary"],
.stFormSubmitButton > button[kind="secondary"],
.stDownloadButton > button[kind="secondary"] {
    background-color: var(--kh-surface);
    border-color: var(--kh-border-strong);
    color: var(--kh-text);
    box-shadow: var(--kh-shadow-xs);
}

.stButton > button[kind="secondary"]:hover,
.stFormSubmitButton > button[kind="secondary"]:hover,
.stDownloadButton > button[kind="secondary"]:hover {
    background-color: var(--kh-surface-subtle);
    border-color: #94A3B8;
}

.stButton > button[kind="tertiary"] {
    color: var(--kh-text-muted);
}

.stButton > button[kind="tertiary"]:hover {
    color: var(--kh-text);
    background-color: var(--kh-surface-subtle);
}

/* Inputs, selectboxes & textareas */
.stTextInput input,
.stTextArea textarea,
div[data-baseweb="select"] > div {
    border-radius: var(--kh-radius-sm) !important;
    border-color: var(--kh-border-strong) !important;
    background-color: var(--kh-surface) !important;
    font-size: 0.9rem !important;
    transition: border-color 0.15s ease, box-shadow 0.15s ease;
}

.stTextInput input:focus,
.stTextArea textarea:focus,
div[data-baseweb="select"] > div:focus-within {
    border-color: var(--kh-primary) !important;
    box-shadow: 0 0 0 3px rgba(37, 99, 235, 0.12) !important;
}

/* Chat messages */
div[data-testid="stChatMessage"] {
    background-color: var(--kh-surface);
    border: 1px solid var(--kh-border);
    border-radius: var(--kh-radius-md);
    padding: 0.95rem 1.15rem;
    margin-bottom: 0.7rem;
    box-shadow: var(--kh-shadow-xs);
    gap: 0.8rem;
}

div[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) {
    background-color: var(--kh-primary-soft);
    border-color: var(--kh-primary-border);
}

div[data-testid="stChatMessageAvatarUser"] {
    background-color: var(--kh-primary) !important;
    color: #FFFFFF !important;
    border-radius: 9px !important;
}

div[data-testid="stChatMessageAvatarAssistant"] {
    background-color: #0F172A !important;
    color: #FFFFFF !important;
    border-radius: 9px !important;
}

div[data-testid="stChatMessage"] p {
    line-height: 1.6;
    font-size: 0.93rem;
}

/* Chat input bar */
div[data-testid="stChatInput"] {
    border-radius: 14px !important;
    border: 1px solid var(--kh-border-strong) !important;
    background-color: var(--kh-surface) !important;
    box-shadow: var(--kh-shadow-sm) !important;
    transition: border-color 0.15s ease, box-shadow 0.15s ease;
}

div[data-testid="stChatInput"]:focus-within {
    border-color: var(--kh-primary) !important;
    box-shadow: 0 0 0 3px rgba(37, 99, 235, 0.12), var(--kh-shadow-sm) !important;
}

/* Spinner styling */
div[data-testid="stSpinner"] {
    padding: 0.45rem 0.75rem;
    border-radius: var(--kh-radius-sm);
    background-color: var(--kh-primary-soft);
    border: 1px solid var(--kh-primary-border);
    color: var(--kh-primary-hover);
    font-size: 0.88rem;
    font-weight: 500;
}

/* Expanders */
div[data-testid="stExpander"] {
    border: 1px solid var(--kh-border) !important;
    border-radius: var(--kh-radius-sm) !important;
    background-color: var(--kh-bg) !important;
    margin-top: 0.5rem;
}

div[data-testid="stExpander"] summary {
    font-size: 0.84rem;
    font-weight: 500;
    color: var(--kh-text-secondary);
}

/* Alerts */
div[data-testid="stAlert"] {
    border-radius: var(--kh-radius-sm);
    font-size: 0.89rem;
}

/* Dataframes */
div[data-testid="stDataFrame"] {
    border: 1px solid var(--kh-border);
    border-radius: var(--kh-radius-sm);
    overflow: hidden;
}

/* Custom cards & grids */
.kh-card {
    background: var(--kh-surface);
    border: 1px solid var(--kh-border);
    border-radius: var(--kh-radius-md);
    padding: 1.15rem 1.25rem;
    box-shadow: var(--kh-shadow-xs);
    margin-bottom: 0.9rem;
}

.kh-card-header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 0.75rem;
    padding-bottom: 0.8rem;
    margin-bottom: 0.85rem;
    border-bottom: 1px solid var(--kh-border);
    flex-wrap: wrap;
}

.kh-card-title {
    font-size: 0.96rem;
    font-weight: 600;
    color: var(--kh-text);
    margin: 0;
    letter-spacing: -0.01em;
}

.kh-card-id {
    font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
    font-size: 0.94rem;
    font-weight: 600;
    color: var(--kh-text);
}

.kh-detail-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(185px, 1fr));
    gap: 0.85rem 1.15rem;
}

.kh-field-label {
    font-size: 0.71rem;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    color: var(--kh-text-muted);
    margin-bottom: 0.2rem;
}

.kh-field-value {
    font-size: 0.92rem;
    font-weight: 500;
    color: var(--kh-text);
    font-variant-numeric: tabular-nums;
}

.kh-desc-box {
    background: var(--kh-bg);
    border: 1px solid var(--kh-border);
    border-radius: var(--kh-radius-sm);
    padding: 0.75rem 0.95rem;
    margin-top: 0.95rem;
    font-size: 0.89rem;
    color: var(--kh-text-secondary);
    line-height: 1.55;
}

.kh-chip-row {
    display: flex;
    flex-wrap: wrap;
    gap: 0.4rem;
    margin-top: 0.3rem;
}

.kh-chip {
    display: inline-flex;
    align-items: center;
    padding: 0.2rem 0.58rem;
    border-radius: 6px;
    font-size: 0.77rem;
    font-weight: 500;
    background: var(--kh-surface-subtle);
    color: var(--kh-text-secondary);
    border: 1px solid var(--kh-border);
}

.kh-chip--green {
    background: var(--kh-success-soft);
    color: #047857;
    border-color: var(--kh-success-border);
}

.kh-chip--amber {
    background: var(--kh-warning-soft);
    color: #B45309;
    border-color: var(--kh-warning-border);
}

.kh-chip--blue {
    background: var(--kh-primary-soft);
    color: var(--kh-primary-hover);
    border-color: var(--kh-primary-border);
}

.kh-cite-row {
    display: flex;
    flex-wrap: wrap;
    gap: 0.35rem;
    margin-top: 0.65rem;
    padding-top: 0.55rem;
    border-top: 1px dashed var(--kh-border);
}

.kh-cite-pill {
    display: inline-flex;
    align-items: center;
    gap: 0.25rem;
    padding: 0.18rem 0.55rem;
    border-radius: 6px;
    font-size: 0.73rem;
    font-weight: 500;
    color: var(--kh-text-secondary);
    background: var(--kh-surface-subtle);
    border: 1px solid var(--kh-border);
    font-variant-numeric: tabular-nums;
}

.kh-evidence-groups {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(210px, 1fr));
    gap: 0.85rem;
    margin-top: 0.9rem;
    padding-top: 0.85rem;
    border-top: 1px solid var(--kh-border);
}

/* Recommendation banner */
.kh-rec-banner {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 0.75rem;
    padding: 0.8rem 1rem;
    border-radius: var(--kh-radius-sm);
    margin-bottom: 0.85rem;
    border: 1px solid var(--kh-info-border);
    background: var(--kh-info-soft);
    color: #075985;
    flex-wrap: wrap;
}

.kh-rec-banner--green { background: var(--kh-success-soft); border-color: var(--kh-success-border); color: #065F46; }
.kh-rec-banner--amber { background: var(--kh-warning-soft); border-color: var(--kh-warning-border); color: #92400E; }
.kh-rec-banner--red { background: var(--kh-danger-soft); border-color: var(--kh-danger-border); color: #991B1B; }

.kh-rec-label {
    font-size: 0.72rem;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    opacity: 0.8;
}

.kh-rec-value {
    font-size: 0.98rem;
    font-weight: 700;
    letter-spacing: -0.01em;
}

/* Estimate invoice table */
.kh-estimate-group {
    font-size: 0.71rem;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    color: var(--kh-text-muted);
    padding: 0.5rem 0 0.25rem 0;
}

.kh-line-item {
    display: flex;
    align-items: baseline;
    justify-content: space-between;
    gap: 1rem;
    padding: 0.48rem 0;
    border-bottom: 1px solid #F1F5F9;
    font-size: 0.89rem;
}

.kh-line-item--subtotal {
    border-top: 1px solid var(--kh-border);
    border-bottom: 1px solid var(--kh-border);
    font-weight: 600;
    padding: 0.55rem 0;
    margin-top: 0.15rem;
}

.kh-line-item--last {
    border-bottom: none;
}

.kh-line-sub {
    font-size: 0.77rem;
    color: var(--kh-text-muted);
    margin-top: 1px;
}

.kh-line-amount {
    font-weight: 600;
    font-variant-numeric: tabular-nums;
    white-space: nowrap;
    color: var(--kh-text);
}

.kh-total-bar {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 1rem;
    background: linear-gradient(135deg, #F8FAFC 0%, #EFF6FF 100%);
    border: 1px solid var(--kh-primary-border);
    border-radius: var(--kh-radius-sm);
    padding: 0.95rem 1.1rem;
    margin-top: 0.8rem;
    flex-wrap: wrap;
}

.kh-total-label {
    font-size: 0.95rem;
    font-weight: 600;
    color: var(--kh-text);
}

.kh-total-sub {
    font-size: 0.77rem;
    color: var(--kh-text-muted);
    margin-top: 2px;
}

.kh-total-amount {
    font-size: 1.45rem;
    font-weight: 700;
    color: var(--kh-primary-hover);
    letter-spacing: -0.02em;
    font-variant-numeric: tabular-nums;
}

/* KPI grid */
.kh-kpi-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(155px, 1fr));
    gap: 0.75rem;
    margin: 0.5rem 0 1.1rem 0;
}

.kh-kpi-card {
    background: var(--kh-surface);
    border: 1px solid var(--kh-border);
    border-radius: var(--kh-radius-md);
    padding: 0.9rem 1rem;
    box-shadow: var(--kh-shadow-xs);
}

.kh-kpi-top {
    display: flex;
    align-items: center;
    gap: 0.4rem;
    font-size: 0.78rem;
    font-weight: 500;
    color: var(--kh-text-muted);
}

.kh-kpi-dot {
    width: 7px;
    height: 7px;
    border-radius: 50%;
    flex-shrink: 0;
}

.kh-kpi-value {
    font-size: 1.65rem;
    font-weight: 700;
    color: var(--kh-text);
    letter-spacing: -0.02em;
    margin-top: 0.35rem;
    line-height: 1.15;
    font-variant-numeric: tabular-nums;
}

/* Empty state card */
.kh-empty {
    background: var(--kh-surface);
    border: 1px dashed var(--kh-border-strong);
    border-radius: var(--kh-radius-md);
    padding: 2rem 1.5rem;
    text-align: center;
    margin: 0.75rem 0 1rem 0;
}

.kh-empty-icon {
    width: 44px;
    height: 44px;
    border-radius: 12px;
    background: var(--kh-primary-soft);
    color: var(--kh-primary);
    border: 1px solid var(--kh-primary-border);
    display: inline-flex;
    align-items: center;
    justify-content: center;
    margin-bottom: 0.8rem;
}

.kh-empty-title {
    font-size: 1rem;
    font-weight: 600;
    color: var(--kh-text);
    margin: 0 0 0.3rem 0;
}

.kh-empty-desc {
    font-size: 0.87rem;
    color: var(--kh-text-muted);
    width: 100%;
    margin: 0 auto;
    line-height: 1.5;
    text-align: center !important;
}

.kh-empty-hints {
    display: flex;
    flex-wrap: wrap;
    justify-content: center;
    gap: 0.45rem;
    margin-top: 1rem;
}

.kh-muted-note {
    font-size: 0.78rem;
    color: var(--kh-text-muted);
    margin-top: 0.55rem;
    line-height: 1.45;
}

/* Responsive adjustments */
@media (max-width: 768px) {
    .block-container {
        padding-left: 1rem;
        padding-right: 1rem;
        padding-top: 1.75rem;
    }
    .kh-page-title {
        font-size: 1.38rem;
    }
    .kh-total-amount {
        font-size: 1.25rem;
    }
    .kh-kpi-grid {
        grid-template-columns: repeat(2, minmax(0, 1fr));
    }
}
</style>
"""

st.markdown(CUSTOM_CSS, unsafe_allow_html=True)

# Inline SVG icons for small branded & empty-state marks
_BRAND_SVG = (
    '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" '
    'stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
    '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/>'
    '<path d="m9 12 2 2 4-4"/></svg>'
)
_CHAT_SVG = (
    '<svg width="21" height="21" viewBox="0 0 24 24" fill="none" '
    'stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round">'
    '<path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/></svg>'
)
_SPARK_SVG = (
    '<svg width="21" height="21" viewBox="0 0 24 24" fill="none" '
    'stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round">'
    '<path d="M12 3l1.9 5.8L20 10.5l-6.1 1.7L12 18l-1.9-5.8L4 10.5l6.1-1.7L12 3z"/>'
    '<path d="M19 16l.8 2.2L22 19l-2.2.8L19 22l-.8-2.2L16 19l2.2-.8L19 16z"/></svg>'
)
_INBOX_SVG = (
    '<svg width="21" height="21" viewBox="0 0 24 24" fill="none" '
    'stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round">'
    '<polyline points="22 12 16 12 14 15 10 15 8 12 2 12"/>'
    '<path d="M5.45 5.11L2 12v6a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2v-6l-3.45-6.89A2 2 0 0 0 16.76 4H7.24a2 2 0 0 0-1.79 1.11z"/></svg>'
)

# ---------------------------------------------------------------------------
# Helpers & Backend Client
# ---------------------------------------------------------------------------


def esc(value):
    """Safely escape any dynamic text before embedding in HTML."""
    return html.escape("" if value is None else str(value))


def humanize(value):
    """Convert snake_case status strings into clean title-case labels."""
    return str(value or "-").replace("_", " ").strip().title()


def status_tone(status):
    """Map status / recommendation values to semantic badge color tones."""
    key = str(status or "").lower()
    if any(word in key for word in ("approve", "covered", "available", "complete", "done", "online")):
        if "not_" in key or "reject" in key:
            return "red"
        return "green"
    if any(word in key for word in ("reject", "fail", "denied", "excluded", "not_covered")):
        return "red"
    if any(word in key for word in ("awaiting", "pending", "waiting", "need", "missing", "review_required", "escalat")):
        return "amber"
    if any(word in key for word in ("report_generated", "ready")):
        return "violet"
    if any(word in key for word in ("progress", "submitted")):
        return "blue"
    return "slate"


def badge_html(label, tone="slate"):
    """Return a clean pill badge HTML snippet."""
    return (
        f'<span class="kh-badge kh-badge--{esc(tone)}">'
        f'<span class="kh-badge-dot"></span>{esc(label)}</span>'
    )


def render_page_header(title, subtitle, right_html=""):
    """Render a minimal page header band."""
    right_block = f'<div>{right_html}</div>' if right_html else ""
    st.markdown(
        f'<div class="kh-page-header">'
        f'<div><h1 class="kh-page-title">{esc(title)}</h1>'
        f'<p class="kh-page-subtitle">{esc(subtitle)}</p></div>'
        f'{right_block}</div>',
        unsafe_allow_html=True,
    )


def render_section_header(title, description=""):
    """Render a compact section title with optional one-line description."""
    desc_html = f'<p class="kh-section-desc">{esc(description)}</p>' if description else ""
    st.markdown(
        f'<div class="kh-section-bar">'
        f'<div class="kh-section-title">{esc(title)}</div>{desc_html}</div>',
        unsafe_allow_html=True,
    )


def render_empty_state(icon_svg, title, description, hints=None):
    """Render a calm, minimal empty state card."""
    hints_html = ""
    if hints:
        pills = "".join(f'<span class="kh-chip">{esc(item)}</span>' for item in hints)
        hints_html = f'<div class="kh-empty-hints">{pills}</div>'
    st.markdown(
        f'<div class="kh-empty">'
        f'<div class="kh-empty-icon">{icon_svg}</div>'
        f'<div class="kh-empty-title">{esc(title)}</div>'
        f'<p class="kh-empty-desc">{esc(description)}</p>'
        f'{hints_html}</div>',
        unsafe_allow_html=True,
    )


def set_flash(message, level="success"):
    """Persist a one-shot feedback message across st.rerun()."""
    st.session_state._kh_flash = (level, message)


def show_flash():
    """Display and clear any queued one-shot feedback message."""
    flash = st.session_state.pop("_kh_flash", None)
    if not flash:
        return
    level, message = flash
    if level == "success":
        st.success(message, icon=":material/check_circle:")
    elif level == "info":
        st.info(message, icon=":material/info:")
    elif level == "warning":
        st.warning(message, icon=":material/warning:")
    else:
        st.error(message, icon=":material/error:")


def request(method, path, **options):
    try:
        response = requests.request(method, api + path, timeout=300, **options)
        if not response.ok:
            st.error(response.text, icon=":material/error:")
            st.stop()
        return response.json()
    except requests.RequestException as error:
        st.error(
            f"Cannot reach the API. Check the server and try again. ({error})",
            icon=":material/cloud_off:",
        )
        st.stop()


def refresh_workspace_tab(tab_key, audience):
    """Refresh the data behind a selected workspace tab when it changes."""
    selected = st.session_state.get(tab_key)
    if audience == "officer":
        if selected == "Generated Reports":
            st.session_state.generated_reports = request("GET", "/reviews/generated-reports")
        elif selected == "Track Claims":
            st.session_state.claim_tracking_cases = request("GET", "/reviews/cases")
    elif audience == "reviewer":
        if selected == "Review Queue":
            st.session_state.shared_claim_cases = request("GET", "/reviews/cases")
        elif selected == "Track Claims":
            st.session_state.shared_claim_cases = request("GET", "/reviews/cases")


def format_timestamp(value):
    """Format stored ISO timestamps as dd-Mon-yyyy HH:MM:SS (24-hour time)."""
    if not value:
        return "-"
    try:
        normalized = value.replace("Z", "+00:00") if isinstance(value, str) else value
        return datetime.fromisoformat(normalized).strftime("%d-%b-%Y %H:%M:%S")
    except (TypeError, ValueError):
        return str(value)


# ---------------------------------------------------------------------------
# Domain UI Components
# ---------------------------------------------------------------------------


def show_claim_details(claim):
    """Render a claim record as a clean structured card."""
    if not claim:
        return

    claim_id = claim.get("claim_id")
    raw_status = claim.get("claim_status", claim.get("status"))
    status_badge = badge_html(humanize(raw_status), status_tone(raw_status)) if raw_status else ""

    fields = [
        ("Policy number", claim.get("policy_number")),
        ("Incident date", claim.get("incident_date")),
        ("Vehicle type", claim.get("vehicle_type")),
        ("Damage type", claim.get("damage_type")),
        ("Severity", humanize(claim.get("severity")) if claim.get("severity") else None),
        ("Estimated damage", claim.get("estimated_damage_amount")),
        ("Assigned team", claim.get("assigned_team")),
    ]
    grid_cells = "".join(
        f'<div><div class="kh-field-label">{esc(label)}</div>'
        f'<div class="kh-field-value">{esc(value)}</div></div>'
        for label, value in fields
        if value is not None
    )

    desc_html = ""
    if claim.get("reported_description"):
        desc_html = (
            '<div class="kh-desc-box">'
            '<div class="kh-field-label" style="margin-bottom:0.3rem;">Incident description</div>'
            f'{esc(claim["reported_description"])}</div>'
        )

    evidence_blocks = []
    for field, label, chip_class in (
        ("evidence_present", "Evidence available", "kh-chip kh-chip--green"),
        ("evidence_missing", "Evidence still needed", "kh-chip kh-chip--amber"),
        ("evidence_files", "Uploaded files", "kh-chip kh-chip--blue"),
    ):
        values = claim.get(field) or []
        if values:
            chips = "".join(f'<span class="{chip_class}">{esc(v)}</span>' for v in values)
        else:
            chips = '<span class="kh-muted-note" style="margin-top:0;">None</span>'
        evidence_blocks.append(
            f'<div><div class="kh-field-label">{esc(label)}</div>'
            f'<div class="kh-chip-row">{chips}</div></div>'
        )

    header_title = f'<span class="kh-card-id">{esc(claim_id)}</span>' if claim_id else '<span class="kh-card-title">Claim details</span>'
    st.markdown(
        f'<div class="kh-card">'
        f'<div class="kh-card-header">'
        f'<div style="display:flex;align-items:center;gap:0.65rem;flex-wrap:wrap;">'
        f'<span class="kh-card-title">Claim details</span>'
        f'<span style="color:#CBD5E1;">|</span>{header_title}</div>'
        f'{status_badge}</div>'
        f'<div class="kh-detail-grid">{grid_cells}</div>'
        f'{desc_html}'
        f'<div class="kh-evidence-groups">{"".join(evidence_blocks)}</div>'
        f'</div>',
        unsafe_allow_html=True,
    )


def show_assessment(report):
    """Display the preliminary workflow assessment in clean structured cards."""
    if not report:
        return

    render_section_header("Preliminary assessment", "AI-assisted review output prepared for human verification.")

    recommendation = report.get("recommendation")
    if recommendation:
        rec_tone = status_tone(recommendation)
        banner_mod = f"kh-rec-banner--{rec_tone}" if rec_tone in {"green", "amber", "red"} else ""
        st.markdown(
            f'<div class="kh-rec-banner {banner_mod}">'
            f'<div><div class="kh-rec-label">Recommendation</div>'
            f'<div class="kh-rec-value">{esc(humanize(recommendation))}</div></div>'
            f'{badge_html("Preliminary", "slate")}</div>',
            unsafe_allow_html=True,
        )

    if report.get("summary"):
        st.markdown(
            '<div class="kh-card">'
            '<div class="kh-field-label" style="margin-bottom:0.35rem;">Executive summary</div>'
            f'<div style="font-size:0.92rem;line-height:1.6;color:#334155;">{esc(report["summary"])}</div>'
            '</div>',
            unsafe_allow_html=True,
        )

    policy = report.get("policy") or {}
    evidence = report.get("evidence") or {}
    estimate = report.get("estimate") or {}

    policy_col, evidence_col = st.columns(2, gap="medium")
    with policy_col:
        coverage = policy.get("coverage")
        coverage_badge = badge_html(humanize(coverage), status_tone(coverage)) if coverage else ""
        reason_html = (
            f'<div style="font-size:0.89rem;line-height:1.55;color:#334155;">{esc(policy["reason"])}</div>'
            if policy.get("reason")
            else '<div class="kh-muted-note" style="margin-top:0;">No policy notes provided.</div>'
        )
        meta_parts = []
        if policy.get("clauses"):
            clause_chips = "".join(f'<span class="kh-chip kh-chip--blue">{esc(c)}</span>' for c in policy["clauses"])
            meta_parts.append(
                f'<div style="margin-top:0.75rem;"><div class="kh-field-label">Applicable clauses</div>'
                f'<div class="kh-chip-row">{clause_chips}</div></div>'
            )
        if policy.get("citations"):
            cite_pills = "".join(f'<span class="kh-cite-pill">{esc(c)}</span>' for c in policy["citations"])
            meta_parts.append(f'<div class="kh-cite-row">{cite_pills}</div>')
        st.markdown(
            f'<div class="kh-card" style="height:100%;">'
            f'<div class="kh-card-header"><span class="kh-card-title">Policy review</span>{coverage_badge}</div>'
            f'{reason_html}{"".join(meta_parts)}</div>',
            unsafe_allow_html=True,
        )

    with evidence_col:
        present = evidence.get("present") or []
        missing = evidence.get("missing") or []
        present_chips = (
            "".join(f'<span class="kh-chip kh-chip--green">{esc(item)}</span>' for item in present)
            if present
            else '<span class="kh-muted-note" style="margin-top:0;">None listed</span>'
        )
        missing_chips = (
            "".join(f'<span class="kh-chip kh-chip--amber">{esc(item)}</span>' for item in missing)
            if missing
            else '<span class="kh-muted-note" style="margin-top:0;">None listed</span>'
        )
        ev_badge = (
            badge_html(f"{len(missing)} missing", "amber")
            if missing
            else badge_html("Complete", "green")
        )
        next_step_html = (
            f'<div class="kh-desc-box" style="margin-top:0.75rem;">'
            f'<div class="kh-field-label" style="margin-bottom:0.2rem;">Next step</div>'
            f'{esc(evidence["next_step"])}</div>'
            if evidence.get("next_step")
            else ""
        )
        cite_html = ""
        if evidence.get("citations"):
            cite_pills = "".join(f'<span class="kh-cite-pill">{esc(c)}</span>' for c in evidence["citations"])
            cite_html = f'<div class="kh-cite-row">{cite_pills}</div>'
        st.markdown(
            f'<div class="kh-card" style="height:100%;">'
            f'<div class="kh-card-header"><span class="kh-card-title">Evidence review</span>{ev_badge}</div>'
            f'<div style="margin-bottom:0.65rem;"><div class="kh-field-label">Available</div>'
            f'<div class="kh-chip-row">{present_chips}</div></div>'
            f'<div><div class="kh-field-label">Missing</div>'
            f'<div class="kh-chip-row">{missing_chips}</div></div>'
            f'{next_step_html}{cite_html}</div>',
            unsafe_allow_html=True,
        )

    # Repair estimate card
    if estimate.get("ok") is False:
        st.markdown(
            '<div class="kh-card">'
            '<div class="kh-card-header"><span class="kh-card-title">Repair estimate</span>'
            f'{badge_html("Unavailable", "amber")}</div></div>',
            unsafe_allow_html=True,
        )
        st.warning(
            estimate.get("message", estimate.get("error_code", "Estimate unavailable.")),
            icon=":material/warning:",
        )
    else:
        currency = estimate.get("currency", "INR")

        def money(value):
            return f"{currency} {float(value):,.2f}" if isinstance(value, (int, float)) else "-"

        line_items = estimate.get("line_items") or []
        labor = next((item for item in line_items if item.get("item") == "labour"), None)
        adjustment = next(
            (item for item in line_items if str(item.get("item", "")).startswith("severity adjustment")),
            None,
        )
        tax_item = next((item for item in line_items if item.get("item") == "tax"), None)
        parts = [
            item
            for item in line_items
            if item is not labor and item is not adjustment and item is not tax_item
        ]

        rows_html = []
        if parts:
            rows_html.append('<div class="kh-estimate-group">Parts and materials</div>')
            for item in parts:
                label = humanize(item.get("item", "Part"))
                rows_html.append(
                    f'<div class="kh-line-item"><span>{esc(label)}</span>'
                    f'<span class="kh-line-amount">{esc(money(item.get("amount")))}</span></div>'
                )
            rows_html.append(
                f'<div class="kh-line-item kh-line-item--subtotal">'
                f'<span>Parts subtotal</span>'
                f'<span class="kh-line-amount">{esc(money(estimate.get("parts_total")))}</span></div>'
            )

        if labor or adjustment or tax_item:
            rows_html.append('<div class="kh-estimate-group" style="margin-top:0.55rem;">Labor &amp; adjustments</div>')

        if labor:
            hours = labor.get("hours")
            rate = labor.get("rate_per_hour")
            detail = (
                f"{hours:g} hours × {money(rate)} / hour"
                if isinstance(hours, (int, float)) and isinstance(rate, (int, float))
                else "Labor charge"
            )
            rows_html.append(
                f'<div class="kh-line-item"><div><div>Labor</div>'
                f'<div class="kh-line-sub">{esc(detail)}</div></div>'
                f'<span class="kh-line-amount">{esc(money(labor.get("amount")))}</span></div>'
            )

        if adjustment:
            detail = (
                f"Severity multiplier: ×{adjustment['multiplier']:g}"
                if isinstance(adjustment.get("multiplier"), (int, float))
                else ""
            )
            sub_html = f'<div class="kh-line-sub">{esc(detail)}</div>' if detail else ""
            rows_html.append(
                f'<div class="kh-line-item"><div><div>{esc(humanize(adjustment["item"]))}</div>'
                f'{sub_html}</div>'
                f'<span class="kh-line-amount">{esc(money(adjustment.get("amount")))}</span></div>'
            )

        if tax_item:
            tax_rate = tax_item.get("rate")
            detail = f"Rate: {tax_rate:.0%}" if isinstance(tax_rate, (int, float)) else ""
            sub_html = f'<div class="kh-line-sub">{esc(detail)}</div>' if detail else ""
            rows_html.append(
                f'<div class="kh-line-item kh-line-item--last"><div><div>Tax</div>'
                f'{sub_html}</div>'
                f'<span class="kh-line-amount">{esc(money(tax_item.get("amount")))}</span></div>'
            )

        assumptions_html = (
            f'<div class="kh-muted-note">{esc(estimate["assumptions"])}</div>'
            if estimate.get("assumptions")
            else ""
        )

        st.markdown(
            f'<div class="kh-card">'
            f'<div class="kh-card-header"><span class="kh-card-title">Repair estimate</span>'
            f'{badge_html(currency, "slate")}</div>'
            f'{"".join(rows_html)}'
            f'<div class="kh-total-bar">'
            f'<div><div class="kh-total-label">Indicative total</div>'
            f'<div class="kh-total-sub">Preliminary estimate for human review</div></div>'
            f'<div class="kh-total-amount">{esc(money(estimate.get("total")))}</div>'
            f'</div>'
            f'{assumptions_html}</div>',
            unsafe_allow_html=True,
        )

    if report.get("uncertainty"):
        st.caption(report["uncertainty"])


def show_response(answer):
    """Display assistant responses as readable text, including JSON-shaped replies."""
    value = answer
    if isinstance(value, str):
        text = value.strip()
        if text.startswith("```"):
            text = text.split("\n", 1)[-1].removesuffix("```").strip()
        for parser in (json.loads, ast.literal_eval):
            try:
                value = parser(text)
                break
            except (ValueError, SyntaxError, TypeError):
                value = answer

    if isinstance(value, dict):
        for key in ("answer", "response", "message", "summary", "text", "content"):
            if key in value and value[key] not in (None, ""):
                show_response(value[key])
                return
        for key, item in value.items():
            if key in {"tool_results", "tool_calls", "metadata", "usage"}:
                continue
            label = str(key).replace("_", " ").title()
            if isinstance(item, (dict, list)):
                st.markdown(f"**{label}**")
                show_response(item)
            else:
                st.markdown(f"**{label}:** {item}")
    elif isinstance(value, list):
        for item in value:
            if isinstance(item, dict) and item.get("text"):
                show_response(item["text"])
            elif isinstance(item, dict):
                show_response(item)
            else:
                st.markdown(f"- {item}")
    else:
        st.markdown(str(value))


def show_tools_used(tool_results):
    """Show only the names of tools called, rendered as clean chips."""
    names = list(
        dict.fromkeys(
            str(item.get("tool_name", "Claim tool")).replace("_", " ").title()
            for item in (tool_results or [])
        )
    )
    if names:
        with st.expander(f"Tools used ({len(names)})", icon=":material/build:"):
            chips = "".join(f'<span class="kh-chip kh-chip--blue">{esc(name)}</span>' for name in names)
            st.markdown(f'<div class="kh-chip-row">{chips}</div>', unsafe_allow_html=True)


def show_workflow_tracking(events, current_stage=None):
    """Render the current workflow stage and recorded audit events."""
    current_stage = current_stage or "not_started"
    stage_label = humanize(current_stage)
    st.markdown(
        f'<div class="kh-card-header" style="margin-top:0.25rem;margin-bottom:0.75rem;">'
        f'<span class="kh-card-title">Claim workflow tracking</span>'
        f'{badge_html(stage_label, status_tone(current_stage))}</div>',
        unsafe_allow_html=True,
    )
    if not events:
        st.info("No workflow steps have been recorded yet.", icon=":material/schedule:")
        return

    rows = []
    for event in events:
        event_name = event.get("event", "")
        if event_name == "failed":
            continue
        node = event.get("node")
        status = "Done"
        if event_name == "review_required":
            node = node or "human_review"
            status = "Waiting for reviewer"
        elif event_name == "completed":
            node = node or "human_review"
        rows.append(
            {
                "Node called": humanize(node or event_name),
                "Step": humanize(event_name),
                "Status": status,
                "Time": format_timestamp(event.get("timestamp")),
                "Duration (ms)": event.get("duration_ms", ""),
            }
        )
    st.dataframe(rows, hide_index=True, use_container_width=True)


def show_claim_tracking_panel(cases, key_prefix):
    """Show aggregate processing states and audit access, without claim details."""
    if not cases:
        render_empty_state(
            _INBOX_SVG,
            "No claim records yet",
            "Preliminary reports and reviewed cases will appear here once generated.",
        )
        return

    labels = {
        "report_generated": ("Reports ready", "#6D28D9"),
        "awaiting_reviewer": ("Awaiting reviewer", "#D97706"),
        "approved_for_progression": ("Approved", "#059669"),
        "recommendation_rejected": ("Rejected", "#DC2626"),
        "needs_information": ("Need more evidence", "#0284C7"),
    }
    kpi_cards = []
    for status_key, (label, dot_color) in labels.items():
        count = sum(item.get("status") == status_key for item in cases)
        kpi_cards.append(
            f'<div class="kh-kpi-card">'
            f'<div class="kh-kpi-top"><span class="kh-kpi-dot" style="background:{dot_color};"></span>'
            f'{esc(label)}</div>'
            f'<div class="kh-kpi-value">{count}</div></div>'
        )
    st.markdown(f'<div class="kh-kpi-grid">{"".join(kpi_cards)}</div>', unsafe_allow_html=True)

    stage_counts = {}
    for item in cases:
        stage = item.get("current_stage", "unknown")
        stage_counts[stage] = stage_counts.get(stage, 0) + 1

    stage_col, records_col = st.columns([1, 2], gap="medium")
    with stage_col:
        with st.container(border=True):
            st.markdown('<div class="kh-card-title" style="margin-bottom:0.65rem;">By workflow stage</div>', unsafe_allow_html=True)
            st.dataframe(
                [
                    {"Stage": humanize(stage), "Claims": count}
                    for stage, count in sorted(stage_counts.items())
                ],
                hide_index=True,
                use_container_width=True,
            )

    with records_col:
        with st.container(border=True):
            st.markdown('<div class="kh-card-title" style="margin-bottom:0.65rem;">Claim records</div>', unsafe_allow_html=True)
            rows = [
                {
                    "Claim ID": item["claim_id"],
                    "Status": labels.get(item.get("status"), (humanize(item.get("status", "unknown")), ""))[0],
                    "Current stage": humanize(item.get("current_stage", "unknown")),
                    "Reviewed": format_timestamp(item.get("reviewed_at")),
                }
                for item in cases
            ]
            st.dataframe(rows, hide_index=True, use_container_width=True)

    with st.container(border=True):
        option_labels = {
            item["review_id"]: f"{item['claim_id']} - {labels.get(item.get('status'), (item.get('status', 'Unknown'), ''))[0]}"
            for item in cases
        }
        selected_id = st.selectbox(
            "Select a claim to inspect workflow steps",
            list(option_labels),
            format_func=option_labels.get,
            key=f"{key_prefix}_workflow_selection",
        )
        selected = next(item for item in cases if item["review_id"] == selected_id)
        show_workflow_tracking(selected.get("audit", []), selected.get("current_stage"))


# ---------------------------------------------------------------------------
# Sidebar Navigation
# ---------------------------------------------------------------------------

with st.sidebar:
    st.markdown(
        '<div class="kh-brand">'
        f'<div class="kh-brand-icon">{_BRAND_SVG}</div>'
        '<div><div class="kh-brand-title">ClaimDesk AI</div>'
        '<div class="kh-brand-sub">Motor Claims AI</div></div></div>',
        unsafe_allow_html=True,
    )
    st.markdown('<div class="kh-nav-label">Workspace</div>', unsafe_allow_html=True)

    _NAV_LABELS = {
        "Chat Bot": ":material/forum:  Chat Bot",
        "Claim Officer": ":material/assignment:  Claim Officer",
        "Claim Reviewer": ":material/fact_check:  Claim Reviewer",
    }
    main_section = st.radio(
        "Main navigation",
        ["Chat Bot", "Claim Officer", "Claim Reviewer"],
        format_func=lambda key: _NAV_LABELS[key],
        label_visibility="collapsed",
    )

    st.markdown('<div class="kh-sidebar-divider"></div>', unsafe_allow_html=True)
    st.markdown('<div class="kh-nav-label">System</div>', unsafe_allow_html=True)

    if st.button(
        "Check service health",
        icon=":material/monitor_heart:",
        use_container_width=True,
    ):
        health = request("GET", "/health")
        st.session_state._kh_health = health

    if "_kh_health" in st.session_state:
        health_payload = st.session_state._kh_health
        status_msg = (
            health_payload.get("status", "Reachable")
            if isinstance(health_payload, dict)
            else str(health_payload)
        )
        st.markdown(
            '<div class="kh-health-card">'
            '<span class="kh-health-dot"></span>'
            f'<div><div style="font-weight:600;">API Connected</div>'
            f'<div style="opacity:0.85;margin-top:1px;">{esc(status_msg)}</div></div></div>',
            unsafe_allow_html=True,
        )
        with st.expander("Health response", icon=":material/code:"):
            st.json(health_payload)

    st.markdown(
        '<div class="kh-sidebar-meta">'
        'Preliminary decision support only. All claim outcomes require human review.'
        '</div>',
        unsafe_allow_html=True,
    )


# ---------------------------------------------------------------------------
# Main Views
# ---------------------------------------------------------------------------

if main_section == "Chat Bot":
    render_page_header(
        "AI Assistants",
        "Search cited policy documents with RAG or query live claim records, coverage, and estimates.",
    )
    chat_workspace_tab = st.radio(
        "Chat workspace",
        ["RAG Chat Bot", "Claim Agent"],
        format_func=lambda value: f":material/{'menu_book' if value == 'RAG Chat Bot' else 'smart_toy'}: {value}",
        horizontal=True,
        key="kh_chat_workspace_tab",
        label_visibility="collapsed",
    )

    for messages_key in ("rag_chat_messages", "claim_agent_messages"):
        if messages_key not in st.session_state:
            st.session_state[messages_key] = []
    if "rag_chat_session_id" not in st.session_state:
        st.session_state.rag_chat_session_id = uuid4().hex

    def render_chat_history(messages):
        for message in messages:
            role = message["role"]
            avatar = ":material/person:" if role == "user" else ":material/auto_awesome:"
            with st.chat_message(role, avatar=avatar):
                show_response(message["content"])
                citations = message.get("citations") or []
                if citations:
                    cite_pills = "".join(
                        f'<span class="kh-cite-pill">{esc(c["source"])} · p. {esc(c["page"])}</span>'
                        for c in citations
                    )
                    st.markdown(f'<div class="kh-cite-row">{cite_pills}</div>', unsafe_allow_html=True)
                if message.get("tool_results"):
                    show_tools_used(message["tool_results"])

    if chat_workspace_tab == "RAG Chat Bot":
        head_col, clear_col = st.columns([4, 1], vertical_alignment="center")
        with head_col:
            st.caption("Hybrid search across indexed policy, SOP, and historical claim documents with page citations.")
        with clear_col:
            if st.button(
                "Clear RAG conversation",
                key="clear_rag_conversation",
                icon=":material/delete_sweep:",
                type="tertiary",
                use_container_width=True,
                disabled=not st.session_state.rag_chat_messages,
            ):
                st.session_state.rag_chat_messages = []
                st.session_state.rag_chat_session_id = uuid4().hex
                st.rerun()

        if not st.session_state.rag_chat_messages:
            render_empty_state(
                _CHAT_SVG,
                "Ask your knowledge base",
                "Ask questions about motor insurance policies, standard operating procedures, or historical claims. Answers include source citations.",
                hints=["Policy coverage rules", "SOP timelines", "Claim exclusions"],
            )
        else:
            render_chat_history(st.session_state.rag_chat_messages)

        rag_question = st.chat_input("Ask a question about your documents", key="rag_chat_input")
        if rag_question:
            st.session_state.rag_chat_messages.append({"role": "user", "content": rag_question})
            with st.chat_message("user", avatar=":material/person:"):
                st.write(rag_question)
            with st.chat_message("assistant", avatar=":material/auto_awesome:"):
                with st.spinner("Searching documents and generating an answer..."):
                    result = request(
                        "POST",
                        "/conversation",
                        json={
                            "question": rag_question,
                            "mode": "hybrid",
                            "session_id": st.session_state.rag_chat_session_id,
                        },
                    )
                show_response(result["answer"])
            st.session_state.rag_chat_messages.append(
                {
                    "role": "assistant",
                    "content": result["answer"],
                    "citations": result.get("citations", []),
                    "tool_results": [],
                }
            )
            st.rerun()

    elif chat_workspace_tab == "Claim Agent":
        head_col, clear_col = st.columns([4, 1], vertical_alignment="center")
        with head_col:
            st.caption("Tool-augmented agent for inspecting claim status, checking policy coverage, and estimating repairs.")
        with clear_col:
            if st.button(
                "Clear Claim Agent conversation",
                key="clear_claim_agent_conversation",
                icon=":material/delete_sweep:",
                type="tertiary",
                use_container_width=True,
                disabled=not st.session_state.claim_agent_messages,
            ):
                st.session_state.claim_agent_messages = []
                st.rerun()

        if not st.session_state.claim_agent_messages:
            render_empty_state(
                _SPARK_SVG,
                "Claim Agent is ready",
                "Reference a claim ID to check details, verify policy coverage, review missing evidence, or calculate indicative repair estimates.",
                hints=["Claim lookup (e.g. CLM-1001)", "Coverage check", "Repair estimate"],
            )
        else:
            render_chat_history(st.session_state.claim_agent_messages)

        claim_question = st.chat_input(
            "Ask about a claim, coverage, or estimate", key="claim_agent_chat_input"
        )
        if claim_question:
            st.session_state.claim_agent_messages.append({"role": "user", "content": claim_question})
            with st.chat_message("user", avatar=":material/person:"):
                st.write(claim_question)
            with st.chat_message("assistant", avatar=":material/auto_awesome:"):
                with st.spinner("Checking claim information and preparing an answer..."):
                    result = request("POST", "/claims/assistant", json={"question": claim_question})
                show_response(result.get("answer", "No answer was returned."))
            st.session_state.claim_agent_messages.append(
                {
                    "role": "assistant",
                    "content": result.get("answer", "No answer was returned."),
                    "citations": [],
                    "tool_results": result.get("tool_results", []),
                }
            )
            st.rerun()

elif main_section == "Claim Officer":
    render_page_header(
        "Claim Officer Workspace",
        "Look up claims, generate preliminary assessments, and submit reports for human review.",
    )
    show_flash()
    officer_tab = st.radio(
        "Claim officer workspace",
        ["Generate Report", "Generated Reports", "Track Claims"],
        format_func=lambda value: {
            "Generate Report": ":material/auto_awesome: Generate Report",
            "Generated Reports": ":material/description: Generated Reports",
            "Track Claims": ":material/monitoring: Track Claims",
        }[value],
        horizontal=True,
        key="kh_claim_officer_tab",
        on_change=refresh_workspace_tab,
        args=("kh_claim_officer_tab", "officer"),
        label_visibility="collapsed",
    )

    if officer_tab == "Generate Report":
        render_section_header(
            "Generate a Preliminary Report",
            "Verify claim availability before running the automated policy, evidence, and estimate assessment.",
        )
        with st.form("claim_availability_lookup"):
            input_col, btn_col = st.columns([3.5, 1.3], vertical_alignment="bottom")
            with input_col:
                claim_id_input = st.text_input("Claim ID", placeholder="CLM-1001")
            with btn_col:
                check_claim = st.form_submit_button(
                    "Check claim availability",
                    type="primary",
                    icon=":material/search:",
                    use_container_width=True,
                )

        if check_claim:
            claim_id = claim_id_input.strip().upper()
            claim = request("GET", f"/claims/{claim_id}")
            st.session_state.claim_officer_claim = claim
            st.session_state.claim_officer_claim_id = claim_id
            st.session_state.claim_officer_report = None
            st.session_state.last_claim_id = claim_id

        claim = st.session_state.get("claim_officer_claim")
        claim_id = st.session_state.get("claim_officer_claim_id")
        if claim and claim_id:
            st.success(f"Claim {claim_id} is available", icon=":material/check_circle:")
            show_claim_details(claim)

            action_left, action_right = st.columns([3, 1.6], vertical_alignment="center")
            with action_left:
                st.caption("Generates policy review, evidence checklist, and repair estimate, then saves the draft report.")
            with action_right:
                run_assessment = st.button(
                    "Generate preliminary report",
                    type="primary",
                    icon=":material/auto_awesome:",
                    use_container_width=True,
                )
            if run_assessment:
                with st.spinner("Generating and saving the preliminary report..."):
                    result = request(
                        "POST",
                        f"/claims/{claim_id}/preliminary-assessment",
                        headers={"Idempotency-Key": uuid4().hex},
                    )
                st.session_state.claim_officer_report = result
                st.session_state.claim_tracking_cases = request("GET", "/reviews/cases")
                st.session_state.generated_reports = request("GET", "/reviews/generated-reports")
                set_flash("Preliminary report saved. Select it in Generated Reports to send it for review.")
                st.rerun()

            if st.session_state.get("claim_officer_report"):
                show_assessment(st.session_state.claim_officer_report.get("report"))

    elif officer_tab == "Generated Reports":
        title_col, refresh_col = st.columns([4, 1.2], vertical_alignment="center")
        with title_col:
            render_section_header(
                "Generated Reports",
                "Select a saved report to inspect it and submit it to the reviewer queue.",
            )
        with refresh_col:
            refresh_reports = st.button(
                "Refresh generated reports",
                key="refresh_generated_reports",
                icon=":material/refresh:",
                use_container_width=True,
            )
        if refresh_reports or "generated_reports" not in st.session_state:
            st.session_state.generated_reports = request("GET", "/reviews/generated-reports")

        generated = st.session_state.generated_reports
        if not generated:
            render_empty_state(
                _INBOX_SVG,
                "No preliminary reports yet",
                "Run a claim assessment in the Generate Report tab to save a report here.",
            )
        else:
            with st.container(border=True):
                report_labels = {
                    item["review_id"]: f"{item['claim_id']} - {humanize(item['status'])}"
                    for item in generated
                }
                selected_report_id = st.selectbox(
                    "Select generated report",
                    list(report_labels),
                    format_func=report_labels.get,
                    key="officer_generated_report_selection",
                )
                selected_report = next(item for item in generated if item["review_id"] == selected_report_id)
                rep_status = selected_report.get("status")

                meta_col, action_col = st.columns([3, 1.4], vertical_alignment="center")
                with meta_col:
                    st.markdown(
                        '<div style="display:flex;align-items:center;gap:0.65rem;flex-wrap:wrap;padding-top:0.2rem;">'
                        f'<span class="kh-card-id">{esc(selected_report["claim_id"])}</span>'
                        f'{badge_html(humanize(rep_status), status_tone(rep_status))}</div>',
                        unsafe_allow_html=True,
                    )
                with action_col:
                    if rep_status == "report_generated":
                        if st.button(
                            "Apply for review",
                            type="primary",
                            icon=":material/send:",
                            key=f"apply-{selected_report_id}",
                            use_container_width=True,
                        ):
                            with st.spinner("Sending report to the reviewer queue..."):
                                request("POST", f"/reviews/{selected_report_id}/submit")
                            st.session_state.generated_reports = request("GET", "/reviews/generated-reports")
                            st.session_state.claim_tracking_cases = request("GET", "/reviews/cases")
                            st.session_state.shared_claim_cases = st.session_state.claim_tracking_cases
                            set_flash("Report submitted. It is now waiting at the human-review stage.")
                            st.rerun()

            if rep_status in {"review_required", "awaiting_reviewer"}:
                st.info("This report is in the reviewer queue.", icon=":material/hourglass_top:")

            show_assessment(selected_report.get("report"))

    elif officer_tab == "Track Claims":
        title_col, refresh_col = st.columns([4, 1.2], vertical_alignment="center")
        with title_col:
            render_section_header(
                "Claim Processing Overview",
                "See how many claims are at each status, then inspect the audit history for one record.",
            )
        with refresh_col:
            refresh_officer_claims = st.button(
                "Refresh claim records",
                key="officer_refresh_claims",
                icon=":material/refresh:",
                use_container_width=True,
            )
        if refresh_officer_claims or "claim_tracking_cases" not in st.session_state:
            st.session_state.claim_tracking_cases = request("GET", "/reviews/cases")
        show_claim_tracking_panel(st.session_state.claim_tracking_cases, "officer")

else:
    render_page_header(
        "Claim Reviewer Workspace",
        "Inspect submitted claims, verify supporting evidence, and record final human decisions.",
    )
    show_flash()
    reviewer_tab = st.radio(
        "Claim reviewer workspace",
        ["Review Queue", "Track Claims"],
        format_func=lambda value: f":material/{'inbox' if value == 'Review Queue' else 'monitoring'}: {value}",
        horizontal=True,
        key="kh_claim_reviewer_tab",
        on_change=refresh_workspace_tab,
        args=("kh_claim_reviewer_tab", "reviewer"),
        label_visibility="collapsed",
    )

    if reviewer_tab == "Review Queue":
        title_col, refresh_col = st.columns([4, 1.2], vertical_alignment="center")
        with title_col:
            render_section_header(
                "Claims Awaiting Review",
                "Reports appear here after the officer submits them from Generated Reports.",
            )
        with refresh_col:
            refresh_queue = st.button(
                "Refresh review queue",
                key="reviewer_refresh_queue",
                icon=":material/refresh:",
                use_container_width=True,
            )
        if refresh_queue or "shared_claim_cases" not in st.session_state:
            st.session_state.shared_claim_cases = request("GET", "/reviews/cases")

        pending = [
            item
            for item in st.session_state.shared_claim_cases
            if item.get("status") == "awaiting_reviewer"
        ]
        if not pending:
            render_empty_state(
                _INBOX_SVG,
                "All caught up",
                "No claims are currently waiting for review. Submitted reports will appear here automatically.",
            )
        else:
            with st.container(border=True):
                sel_col, badge_col = st.columns([3.5, 1], vertical_alignment="bottom")
                with sel_col:
                    labels = {
                        item["review_id"]: f"{item['claim_id']} - {item['review_id'][:8]}"
                        for item in pending
                    }
                    review_id = st.selectbox(
                        "Select claim to review",
                        list(labels),
                        format_func=labels.get,
                    )
                with badge_col:
                    st.markdown(
                        '<div style="padding-bottom:0.45rem;text-align:right;">'
                        f'{badge_html(f"{len(pending)} pending", "amber")}</div>',
                        unsafe_allow_html=True,
                    )

            selected = next(item for item in pending if item["review_id"] == review_id)
            show_claim_details(selected.get("claim") or {})
            show_assessment(selected.get("report"))

            evidence_files = request("GET", f"/claims/{selected['claim_id']}/evidence")
            if evidence_files:
                with st.container(border=True):
                    st.markdown(
                        '<div class="kh-card-title" style="margin-bottom:0.65rem;">Evidence attachments</div>',
                        unsafe_allow_html=True,
                    )
                    cols = st.columns(min(len(evidence_files), 3))
                    for file_index, evidence in enumerate(evidence_files):
                        response = requests.get(api + evidence["download_url"], timeout=60)
                        if response.ok:
                            with cols[file_index % len(cols)]:
                                st.download_button(
                                    f"Download evidence: {evidence['filename']}",
                                    response.content,
                                    file_name=evidence["filename"],
                                    key=f"evidence-{review_id}-{file_index}",
                                    icon=":material/download:",
                                    use_container_width=True,
                                )

            render_section_header(
                "Record Decision",
                "Remarks are required for audit traceability before submitting your review decision.",
            )
            with st.form(f"decision-{review_id}"):
                reviewer_name = st.text_input(
                    "Reviewer name",
                    value="Reviewer",
                    key=f"reviewer-{review_id}",
                )
                remarks = st.text_area(
                    "Reviewer remarks (required)",
                    placeholder="Summarize your rationale, policy checks, or any missing documents...",
                    height=105,
                    key=f"remarks-{review_id}",
                )
                approve_col, reject_col, evidence_col = st.columns(3, gap="small")
                with approve_col:
                    approve_decision = st.form_submit_button(
                        "Approve",
                        type="primary",
                        icon=":material/check_circle:",
                        use_container_width=True,
                    )
                with reject_col:
                    reject_decision = st.form_submit_button(
                        "Reject",
                        icon=":material/cancel:",
                        use_container_width=True,
                    )
                with evidence_col:
                    request_evidence_decision = st.form_submit_button(
                        "Need more evidence",
                        icon=":material/help_outline:",
                        use_container_width=True,
                    )

            action = None
            if approve_decision:
                action = "approve"
            elif reject_decision:
                action = "reject"
            elif request_evidence_decision:
                action = "request_more_information"

            if action:
                if not remarks.strip():
                    st.error(
                        "Enter reviewer remarks before recording the decision.",
                        icon=":material/error:",
                    )
                else:
                    request(
                        "POST",
                        f"/reviews/{review_id}/decision",
                        json={
                            "action": action,
                            "reviewer_name": reviewer_name,
                            "reason": remarks,
                        },
                    )
                    st.session_state.shared_claim_cases = request("GET", "/reviews/cases")
                    decision_label = {
                        "approve": "approved",
                        "reject": "rejected",
                        "request_more_information": "returned for more evidence",
                    }[action]
                    set_flash(f"Claim {selected['claim_id']} {decision_label}.")
                    st.rerun()

    elif reviewer_tab == "Track Claims":
        title_col, refresh_col = st.columns([4, 1.2], vertical_alignment="center")
        with title_col:
            render_section_header(
                "Claim Processing Overview",
                "Monitor aggregate claim counts across stages and review complete audit trails.",
            )
        with refresh_col:
            refresh_reviewer_cases = st.button(
                "Refresh all claim records",
                key="reviewer_refresh_cases",
                icon=":material/refresh:",
                use_container_width=True,
            )
        if refresh_reviewer_cases or "shared_claim_cases" not in st.session_state:
            st.session_state.shared_claim_cases = request("GET", "/reviews/cases")
        show_claim_tracking_panel(st.session_state.shared_claim_cases, "reviewer")
