"""Institutional FinTech UI styling, HTML ledger components, and Altair 6.2.2 charts."""
from __future__ import annotations

import html as html_lib
from typing import Any

import altair as alt
import pandas as pd

from finai.rules import income_tax


@alt.theme.register("finai", enable=True)
def finai_theme() -> alt.theme.ThemeConfig:
    ax = dict(
        grid=True,
        gridColor="#EEF2F7",
        domain=False,
        ticks=False,
        labelFont="IBM Plex Mono",
        labelFontSize=10.5,
        labelColor="#64748B",
        titleFont="Inter",
        titleFontSize=10.5,
        titleFontWeight=600,
        titleColor="#475569",
        titlePadding=8,
        labelPadding=6,
    )
    return alt.theme.ThemeConfig({
        "config": {
            "background": "transparent",
            "view": {"stroke": "transparent"},
            "font": "Inter",
            "axis": ax,
            "axisX": {**ax, "grid": False},
            "legend": {
                "orient": "top",
                "direction": "horizontal",
                "title": None,
                "labelFont": "Inter",
                "labelFontSize": 11,
                "labelColor": "#475569",
                "symbolSize": 90,
                "padding": 0,
                "offset": 6,
            },
            "range": {"category": ["#0F172A", "#1D4ED8", "#047857", "#D97706", "#B91C1C", "#64748B"]},
            "line": {"strokeWidth": 2.25},
            "bar": {"cornerRadiusEnd": 2},
            "title": {
                "font": "Inter",
                "fontSize": 12,
                "fontWeight": 600,
                "anchor": "start",
                "color": "#0F172A",
            },
        }
    })


NAV_ICONS = {
    1: "M3 3h7v9H3z M14 3h7v5h-7z M14 12h7v9h-7z M3 16h7v5H3z",
    2: "M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z",
    3: "M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2 M12 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8z",
    4: "M19 5L5 19 M6.5 9a2.5 2.5 0 1 0 0-5 2.5 2.5 0 0 0 0 5z M17.5 20a2.5 2.5 0 1 0 0-5 2.5 2.5 0 0 0 0 5z",
    5: "M3 21h18 M5 21V10 M9 21V10 M15 21V10 M19 21V10 M12 3L3 9h18z",
    6: "M3 17l6-6 4 4 8-8 M15 7h6v6",
    7: "M3 7h18v13H3z M8 7V4h8v3",
    8: "M4 20h16 M7 20v-6 M12 20V8 M17 20v-9",
    9: "M7 7h13l-4-4 M17 17H4l4 4",
    10: "M4 5.5C4 4.1 7.6 3 12 3s8 1.1 8 2.5S16.4 8 12 8 4 6.9 4 5.5z M4 5.5v13C4 19.9 7.6 21 12 21s8-1.1 8-2.5v-13 M4 12c0 1.4 3.6 2.5 8 2.5s8-1.1 8-2.5",
    11: "M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6z M9 12l2 2 4-4",
}
_RG = 'section[data-testid="stSidebar"] div[role="radiogroup"] > label'


def _icon_rule(i: int, d: str) -> str:
    url = (
        'url("data:image/svg+xml,%3Csvg xmlns=\'http://www.w3.org/2000/svg\' viewBox=\'0 0 24 24\' '
        'fill=\'none\' stroke=\'black\' stroke-width=\'2\' stroke-linecap=\'round\' stroke-linejoin=\'round\''
        f'%3E%3Cpath d=\'{d}\'/%3E%3C/svg%3E")'
    )
    return (
        f"{_RG}:nth-of-type({i}) [data-testid='stMarkdownContainer'] p::before"
        f"{{-webkit-mask-image:{url};mask-image:{url};}}"
    )


ICON_CSS = "".join(_icon_rule(i, d) for i, d in NAV_ICONS.items())

_BASE_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=IBM+Plex+Mono:wght@400;500;600&display=swap');

:root {
  --bg: #F8FAFC;
  --surface: #FFFFFF;
  --surface-muted: #F1F5F9;
  --border: #E2E8F0;
  --border-strong: #CBD5E1;
  --line: #E2E8F0;
  --ink: #0F172A;
  --ink-muted: #475569;
  --ink-subtle: #64748B;
  --mute: #64748B;
  --navy: #0B1221;
  --navy-hover: #141F35;
  --accent: #1D4ED8;
  --blue: #1D4ED8;
  --accent-soft: #EFF6FF;
  --emerald: #047857;
  --emerald-bg: #ECFDF5;
  --emerald-border: #A7F3D0;
  --amber: #B45309;
  --amber-bg: #FFFBEB;
  --amber-border: #FDE68A;
  --crimson: #B91C1C;
  --crimson-bg: #FEF2F2;
  --crimson-border: #FECACA;
  --shadow: 0 1px 2px rgba(15, 23, 42, .05), 0 1px 1px rgba(15, 23, 42, .03);
}

html, body, [class*="st-"] {
  font-feature-settings: "cv11", "tnum" 0;
}

.stApp {
  background-color: var(--bg);
  color: var(--ink);
  font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
  font-feature-settings: "cv02", "cv03", "cv04", "cv11";
}

.num, [data-testid="stMetricValue"], .fin-stmt td.num, .kpi-v {
  font-family: 'IBM Plex Mono', monospace;
  font-variant-numeric: tabular-nums;
  font-feature-settings: "tnum", "zero" 0;
}

/* Chrome & Top Header Bar (keep expand/collapse sidebar buttons functional) */
#MainMenu, footer, [data-testid="stDecoration"],
[data-testid="stToolbarActions"], [data-testid="stMainMenu"],
[data-testid="stAppDeployButton"], [data-testid="stStatusWidget"] {
  display: none !important;
}
header[data-testid="stHeader"] {
  background: transparent !important;
  height: 2.9rem !important;
  z-index: 999990 !important;
  pointer-events: none;
}
[data-testid="stToolbar"] {
  background: transparent !important;
  pointer-events: none;
  left: 0.75rem;
  right: auto;
}
[data-testid="stExpandSidebarButton"],
[data-testid="stSidebarCollapseButton"] {
  pointer-events: auto !important;
  visibility: visible !important;
}
[data-testid="stExpandSidebarButton"] button,
[data-testid="stExpandSidebarButton"]:not(:has(button)) {
  pointer-events: auto !important;
  visibility: visible !important;
  background-color: #FFFFFF !important;
  color: #0F172A !important;
  border: 1px solid #CBD5E1 !important;
  border-radius: 6px !important;
  box-shadow: 0 1px 3px rgba(15, 23, 42, 0.10) !important;
  opacity: 1 !important;
  width: 2.15rem !important;
  height: 2.15rem !important;
  z-index: 999991 !important;
}
[data-testid="stExpandSidebarButton"] button:hover,
[data-testid="stExpandSidebarButton"]:not(:has(button)):hover {
  background-color: #EFF6FF !important;
  border-color: #1D4ED8 !important;
  color: #1D4ED8 !important;
}
[data-testid="stSidebarCollapseButton"] button,
[data-testid="stSidebarCollapseButton"]:not(:has(button)) {
  color: #94A3B8 !important;
  border-radius: 6px !important;
}
[data-testid="stSidebarCollapseButton"] button:hover,
[data-testid="stSidebarCollapseButton"]:not(:has(button)):hover {
  color: #FFFFFF !important;
  background: rgba(255, 255, 255, 0.10) !important;
}
[data-testid="stMainBlockContainer"] {
  max-width: 1280px;
  padding: 2.95rem 2rem 2.75rem 2rem !important;
}

