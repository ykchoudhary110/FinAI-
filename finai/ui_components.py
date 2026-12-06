"""Institutional FinTech UI styling, HTML ledger components, and Altair 6.2.2 charts."""
from __future__ import annotations

import html as html_lib
from typing import Any

import altair as alt
import pandas as pd

from finai.rules import income_tax

THEME_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=IBM+Plex+Mono:wght@400;500;600&display=swap');

:root {
  --bg: #F8FAFC;
  --surface: #FFFFFF;
  --surface-muted: #F1F5F9;
  --border: #E2E8F0;
  --border-strong: #CBD5E1;
  --ink: #0F172A;
  --ink-muted: #475569;
  --ink-subtle: #64748B;
  --navy: #0B1221;
  --navy-hover: #141F35;
  --accent: #1D4ED8;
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
}

.stApp {
  background-color: var(--bg);
  color: var(--ink);
  font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
  font-feature-settings: "cv02", "cv03", "cv04", "cv11";
}

/* Chrome & Top Header Bar (keep expand/collapse sidebar buttons functional) */
#MainMenu, footer, [data-testid="stToolbar"], [data-testid="stDecoration"] {
  display: none !important;
}
header[data-testid="stHeader"] {
  background: transparent !important;
  height: 2.4rem !important;
  pointer-events: none;
}
[data-testid="stExpandSidebarButton"],
[data-testid="stSidebarCollapseButton"] {
  pointer-events: auto;
  color: var(--ink-subtle);
}
[data-testid="stMainBlockContainer"] {
  max-width: 1280px;
  padding: 0.75rem 2rem 2.75rem 2rem !important;
}

