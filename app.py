from __future__ import annotations

from datetime import date
import html as html_lib
import json
from pathlib import Path
from xml.sax.saxutils import escape

import pandas as pd
import streamlit as st

from finai.catalog import CATALOG, DATASET_VERSION, by_code
from finai.chatbot import answer_query
from finai.gst_engine import resolve_rate
from finai.legal_sources import refresh as refresh_legal_sources
from finai.local_model import status as model_status
from finai.ocr import ocr_available, scan_invoice_image, scan_invoice_pdf
from finai.parser import parse_transaction
from finai.rag import (
    RAG_DOCS_DIR,
    compare_retrieval_modes,
    delete_document,
    ensure_indexed,
    get_document_chunks,
    list_documents,
    search_hybrid,
    stats as rag_stats,
)
from finai.rules import (
    blocked_credit_17_5,
    capital_gains,
    emi,
    gst,
    gst_reverse,
    hra_exemption,
    income_tax,
    presumptive_44ad,
    presumptive_44ada,
    rule_86b_check,
    rule_88a_setoff,
    tds_estimate,
)
from finai.storage import history, save, verify_chain
from finai.validators import validate_gst, validate_income_tax, validate_rule_88a

st.set_page_config(
    page_title="FinAI Enterprise — Tax & GST Compliance Suite",
    page_icon="F",
    layout="wide",
    initial_sidebar_state="expanded",
)

ensure_indexed()

# ==================== ENTERPRISE DESIGN SYSTEM (NON-AI) ====================

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=IBM+Plex+Mono:wght@400;500;600&display=swap');

:root {
    --bg: #F8FAFC;
    --surface: #FFFFFF;
    --border: #E2E8F0;
    --border-strong: #CBD5E1;
    --ink: #0F172A;
    --ink-muted: #475569;
    --ink-subtle: #64748B;
    --navy: #0B1221;
    --navy-elevated: #162033;
    --accent: #1D4ED8;
    --accent-soft: #EFF6FF;
    --emerald: #047857;
    --emerald-bg: #ECFDF5;
    --emerald-border: #A7F3D0;
    --crimson: #B91C1C;
    --crimson-bg: #FEF2F2;
    --crimson-border: #FECACA;
}

.stApp {
    background-color: var(--bg);
    color: var(--ink);
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
}

#MainMenu, footer, header { visibility: hidden; }
.block-container { max-width: 1220px; padding-top: 1.75rem; padding-bottom: 3rem; }