/* Sidebar Navigation */
[data-testid="stSidebar"] {
  background-color: var(--navy);
  border-right: 1px solid #1E293B;
}
[data-testid="stSidebar"] > div:first-child {
  padding-top: 0.9rem;
}
[data-testid="stSidebar"] hr {
  margin: 0.65rem 0 !important;
  border-color: #1E293B !important;
}
[data-testid="stSidebar"] [data-testid="stCaptionContainer"] p {
  color: #64748B !important;
  font-size: 0.72rem;
  font-family: 'IBM Plex Mono', monospace;
}
.brand-sub {
  font-size: 0.66rem;
  font-weight: 600;
  letter-spacing: 0.14em;
  text-transform: uppercase;
  color: #60A5FA;
  margin-bottom: 0.15rem;
}
.brand-mark {
  font-weight: 700;
  font-size: 1.32rem;
  letter-spacing: -0.025em;
  color: #FFFFFF;
  margin: 0 0 0.1rem 0;
}
.sb-pill {
  display: flex;
  align-items: center;
  gap: 8px;
  background: #131C2E;
  border: 1px solid #24324B;
  border-radius: 6px;
  padding: 0.42rem 0.65rem;
  font-size: 0.75rem;
  font-family: 'IBM Plex Mono', monospace;
  color: #CBD5E1;
  margin-bottom: 0.4rem;
}
.dot-green { width: 7px; height: 7px; border-radius: 50%; background: #10B981; display: inline-block; flex-shrink: 0; }
.dot-blue { width: 7px; height: 7px; border-radius: 50%; background: #3B82F6; display: inline-block; flex-shrink: 0; }

/* Hide BaseWeb radio circle indicator completely in sidebar and main segmented radios */
[data-testid="stSidebar"] [data-testid="stRadio"] label[data-baseweb="radio"] div:has(+ [data-testid="stMarkdownContainer"]),
[data-testid="stSidebar"] [data-testid="stRadio"] label[data-baseweb="radio"] > div:first-child,
[data-testid="stMain"] [data-testid="stRadio"] label[data-baseweb="radio"] div:has(+ [data-testid="stMarkdownContainer"]),
[data-testid="stMain"] [data-testid="stRadio"] label[data-baseweb="radio"] > div:first-child {
  display: none !important;
}
[data-testid="stSidebar"] [data-testid="stRadio"] input[type="radio"] {
  position: absolute;
  opacity: 0;
  pointer-events: none;
}
[data-testid="stMain"] [data-testid="stRadio"] div[role="radiogroup"] {
  display: inline-flex;
  background: var(--surface-muted);
  border: 1px solid var(--border);
  border-radius: 7px;
  padding: 3px;
  gap: 3px;
}
[data-testid="stMain"] [data-testid="stRadio"] label[data-baseweb="radio"] {
  padding: 0.32rem 0.78rem;
  border-radius: 5px;
  margin: 0;
  cursor: pointer;
}
[data-testid="stMain"] [data-testid="stRadio"] label[data-baseweb="radio"] p {
  font-size: 0.80rem;
  color: var(--ink-muted);
  margin: 0;
}
[data-testid="stMain"] [data-testid="stRadio"] label[data-baseweb="radio"]:has(input:checked) {
  background: var(--surface);
  box-shadow: 0 1px 2px rgba(15, 23, 42, 0.08);
}
[data-testid="stMain"] [data-testid="stRadio"] label[data-baseweb="radio"]:has(input:checked) p {
  color: var(--ink) !important;
  font-weight: 600 !important;
}

/* Workspace Topbar */
.ws-topbar {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  align-items: flex-end;
  gap: 0.75rem 1.25rem;
  padding-bottom: 0.9rem;
  margin-bottom: 1.1rem;
  border-bottom: 1px solid var(--line);
}
.ws-topbar > div:first-child {
  flex: 1 1 320px;
  min-width: 0;
}
.ws-crumb {
  font-family: 'IBM Plex Mono', monospace;
  font-size: 0.66rem;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.14em;
  color: #94A3B8;
  margin-bottom: 0.22rem;
}
.ws-crumb-leaf {
  color: var(--blue);
}
.ws-title {
  font-size: 1.5rem;
  font-weight: 650;
  letter-spacing: -0.02em;
  color: var(--ink);
  margin: 0;
  line-height: 1.15;
}
.ws-sub {
  font-size: 0.84rem;
  color: var(--mute);
  margin: 0.28rem 0 0 0;
  max-width: 62ch;
  line-height: 1.42;
}
.ws-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 0.38rem;
  max-width: 100%;
}
.ws-chip {
  display: inline-flex;
  align-items: center;
  gap: 0.35rem;
  height: 24px;
  font-family: 'IBM Plex Mono', monospace;
  font-size: 0.68rem;
  font-weight: 500;
  padding: 0 0.55rem;
  border-radius: 5px;
  background: transparent;
  border: 1px solid #CBD5E1;
  color: var(--ink-muted);
}
.ws-chip::before {
  content: "";
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: #94A3B8;
  flex-shrink: 0;
}
.ws-chip-ok {
  background: var(--emerald-bg);
  border-color: var(--emerald-border);
  color: var(--emerald);
}
.ws-chip-ok::before {
  background: var(--emerald);
}
.ws-chip-warn {
  background: var(--amber-bg);
  border-color: var(--amber-border);
  color: var(--amber);
}
.ws-chip-warn::before {
  background: var(--amber);
}
.ws-chip-risk {
  background: var(--crimson-bg);
  border-color: var(--crimson-border);
  color: var(--crimson);
}
.ws-chip-risk::before {
  background: var(--crimson);
}

/* Native stMetric styling */
[data-testid="stMetric"] {
  background: var(--surface);
  border: 1px solid var(--line);
  border-radius: 8px;
  padding: 0.85rem 1rem;
  box-shadow: var(--shadow);
}
[data-testid="stMetricLabel"] p {
  font-size: 0.68rem !important;
  font-weight: 600 !important;
  text-transform: uppercase;
  letter-spacing: 0.08em;
  color: var(--mute) !important;
}
[data-testid="stMetricValue"] {
  font-size: 1.32rem !important;
  font-weight: 600;
  letter-spacing: -0.02em;
  color: var(--ink);
  text-align: left;
}

/* Bordered containers */
[data-testid="stVerticalBlockBorderWrapper"] {
  background: var(--surface);
  border-color: var(--line) !important;
  border-radius: 10px !important;
  box-shadow: var(--shadow);
}

/* RazorpayX Underline Tabs */
.stTabs [data-baseweb="tab-list"] {
  gap: 1.25rem;
  border-bottom: 1px solid var(--line);
  margin-bottom: 0.75rem;
}
.stTabs [data-baseweb="tab"] {
  font-size: 0.84rem;
  font-weight: 500;
  color: var(--ink-subtle);
  padding: 0.45rem 0.1rem;
  background: transparent !important;
}
.stTabs [data-baseweb="tab"][aria-selected="true"] {
  color: var(--ink) !important;
  font-weight: 600;
}
.stTabs [data-baseweb="tab-highlight"] {
  background-color: var(--blue) !important;
  height: 2px !important;
}
.stTabs [data-baseweb="tab-border"] {
  display: none !important;
}

/* Uploaders, Expanders, DataFrames */
[data-testid="stFileUploaderDropzone"],
[data-testid="stFileUploadDropzone"] {
  background: #F8FAFC !important;
  border: 1.5px dashed var(--border-strong) !important;
  border-radius: 8px !important;
  padding: 0.8rem 1rem !important;
}
[data-testid="stFileUploaderDropzone"]:hover,
[data-testid="stFileUploadDropzone"]:hover {
  border-color: var(--blue) !important;
  background: var(--accent-soft) !important;
}
[data-testid="stExpander"] {
  background: var(--surface);
  border: 1px solid var(--line) !important;
  border-radius: 8px !important;
}
[data-testid="stExpander"] summary p {
  font-size: 0.82rem;
  font-weight: 600;
  color: var(--ink);
}
[data-testid="stDataFrame"] {
  border: 1px solid var(--line);
  border-radius: 8px;
  overflow: hidden;
}

/* Chat & Verification Strip */
[data-testid="stChatMessage"] {
  background: var(--surface);
  border: 1px solid var(--line);
  border-radius: 10px;
  padding: 0.9rem 1.05rem;
  margin-bottom: 0.65rem;
  box-shadow: var(--shadow);
}
[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) {
  background: #F1F5F9;
  border-color: #E2E8F0;
}
[data-testid="stChatInput"] {
  border-radius: 8px !important;
  border: 1px solid var(--border-strong) !important;
  background: var(--surface) !important;
  box-shadow: var(--shadow);
}
[data-testid="stChatInput"]:focus-within {
  border-color: var(--blue) !important;
  box-shadow: 0 0 0 3px rgba(29, 78, 216, .14) !important;
}
.verify-strip {
  display: flex;
  flex-wrap: wrap;
  gap: 0.35rem;
  margin: 0 0 0.55rem 0;
}
.v-pill {
  font-family: 'IBM Plex Mono', monospace;
  font-size: 0.64rem;
  font-weight: 500;
  padding: 0.14rem 0.48rem;
  border-radius: 4px;
  border: 1px solid var(--line);
  background: var(--surface-muted);
  color: var(--ink-muted);
}
.v-pill-det { background: var(--emerald-bg); border-color: var(--emerald-border); color: var(--emerald); }
.v-pill-rag { background: var(--accent-soft); border-color: #BFDBFE; color: var(--blue); }

/* Quick-Launch & Helper Blocks */
.ql-title {
  font-size: 0.90rem;
  font-weight: 600;
  color: var(--ink);
  margin: 0 0 0.25rem 0;
}
.ql-desc {
  font-size: 0.78rem;
  color: var(--mute);
  line-height: 1.4;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
  min-height: 2.2rem;
  margin: 0 0 0.55rem 0;
}
.form-sec-head {
  font-family: 'IBM Plex Mono', monospace;
  font-size: 0.66rem;
  font-weight: 600;
  letter-spacing: 0.12em;
  text-transform: uppercase;
  color: var(--blue);
  padding: 0.55rem 0 0.25rem 0;
  border-top: 1px solid #F1F5F9;
  margin-top: 0.35rem;
}
.portal-strip {
  border-top: 1px solid var(--line);
  padding-top: 0.75rem;
  margin-top: 0.75rem;
}
.portal-strip-head {
  font-family: 'IBM Plex Mono', monospace;
  font-size: 0.66rem;
  font-weight: 600;
  letter-spacing: 0.12em;
  text-transform: uppercase;
  color: var(--mute);
  margin-bottom: 0.35rem;
}
.portal-strip [data-testid="stLinkButton"] a,
.st-key-portal_strip [data-testid="stLinkButton"] a {
  background: transparent !important;
  border-color: transparent !important;
  box-shadow: none !important;
  color: var(--blue) !important;
  justify-content: flex-start !important;
  padding-left: 0.25rem !important;
  min-height: 2rem !important;
}
.portal-strip [data-testid="stLinkButton"] a:hover,
.st-key-portal_strip [data-testid="stLinkButton"] a:hover {
  background: var(--accent-soft) !important;
  border-color: #DBEAFE !important;
}
.audit-hash-box {
  font-family: 'IBM Plex Mono', monospace;
  font-size: 0.74rem;
  line-height: 1.5;
  word-break: break-all;
  background: #F8FAFC;
  border: 1px solid var(--line);
  border-radius: 6px;
  padding: 0.65rem 0.8rem;
  color: var(--ink);
  margin-bottom: 0.75rem;
}
[data-testid="stColumn"]:has(.st-key-audit_sticky) > div,
.st-key-audit_sticky {
  position: sticky;
  top: 3rem;
}
.ablation-rank {
  font-family: 'IBM Plex Mono', monospace;
  font-size: 1.15rem;
  font-weight: 700;
  color: var(--ink);
  border-top: 2px solid var(--blue);
  padding-top: 0.35rem;
  margin-bottom: 0.15rem;
}

/* Institutional Financial Statements */
.fin-stmt {
  background: var(--surface);
  border: 1px solid var(--line);
  border-radius: 8px;
  overflow: hidden;
  margin: 0.45rem 0 0.85rem 0;
  box-shadow: var(--shadow);
}
.fin-stmt-skeleton {
  border-style: dashed;
  border-color: var(--border-strong);
  padding: 2.2rem 1.2rem;
  text-align: center;
  color: var(--mute);
  font-size: 0.84rem;
  background: #FCFDFE;
}
.fin-stmt-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 0.7rem 0.9rem;
  background: #F8FAFC;
  border-bottom: 1px solid var(--line);
}
.fin-stmt-title {
  font-size: 0.82rem;
  font-weight: 700;
  color: var(--ink);
  letter-spacing: -0.01em;
}
.fin-badge {
  font-family: 'IBM Plex Mono', monospace;
  font-size: 0.64rem;
  font-weight: 600;
  padding: 0.12rem 0.45rem;
  border-radius: 4px;
  letter-spacing: 0.06em;
}
.fin-badge-ok { background: var(--emerald-bg); color: var(--emerald); border: 1px solid var(--emerald-border); }
.fin-badge-warn { background: var(--crimson-bg); color: var(--crimson); border: 1px solid var(--crimson-border); }
.fin-badge-info { background: var(--accent-soft); color: var(--blue); border: 1px solid #BFDBFE; }
.fin-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 0.83rem;
}
.fin-stmt th, .fin-table th {
  background: #F8FAFC;
  font: 600 0.66rem 'Inter', sans-serif;
  letter-spacing: 0.08em;
  text-transform: uppercase;
  color: #64748B;
  padding: 0.55rem 0.9rem;
  text-align: left;
  border-bottom: 1px solid var(--line);
}
.fin-stmt th.num, .fin-table th.num, .fin-table td.num {
  text-align: right;
  font-family: 'IBM Plex Mono', monospace;
  font-variant-numeric: tabular-nums;
}
.fin-stmt td, .fin-table td {
  padding: 0.5rem 0.9rem;
  font-size: 0.83rem;
  border-top: 1px solid #F1F5F9;
  color: var(--ink);
}
.fin-stmt tr:hover td, .fin-table tr:hover td {
  background: #FBFDFF;
}
.fin-stmt tr.fin-total td, .fin-table tr.fin-total td {
  border-top: 2px solid #0F172A;
  font-weight: 700;
  background: #F8FAFC;
}
.fin-stmt-foot {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 0.5rem;
  font: 500 0.68rem 'IBM Plex Mono', monospace;
  color: #64748B;
  background: #F8FAFC;
  border-top: 1px solid var(--line);
  padding: 0.45rem 0.9rem;
  letter-spacing: 0.02em;
}
</style>
"""

_PATCH_CSS = f"""
<style>
/* ---- Sidebar: group labels, icons, active rail ---- */
section[data-testid="stSidebar"] div[role="radiogroup"] {{
  gap: 2px;
  overflow: visible;
  padding-top: 0.35rem;
}}
{_RG} {{
  position: relative;
  width: 100%;
  margin: 0;
  padding: .5rem .75rem;
  border-radius: 6px;
  border: 0 !important;
  border-left: 2px solid transparent !important;
  color: #94A3B8;
  transition: background .12s, color .12s;
  cursor: pointer;
}}
{_RG}:hover {{
  background: rgba(148, 163, 184, .08);
  color: #E2E8F0;
}}
{_RG}:has(input:checked) {{
  background: rgba(59, 130, 246, .16) !important;
  border-left-color: #3B82F6 !important;
  color: #F8FAFC !important;
}}
{_RG} [data-testid="stMarkdownContainer"] p {{
  font-size: .85rem;
  font-weight: 500;
  color: inherit !important;
  display: flex;
  align-items: center;
  margin: 0;
  line-height: 1.3;
}}
{_RG}:has(input:checked) [data-testid="stMarkdownContainer"] p {{
  font-weight: 600 !important;
  color: #FFFFFF !important;
}}
{_RG} [data-testid="stMarkdownContainer"] p::before {{
  content: "";
  width: 15px;
  height: 15px;
  margin-right: .65rem;
  flex: none;
  background: currentColor;
  -webkit-mask: center/contain no-repeat;
  mask: center/contain no-repeat;
  opacity: .85;
}}
{_RG}:has(input:checked) [data-testid="stMarkdownContainer"] p::before {{
  background: #60A5FA;
  opacity: 1;
}}
{_RG}:nth-of-type(1), {_RG}:nth-of-type(4), {_RG}:nth-of-type(9) {{
  margin-top: 1.75rem;
}}
{_RG}:nth-of-type(1)::before, {_RG}:nth-of-type(4)::before, {_RG}:nth-of-type(9)::before {{
  position: absolute;
  top: -1.28rem;
  left: .75rem;
  font: 600 .60rem 'IBM Plex Mono', monospace;
  letter-spacing: .16em;
  color: #64748B;
  pointer-events: none;
}}
{_RG}:nth-of-type(1)::before {{ content: "CORE"; }}
{_RG}:nth-of-type(4)::before {{ content: "TAX ENGINES"; }}
{_RG}:nth-of-type(9)::before {{ content: "CONTROLS"; }}
{ICON_CSS}

/* ---- Static KPI cards + stopgap for remaining st.metric deltas ---- */
[data-testid="stMetricDelta"] {{
  background: transparent !important;
  color: var(--mute) !important;
  font: 500 .72rem 'IBM Plex Mono', monospace !important;
  padding: 0 !important;
}}
[data-testid="stMetricDelta"] svg {{ display: none; }}
.kpi {{
  background: #fff;
  border: 1px solid var(--line);
  border-radius: 8px;
  padding: .85rem 1rem;
  box-shadow: var(--shadow);
  height: 100%;
  min-width: 0;
  overflow: hidden;
}}
.kpi-l {{
  font: 600 .68rem 'Inter', sans-serif;
  letter-spacing: .08em;
  text-transform: uppercase;
  color: var(--mute);
}}
.kpi-v {{
  font-size: clamp(1.02rem, 1.55vw, 1.30rem);
  font-weight: 600;
  color: var(--ink);
  margin-top: .32rem;
  line-height: 1.15;
  text-align: left;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}}
.kpi-m {{
  display: inline-flex;
  align-items: center;
  gap: .35rem;
  margin-top: .5rem;
  font: 500 .68rem 'IBM Plex Mono', monospace;
  color: var(--mute);
  background: #F1F5F9;
  border-radius: 4px;
  padding: .14rem .48rem;
  max-width: 100%;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}}
.kpi-m.ok {{ color: #047857; background: #ECFDF5; }}
.kpi-m.warn {{ color: #B45309; background: #FFFBEB; }}
.kpi-m.risk {{ color: #B91C1C; background: #FEF2F2; }}
.kpi-m.ok::before, .kpi-m.warn::before, .kpi-m.risk::before {{
  content: "";
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: currentColor;
  flex-shrink: 0;
}}

/* ---- Double-border elimination ---- */
[data-testid="stVerticalBlockBorderWrapper"] [data-testid="stVerticalBlockBorderWrapper"],
[data-testid="stLayoutWrapper"]:has(> div.stVerticalBlock) [data-testid="stVerticalBlockBorderWrapper"] {{
  border: 0 !important;
  box-shadow: none !important;
  background: transparent !important;
  padding: 0 !important;
}}

/* ---- Inputs, buttons, focus ---- */
[data-testid="stWidgetLabel"] p {{
  font: 600 .76rem 'Inter', sans-serif;
  color: #334155;
  letter-spacing: .01em;
}}
[data-baseweb="input"], [data-baseweb="select"] > div, [data-baseweb="base-input"] {{
  min-height: 2.5rem;
}}
[data-baseweb="input"], [data-baseweb="select"] > div, [data-baseweb="textarea"] {{
  transition: box-shadow .12s, border-color .12s;
}}
[data-baseweb="input"]:focus-within,
[data-baseweb="select"] > div:focus-within,
[data-baseweb="textarea"]:focus-within {{
  border-color: var(--blue) !important;
  box-shadow: 0 0 0 3px rgba(29, 78, 216, .14) !important;
}}
.stButton > button, .stDownloadButton > button, [data-testid="stLinkButton"] a {{
  min-height: 2.5rem;
  font: 600 .84rem 'Inter', sans-serif;
  box-shadow: var(--shadow);
  transition: transform .08s, box-shadow .12s, background-color .12s, border-color .12s;
}}
.stButton > button:active {{ transform: translateY(1px); }}
.stButton > button:focus-visible {{
  box-shadow: 0 0 0 3px rgba(29, 78, 216, .25) !important;
  outline: 0;
}}
.stButton > button[kind="primary"] {{
  background: #1D4ED8;
  border-color: #1E40AF;
  color: #FFFFFF;
}}
.stButton > button[kind="primary"]:hover {{
  background: #1E40AF;
  border-color: #1E3A8A;
}}
.stButton > button[kind="secondary"] {{
  background: #FFFFFF;
  color: var(--ink);
  border-color: var(--border-strong);
}}
.stButton > button[kind="secondary"]:hover {{
  border-color: var(--blue);
  color: var(--blue);
  background: var(--accent-soft);
}}
hr {{
  margin: .9rem 0 !important;
  border-color: #EEF2F7 !important;
}}

/* ---- Banners & Paired Grid ---- */
.notice-ok, .notice-risk {{
  border: 1px solid var(--line);
  border-left-width: 3px;
  border-radius: 6px;
  padding: .68rem .9rem;
  font-size: .84rem;
  box-shadow: var(--shadow);
  margin: .35rem 0;
}}
.notice-ok {{ background: #F0FDF9; border-left-color: #047857; color: #064E3B; }}
.notice-risk {{ background: #FEF7F7; border-left-color: #B91C1C; color: #7F1D1D; }}
.notice-pair {{
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: .75rem;
  margin: .4rem 0 .65rem 0;
}}
.notice-pair .notice-ok, .notice-pair .notice-risk {{
  margin: 0;
}}
@media (max-width: 768px) {{
  .notice-pair {{ grid-template-columns: 1fr; }}
}}

/* ---- Scrollbars ---- */
*::-webkit-scrollbar {{ width: 8px; height: 8px; }}
*::-webkit-scrollbar-thumb {{ background: #CBD5E1; border-radius: 8px; }}
*::-webkit-scrollbar-track {{ background: transparent; }}
section[data-testid="stSidebar"] *::-webkit-scrollbar-thumb {{ background: #24324B; }}
</style>
"""

THEME_CSS = _BASE_CSS + _PATCH_CSS


def rupees(amount: float) -> str:
    return f"₹{amount:,.2f}"


def kpi_html(label: str, value: str, meta: str | None = None, tone: str = "") -> str:
    esc_label = html_lib.escape(str(label))
    esc_value = html_lib.escape(str(value))
    if meta:
        tone_cls = f" {html_lib.escape(tone)}" if tone in {"ok", "warn", "risk"} else ""
        meta_div = f'<div class="kpi-m{tone_cls}">{html_lib.escape(str(meta))}</div>'
    else:
        meta_div = ""
    return f'<div class="kpi"><div class="kpi-l">{esc_label}</div><div class="kpi-v">{esc_value}</div>{meta_div}</div>'


def topbar_html(
    eyebrow: str,
    title: str,
    subtitle: str,
    chips: list[tuple[str, bool | str]],
) -> str:
    parts = [p.strip() for p in eyebrow.split("/") if p.strip()]
    if len(parts) >= 2:
        prefix = " / ".join(html_lib.escape(p) for p in parts[:-1])
        leaf = html_lib.escape(parts[-1])
        crumb_html = f'{prefix} / <span class="ws-crumb-leaf">{leaf}</span>'
    else:
        crumb_html = f'<span class="ws-crumb-leaf">{html_lib.escape(eyebrow)}</span>'

    chip_items = []
    for label, state in chips:
        if state is True or state == "ok":
            cls = "ws-chip ws-chip-ok"
        elif state == "warn":
            cls = "ws-chip ws-chip-warn"
        elif state == "risk":
            cls = "ws-chip ws-chip-risk"
        else:
            cls = "ws-chip"
        chip_items.append(f'<span class="{cls}">{html_lib.escape(str(label))}</span>')

    return (
        f'<div class="ws-topbar">'
        f'<div><div class="ws-crumb">{crumb_html}</div>'
        f'<h1 class="ws-title">{html_lib.escape(title)}</h1>'
        f'<p class="ws-sub">{html_lib.escape(subtitle)}</p></div>'
        f'<div class="ws-meta">{"".join(chip_items)}</div></div>'
    )


def verify_strip_html(engine_name: str, rag_count: int, latency_ms: float, audit_rec: dict | None) -> str:
    audit_txt = f"Audit #{audit_rec['id']} · {audit_rec['hash'][:8]}" if audit_rec else "Draft (Not Saved)"
    return (
        f'<div class="verify-strip">'
        f'<span class="v-pill v-pill-det">ENGINE: {html_lib.escape(engine_name)}</span>'
        f'<span class="v-pill v-pill-rag">HYBRID RAG: {rag_count} STATUTES ({latency_ms} ms)</span>'
        f'<span class="v-pill">{html_lib.escape(audit_txt)}</span>'
        f'</div>'
    )


def skeleton_statement_html(message: str = "Statement & deterministic tax schedules appear here after generation.") -> str:
    return (
        f'<div class="fin-stmt">'
        f'<div class="fin-stmt-head"><span class="fin-stmt-title">CA ADVISORY LEDGER · PREVIEW</span>'
        f'<span class="fin-badge fin-badge-info">AWAITING INPUT</span></div>'
        f'<div class="fin-stmt-skeleton">{html_lib.escape(message)}</div>'
        f'</div>'
    )


def gst_invoice_card_html(
    result: dict,
    code: str,
    name: str,
    rate: float,
    source_notif: str,
    eff_from: str,
    eff_to: str | None,
    itc_eligible: bool,
    blocked_reason: str,
    interstate: bool,
    mode_label: str = "Forward",
) -> str:
    badge_cls = "fin-badge-ok" if itc_eligible else "fin-badge-warn"
    badge_txt = "ITC ELIGIBLE" if itc_eligible else f"ITC BLOCKED · {blocked_reason or 'RESTRICTED'}"
    if interstate:
        split_rows = f'<tr><td>IGST @ {rate:g}%</td><td class="num">{rupees(result["igst"])}</td></tr>'
    else:
        half = rate / 2.0
        split_rows = (
            f'<tr><td>CGST @ {half:g}%</td><td class="num">{rupees(result["cgst"])}</td></tr>'
            f'<tr><td>SGST @ {half:g}%</td><td class="num">{rupees(result["sgst"])}</td></tr>'
        )
    window = f"{eff_from} -> {eff_to or 'Present'}"
    return (
        f'<div class="fin-stmt">'
        f'<div class="fin-stmt-head">'
        f'<span class="fin-stmt-title">TAX COMPUTATION SLIP · HSN/SAC {html_lib.escape(code)} ({html_lib.escape(mode_label)})</span>'
        f'<span class="fin-badge {badge_cls}">{html_lib.escape(badge_txt)}</span>'
        f'</div>'
        f'<table class="fin-table">'
        f'<thead><tr><th>Description ({html_lib.escape(name)})</th><th class="num">Amount</th></tr></thead>'
        f'<tbody>'
        f'<tr><td>Taxable Value</td><td class="num">{rupees(result["taxable_value"])}</td></tr>'
        f'{split_rows}'
        f'<tr><td>Total GST</td><td class="num">{rupees(result["gst_amount"])}</td></tr>'
        f'<tr class="fin-total"><td>Gross Invoice Total</td><td class="num">{rupees(result["invoice_total"])}</td></tr>'
        f'</tbody></table>'
        f'<div class="fin-stmt-foot">'
        f'<span>Authority: {html_lib.escape(source_notif)}</span>'
        f'<span>Effective: {html_lib.escape(window)}</span>'
        f'</div></div>'
    )


def tax_statement_card_html(new: dict, old: dict, winner: str, saved: float) -> str:
    rows = [
        ("Gross Annual Income", new["gross_income"], old["gross_income"], False),
        ("Deductions Allowed", -new["deductions_allowed"], -old["deductions_allowed"], False),
        ("Net Taxable Income", new["taxable_income"], old["taxable_income"], False),
        ("Progressive Slab Tax", new["slab_tax"], old["slab_tax"], False),
        ("Section 87A Rebate", -new["rebate"], -old["rebate"], False),
        ("Marginal Relief", -new.get("marginal_relief", 0.0), -old.get("marginal_relief", 0.0), False),
        ("High-Income Surcharge", new.get("surcharge", 0.0), old.get("surcharge", 0.0), False),
        ("Health & Ed. Cess (4%)", new["cess"], old["cess"], False),
        ("Net Annual Tax Payable", new["total_tax"], old["total_tax"], True),
    ]
    trs = []
    for label, v_new, v_old, is_total in rows:
        cls = ' class="fin-total"' if is_total else ""
        trs.append(f'<tr{cls}><td>{html_lib.escape(label)}</td><td class="num">{rupees(v_new)}</td><td class="num">{rupees(v_old)}</td></tr>')
    return (
        f'<div class="fin-stmt">'
        f'<div class="fin-stmt-head">'
        f'<span class="fin-stmt-title">DIRECT TAX COMPARISON LEDGER (AY 2025-26 / 2026-27)</span>'
        f'<span class="fin-badge fin-badge-ok">OPTIMAL: {html_lib.escape(winner.upper())} · SAVES {rupees(saved)}</span>'
        f'</div>'
        f'<table class="fin-table">'
        f'<thead><tr><th>Statutory Line Item</th><th class="num">New Regime (115BAC)</th><th class="num">Old Regime</th></tr></thead>'
        f'<tbody>{"".join(trs)}</tbody>'
        f'</table>'
        f'<div class="fin-stmt-foot"><span>Precision: Decimal ROUND_HALF_UP</span><span>87A New Limit: ₹12,00,000 + Marginal Relief</span></div>'
        f'</div>'
    )


def rule88a_statement_html(r88: dict, out_vals: tuple[float, float, float]) -> str:
    u, cash, close = r88["utilization"], r88["cash_payable"], r88["closing_itc"]
    o_i, o_c, o_s = out_vals
    return (
        f'<div class="fin-stmt">'
        f'<div class="fin-stmt-head">'
        f'<span class="fin-stmt-title">RULE 88A CROSS-UTILIZATION SCHEDULE</span>'
        f'<span class="fin-badge fin-badge-info">NET CASH: {rupees(cash["total"])}</span>'
        f'</div>'
        f'<table class="fin-table">'
        f'<thead><tr><th>Tax Head</th><th class="num">Output Tax</th><th class="num">IGST ITC</th><th class="num">CGST ITC</th><th class="num">SGST ITC</th><th class="num">Cash Paid</th><th class="num">Closing ITC</th></tr></thead>'
        f'<tbody>'
        f'<tr><td>IGST</td><td class="num">{rupees(o_i)}</td><td class="num">{rupees(u["igst_for_igst"])}</td><td class="num">{rupees(u["cgst_for_igst"])}</td><td class="num">{rupees(u["sgst_for_igst"])}</td><td class="num">{rupees(cash["igst"])}</td><td class="num">{rupees(close["igst"])}</td></tr>'
        f'<tr><td>CGST</td><td class="num">{rupees(o_c)}</td><td class="num">{rupees(u["igst_for_cgst"])}</td><td class="num">{rupees(u["cgst_for_cgst"])}</td><td class="num">—</td><td class="num">{rupees(cash["cgst"])}</td><td class="num">{rupees(close["cgst"])}</td></tr>'
        f'<tr><td>SGST</td><td class="num">{rupees(o_s)}</td><td class="num">{rupees(u["igst_for_sgst"])}</td><td class="num">—</td><td class="num">{rupees(u["sgst_for_sgst"])}</td><td class="num">{rupees(cash["sgst"])}</td><td class="num">{rupees(close["sgst"])}</td></tr>'
        f'<tr class="fin-total"><td>Total</td><td class="num">{rupees(r88["total_output_tax"])}</td><td class="num" colspan="3">{rupees(r88["total_itc_utilized"])} Total Credit</td><td class="num">{rupees(cash["total"])}</td><td class="num">{rupees(close["total"])}</td></tr>'
        f'</tbody></table>'
        f'<div class="fin-stmt-foot"><span>Circular No. 98/17/2019-GST Compliant</span><span>CGST &lt;-&gt; SGST Cross-Offset Blocked</span></div>'
        f'</div>'
    )


def capital_gains_statement_html(res: dict) -> str:
    return (
        f'<div class="fin-stmt">'
        f'<div class="fin-stmt-head"><span class="fin-stmt-title">CAPITAL GAINS ASSESSMENT (BUDGET 2024/25 RATES)</span>'
        f'<span class="fin-badge fin-badge-info">NET TAX: {rupees(res["total_capital_gains_tax"])}</span></div>'
        f'<table class="fin-table">'
        f'<thead><tr><th>Asset Category / Provision</th><th class="num">Computed Tax</th></tr></thead>'
        f'<tbody>'
        f'<tr><td>STCG Equity @ 20% (Section 111A)</td><td class="num">{rupees(res["stcg_tax"])}</td></tr>'
        f'<tr><td>LTCG Equity Annual Exemption (Section 112A)</td><td class="num">-{rupees(res["ltcg_equity_exemption"])}</td></tr>'
        f'<tr><td>LTCG Equity Taxable @ 12.5% (Section 112A)</td><td class="num">{rupees(res["ltcg_equity_tax"])}</td></tr>'
        f'<tr><td>LTCG Property / Gold @ 12.5% (Section 112)</td><td class="num">{rupees(res["ltcg_property_tax"])}</td></tr>'
        f'<tr><td>Health &amp; Education Cess (4%)</td><td class="num">{rupees(res["cess"])}</td></tr>'
        f'<tr class="fin-total"><td>Total Capital Gains Tax</td><td class="num">{rupees(res["total_capital_gains_tax"])}</td></tr>'
        f'</tbody></table></div>'
    )


def build_ca_memorandum_html(profile: str, gross: float, dataset_version: str, record: dict, report: dict, table_sections: list[str]) -> str:
    """Clean printable CA Advisory Memorandum using real styled tables instead of <pre>."""
    savings_html = "".join(
        f'<div style="background:#ECFDF5;border-left:4px solid #047857;padding:8px 12px;margin:6px 0;"><strong>Optimization:</strong> {html_lib.escape(t)}</div>'
        for t in report["savings"]
    )
    risks_html = "".join(
        f'<div style="background:#FEF2F2;border-left:4px solid #B91C1C;padding:8px 12px;margin:6px 0;"><strong>Compliance Risk:</strong> {html_lib.escape(r)}</div>'
        for r in report["risks"]
    )
    sections_html = "".join(table_sections)
    return (
        "<!DOCTYPE html><html><head><meta charset='utf-8'><title>FinAI CA Advisory Memorandum</title>"
        "<style>body{font-family:Inter,Segoe UI,Arial,sans-serif;max-width:880px;margin:36px auto;color:#0F172A;line-height:1.5;}"
        "h1{font-size:20px;border-bottom:2px solid #0F172A;padding-bottom:8px;margin-bottom:12px;}"
        ".meta{background:#F8FAFC;border:1px solid #CBD5E1;padding:12px 16px;border-radius:6px;font-size:13px;margin-bottom:14px;}"
        ".fin-stmt{border:1px solid #CBD5E1;border-radius:8px;overflow:hidden;margin:14px 0;}"
        ".fin-stmt-head{display:flex;justify-content:space-between;background:#F8FAFC;padding:8px 14px;border-bottom:1px solid #E2E8F0;font-weight:700;font-size:13px;}"
        ".fin-table{width:100%;border-collapse:collapse;font-size:13px;}"
        ".fin-table th,.fin-table td{padding:7px 14px;border-bottom:1px solid #F1F5F9;text-align:left;}"
        ".fin-table th.num,.fin-table td.num{text-align:right;font-family:Consolas,monospace;}"
        ".fin-table tr.fin-total td{border-top:2px solid #0F172A;font-weight:700;background:#F8FAFC;}"
        ".fin-stmt-foot{padding:7px 14px;background:#F8FAFC;font-size:12px;color:#475569;border-top:1px solid #E2E8F0;display:flex;justify-content:space-between;}"
        "@media print{body{margin:12mm;}}</style></head><body>"
        f"<h1>FinAI Enterprise — Chartered Accountant Advisory Memorandum</h1>"
        f"<div class='meta'><strong>Taxpayer Profile:</strong> {html_lib.escape(profile)} &nbsp;|&nbsp; "
        f"<strong>Annual Gross:</strong> {rupees(gross)} &nbsp;|&nbsp; <strong>Dataset:</strong> v{html_lib.escape(dataset_version)}<br>"
        f"<strong>SHA-256 Ledger Block #{record['id']}:</strong> <code>{html_lib.escape(record['hash'])}</code></div>"
        f"{savings_html}{risks_html}{sections_html}"
        "<p style='font-size:11px;color:#64748B;margin-top:28px;'>Computed deterministically on-device by FinAI Enterprise. Outputs are compliance drafts for CA/taxpayer verification.</p>"
        "</body></html>"
    )


# ==================== ALTAIR 6.2.2 CHARTS ====================

INR_L_AXIS = "datum.value == 0 ? '₹0' : '₹' + format(datum.value/100000, '.1f') + 'L'"
LAKH_X_AXIS = "'₹' + format(datum.value, '.0f') + 'L'"


def build_tax_curve_chart(
    user_gross: float = 1250000.0,
    deductions: float = 0.0,
    hra: float = 0.0,
    home_loan: float = 0.0,
    height: int = 285,
) -> alt.LayerChart:
    grid = sorted(set(list(range(400_000, 3_050_000, 50_000)) + [1_200_000, 1_275_000, 1_300_000, 1_350_000]))
    rows = []
    for g in grid:
        n = income_tax(g, "new")
        o = income_tax(g, "old", deductions, hra, home_loan)
        rows.append({"gross_lakh": g / 100_000, "New Regime": n["total_tax"], "Old Regime": o["total_tax"]})

    wide = pd.DataFrame(rows)
    long_df = wide.melt("gross_lakh", var_name="Regime", value_name="Tax")
    max_tax = float(long_df["Tax"].max()) if not long_df.empty else 500_000.0
    last_x = float(long_df["gross_lakh"].max())
    end_labels_df = long_df[long_df["gross_lakh"] == last_x].copy()

    nearest = alt.selection_point(nearest=True, on="pointerover", fields=["gross_lakh"], empty=False)
    when_near = alt.when(nearest)
    color_scale = alt.Scale(domain=["New Regime", "Old Regime"], range=["#1D4ED8", "#0F172A"])

    relief_band = (
        alt.Chart(pd.DataFrame({"x1": [12.0], "x2": [13.5]}))
        .mark_rect(opacity=0.07, color="#047857")
        .encode(x=alt.X("x1:Q", scale=alt.Scale(domain=[4.0, 34.0])), x2="x2:Q")
    )
    band_label = (
        alt.Chart(pd.DataFrame({"x": [12.15], "y": [max_tax * 0.96], "lbl": ["87A REBATE ZONE"]}))
        .mark_text(align="left", baseline="top", font="IBM Plex Mono", fontSize=9.5, fontWeight=600, color="#047857")
        .encode(x="x:Q", y="y:Q", text="lbl:N")
    )

    base = alt.Chart(long_df).encode(
        x=alt.X(
            "gross_lakh:Q",
            scale=alt.Scale(domain=[4.0, 34.0]),
            axis=alt.Axis(labelExpr=LAKH_X_AXIS, title=None, grid=False),
        ),
        y=alt.Y("Tax:Q", axis=alt.Axis(labelExpr=INR_L_AXIS, title=None)),
        color=alt.Color("Regime:N", scale=color_scale, legend=None),
    )
    lines = base.mark_line(strokeWidth=2.25, interpolate="monotone")
    hover_pts = base.mark_point(size=55, filled=True).encode(
        opacity=when_near.then(alt.value(1)).otherwise(alt.value(0))
    )
    end_labels = (
        alt.Chart(end_labels_df)
        .mark_text(align="left", dx=6, font="Inter", fontSize=11, fontWeight=600)
        .encode(
            x="gross_lakh:Q",
            y="Tax:Q",
            text="Regime:N",
            color=alt.Color("Regime:N", scale=color_scale, legend=None),
        )
    )
    crosshair = (
        alt.Chart(wide)
        .mark_rule(color="#CBD5E1", strokeWidth=1)
        .encode(
            x="gross_lakh:Q",
            opacity=when_near.then(alt.value(0.9)).otherwise(alt.value(0)),
            tooltip=[
                alt.Tooltip("gross_lakh:Q", title="Gross (₹L)", format=".2f"),
                alt.Tooltip("New Regime:Q", title="New Tax (₹)", format=",.0f"),
                alt.Tooltip("Old Regime:Q", title="Old Tax (₹)", format=",.0f"),
            ],
        )
        .add_params(nearest)
    )

    layers: list[Any] = [relief_band, band_label, lines, end_labels, hover_pts, crosshair]
    if 400_000 <= user_gross <= 3_000_000:
        pin_lakh = user_gross / 100_000
        pin_df = pd.DataFrame({"x": [pin_lakh], "y": [max_tax * 0.88], "lbl": [f"₹{pin_lakh:g}L"]})
        user_pin = (
            alt.Chart(pin_df)
            .mark_rule(color="#B91C1C", strokeDash=[4, 3], strokeWidth=1.5)
            .encode(x="x:Q")
        )
        pin_txt = (
            alt.Chart(pin_df)
            .mark_text(dy=-6, dx=4, align="left", font="IBM Plex Mono", fontSize=10, fontWeight=600, color="#B91C1C")
            .encode(x="x:Q", y="y:Q", text="lbl:N")
        )
        layers.extend([user_pin, pin_txt])

    return alt.layer(*layers).properties(height=height)


def build_corpus_chart(reg: dict[str, list[dict[str, Any]]], height: int = 215) -> alt.LayerChart:
    buckets = {
        "Income Tax & Budget 2026": 0,
        "GST / CBIC / Rules": 0,
        "Supreme Court Precedents": 0,
        "TDS / TCS / MSME": 0,
        "Official Public PDFs/Acts": 0,
    }
    for s in reg["statutes"]:
        title, act = s["Title"].lower(), s["Act / Source"].lower()
        if "supreme court" in act:
            buckets["Supreme Court Precedents"] += 1
        elif any(k in title for k in ("tds", "tcs", "msme")):
            buckets["TDS / TCS / MSME"] += 1
        elif any(k in title or k in act for k in ("gst", "cbic", "cgst", "igst", "88a", "e-way", "composition", "ims")):
            buckets["GST / CBIC / Rules"] += 1
        else:
            buckets["Income Tax & Budget 2026"] += 1
    buckets["Official Public PDFs/Acts"] = sum(f["Chunks Indexed"] for f in reg["files"])

    df = pd.DataFrame([{"Domain": k, "Chunks": v} for k, v in buckets.items() if v > 0])
    max_chunks = max(1, int(df["Chunks"].max())) if not df.empty else 10
    base = alt.Chart(df).encode(
        y=alt.Y("Domain:N", sort="-x", title=None, axis=alt.Axis(labelLimit=180, domain=False, ticks=False)),
        x=alt.X("Chunks:Q", axis=None, scale=alt.Scale(domain=[0, max_chunks * 1.25])),
    )
    bars = base.mark_bar(cornerRadiusTopRight=4, cornerRadiusBottomRight=4, height=20).encode(
        color=alt.Color(
            "Domain:N",
            scale=alt.Scale(range=["#0F172A", "#1D4ED8", "#047857", "#D97706", "#64748B"]),
            legend=None,
        ),
        tooltip=[alt.Tooltip("Domain:N"), alt.Tooltip("Chunks:Q", format=",d")],
    )
    labels = base.mark_text(align="left", dx=6, font="IBM Plex Mono", fontSize=11, color="#0F172A").encode(
        text=alt.Text("Chunks:Q", format=",d")
    )
    return alt.layer(bars, labels).properties(height=height)


def build_rule88a_chart(r88: dict, height: int = 175) -> alt.Chart:
    u, cash = r88["utilization"], r88["cash_payable"]
    rows = [
        {"Head": "IGST Output", "Source": "IGST ITC", "Amount": u["igst_for_igst"]},
        {"Head": "IGST Output", "Source": "CGST ITC", "Amount": u["cgst_for_igst"]},
        {"Head": "IGST Output", "Source": "SGST ITC", "Amount": u["sgst_for_igst"]},
        {"Head": "IGST Output", "Source": "Cash Ledger", "Amount": cash["igst"]},
        {"Head": "CGST Output", "Source": "IGST ITC", "Amount": u["igst_for_cgst"]},
        {"Head": "CGST Output", "Source": "CGST ITC", "Amount": u["cgst_for_cgst"]},
        {"Head": "CGST Output", "Source": "Cash Ledger", "Amount": cash["cgst"]},
        {"Head": "SGST Output", "Source": "IGST ITC", "Amount": u["igst_for_sgst"]},
        {"Head": "SGST Output", "Source": "SGST ITC", "Amount": u["sgst_for_sgst"]},
        {"Head": "SGST Output", "Source": "Cash Ledger", "Amount": cash["sgst"]},
    ]
    df = pd.DataFrame([r for r in rows if r["Amount"] > 0])
    if df.empty:
        df = pd.DataFrame([{"Head": "IGST Output", "Source": "Cash Ledger", "Amount": 0.0}])
    source_order = ["IGST ITC", "CGST ITC", "SGST ITC", "Cash Ledger"]
    palette = alt.Scale(domain=source_order, range=["#1D4ED8", "#047857", "#0F766E", "#475569"])
    return (
        alt.Chart(df)
        .mark_bar(height=24)
        .encode(
            y=alt.Y("Head:N", sort=["IGST Output", "CGST Output", "SGST Output"], title=None),
            x=alt.X("Amount:Q", stack="zero", axis=alt.Axis(labelExpr=INR_L_AXIS, title=None)),
            color=alt.Color(
                "Source:N",
                scale=palette,
                sort=source_order,
                legend=alt.Legend(orient="top", direction="horizontal", title=None),
            ),
            order=alt.Order("Source:N"),
            tooltip=[alt.Tooltip("Head:N"), alt.Tooltip("Source:N"), alt.Tooltip("Amount:Q", format=",.2f")],
        )
        .properties(height=height)
    )


def build_recon_exposure_chart(eligible_itc: float, blocked_amt: float, missing_amt: float, height: int = 120) -> alt.LayerChart:
    df = pd.DataFrame([
        {"Bucket": "Claimable ITC", "Amount": eligible_itc, "Label": rupees(eligible_itc)},
        {"Bucket": "Blocked u/s 17(5)", "Amount": blocked_amt, "Label": rupees(blocked_amt)},
        {"Bucket": "Missing / Mismatch", "Amount": missing_amt, "Label": rupees(missing_amt)},
    ])
    max_amt = max(1.0, float(df["Amount"].max()))
    palette = alt.Scale(
        domain=["Claimable ITC", "Blocked u/s 17(5)", "Missing / Mismatch"],
        range=["#047857", "#B91C1C", "#D97706"],
    )
    base = alt.Chart(df).encode(
        y=alt.Y("Bucket:N", sort="-x", title=None, axis=alt.Axis(domain=False, ticks=False)),
        x=alt.X("Amount:Q", axis=None, scale=alt.Scale(domain=[0, max_amt * 1.32])),
    )
    bars = base.mark_bar(height=20, cornerRadiusTopRight=4, cornerRadiusBottomRight=4).encode(
        color=alt.Color("Bucket:N", scale=palette, legend=None),
        tooltip=[alt.Tooltip("Bucket:N"), alt.Tooltip("Amount:Q", format=",.2f")],
    )
    labels = base.mark_text(align="left", dx=6, font="IBM Plex Mono", fontSize=11, color="#0F172A").encode(
        text="Label:N"
    )
    return alt.layer(bars, labels).properties(height=height)


def build_emi_schedule_chart(principal: float, annual_rate: float, tenure_months: int, monthly_emi: float, height: int = 230) -> alt.Chart:
    bal = float(principal)
    r = float(annual_rate) / 12.0 / 100.0
    rows = []
    yr_prin = 0.0
    yr_int = 0.0
    for m in range(1, int(tenure_months) + 1):
        interest = bal * r
        prin = min(bal, max(0.0, monthly_emi - interest))
        bal = max(0.0, bal - prin)
        yr_prin += prin
        yr_int += interest
        if m % 12 == 0 or m == int(tenure_months):
            yr = (m + 11) // 12
            rows.append({"Year": f"Y{yr}", "YearNum": yr, "Component": "Principal Repaid", "Amount": round(yr_prin, 2)})
            rows.append({"Year": f"Y{yr}", "YearNum": yr, "Component": "Interest Paid", "Amount": round(yr_int, 2)})
            yr_prin = 0.0
            yr_int = 0.0
    df = pd.DataFrame(rows)
    return (
        alt.Chart(df)
        .mark_bar()
        .encode(
            x=alt.X("Year:N", sort=alt.EncodingSortField("YearNum"), axis=alt.Axis(title=None)),
            y=alt.Y("Amount:Q", stack="zero", axis=alt.Axis(labelExpr=INR_L_AXIS, title=None)),
            color=alt.Color(
                "Component:N",
                scale=alt.Scale(domain=["Principal Repaid", "Interest Paid"], range=["#1D4ED8", "#CBD5E1"]),
                legend=alt.Legend(orient="top", direction="horizontal", title=None),
            ),
            tooltip=[alt.Tooltip("Year:N"), alt.Tooltip("Component:N"), alt.Tooltip("Amount:Q", format=",.2f")],
        )
        .properties(height=height)
    )