/* Sidebar Navigation (Zero Radio Circles + Grouped Micro-Headers + Active Rail) */
[data-testid="stSidebar"] {
  background-color: var(--navy);
  border-right: 1px solid #1E293B;
}
[data-testid="stSidebar"] > div:first-child {
  padding-top: 0.9rem;
}
[data-testid="stSidebar"] hr {
  margin: 0.65rem 0;
  border-color: #1E293B;
}
[data-testid="stSidebar"] [data-testid="stCaptionContainer"] p {
  color: #64748B !important;
  font-size: 0.72rem;
  font-family: 'IBM Plex Mono', monospace;
}
.brand-sub {
  font-size: 0.68rem;
  font-weight: 600;
  letter-spacing: 0.12em;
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
  font-size: 0.76rem;
  color: #CBD5E1;
  margin-bottom: 0.4rem;
}
.dot-green { width: 7px; height: 7px; border-radius: 50%; background: #10B981; display: inline-block; flex-shrink: 0; }
.dot-blue { width: 7px; height: 7px; border-radius: 50%; background: #3B82F6; display: inline-block; flex-shrink: 0; }

/* Hide BaseWeb radio circle indicator completely inside sidebar */
[data-testid="stSidebar"] [data-testid="stRadio"] label[data-baseweb="radio"] > div:first-child {
  display: none !important;
}
[data-testid="stSidebar"] [data-testid="stRadio"] input[type="radio"] {
  position: absolute;
  opacity: 0;
  pointer-events: none;
}
[data-testid="stSidebar"] [data-testid="stRadio"] div[role="radiogroup"] {
  gap: 2px;
}
[data-testid="stSidebar"] [data-testid="stRadio"] label[data-baseweb="radio"] {
  width: 100%;
  margin: 0;
  padding: 0.42rem 0.72rem;
  border-radius: 6px;
  border-left: 2px solid transparent;
  transition: background-color 0.12s ease, border-color 0.12s ease;
  cursor: pointer;
  position: relative;
}
[data-testid="stSidebar"] [data-testid="stRadio"] label[data-baseweb="radio"]:hover {
  background-color: var(--navy-hover);
}
[data-testid="stSidebar"] [data-testid="stRadio"] label[data-baseweb="radio"] [data-testid="stMarkdownContainer"] p {
  color: #94A3B8;
  font-size: 0.84rem;
  font-weight: 500;
  line-height: 1.3;
  margin: 0;
}
[data-testid="stSidebar"] [data-testid="stRadio"] label[data-baseweb="radio"]:hover [data-testid="stMarkdownContainer"] p {
  color: #E2E8F0;
}
[data-testid="stSidebar"] [data-testid="stRadio"] label[data-baseweb="radio"]:has(input:checked) {
  background: rgba(59, 130, 246, 0.16) !important;
  border-left: 2px solid #3B82F6 !important;
}
[data-testid="stSidebar"] [data-testid="stRadio"] label[data-baseweb="radio"]:has(input:checked) [data-testid="stMarkdownContainer"] p {
  color: #FFFFFF !important;
  font-weight: 600 !important;
}
/* Visual section separators across the 11 nav options (keeps 1 radio widget) */
[data-testid="stSidebar"] [data-testid="stRadio"] label[data-baseweb="radio"]:nth-of-type(4),
[data-testid="stSidebar"] [data-testid="stRadio"] label[data-baseweb="radio"]:nth-of-type(9) {
  margin-top: 0.7rem;
  border-top: 1px solid #1E293B;
  padding-top: 0.65rem;
}

/* Segmented Control look for radios in Main Canvas */
[data-testid="stMain"] [data-testid="stRadio"] label[data-baseweb="radio"] > div:first-child {
  display: none !important;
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
  font-size: 0.82rem;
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
  justify-content: space-between;
  align-items: flex-end;
  gap: 1rem;
  padding-bottom: 0.85rem;
  margin-bottom: 1rem;
  border-bottom: 1px solid var(--border);
}
.ws-crumb {
  font-family: 'IBM Plex Mono', monospace;
  font-size: 0.69rem;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.08em;
  color: var(--accent);
  margin-bottom: 0.18rem;
}
.ws-title {
  font-size: 1.52rem;
  font-weight: 700;
  letter-spacing: -0.025em;
  color: var(--ink);
  margin: 0;
  line-height: 1.2;
}
.ws-sub {
  font-size: 0.86rem;
  color: var(--ink-muted);
  margin: 0.25rem 0 0 0;
}
.ws-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 0.35rem;
  flex-shrink: 0;
}
.ws-chip {
  font-family: 'IBM Plex Mono', monospace;
  font-size: 0.70rem;
  font-weight: 500;
  padding: 0.22rem 0.52rem;
  border-radius: 4px;
  background: var(--surface);
  border: 1px solid var(--border);
  color: var(--ink-muted);
}
.ws-chip-ok {
  background: var(--emerald-bg);
  border-color: var(--emerald-border);
  color: var(--emerald);
}

/* KPI Metrics & Bordered Containers */
[data-testid="stMetric"] {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 8px;
  padding: 0.75rem 0.95rem;
  box-shadow: 0 1px 2px rgba(15, 23, 42, 0.03);
}
[data-testid="stMetricLabel"] p {
  font-size: 0.70rem !important;
  font-weight: 600 !important;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  color: var(--ink-subtle) !important;
}
[data-testid="stMetricValue"] {
  font-family: 'IBM Plex Mono', monospace;
  font-variant-numeric: tabular-nums;
  font-size: 1.26rem !important;
  font-weight: 600;
  letter-spacing: -0.02em;
  color: var(--ink);
}
[data-testid="stMetricDelta"] {
  font-family: 'IBM Plex Mono', monospace;
  font-size: 0.74rem !important;
}
[data-testid="stVerticalBlockBorderWrapper"] {
  background: var(--surface);
  border-color: var(--border) !important;
  border-radius: 10px !important;
  box-shadow: 0 1px 2px rgba(15, 23, 42, 0.03);
}

/* RazorpayX Underline Tabs */
.stTabs [data-baseweb="tab-list"] {
  gap: 1.25rem;
  border-bottom: 1px solid var(--border);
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
  background-color: var(--accent) !important;
  height: 2px !important;
}
.stTabs [data-baseweb="tab-border"] {
  display: none !important;
}

/* Buttons, Inputs, Uploaders, Expanders */
.stButton > button,
.stDownloadButton > button,
.stLinkButton > a {
  border-radius: 6px !important;
  font-size: 0.82rem !important;
  font-weight: 600 !important;
  min-height: 2.25rem;
  border: 1px solid var(--border-strong);
  transition: border-color 0.12s ease, background-color 0.12s ease;
}
.stButton > button[kind="primary"] {
  background-color: #0F172A;
  border-color: #0F172A;
  color: #FFFFFF;
}
.stButton > button[kind="primary"]:hover {
  background-color: var(--accent);
  border-color: var(--accent);
}
[data-testid="stFileUploaderDropzone"],
[data-testid="stFileUploadDropzone"] {
  background: #F8FAFC !important;
  border: 1.5px dashed var(--border-strong) !important;
  border-radius: 8px !important;
  padding: 0.8rem 1rem !important;
}
[data-testid="stFileUploaderDropzone"]:hover,
[data-testid="stFileUploadDropzone"]:hover {
  border-color: var(--accent) !important;
  background: var(--accent-soft) !important;
}
[data-testid="stExpander"] {
  background: var(--surface);
  border: 1px solid var(--border) !important;
  border-radius: 8px !important;
}
[data-testid="stExpander"] summary p {
  font-size: 0.83rem;
  font-weight: 600;
  color: var(--ink);
}
[data-testid="stDataFrame"] {
  border: 1px solid var(--border);
  border-radius: 8px;
  overflow: hidden;
}

/* Chat & Verification Strip */
[data-testid="stChatMessage"] {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 10px;
  padding: 0.9rem 1.05rem;
  margin-bottom: 0.65rem;
  box-shadow: 0 1px 2px rgba(15, 23, 42, 0.03);
}
[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) {
  background: #F1F5F9;
  border-color: #E2E8F0;
}
.verify-strip {
  display: flex;
  flex-wrap: wrap;
  gap: 0.35rem;
  margin: 0 0 0.6rem 0;
}
.v-pill {
  font-family: 'IBM Plex Mono', monospace;
  font-size: 0.68rem;
  font-weight: 500;
  padding: 0.16rem 0.5rem;
  border-radius: 4px;
  border: 1px solid var(--border);
  background: var(--surface-muted);
  color: var(--ink-muted);
}
.v-pill-det { background: var(--emerald-bg); border-color: var(--emerald-border); color: var(--emerald); }
.v-pill-rag { background: var(--accent-soft); border-color: #BFDBFE; color: var(--accent); }

/* Notices */
.notice-ok {
  background: var(--emerald-bg);
  border-left: 3px solid var(--emerald);
  border-top: 1px solid var(--emerald-border);
  border-right: 1px solid var(--emerald-border);
  border-bottom: 1px solid var(--emerald-border);
  border-radius: 6px;
  padding: 0.7rem 0.95rem;
  margin: 0.45rem 0;
  color: #064E3B;
  font-size: 0.87rem;
}
.notice-risk {
  background: var(--crimson-bg);
  border-left: 3px solid var(--crimson);
  border-top: 1px solid var(--crimson-border);
  border-right: 1px solid var(--crimson-border);
  border-bottom: 1px solid var(--crimson-border);
  border-radius: 6px;
  padding: 0.7rem 0.95rem;
  margin: 0.45rem 0;
  color: #7F1D1D;
  font-size: 0.87rem;
}

/* Institutional Financial Statements */
.fin-stmt {
  background: var(--surface);
  border: 1px solid var(--border-strong);
  border-radius: 10px;
  overflow: hidden;
  margin: 0.45rem 0 0.85rem 0;
  box-shadow: 0 1px 3px rgba(15, 23, 42, 0.05);
}
.fin-stmt-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 0.7rem 1rem;
  background: #F8FAFC;
  border-bottom: 1px solid var(--border);
}
.fin-stmt-title {
  font-size: 0.84rem;
  font-weight: 700;
  color: var(--ink);
  letter-spacing: -0.01em;
}
.fin-badge {
  font-family: 'IBM Plex Mono', monospace;
  font-size: 0.68rem;
  font-weight: 600;
  padding: 0.16rem 0.48rem;
  border-radius: 4px;
}
.fin-badge-ok { background: var(--emerald-bg); color: var(--emerald); border: 1px solid var(--emerald-border); }
.fin-badge-warn { background: var(--crimson-bg); color: var(--crimson); border: 1px solid var(--crimson-border); }
.fin-badge-info { background: var(--accent-soft); color: var(--accent); border: 1px solid #BFDBFE; }
.fin-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 0.82rem;
}
.fin-table th {
  text-align: left;
  font-size: 0.68rem;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  color: var(--ink-subtle);
  padding: 0.5rem 1rem;
  border-bottom: 1px solid var(--border);
  background: #FCFDFE;
}
.fin-table th.num, .fin-table td.num {
  text-align: right;
  font-family: 'IBM Plex Mono', monospace;
  font-variant-numeric: tabular-nums;
}
.fin-table td {
  padding: 0.5rem 1rem;
  border-bottom: 1px solid #F1F5F9;
  color: var(--ink);
}
.fin-table tr.fin-total td {
  border-top: 2px solid var(--ink);
  border-bottom: none;
  background: #F8FAFC;
  font-weight: 700;
}
.fin-stmt-foot {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 0.5rem;
  padding: 0.55rem 1rem;
  background: #F8FAFC;
  border-top: 1px solid var(--border);
  font-size: 0.74rem;
  color: var(--ink-muted);
}
</style>
"""


def rupees(amount: float) -> str:
    return f"₹{amount:,.2f}"


def topbar_html(eyebrow: str, title: str, subtitle: str, chips: list[tuple[str, bool]]) -> str:
    chip_markup = "".join(
        f'<span class="ws-chip {"ws-chip-ok" if ok else ""}">{html_lib.escape(label)}</span>'
        for label, ok in chips
    )
    return (
        f'<div class="ws-topbar">'
        f'<div><div class="ws-crumb">{html_lib.escape(eyebrow)}</div>'
        f'<h1 class="ws-title">{html_lib.escape(title)}</h1>'
        f'<p class="ws-sub">{html_lib.escape(subtitle)}</p></div>'
        f'<div class="ws-meta">{chip_markup}</div></div>'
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

    nearest = alt.selection_point(nearest=True, on="pointerover", fields=["gross_lakh"], empty=False)
    when_near = alt.when(nearest)
    color_scale = alt.Scale(domain=["New Regime", "Old Regime"], range=["#1D4ED8", "#0F172A"])

    relief_band = alt.Chart(pd.DataFrame({"x1": [12.0], "x2": [13.5]})).mark_rect(
        opacity=0.10, color="#047857"
    ).encode(x="x1:Q", x2="x2:Q")

    base = alt.Chart(long_df).encode(
        x=alt.X("gross_lakh:Q", title="Annual Gross Income (₹ Lakhs)", axis=alt.Axis(grid=False, format=".1f")),
        y=alt.Y("Tax:Q", title="Net Tax Payable (₹)", axis=alt.Axis(format=",.0f", gridColor="#F1F5F9")),
        color=alt.Color("Regime:N", scale=color_scale, legend=alt.Legend(orient="top", title=None)),
    )
    lines = base.mark_line(strokeWidth=2.4, interpolate="monotone")
    hover_pts = base.mark_point(size=55, filled=True).encode(
        opacity=when_near.then(alt.value(1)).otherwise(alt.value(0))
    )
    crosshair = (
        alt.Chart(wide)
        .mark_rule(color="#94A3B8", strokeWidth=1)
        .encode(
            x="gross_lakh:Q",
            opacity=when_near.then(alt.value(0.8)).otherwise(alt.value(0)),
            tooltip=[
                alt.Tooltip("gross_lakh:Q", title="Gross (₹L)", format=".2f"),
                alt.Tooltip("New Regime:Q", title="New Tax (₹)", format=",.0f"),
                alt.Tooltip("Old Regime:Q", title="Old Tax (₹)", format=",.0f"),
            ],
        )
        .add_params(nearest)
    )

    layers = [relief_band, lines, hover_pts, crosshair]
    if 400_000 <= user_gross <= 3_000_000:
        user_pin = alt.Chart(pd.DataFrame({"x": [user_gross / 100_000]})).mark_rule(
            color="#B91C1C", strokeDash=[4, 3], strokeWidth=1.5
        ).encode(x="x:Q")
        layers.append(user_pin)

    return (
        alt.layer(*layers)
        .properties(height=height)
        .configure_view(stroke=None)
        .configure_axis(labelFont="IBM Plex Mono", labelFontSize=11, titleFont="Inter", titleFontSize=11, titleColor="#475569")
    )


def build_corpus_chart(reg: dict[str, list[dict[str, Any]]], height: int = 215) -> alt.Chart:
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
    return (
        alt.Chart(df)
        .mark_bar(cornerRadiusTopRight=4, cornerRadiusBottomRight=4, height=20)
        .encode(
            y=alt.Y("Domain:N", sort="-x", title=None, axis=alt.Axis(labelLimit=180)),
            x=alt.X("Chunks:Q", title="Indexed Vector Chunks", axis=alt.Axis(gridColor="#F1F5F9")),
            color=alt.Color("Domain:N", scale=alt.Scale(range=["#0F172A", "#1D4ED8", "#047857", "#D97706", "#64748B"]), legend=None),
            tooltip=[alt.Tooltip("Domain:N"), alt.Tooltip("Chunks:Q", format=",d")],
        )
        .properties(height=height)
        .configure_view(stroke=None)
        .configure_axis(labelFont="Inter", labelFontSize=11, titleFontSize=11, titleColor="#475569")
    )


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
    palette = alt.Scale(domain=source_order, range=["#1D4ED8", "#047857", "#0F766E", "#B91C1C"])
    return (
        alt.Chart(df)
        .mark_bar(height=26)
        .encode(
            y=alt.Y("Head:N", sort=["IGST Output", "CGST Output", "SGST Output"], title=None),
            x=alt.X("Amount:Q", stack="zero", title="Liability Discharge (₹)", axis=alt.Axis(format=",.0f", gridColor="#F1F5F9")),
            color=alt.Color("Source:N", scale=palette, sort=source_order, legend=alt.Legend(orient="top", title=None)),
            order=alt.Order("Source:N"),
            tooltip=[alt.Tooltip("Head:N"), alt.Tooltip("Source:N"), alt.Tooltip("Amount:Q", format=",.2f")],
        )
        .properties(height=height)
        .configure_view(stroke=None)
        .configure_axis(labelFont="IBM Plex Mono", labelFontSize=11, titleFont="Inter", titleFontSize=11)
    )


def build_recon_exposure_chart(eligible_itc: float, blocked_amt: float, missing_amt: float, height: int = 120) -> alt.Chart:
    df = pd.DataFrame([
        {"Bucket": "Claimable ITC", "Amount": eligible_itc},
        {"Bucket": "Blocked u/s 17(5)", "Amount": blocked_amt},
        {"Bucket": "Missing / Mismatch", "Amount": missing_amt},
    ])
    palette = alt.Scale(
        domain=["Claimable ITC", "Blocked u/s 17(5)", "Missing / Mismatch"],
        range=["#047857", "#B91C1C", "#D97706"],
    )
    return (
        alt.Chart(df)
        .mark_bar(height=20, cornerRadiusTopRight=4, cornerRadiusBottomRight=4)
        .encode(
            y=alt.Y("Bucket:N", sort=None, title=None),
            x=alt.X("Amount:Q", title="GST Exposure (₹)", axis=alt.Axis(format=",.0f", gridColor="#F1F5F9")),
            color=alt.Color("Bucket:N", scale=palette, legend=None),
            tooltip=[alt.Tooltip("Bucket:N"), alt.Tooltip("Amount:Q", format=",.2f")],
        )
        .properties(height=height)
        .configure_view(stroke=None)
        .configure_axis(labelFont="Inter", labelFontSize=11, titleFontSize=11)
    )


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
            x=alt.X("Year:N", sort=alt.EncodingSortField("YearNum"), title="Loan Year"),
            y=alt.Y("Amount:Q", stack="zero", title="Annual Outflow (₹)", axis=alt.Axis(format=",.0f", gridColor="#F1F5F9")),
            color=alt.Color("Component:N", scale=alt.Scale(domain=["Principal Repaid", "Interest Paid"], range=["#0F172A", "#1D4ED8"]), legend=alt.Legend(orient="top", title=None)),
            tooltip=[alt.Tooltip("Year:N"), alt.Tooltip("Component:N"), alt.Tooltip("Amount:Q", format=",.2f")],
        )
        .properties(height=height)
        .configure_view(stroke=None)
        .configure_axis(labelFont="IBM Plex Mono", labelFontSize=10, titleFont="Inter", titleFontSize=11)
    )