/* Sidebar */
[data-testid="stSidebar"] {
    background-color: var(--navy);
    border-right: 1px solid #1E293B;
}
[data-testid="stSidebar"] * { color: #E2E8F0; }
[data-testid="stSidebar"] .stRadio > div { gap: 2px; }
[data-testid="stSidebar"] .stRadio label {
    border-radius: 6px;
    padding: 0.42rem 0.65rem;
    margin: 1px 0;
    font-size: 0.88rem;
    font-weight: 500;
    transition: background 0.15s ease;
}
[data-testid="stSidebar"] .stRadio label:hover {
    background-color: var(--navy-elevated);
}

.brand-mark {
    font-weight: 700;
    font-size: 1.35rem;
    letter-spacing: -0.02em;
    color: #FFFFFF;
    margin: 0;
}
.brand-sub {
    font-size: 0.72rem;
    font-weight: 600;
    letter-spacing: 0.1em;
    text-transform: uppercase;
    color: #94A3B8;
    margin-bottom: 0.25rem;
}

/* Status badges inside sidebar */
.sb-pill {
    display: flex;
    align-items: center;
    gap: 8px;
    background: #131C2E;
    border: 1px solid #24324B;
    border-radius: 6px;
    padding: 0.45rem 0.65rem;
    font-size: 0.78rem;
    color: #CBD5E1;
    margin-bottom: 0.45rem;
}
.dot-green { width: 7px; height: 7px; border-radius: 50%; background: #10B981; display: inline-block; flex-shrink: 0; }
.dot-blue { width: 7px; height: 7px; border-radius: 50%; background: #3B82F6; display: inline-block; flex-shrink: 0; }

/* Header & Cards */
.page-eyebrow {
    font-size: 0.72rem;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.08em;
    color: var(--accent);
    margin-bottom: 0.2rem;
}
.page-title {
    font-size: 1.75rem;
    font-weight: 700;
    letter-spacing: -0.025em;
    color: var(--ink);
    margin: 0 0 0.25rem 0;
}
.page-subtitle {
    font-size: 0.94rem;
    color: var(--ink-muted);
    margin-bottom: 1.25rem;
}

.exec-banner {
    background: linear-gradient(135deg, #0B1221 0%, #172542 60%, #1E3A8A 100%);
    color: #FFFFFF;
    border-radius: 12px;
    padding: 2rem 2.2rem;
    border: 1px solid #1E293B;
    margin-bottom: 1.4rem;
}
.exec-banner h1 {
    font-size: 2rem;
    font-weight: 700;
    letter-spacing: -0.03em;
    margin: 0.25rem 0 0.55rem 0;
    color: #FFFFFF;
}
.exec-banner p {
    color: #CBD5E1;
    max-width: 680px;
    font-size: 0.95rem;
    line-height: 1.55;
    margin-bottom: 1.1rem;
}
.exec-tags {
    display: flex;
    flex-wrap: wrap;
    gap: 0.5rem;
}
.exec-tag {
    font-family: 'IBM Plex Mono', monospace;
    font-size: 0.74rem;
    padding: 0.25rem 0.6rem;
    border-radius: 4px;
    background: rgba(255, 255, 255, 0.09);
    border: 1px solid rgba(255, 255, 255, 0.16);
    color: #E2E8F0;
}

.panel-card {
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 10px;
    padding: 1.25rem 1.35rem;
    margin-bottom: 0.75rem;
    box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04);
}
.panel-card h3 {
    font-size: 1.05rem;
    font-weight: 600;
    color: var(--ink);
    margin: 0.2rem 0 0.35rem 0;
}
.panel-card p {
    font-size: 0.88rem;
    color: var(--ink-muted);
    line-height: 1.48;
    margin: 0;
}

.notice-ok {
    background: var(--emerald-bg);
    border-left: 3px solid var(--emerald);
    border-top: 1px solid var(--emerald-border);
    border-right: 1px solid var(--emerald-border);
    border-bottom: 1px solid var(--emerald-border);
    border-radius: 6px;
    padding: 0.75rem 1rem;
    margin: 0.45rem 0;
    color: #064E3B;
    font-size: 0.89rem;
}
.notice-risk {
    background: var(--crimson-bg);
    border-left: 3px solid var(--crimson);
    border-top: 1px solid var(--crimson-border);
    border-right: 1px solid var(--crimson-border);
    border-bottom: 1px solid var(--crimson-border);
    border-radius: 6px;
    padding: 0.75rem 1rem;
    margin: 0.45rem 0;
    color: #7F1D1D;
    font-size: 0.89rem;
}

/* Metrics */
[data-testid="stMetric"] {
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 8px;
    padding: 0.85rem 1rem;
    box-shadow: 0 1px 2px rgba(15, 23, 42, 0.03);
}
[data-testid="stMetricValue"] {
    font-family: 'IBM Plex Mono', monospace;
    font-size: 1.35rem !important;
    font-weight: 600;
    color: var(--ink);
}
[data-testid="stMetricLabel"] {
    font-size: 0.76rem !important;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.04em;
    color: var(--ink-subtle);
}

/* Buttons & Inputs */
.stButton > button {
    border-radius: 6px;
    border: 1px solid var(--border-strong);
    background-color: #FFFFFF;
    color: var(--ink);
    font-weight: 600;
    font-size: 0.85rem;
    padding: 0.46rem 0.9rem;
    transition: all 0.12s ease;
}
.stButton > button:hover {
    border-color: var(--accent);
    color: var(--accent);
    background-color: var(--accent-soft);
}
.stButton > button[kind="primary"] {
    background-color: #0F172A;
    border-color: #0F172A;
    color: #FFFFFF;
}
.stButton > button[kind="primary"]:hover {
    background-color: var(--accent);
    border-color: var(--accent);
    color: #FFFFFF;
}
.stDownloadButton > button {
    border-radius: 6px;
    font-weight: 600;
    font-size: 0.85rem;
}

.stTextInput input, .stNumberInput input, .stTextArea textarea, .stSelectbox div[data-baseweb="select"] {
    border-radius: 6px !important;
    border-color: var(--border-strong) !important;
    background-color: #FFFFFF !important;
}

/* Tabs */
.stTabs [data-baseweb="tab-list"] {
    gap: 6px;
    border-bottom: 1px solid var(--border);
}
.stTabs [data-baseweb="tab"] {
    font-size: 0.86rem;
    font-weight: 600;
    padding: 0.5rem 0.9rem;
}
</style>
""", unsafe_allow_html=True)

WORKSPACES = [
    "Overview",
    "Advisory Chat (RAG)",
    "CA Consultation",
    "GST & Rule 88A",
    "Income Tax & HRA",
    "Capital Gains",
    "MSME & TDS",
    "Loan Amortization",
    "GSTR-2B Reconciliation",
    "Knowledge Base & Vectors",
    "Audit Ledger",
]


def navigate(target: str) -> None:
    st.session_state.workspace = target


def rupees(amount: float) -> str:
    return f"₹{amount:,.2f}"


def page_header(eyebrow: str, title: str, subtitle: str) -> None:
    st.markdown(
        f'<div class="page-eyebrow">{html_lib.escape(eyebrow)}</div>'
        f'<div class="page-title">{html_lib.escape(title)}</div>'
        f'<div class="page-subtitle">{html_lib.escape(subtitle)}</div>',
        unsafe_allow_html=True,
    )


def render_filing_portals(scope: str = "all") -> None:
    """Clean official portal redirect links for user login & external filing."""
    with st.container(border=True):
        st.markdown('<div class="page-eyebrow">External Government Portals</div>', unsafe_allow_html=True)
        st.caption("FinAI prepares verified drafts locally. Click below to open the official portal, log in, and file directly:")
        if scope == "it":
            c1, c2 = st.columns(2)
            c1.link_button("Open Income Tax e-Filing Portal", "https://www.incometax.gov.in/iec/foportal/", width="stretch")
            c2.link_button("Open AIS / Form 26AS Guidance", "https://www.incometax.gov.in/iec/foportal/help/all-topics/e-filing-services/income-tax-returns", width="stretch")
        elif scope == "gst":
            c1, c2 = st.columns(2)
            c1.link_button("Login to GST Portal (gst.gov.in)", "https://services.gst.gov.in/services/login", width="stretch")
            c2.link_button("Open CBIC Official Notifications", "https://cbic-gst.gov.in/hindi/central-tax-notifications.html", width="stretch")
        else:
            c1, c2, c3 = st.columns(3)
            c1.link_button("Income Tax e-Filing Portal", "https://www.incometax.gov.in/iec/foportal/", width="stretch")
            c2.link_button("GST Portal Login (gst.gov.in)", "https://services.gst.gov.in/services/login", width="stretch")
            c3.link_button("CBIC GST Act & Circulars", "https://cbic-gst.gov.in/hindi/central-tax-notifications.html", width="stretch")


def _build_tally_xml(df: pd.DataFrame) -> str:
    rows_xml = []
    for _, row in df.iterrows():
        inv = escape(str(row.get("invoice_no", "")))
        status = escape(str(row.get("status", "")))
        amt = float(row.get("tax_amount_purchase", 0.0) or 0.0)
        blocked = bool(row.get("itc_blocked", False))
        rows_xml.append(
            f"    <VOUCHER>\n"
            f"      <INVOICENO>{inv}</INVOICENO>\n"
            f"      <GSTR2BSTATUS>{status}</GSTR2BSTATUS>\n"
            f"      <TAXAMOUNT>{amt:.2f}</TAXAMOUNT>\n"
            f"      <ITCBLOCKED>{str(blocked).lower()}</ITCBLOCKED>\n"
            f"    </VOUCHER>"
        )
    return "<ENVELOPE>\n  <BODY>\n    <FINAIRECONCILIATION>\n" + "\n".join(rows_xml) + "\n    </FINAIRECONCILIATION>\n  </BODY>\n</ENVELOPE>"


# ==================== SIDEBAR ====================

def sidebar() -> str:
    with st.sidebar:
        st.markdown('<div class="brand-sub">Compliance Intelligence</div><div class="brand-mark">FinAI Enterprise</div>', unsafe_allow_html=True)
        st.caption(f"Dataset v{DATASET_VERSION} · On-Device")
        st.divider()

        online, msg = model_status()
        rstats = rag_stats()
        dot_cls = "dot-green" if online else "dot-blue"
        llm_txt = msg if online else "Deterministic + Vector RAG"
        st.markdown(f'<div class="sb-pill"><span class="{dot_cls}"></span><span>{html_lib.escape(llm_txt)}</span></div>', unsafe_allow_html=True)
        st.markdown(
            f'<div class="sb-pill"><span class="dot-blue"></span><span>{rstats["total_chunks"]} Chunks · {rstats["vector_count"]} Vectors</span></div>',
            unsafe_allow_html=True,
        )
        st.divider()
        return st.radio("Navigation", WORKSPACES, key="workspace", label_visibility="collapsed")


# ==================== CONSULTATION LOGIC ====================

def run_consultation(
    profile: str, gross: float, gst_turnover: float, is_interstate: bool,
    deductions: float, hra: float, home_loan: float, stcg: float,
    ltcg_eq: float, ltcg_prop: float, has_car: bool, has_food_expenses: bool,
    digital_pct: float,
) -> dict:
    report = {"sections": [], "risks": [], "savings": [], "numbers": {}}

    new = income_tax(gross, "new")
    old = income_tax(gross, "old", deductions, hra, home_loan)
    winner = "New Regime" if new["total_tax"] <= old["total_tax"] else "Old Regime"
    tax_saved = abs(new["total_tax"] - old["total_tax"])
    report["numbers"]["income_tax"] = {"new": new, "old": old, "winner": winner, "saved": tax_saved}
    report["sections"].append({
        "title": "Direct Tax — Regime Comparison (AY 2025-26 / 2026-27)",
        "content": (
            f"On gross income of {rupees(gross)}, **{winner}** reduces liability by **{rupees(tax_saved)}**.\n\n"
            f"| Component | New Regime (Sec 115BAC) | Old Regime |\n|:--|:--|:--|\n"
            f"| Deductions Allowed | {rupees(new['deductions_allowed'])} | {rupees(old['deductions_allowed'])} |\n"
            f"| Taxable Income | {rupees(new['taxable_income'])} | {rupees(old['taxable_income'])} |\n"
            f"| Slab Tax | {rupees(new['slab_tax'])} | {rupees(old['slab_tax'])} |\n"
            f"| Sec 87A Rebate | {rupees(new['rebate'])} | {rupees(old['rebate'])} |\n"
            f"| Marginal Relief | {rupees(new['marginal_relief'])} | {rupees(old['marginal_relief'])} |\n"
            f"| Surcharge | {rupees(new['surcharge'])} | {rupees(old['surcharge'])} |\n"
            f"| Cess (4%) | {rupees(new['cess'])} | {rupees(old['cess'])} |\n"
            f"| **Net Tax Payable** | **{rupees(new['total_tax'])}** | **{rupees(old['total_tax'])}** |"
        ),
    })

    if tax_saved > 0:
        report["savings"].append(f"Select {winner} for an estimated annual tax saving of {rupees(tax_saved)}.")
    if new["marginal_relief"] > 0:
        report["savings"].append(f"Section 87A / Surcharge Marginal Relief of {rupees(new['marginal_relief'])} applied automatically.")
    if new["taxable_income"] <= 1200000 and new["total_tax"] == 0:
        report["savings"].append(f"Taxable income {rupees(new['taxable_income'])} qualifies for 100% Section 87A rebate under New Regime (Rs 0 tax).")

    if stcg > 0 or ltcg_eq > 0 or ltcg_prop > 0:
        cg = capital_gains(stcg, ltcg_eq, ltcg_prop)
        report["numbers"]["capital_gains"] = cg
        report["sections"].append({
            "title": "Capital Gains Liability (Sec 111A / 112A / 112)",
            "content": (
                f"| Component | Amount |\n|:--|:--|\n"
                f"| STCG Equity @ 20% (Sec 111A) | {rupees(cg['stcg_tax'])} |\n"
                f"| LTCG Equity Exemption (Sec 112A) | -{rupees(cg['ltcg_equity_exemption'])} |\n"
                f"| LTCG Equity @ 12.5% | {rupees(cg['ltcg_equity_tax'])} |\n"
                f"| LTCG Property @ 12.5% (Sec 112) | {rupees(cg['ltcg_property_tax'])} |\n"
                f"| Cess (4%) | {rupees(cg['cess'])} |\n"
                f"| **Total CG Tax** | **{rupees(cg['total_capital_gains_tax'])}** |"
            ),
        })

    if gst_turnover > 0:
        if profile == "Freelancer / Professional":
            ada = presumptive_44ada(gst_turnover)
            report["numbers"]["presumptive"] = ada
            report["sections"].append({
                "title": "Presumptive Taxation — Section 44ADA",
                "content": f"Gross receipts {rupees(gst_turnover)} yield 50% deemed taxable profit of **{rupees(ada['taxable_profit'])}** (up to ₹75L ceiling).",
            })
        elif profile == "Business Owner":
            digital = gst_turnover * (digital_pct / 100)
            cash = gst_turnover - digital
            ad = presumptive_44ad(digital, cash)
            report["numbers"]["presumptive"] = ad
            report["sections"].append({
                "title": "Presumptive Taxation — Section 44AD",
                "content": f"Digital (6%): {rupees(ad['digital_profit'])} + Cash (8%): {rupees(ad['cash_profit'])} = **{rupees(ad['total_profit'])}**",
            })

        if gst_turnover > 2000000:
            report["risks"].append(f"GST Registration Check: Turnover {rupees(gst_turnover)} exceeds ₹20L services threshold (Sec 22 CGST Act).")
        if gst_turnover > 10000000:
            report["risks"].append("Tax Audit (Sec 44AB): Turnover exceeds ₹1Cr — verify audit applicability vs 44AD/44ADA conditions.")
        if gst_turnover > 50000000:
            report["risks"].append("E-Invoicing Mandatory: Aggregate turnover exceeds ₹5Cr — IRN generation required for B2B supplies.")

    if has_car:
        bc = blocked_credit_17_5("motor vehicle")
        report["risks"].append(f"Blocked ITC (Motor Vehicle): {bc['reason']} (Section {bc['section']}).")
    if has_food_expenses:
        bc = blocked_credit_17_5("food catering")
        report["risks"].append(f"Blocked ITC (Food & Catering): {bc['reason']} (Section {bc['section']}).")

    total_tax = min(new["total_tax"], old["total_tax"]) + report["numbers"].get("capital_gains", {}).get("total_capital_gains_tax", 0)
    if total_tax > 10000:
        report["risks"].append(f"Advance Tax Requirement: Combined liability {rupees(total_tax)} exceeds ₹10,000 (Sections 208, 234B, 234C).")

    rag_query = f"{profile} income tax 115bac 87a " + ("44ada " if profile == "Freelancer / Professional" else "") + ("blocked itc 17(5) " if (has_car or has_food_expenses) else "") + ("capital gains 112a" if (stcg or ltcg_eq) else "")
    report["rag_hits"] = search_hybrid(rag_query, top_k=3)
    return report


# ==================== WORKSPACES ====================

def overview_workspace() -> None:
    rstats = rag_stats()
    chain = verify_chain()
    online, model_msg = model_status()

    st.markdown(
        f"""
        <div class="exec-banner">
          <div class="brand-sub" style="color:#93C5FD;">ON-DEVICE FINANCIAL COMPLIANCE PLATFORM</div>
          <h1>FinAI Enterprise</h1>
          <p>Deterministic Indian Direct Tax &amp; GST computation paired with Hybrid Vector + Weighted Lexical RAG over Budget 2026, Income Tax Act 2025, and CBIC statutes. Zero cloud telemetry.</p>
          <div class="exec-tags">
            <span class="exec-tag">RAG INDEX: {rstats['total_chunks']} CHUNKS</span>
            <span class="exec-tag">VECTORS: {rstats['vector_count']} ({rstats['vector_model']})</span>
            <span class="exec-tag">CATALOG: v{DATASET_VERSION}</span>
            <span class="exec-tag">LEDGER: {"VERIFIED" if chain['valid'] else "ALERT"} ({chain['total_records']} BLOCKS)</span>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Statutory Corpus", f"{rstats['curated_statutes']} + {rstats['public_files']}", "Curated + Public Docs")
    k2.metric("Dense Vector Index", f"{rstats['vector_count']} Vectors", rstats["vector_model"])
    k3.metric("Audit Ledger", f"{chain['total_records']} Blocks", "SHA-256 Valid" if chain["valid"] else "Tamper Alert")
    k4.metric("Local Inference", "Ollama Ready" if online else "Deterministic Only", model_msg.split("(")[-1].rstrip(")") if online else "Offline Engine")

    st.markdown("<div style='height:0.6rem'></div>", unsafe_allow_html=True)
    col_a, col_b = st.columns(2, gap="medium")
    with col_a:
        st.markdown(
            '<div class="panel-card"><div class="page-eyebrow">Primary Workflow</div><h3>Advisory Chat (Hybrid RAG + Deterministic Rules)</h3>'
            '<p>Query statutory sections, calculate New vs Old tax slabs with marginal relief, or verify GST invoices &amp; Rule 88A utilization in plain English with full citation proof.</p></div>',
            unsafe_allow_html=True,
        )
        st.button("Launch Advisory Chat", key="nav_chat", type="primary", on_click=navigate, args=("Advisory Chat (RAG)",), width="stretch")
    with col_b:
        st.markdown(
            '<div class="panel-card"><div class="page-eyebrow">Structured Assessment</div><h3>Multi-Statute CA Consultation</h3>'
            '<p>Run an integrated compliance review across Income Tax, Capital Gains, Presumptive Tax, and Section 17(5) blocked credits with exportable memorandum.</p></div>',
            unsafe_allow_html=True,
        )
        st.button("Open CA Consultation", key="nav_consult", type="primary", on_click=navigate, args=("CA Consultation",), width="stretch")

    st.markdown("<div style='height:0.4rem'></div>", unsafe_allow_html=True)
    quick_nav = [
        ("GST & Rule 88A", "Date-aware GST 2.0 invoice engine and ITC set-off optimizer."),
        ("Income Tax & HRA", "Section 115BAC, 87A marginal relief, surcharges, and HRA."),
        ("GSTR-2B Reconciliation", "Purchase vs 2B matching, 17(5) flags, and Tally XML export."),
        ("Knowledge Base & Vectors", "Document registry, chunk inspector, and RAG weight tuning."),
    ]
    qcols = st.columns(4, gap="medium")
    for col, (target, desc) in zip(qcols, quick_nav):
        with col:
            st.markdown(f'<div class="panel-card" style="min-height:115px;"><h3>{target}</h3><p>{desc}</p></div>', unsafe_allow_html=True)
            st.button(f"Open {target}", key=f"ov_{target}", on_click=navigate, args=(target,), width="stretch")

    st.markdown("<div style='height:0.6rem'></div>", unsafe_allow_html=True)
    render_filing_portals("all")


def chatbot_workspace() -> None:
    page_header(
        "Hybrid Vector + Lexical RAG",
        "Advisory Chat",
        "Natural language tax & GST assistant. Statutory clauses are retrieved via Hybrid RAG and every figure is computed by deterministic Python rule engines.",
    )

    online, msg = model_status()
    c1, c2 = st.columns([3, 1])
    with c1:
        st.caption(f"Inference Engine: **{'Active — ' + msg if online else 'Deterministic + Vector RAG Mode'}**")
    with c2:
        use_llm = st.toggle("Ollama Synthesis", value=online, disabled=not online)

    presets = [
        ("Tax on 12.2L + Relief", "Calculate my income tax on 12.2 lakh salary with marginal relief"),
        ("Laptop GST (Interstate)", "I sold laptops for Rs 80,000 interstate"),
        ("Client Dinner ITC", "Can I claim GST ITC on a client restaurant dinner bill?"),
        ("Cement GST 2.0", "What is the GST 2.0 rate on cement and ACs after Sept 2025?"),
        ("Rule 88A Set-Off", "Setoff IGST output 100000 CGST 80000 SGST 80000 with IGST ITC 150000 CGST 40000 SGST 20000"),
    ]
    pcols = st.columns(len(presets))
    queued_prompt = None
    for col, (label, prompt_text) in zip(pcols, presets):
        with col:
            if st.button(label, key=f"pre_{label}", width="stretch"):
                queued_prompt = prompt_text

    if "finai_chat" not in st.session_state:
        st.session_state.finai_chat = []

    if st.session_state.finai_chat:
        _, clr_col = st.columns([5, 1])
        with clr_col:
            if st.button("Clear History", key="clear_chat", width="stretch"):
                st.session_state.finai_chat = []
                st.rerun()

    for idx, turn in enumerate(st.session_state.finai_chat):
        with st.chat_message("user"):
            st.write(turn["query"])
        with st.chat_message("assistant"):
            res = turn["response"]
            st.markdown(res["answer"])
            comp = res["computation"]
            if comp.get("intent") == "gst_needs_classification" and comp.get("quick_picks"):
                qcols = st.columns(4)
                for qi, pick in enumerate(comp["quick_picks"]):
                    with qcols[qi % 4]:
                        if st.button(pick["label"], key=f"chat_qp_{idx}_{qi}", width="stretch"):
                            resolved_q = f"{turn['query']} ({pick['label']})"
                            new_res = answer_query(resolved_q, use_ollama=use_llm, auto_save=True)
                            st.session_state.finai_chat.append({"query": resolved_q, "response": new_res})
                            st.rerun()

            with st.expander("Statutory Trace, Retrieval Scores & Audit Hash"):
                if res["llm_used"]:
                    st.markdown("**Deterministic Proof Record:**")
                    st.markdown(res["deterministic_summary"])
                if res["rag_hits"]:
                    lat = res["rag_hits"][0].get("latency_ms", 0)
                    st.caption(f"Hybrid Retrieval Latency: {lat} ms | Vector Engine: {rag_stats()['vector_model']}")
                    rows = [
                        {
                            "Doc ID": h["doc_id"],
                            "Provision": h["title"],
                            "Lexical": h.get("lexical_score", 0.0),
                            "Vector": h.get("vector_score", 0.0),
                            "Score": h["score"],
                        }
                        for h in res["rag_hits"]
                    ]
                    st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)
                if res["audit_record"]:
                    rec = res["audit_record"]
                    st.code(f"Audit Record #{rec['id']}\nSHA-256: {rec['hash']}\nPrevious: {rec['previous_hash']}", language="text")

    user_input = st.chat_input("Ask about Income Tax slabs, marginal relief, GST 2.0 rates, Rule 88A, or CBIC circulars...")
    active_query = queued_prompt or user_input
    if active_query:
        with st.spinner("Retrieving statutes and executing deterministic rules..."):
            res = answer_query(active_query, use_ollama=use_llm, auto_save=True)
        st.session_state.finai_chat.append({"query": active_query, "response": res})
        st.rerun()


def copilot_workspace() -> None:
    page_header("Multi-Statute Assessment", "CA Consultation", "Generate an integrated direct & indirect tax memorandum verified by deterministic statutory logic.")

    with st.container(border=True):
        profile = st.selectbox("Taxpayer Classification", ["Salaried", "Freelancer / Professional", "Business Owner"], key="profile")
        col1, col2 = st.columns(2)
        gross = col1.number_input("Annual gross income / salary (INR)", min_value=0.0, value=1250000.0, step=50000.0, key="c_gross")
        gst_turnover = col2.number_input("Business / professional gross receipts (INR)", min_value=0.0, value=0.0, step=100000.0, key="c_turnover")
        digital_pct = st.slider("Percentage of turnover received digitally (%)", 0, 100, 80, key="c_digital") if profile != "Salaried" else 80.0

        dc1, dc2, dc3 = st.columns(3)
        deductions = dc1.number_input("Ch VI-A Deductions (80C + 80D + NPS)", min_value=0.0, value=0.0, step=10000.0, key="c_ded")
        hra_val = dc2.number_input("HRA Exemption u/s 10(13A)", min_value=0.0, value=0.0, step=10000.0, key="c_hra")
        home_loan = dc3.number_input("Home Loan Interest u/s 24(b)", min_value=0.0, value=0.0, step=10000.0, key="c_home")

        cg1, cg2, cg3 = st.columns(3)
        stcg_val = cg1.number_input("STCG — Equity (Sec 111A)", min_value=0.0, value=0.0, step=10000.0, key="c_stcg")
        ltcg_eq_val = cg2.number_input("LTCG — Equity (Sec 112A)", min_value=0.0, value=0.0, step=10000.0, key="c_ltcg_eq")
        ltcg_prop_val = cg3.number_input("LTCG — Property / Gold (Sec 112)", min_value=0.0, value=0.0, step=50000.0, key="c_ltcg_prop")

        exp1, exp2, exp3 = st.columns(3)
        has_car = exp1.checkbox("Motor vehicle purchase/lease", key="c_car")
        has_food = exp2.checkbox("Food / catering expenses", key="c_food")
        interstate = exp3.checkbox("Primarily interstate supply (IGST)", key="c_inter")

    if st.button("Generate CA Advisory Memorandum", type="primary"):
        report = run_consultation(profile, gross, gst_turnover, interstate, deductions, hra_val, home_loan, stcg_val, ltcg_eq_val, ltcg_prop_val, has_car, has_food, digital_pct)
        st.markdown("---")
        st.subheader("CA Advisory Memorandum")
        st.caption(f"Taxpayer Profile: {profile} | Gross Income: {rupees(gross)} | Catalog Dataset: v{DATASET_VERSION}")

        for tip in report["savings"]:
            st.markdown(f'<div class="notice-ok"><strong>Optimization:</strong> {html_lib.escape(tip)}</div>', unsafe_allow_html=True)
        for risk in report["risks"]:
            st.markdown(f'<div class="notice-risk"><strong>Compliance Risk:</strong> {html_lib.escape(risk)}</div>', unsafe_allow_html=True)

        for section in report["sections"]:
            st.markdown(f"#### {section['title']}")
            st.markdown(section["content"])

        if report.get("rag_hits"):
            with st.expander("Supporting Statutory Authorities (RAG)"):
                for h in report["rag_hits"]:
                    st.markdown(f"- **{h['title']}** ({h['act_title']}): {h['snippet']}")

        inputs = {"profile": profile, "gross_income": gross, "gst_turnover": gst_turnover, "deductions": deductions, "hra": hra_val, "home_loan": home_loan}
        record = save("ca_consultation", inputs, report["numbers"])
        st.success(f"Committed to SHA-256 Audit Ledger (Record #{record['id']} · Hash {record['hash'][:16]}...)")

        memo_md = f"# FinAI CA Advisory Memorandum\nProfile: {profile} | Gross: {rupees(gross)}\nAudit Hash: {record['hash']}\n\n" + "\n\n".join(f"## {s['title']}\n{s['content']}" for s in report["sections"])
        memo_html = (
            "<!DOCTYPE html><html><head><meta charset='utf-8'><title>FinAI CA Advisory Memorandum</title>"
            "<style>body{font-family:Inter,Segoe UI,Arial,sans-serif;max-width:860px;margin:40px auto;color:#0F172A;line-height:1.55;}"
            "h1{border-bottom:2px solid #0F172A;padding-bottom:8px;}h2{color:#1E3A8A;margin-top:24px;}"
            ".meta{background:#F8FAFC;border:1px solid #CBD5E1;padding:12px 16px;border-radius:6px;font-size:13px;}"
            ".flag-ok{background:#ECFDF5;border-left:4px solid #047857;padding:8px 12px;margin:6px 0;}"
            ".flag-risk{background:#FEF2F2;border-left:4px solid #B91C1C;padding:8px 12px;margin:6px 0;}"
            "pre{background:#F1F5F9;padding:12px;border-radius:6px;font-size:12px;overflow-x:auto;}</style></head><body>"
            f"<h1>FinAI Enterprise — CA Advisory Memorandum</h1>"
            f"<div class='meta'><strong>Profile:</strong> {html_lib.escape(profile)} | <strong>Gross Income:</strong> {rupees(gross)} | "
            f"<strong>Dataset:</strong> v{DATASET_VERSION}<br><strong>SHA-256 Record #{record['id']}:</strong> <code>{record['hash']}</code></div>"
            + "".join(f"<div class='flag-ok'><strong>Optimization:</strong> {html_lib.escape(t)}</div>" for t in report["savings"])
            + "".join(f"<div class='flag-risk'><strong>Compliance Risk:</strong> {html_lib.escape(r)}</div>" for r in report["risks"])
            + "".join(f"<h2>{html_lib.escape(s['title'])}</h2><pre>{html_lib.escape(s['content'])}</pre>" for s in report["sections"])
            + "<p style='font-size:12px;color:#64748B;margin-top:32px;'>Draft advisory generated deterministically on-device by FinAI Enterprise. Not a statutory portal filing.</p></body></html>"
        )
        dl1, dl2 = st.columns(2)
        dl1.download_button("Export Memorandum (Markdown)", memo_md, "finai_ca_advisory.md", "text/markdown", width="stretch")
        dl2.download_button("Export Print-Ready Report (HTML/PDF)", memo_html, "finai_ca_advisory.html", "text/html", width="stretch")
        render_filing_portals("all")


def gst_workspace() -> None:
    page_header("Indirect Tax Engine", "GST Desk, OCR Scanner & Rule 88A", "Date-aware GST 2.0 rate resolution, scanned invoice OCR extraction, forward/reverse splits, and Rule 88A ITC optimization.")
    tab1, tab2, tab3 = st.tabs(["Invoice & Rate Engine", "Rule 88A ITC Set-Off Optimizer", "Scanned Bill OCR"])

    with tab1:
        text = st.text_area("Natural Language Transaction Input", placeholder="Example: Sold Portland cement for Rs 1,20,000 interstate", height=80)
        if text:
            st.session_state.gst_draft = parse_transaction(text)
        draft = st.session_state.get("gst_draft") or {"raw": "", "amount": None, "transaction_type": "sale", "interstate": False, "candidates": [], "needs_classification": False, "quick_picks": []}

        if draft.get("needs_classification") and draft.get("quick_picks"):
            st.warning(f"Amount {rupees(draft['amount'])} detected without HSN/SAC classification. Select category:")
            cols = st.columns(4)
            for i, pick in enumerate(draft["quick_picks"]):
                with cols[i % 4]:
                    if st.button(pick["label"], key=f"qp_{i}", width="stretch"):
                        item = by_code(pick["code"])
                        if item:
                            draft["candidates"] = [item]
                            draft["needs_classification"] = False
                            st.session_state.gst_draft = draft
                            st.rerun()

        left, right = st.columns(2, gap="large")
        with left:
            mode = st.radio("Computation Mode", ["Forward (Base to Total)", "Reverse (Tax-Inclusive Total to Base)"], horizontal=True)
            amount = st.number_input("Amount (INR)", min_value=0.0, value=float(draft["amount"] or 50000.0), step=1000.0)
            tx_date = st.date_input("Invoice Date (resolves Pre vs Post Sept 22, 2025 GST 2.0 rates)", value=date.today())
            kind = st.selectbox("Supply Direction", ["sale", "purchase"], index=0 if draft["transaction_type"] == "sale" else 1)
            interstate = st.toggle("Interstate Supply (IGST)", value=draft["interstate"])

        with right:
            candidates = draft["candidates"] or CATALOG
            unique_codes = []
            seen = set()
            for c in candidates:
                if c["code"] not in seen:
                    seen.add(c["code"])
                    unique_codes.append(c["code"])
            iso_dt = tx_date.isoformat()
            options = {}
            for code in unique_codes:
                resolved = resolve_rate(code, iso_dt, interstate)
                options[f"{code} — {resolved.name} ({resolved.rate}%)"] = code
            selected_label = st.selectbox("HSN / SAC Code", list(options))
            rate_res = resolve_rate(options[selected_label], iso_dt, interstate)
            st.caption(f"Notification: {rate_res.source_notification} | Window: {rate_res.effective_from} to {rate_res.effective_to or 'Present'}")
            if not rate_res.is_valid_for_date:
                st.warning("Selected date precedes statutory GST effective window.")
            if rate_res.itc_eligible:
                st.markdown('<div class="notice-ok"><strong>ITC Status:</strong> Eligible subject to Section 16 &amp; GSTR-2B reflection.</div>', unsafe_allow_html=True)
            else:
                st.markdown(f'<div class="notice-risk"><strong>ITC Blocked / Restricted:</strong> {html_lib.escape(rate_res.blocked_reason or "Exempt / Restricted supply")}</div>', unsafe_allow_html=True)

        if amount > 0:
            result = gst_reverse(amount, rate_res.rate, interstate) if mode.startswith("Reverse") else gst(amount, rate_res.rate, interstate)
            c1, c2, c3, c4 = st.columns(4)
            c1.metric("Taxable Value", rupees(result["taxable_value"]))
            c2.metric("Total GST", rupees(result["gst_amount"]))
            c3.metric("Tax Head", "IGST" if interstate else "CGST + SGST")
            c4.metric("Invoice Total", rupees(result["invoice_total"]))

            val = validate_gst(result["taxable_value"], result["gst_amount"], result["cgst"], result["sgst"], result["igst"], result["invoice_total"], interstate)
            with st.expander("Statutory Basis, Arithmetic Checks & RAG Citations"):
                for chk in val["checks"]:
                    st.write(chk)
                for h in search_hybrid(f"GST {rate_res.code} {rate_res.name}", top_k=2):
                    st.markdown(f"- **{h['title']}**: {h['snippet']}")

            if st.button("Confirm & Commit to Audit Ledger", type="primary"):
                rec = save("gst_transaction", {"description": draft["raw"], "amount": amount, "date": iso_dt, "mode": mode, "code": rate_res.code, "interstate": interstate}, result)
                st.success(f"Saved as Audit Record #{rec['id']}")

    with tab2:
        st.caption("Mandatory utilization sequence per Rule 88A, Section 49A & Circular 98/17/2019-GST (IGST ITC exhausted first).")
        oc1, oc2, oc3 = st.columns(3)
        o_i = oc1.number_input("Output IGST Liability", min_value=0.0, value=100000.0, step=5000.0)
        o_c = oc2.number_input("Output CGST Liability", min_value=0.0, value=80000.0, step=5000.0)
        o_s = oc3.number_input("Output SGST Liability", min_value=0.0, value=80000.0, step=5000.0)

        ic1, ic2, ic3 = st.columns(3)
        c_i = ic1.number_input("Available IGST Credit", min_value=0.0, value=150000.0, step=5000.0)
        c_c = ic2.number_input("Available CGST Credit", min_value=0.0, value=40000.0, step=5000.0)
        c_s = ic3.number_input("Available SGST Credit", min_value=0.0, value=20000.0, step=5000.0)

        r88 = rule_88a_setoff(o_i, o_c, o_s, c_i, c_c, c_s)
        v88 = validate_rule_88a(r88)
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Output Liability", rupees(r88["total_output_tax"]))
        m2.metric("ITC Utilized", rupees(r88["total_itc_utilized"]))
        m3.metric("Net Cash Payable", rupees(r88["cash_payable"]["total"]))
        m4.metric("Closing ITC Carry-Fwd", rupees(r88["closing_itc"]["total"]))

        st.dataframe(pd.DataFrame([
            {"Head": "IGST", "Cash Payable": r88["cash_payable"]["igst"], "Closing ITC": r88["closing_itc"]["igst"]},
            {"Head": "CGST", "Cash Payable": r88["cash_payable"]["cgst"], "Closing ITC": r88["closing_itc"]["cgst"]},
            {"Head": "SGST", "Cash Payable": r88["cash_payable"]["sgst"], "Closing ITC": r88["closing_itc"]["sgst"]},
        ]).set_index("Head").style.format(rupees), width="stretch")
        for chk in v88["checks"]:
            st.write(chk)
        if st.button("Save Rule 88A Schedule", type="primary", key="save_88a"):
            rec = save("rule_88a_setoff", {"output": [o_i, o_c, o_s], "itc": [c_i, c_c, c_s]}, r88)
            st.success(f"Saved as Audit Record #{rec['id']}")

    with tab3:
        st.caption(
            "On-device RapidOCR (ONNX Runtime) extracts GSTIN, Invoice No, Date, Amount & HSN matches offline. "
            "Review all extracted values before saving."
        )
        inv_file = st.file_uploader("Upload Scanned Bill / Invoice (PNG, JPG, PDF)", type=["png", "jpg", "jpeg", "webp", "pdf"], key="ocr_upload")
        if inv_file is not None:
            with st.spinner("Running local ONNX OCR extraction..."):
                raw_bytes = inv_file.getvalue()
                if inv_file.name.lower().endswith(".pdf"):
                    ocr_res = scan_invoice_pdf(raw_bytes)
                else:
                    st.image(raw_bytes, caption=inv_file.name, width=360)
                    ocr_res = scan_invoice_image(raw_bytes)

            o1, o2, o3, o4 = st.columns(4)
            o1.metric("OCR Confidence", f"{ocr_res['avg_confidence']}%", f"{ocr_res['latency_ms']} ms")
            o2.metric("Detected Amount", rupees(ocr_res["amount"]) if ocr_res["amount"] else "Not Found")
            o3.metric("Invoice Number", ocr_res["invoice_no"] or "N/A")
            o4.metric("Invoice Date", ocr_res["invoice_date"] or "N/A")

            if ocr_res["gstins"]:
                st.markdown(f'<div class="notice-ok"><strong>Detected GSTIN(s):</strong> {", ".join(ocr_res["gstins"])}</div>', unsafe_allow_html=True)
            if ocr_res["parsed"]["candidates"]:
                cand_txt = ", ".join(f"{c['code']} ({c['name']})" for c in ocr_res["parsed"]["candidates"][:3])
                st.info(f"Matched HSN/SAC Candidates: {cand_txt}")

            with st.expander("Raw Extracted Invoice Text"):
                st.text(ocr_res["raw_text"] or "(No readable text detected)")

            if st.button("Load Extracted Bill into GST Invoice Engine", type="primary", key="ocr_apply"):
                st.session_state.gst_draft = ocr_res["parsed"]
                if ocr_res["amount"]:
                    st.session_state.gst_draft["amount"] = ocr_res["amount"]
                st.success("Loaded extracted fields into Tab 1 (`Invoice & Rate Engine`). Switch to Tab 1 to review & save.")

    st.markdown("<div style='height:0.5rem'></div>", unsafe_allow_html=True)
    render_filing_portals("gst")


def tax_workspace() -> None:
    page_header("Direct Tax Planning", "Income Tax & HRA Engine", "Old vs New Regime (Sec 115BAC), Section 87A rebate & marginal relief, high-income surcharges (>₹50L), and HRA exemption.")
    left, right = st.columns(2)
    gross = left.number_input("Annual Gross Income (INR)", min_value=0.0, value=1250000.0, step=25000.0)
    deductions = left.number_input("Old-Regime Deductions (80C/80D/NPS)", min_value=0.0, value=0.0, step=10000.0)
    hra = right.number_input("Eligible HRA Exemption", min_value=0.0, value=0.0, step=10000.0)
    home = right.number_input("Home-Loan Interest u/s 24(b)", min_value=0.0, value=0.0, step=10000.0)

    with st.expander("HRA Exemption Calculator (Sec 10(13A) / Rule 2A)"):
        hc1, hc2 = st.columns(2)
        basic = hc1.number_input("Annual Basic Salary", min_value=0.0, value=600000.0, step=25000.0, key="hb")
        hra_rec = hc1.number_input("Actual HRA Received", min_value=0.0, value=240000.0, step=10000.0, key="hr")
        rent = hc2.number_input("Annual Rent Paid", min_value=0.0, value=240000.0, step=10000.0, key="rp")
        metro = hc2.checkbox("Metro City (50% of basic)", value=True, key="mt")
        h = hra_exemption(basic, hra_rec, rent, metro)
        st.markdown(f'<div class="notice-ok"><strong>Exempt HRA:</strong> {rupees(h["exempt_hra"])} | <strong>Taxable HRA:</strong> {rupees(h["taxable_hra"])}</div>', unsafe_allow_html=True)

    new = income_tax(gross, "new")
    old = income_tax(gross, "old", deductions, hra, home)
    winner = "New Regime" if new["total_tax"] <= old["total_tax"] else "Old Regime"
    savings = abs(new["total_tax"] - old["total_tax"])

    k1, k2, k3 = st.columns(3)
    k1.metric("New Regime Net Tax", rupees(new["total_tax"]))
    k2.metric("Old Regime Net Tax", rupees(old["total_tax"]))
    k3.metric("Recommended Regime", winner, f"Saves {rupees(savings)}")

    tbl = pd.DataFrame([new, old]).set_index("regime")[["deductions_allowed", "taxable_income", "slab_tax", "rebate", "marginal_relief", "surcharge", "cess", "total_tax"]]
    st.dataframe(tbl.style.format(rupees), width="stretch")

    chart_df = pd.DataFrame({"Regime": ["New Regime", "Old Regime"], "Total Tax": [new["total_tax"], old["total_tax"]]}).set_index("Regime")
    st.bar_chart(chart_df, height=210)

    v_new = validate_income_tax(new)
    with st.expander("Arithmetic Guardrails & Retrieved Statutes"):
        for chk in v_new["checks"]:
            st.write(chk)
        for hit in search_hybrid("115BAC 87A marginal relief surcharge", top_k=2):
            st.markdown(f"- **{hit['title']}**: {hit['snippet']}")

    if st.button("Save Tax Calculation", type="primary"):
        record = save("personal_tax", {"gross_income": gross, "deductions": deductions, "hra": hra, "home_loan": home}, {"new": new, "old": old, "winner": winner, "savings": savings})
        st.success(f"Saved as Audit Record #{record['id']}")

    st.markdown("<div style='height:0.5rem'></div>", unsafe_allow_html=True)
    render_filing_portals("it")


def capital_gains_workspace() -> None:
    page_header("Investment Taxation", "Capital Gains Calculator", "Post-Finance Act 2024/2025 rates: STCG 20% u/s 111A, LTCG Equity 12.5% above ₹1.25L u/s 112A, Property 12.5% u/s 112.")
    c1, c2, c3 = st.columns(3)
    stcg_eq = c1.number_input("STCG Equity (Sec 111A) [20%]", min_value=0.0, value=50000.0, step=10000.0)
    ltcg_eq = c2.number_input("LTCG Equity (Sec 112A) [12.5%]", min_value=0.0, value=250000.0, step=10000.0)
    ltcg_prop = c3.number_input("LTCG Property / Gold (Sec 112) [12.5%]", min_value=0.0, value=0.0, step=50000.0)

    res = capital_gains(stcg_eq, ltcg_eq, ltcg_prop)
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("STCG Tax", rupees(res["stcg_tax"]))
    m2.metric("LTCG Equity Tax", rupees(res["ltcg_equity_tax"]))
    m3.metric("Sec 112A Exemption", rupees(res["ltcg_equity_exemption"]))
    m4.metric("Total Tax (incl. 4% Cess)", rupees(res["total_capital_gains_tax"]))

    if st.button("Save Capital Gains Record", type="primary", key="cg_save"):
        record = save("capital_gains", {"stcg_equity": stcg_eq, "ltcg_equity": ltcg_eq, "ltcg_property": ltcg_prop}, res)
        st.success(f"Saved as Audit Record #{record['id']}")

    st.markdown("<div style='height:0.5rem'></div>", unsafe_allow_html=True)
    render_filing_portals("it")


def msme_workspace() -> None:
    page_header("Professionals & MSME", "Presumptive Tax, Rule 86B & TDS", "Deterministic presumptive profit computation (44ADA/44AD), 1% Rule 86B cash compliance check, and TDS deduction estimator.")
    t1, t2 = st.tabs(["Presumptive Tax & Rule 86B", "TDS Withholding Calculator"])

    with t1:
        c1, c2 = st.columns(2)
        with c1:
            st.markdown("#### Section 44ADA — Professionals (50%)")
            p_rec = st.number_input("Gross Receipts (up to ₹75L)", min_value=0.0, max_value=7500000.0, value=3500000.0, step=50000.0)
            ada = presumptive_44ada(p_rec)
            st.metric("Deemed Taxable Profit (44ADA)", rupees(ada["taxable_profit"]))
        with c2:
            st.markdown("#### Section 44AD — Business (6% / 8%)")
            d_to = st.number_input("Digital Turnover (6%)", min_value=0.0, value=8000000.0, step=100000.0)
            c_to = st.number_input("Cash Turnover (8%)", min_value=0.0, value=1000000.0, step=100000.0)
            ad = presumptive_44ad(d_to, c_to)
            st.metric("Deemed Taxable Profit (44AD)", rupees(ad["total_profit"]))

        st.markdown("#### Rule 86B Compliance Check (> ₹50L monthly supply)")
        rc1, rc2 = st.columns(2)
        out_tax = rc1.number_input("Monthly Output GST (INR)", min_value=0.0, value=500000.0, step=10000.0)
        cash_paid = rc2.number_input("Cash Ledger Payment (INR)", min_value=0.0, value=6000.0, step=1000.0)
        r86 = rule_86b_check(out_tax, cash_paid)
        if r86["compliant"]:
            st.markdown(f'<div class="notice-ok"><strong>Rule 86B Compliant:</strong> Minimum 1% cash threshold ({rupees(r86["minimum_cash_required"])}) met.</div>', unsafe_allow_html=True)
        else:
            st.markdown(f'<div class="notice-risk"><strong>Rule 86B Violation:</strong> Pay at least {rupees(r86["minimum_cash_required"])} via Electronic Cash Ledger.</div>', unsafe_allow_html=True)

        if st.button("Save MSME Record", type="primary", key="pt_save"):
            record = save("presumptive_tax", {"44ada": p_rec, "digital": d_to, "cash": c_to}, {"44ada": ada, "44ad": ad, "rule_86b": r86})
            st.success(f"Saved as Audit Record #{record['id']}")

    with t2:
        sec_map = {
            "Section 194J — Professional Services (10%)": "194J_PROF",
            "Section 194J — Technical Services / Call Centre (2%)": "194J_TECH",
            "Section 194C — Contractor Individual/HUF (1%)": "194C_IND",
            "Section 194C — Contractor Company/Firm (2%)": "194C_CORP",
            "Section 194I(b) — Rent of Land/Building (10%)": "194I_PROP",
            "Section 194H — Commission/Brokerage (2%)": "194H",
        }
        chosen_sec = st.selectbox("TDS Statutory Section", list(sec_map))
        gross_pay = st.number_input("Gross Invoice / Payment Amount (INR)", min_value=0.0, value=100000.0, step=5000.0)
        tres = tds_estimate(gross_pay, sec_map[chosen_sec])
        m1, m2, m3 = st.columns(3)
        m1.metric("TDS Rate", f"{tres['tds_rate_pct']:.1f}%")
        m2.metric("TDS Deducted", rupees(tres["tds_deducted"]))
        m3.metric("Net Payable to Vendor", rupees(tres["net_payable"]))
        if st.button("Save TDS Record", type="primary", key="tds_save"):
            rec = save("tds_calculation", {"amount": gross_pay, "section": tres["section"]}, tres)
            st.success(f"Saved as Audit Record #{rec['id']}")

    st.markdown("<div style='height:0.5rem'></div>", unsafe_allow_html=True)
    render_filing_portals("all")


def emi_workspace() -> None:
    page_header("Debt & Financing", "Loan Amortization Calculator", "Exact reducing-balance Decimal EMI computation with principal-to-interest breakdown.")
    c1, c2, c3 = st.columns(3)
    principal = c1.number_input("Loan Principal (INR)", min_value=0.0, value=5000000.0, step=100000.0)
    rate = c2.number_input("Annual Interest Rate (%)", min_value=0.0, max_value=30.0, value=8.5, step=0.25)
    tenure = c3.number_input("Tenure (Months)", min_value=1, max_value=360, value=240, step=12)
    res = emi(principal, rate, tenure)
    m1, m2, m3 = st.columns(3)
    m1.metric("Monthly EMI", rupees(res["monthly_emi"]))
    m2.metric("Total Interest", rupees(res["total_interest"]))
    m3.metric("Total Payment", rupees(res["total_payment"]))
    if st.button("Save Loan Schedule", type="primary", key="emi_save"):
        record = save("emi_calculation", {"principal": principal, "rate": rate, "tenure": tenure}, res)
        st.success(f"Saved as Audit Record #{record['id']}")


def reconciliation_workspace() -> None:
    page_header("Input Tax Credit Control", "GSTR-2B Reconciliation & Tally XML", "Cross-verify purchase registers against GSTR-2B, detect Section 17(5) blocked credits, flag tax mismatches, and export Tally XML.")
    use_demo = st.checkbox("Use built-in sample dataset (`demo_data/`)", value=True)
    pc, bc = st.columns(2)
    pf = pc.file_uploader("Upload Purchase Register CSV", type="csv")
    gf = bc.file_uploader("Upload GSTR-2B Statement CSV", type="csv")

    purchases = two_b = None
    if pf and gf:
        purchases, two_b = pd.read_csv(pf), pd.read_csv(gf)
    elif use_demo:
        demo_p, demo_g = Path("demo_data/purchase_register.csv"), Path("demo_data/gstr2b.csv")
        if demo_p.exists() and demo_g.exists():
            purchases, two_b = pd.read_csv(demo_p), pd.read_csv(demo_g)

    if purchases is not None and two_b is not None:
        required = {"invoice_no", "tax_amount"}
        if not required.issubset(purchases.columns) or not required.issubset(two_b.columns):
            st.error("Both CSV files must contain `invoice_no` and `tax_amount` columns.")
            return

        merged = purchases.merge(two_b[["invoice_no", "tax_amount"]], on="invoice_no", how="left", suffixes=("_purchase", "_2b"))
        merged["tax_variance"] = (merged["tax_amount_purchase"] - merged["tax_amount_2b"].fillna(0)).round(2)

        def row_status(r):
            if pd.isna(r["tax_amount_2b"]):
                return "Missing in GSTR-2B"
            if abs(r["tax_amount_purchase"] - r["tax_amount_2b"]) > 1.0:
                return "Amount Mismatch"
            return "Matched"

        merged["status"] = merged.apply(row_status, axis=1)
        if "category" in merged.columns:
            bl = merged["category"].apply(lambda c: blocked_credit_17_5(str(c)) if pd.notna(c) else {"is_blocked": False})
            merged["itc_blocked"] = bl.apply(lambda x: x["is_blocked"])
            merged["block_reason"] = bl.apply(lambda x: x.get("reason", ""))
        else:
            merged["itc_blocked"] = False
            merged["block_reason"] = ""

        eligible_itc = float(merged.loc[(merged.status == "Matched") & (~merged.itc_blocked), "tax_amount_purchase"].sum())
        blocked_amt = float(merged.loc[merged.itc_blocked, "tax_amount_purchase"].sum())
        missing_cnt = int((merged.status != "Matched").sum())

        m1, m2, m3 = st.columns(3)
        m1.metric("Claimable Eligible ITC", rupees(eligible_itc))
        m2.metric("Blocked Credit u/s 17(5)", rupees(blocked_amt))
        m3.metric("Unmatched / Mismatch Invoices", missing_cnt)

        st.dataframe(merged, width="stretch", hide_index=True)
        d1, d2 = st.columns(2)
        d1.download_button("Export Reconciliation CSV", merged.to_csv(index=False), "finai_gstr2b_reconciliation.csv", "text/csv", width="stretch")
        d2.download_button("Export Tally-Compatible XML", _build_tally_xml(merged), "finai_tally_recon.xml", "application/xml", width="stretch")

    st.markdown("<div style='height:0.5rem'></div>", unsafe_allow_html=True)
    render_filing_portals("gst")


def knowledge_workspace() -> None:
    page_header(
        "Offline Vector + Weighted FTS5 RAG",
        "Legal Knowledge Base & Corpus Manager",
        "Inspect indexed public documents, tune structural/vector retrieval weights, compare unweighted vs hybrid modes, and upload new statutory PDFs.",
    )
    rstats = rag_stats()
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Total Indexed Chunks", rstats["total_chunks"])
    m2.metric("Curated Statutes", rstats["curated_statutes"])
    m3.metric("Public / Custom Files", rstats["public_files"])
    m4.metric("Vector Embeddings", rstats["vector_count"], rstats["vector_model"])

    t_search, t_docs, t_ablation = st.tabs([
        "Weighted Vector + RAG Search",
        "Document Registry & Upload",
        "Retrieval Weight Ablation Lab",
    ])

    with t_search:
        with st.expander("Retrieval Weight Configuration (Paper Eq. 1 + Vector Fusion)", expanded=False):
            w1, w2, w3, w4 = st.columns(4)
            hw = w1.slider("Header Weight", 0.0, 5.0, 2.0, 0.5)
            tw = w2.slider("Topic Tag Weight", 0.0, 5.0, 1.5, 0.5)
            bw = w3.slider("Body Weight", 0.0, 3.0, 1.0, 0.5)
            vw = w4.slider("Neural Vector Weight", 0.0, 15.0, 4.5, 0.5)

        q = st.text_input("Query Tax & GST Law", placeholder="e.g. Section 87A marginal relief, client dinner ITC, Cement GST 2.0, Budget 2026 buyback")
        if q:
            matches = search_hybrid(q, top_k=6, header_weight=hw, tag_weight=tw, body_weight=bw, vector_weight=vw)
            if not matches:
                st.info("No matching statutory clauses found.")
            else:
                st.caption(f"Returned {len(matches)} ranked results in {matches[0].get('latency_ms', 0)} ms")
                for m in matches:
                    with st.container(border=True):
                        st.markdown(f"**{m['title']}** · `{m['doc_id']}`")
                        st.caption(
                            f"Source: {m['url']} | Applicability: {m['ay']} | "
                            f"Final Score: {m['score']} (Lexical: {m['lexical_score']}, Vector Cosine: {m['vector_score']})"
                        )
                        st.write(m["content"])

    with t_docs:
        reg = list_documents()
        st.markdown("#### Public & Uploaded Corpus (`rag_docs/`)")
        if reg["files"]:
            st.dataframe(pd.DataFrame(reg["files"]), width="stretch", hide_index=True)
        else:
            st.info("No external files found in `rag_docs/`.")

        c_up, c_del, c_ref = st.columns([2, 1, 1])
        with c_up:
            uploaded_doc = st.file_uploader("Upload PDF / TXT / MD into Offline Vector Store", type=["pdf", "txt", "md"])
            if uploaded_doc is not None:
                RAG_DOCS_DIR.mkdir(exist_ok=True)
                (RAG_DOCS_DIR / uploaded_doc.name).write_bytes(uploaded_doc.getvalue())
                info = ensure_indexed(force=True, build_vectors=True)
                st.success(f"Indexed `{uploaded_doc.name}` ({info['total_chunks']} chunks, {info['vector_count']} vectors).")
        with c_del:
            file_names = [f["Document"] for f in reg["files"]]
            if file_names:
                del_target = st.selectbox("Select File to Remove / Inspect", file_names)
                if st.button("Remove File", width="stretch"):
                    if delete_document(del_target):
                        st.success(f"Removed `{del_target}` and updated index.")
                        st.rerun()
        with c_ref:
            st.markdown("<div style='height:1.75rem'></div>", unsafe_allow_html=True)
            if st.button("Rebuild Vector Index", type="primary", width="stretch"):
                with st.spinner("Re-indexing text chunks & ONNX vectors..."):
                    info = ensure_indexed(force=True, build_vectors=True)
                st.success(f"Re-indexed {info['total_chunks']} chunks & {info['vector_count']} vectors.")
            if st.button("Sync Govt Portals", width="stretch"):
                with st.spinner("Downloading CBIC / Income Tax portal updates..."):
                    cnt, errs = refresh_legal_sources()
                st.success(f"Synced {cnt} official portal source(s).")
                for e in errs:
                    st.warning(e)

        st.markdown(f"#### Curated Statutory Instruments ({len(reg['statutes'])} Primary Clauses)")
        st.dataframe(pd.DataFrame(reg["statutes"]), width="stretch", hide_index=True)

        inspect_choices = [f["Document"] for f in reg["files"]] + [s["ID"] for s in reg["statutes"]]
        chosen_doc = st.selectbox("Inspect Indexed Chunks for Document", inspect_choices)
        if chosen_doc:
            chunks = get_document_chunks(chosen_doc, limit=8)
            for ch in chunks:
                with st.expander(f"{ch['doc_id']} — {ch['title']}"):
                    st.write(ch["content"])

    with t_ablation:
        st.caption("Live comparison proving why Structural Weighting + Dense Neural Vectors outperform raw unweighted BM25.")
        aq = st.text_input("Test Query for Side-by-Side Comparison", value="can i claim gst back on food bill for office client restaurant dinner")
        if aq:
            comp = compare_retrieval_modes(aq, top_k=3)
            cols = st.columns(3)
            for col, (mode_name, hits) in zip(cols, comp.items()):
                with col:
                    st.markdown(f"**{mode_name}**")
                    for rank, h in enumerate(hits, 1):
                        st.markdown(
                            f'<div class="panel-card" style="padding:0.75rem;min-height:95px;">'
                            f'<div class="page-eyebrow">Rank #{rank} · {h["doc_id"]}</div>'
                            f'<strong>{html_lib.escape(h["title"][:65])}</strong>'
                            f'<p>Score: {h["score"]} (Vec: {h["vector_score"]})</p>'
                            f'</div>',
                            unsafe_allow_html=True,
                        )


def audit_workspace() -> None:
    page_header("Cryptographic Traceability", "SHA-256 Audit Ledger", "Append-only SQLite compliance ledger chaining every computation to its predecessor block hash.")

    c1, c2, c3 = st.columns([1.4, 1, 1])
    if c1.button("Verify Entire SHA-256 Hash Chain", type="primary", width="stretch"):
        v = verify_chain()
        if v["valid"]:
            st.markdown(f'<div class="notice-ok"><strong>Integrity Confirmed:</strong> {html_lib.escape(v["message"])}</div>', unsafe_allow_html=True)
        else:
            st.markdown(f'<div class="notice-risk"><strong>Tamper Alert:</strong> {html_lib.escape(v["message"])} — {v["tampered_ids"]}</div>', unsafe_allow_html=True)

    records = history()
    if not records:
        st.info("No audit records saved yet.")
        return

    c2.download_button("Export Audit JSON", json.dumps(records, indent=2), "finai_audit_ledger.json", "application/json", width="stretch")
    summary_df = pd.DataFrame([
        {
            "ID": r["id"],
            "Timestamp (UTC)": r["created_at"][:19].replace("T", " "),
            "Engine Type": r["kind"],
            "Block Hash": r["audit_hash"][:18] + "...",
            "Previous Hash": r["previous_hash"][:18] + ("..." if r["previous_hash"] != "GENESIS" else ""),
        }
        for r in records
    ])
    c3.download_button("Export Summary CSV", summary_df.to_csv(index=False), "finai_audit_summary.csv", "text/csv", width="stretch")

    st.dataframe(summary_df, width="stretch", hide_index=True)

    for row in records[:25]:
        with st.expander(f"Record #{row['id']} · {row['kind']} · {row['created_at'][:19].replace('T', ' ')}"):
            st.json({"inputs": json.loads(row["input_json"]), "results": json.loads(row["result_json"])})
            st.code(f"Block Hash   : {row['audit_hash']}\nPrevious Hash: {row['previous_hash']}", language="text")


# ==================== ROUTING ====================

workspace = sidebar()
routes = {
    "Overview": overview_workspace,
    "Advisory Chat (RAG)": chatbot_workspace,
    "CA Consultation": copilot_workspace,
    "GST & Rule 88A": gst_workspace,
    "Income Tax & HRA": tax_workspace,
    "Capital Gains": capital_gains_workspace,
    "MSME & TDS": msme_workspace,
    "Loan Amortization": emi_workspace,
    "GSTR-2B Reconciliation": reconciliation_workspace,
    "Knowledge Base & Vectors": knowledge_workspace,
    "Audit Ledger": audit_workspace,
}
routes[workspace]()

