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
from finai.local_model import backend_info, ensure_local_ollama, is_deployment_site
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
from finai.ui_components import (
    THEME_CSS,
    build_ca_memorandum_html,
    build_corpus_chart,
    build_emi_schedule_chart,
    build_recon_exposure_chart,
    build_rule88a_chart,
    build_tax_curve_chart,
    capital_gains_statement_html,
    gst_invoice_card_html,
    kpi_html,
    rule88a_statement_html,
    rupees,
    skeleton_statement_html,
    tax_statement_card_html,
    topbar_html,
    verify_strip_html,
)
from finai.validators import validate_gst, validate_income_tax, validate_rule_88a

st.set_page_config(
    page_title="FinAI Enterprise — Tax & GST Compliance Suite",
    page_icon="F",
    layout="wide",
    initial_sidebar_state="expanded",
)

ensure_indexed(background_vectors=is_deployment_site())
if not is_deployment_site() and not st.session_state.get("_ollama_boot_checked"):
    st.session_state["_ollama_boot_checked"] = True
    ensure_local_ollama(timeout_s=10.0)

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
    st.session_state["_pending_nav"] = target


def page_header(
    eyebrow: str,
    title: str,
    subtitle: str,
    chips: list[tuple[str, bool | str]] | None = None,
) -> None:
    if chips is None:
        if is_deployment_site():
            backend = backend_info()
            runtime_chip = (
                f"Gemini: {backend['model']}" if backend["online"] and backend["model"] else "Cloud · Deterministic",
                backend["online"],
            )
        else:
            runtime_chip = ("On-Device Engine", True)
        default_chips = [
            ("AY 2026-27", False),
            (f"Catalog v{DATASET_VERSION}", False),
            runtime_chip,
        ]
    else:
        default_chips = chips
    st.html(topbar_html(eyebrow, title, subtitle, default_chips))


def render_filing_portals(scope: str = "all") -> None:
    """Clean hairline portal strip with borderless redirect links."""
    with st.container(key="portal_strip"):
        st.html(
            '<div class="portal-strip">'
            '<div class="portal-strip-head">External Government e-Filing Portals · Draft Locally, Sign In &amp; File Externally</div>'
            '</div>'
        )
        if scope == "it":
            c1, c2 = st.columns(2)
            c1.link_button("Open Income Tax e-Filing Portal ->", "https://www.incometax.gov.in/iec/foportal/", width="stretch")
            c2.link_button(
                "Open AIS / Form 26AS Guidance ->",
                "https://www.incometax.gov.in/iec/foportal/help/all-topics/e-filing-services/income-tax-returns",
                width="stretch",
            )
        elif scope == "gst":
            c1, c2 = st.columns(2)
            c1.link_button("Login to GST Portal (gst.gov.in) ->", "https://services.gst.gov.in/services/login", width="stretch")
            c2.link_button(
                "Open CBIC Official Notifications ->",
                "https://cbic-gst.gov.in/hindi/central-tax-notifications.html",
                width="stretch",
            )
        else:
            c1, c2, c3 = st.columns(3)
            c1.link_button("Income Tax e-Filing Portal ->", "https://www.incometax.gov.in/iec/foportal/", width="stretch")
            c2.link_button("GST Portal Login (gst.gov.in) ->", "https://services.gst.gov.in/services/login", width="stretch")
            c3.link_button(
                "CBIC GST Act & Circulars ->",
                "https://cbic-gst.gov.in/hindi/central-tax-notifications.html",
                width="stretch",
            )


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


def _apply_exempt_hra(exempt_val: float) -> None:
    st.session_state["tax_hra_input"] = float(exempt_val)


# ==================== SIDEBAR ====================


def sidebar(current_title: str, pages: dict[str, st.Page]) -> None:
    if "workspace" not in st.session_state or st.session_state.get("_last_page_title") != current_title:
        st.session_state["workspace"] = current_title
        st.session_state["_last_page_title"] = current_title

    with st.sidebar:
        st.html(
            '<div class="brand-sub">Compliance Intelligence</div>'
            '<div class="brand-mark">FinAI Enterprise</div>'
        )
        backend = backend_info()
        rstats = rag_stats()
        exec_label = "Cloud Deployment · Gemini Free Tier" if backend["deploy_mode"] == "cloud" else "Local Execution"
        st.caption(f"Dataset v{DATASET_VERSION} · {exec_label}")
        st.divider()

        dot_cls = "dot-green" if backend["online"] else "dot-blue"
        st.html(
            f'<div class="sb-pill"><span class="{dot_cls}"></span><span>{html_lib.escape(backend["sidebar_label"])}</span></div>'
            f'<div class="sb-pill"><span class="dot-blue"></span><span>{rstats["total_chunks"]} Chunks · {rstats["vector_count"]} Vectors</span></div>'
        )
        st.divider()
        chosen = st.radio("Navigation", WORKSPACES, key="workspace", label_visibility="collapsed")

    if chosen != current_title:
        st.switch_page(pages[chosen])


# ==================== CONSULTATION LOGIC ====================


def run_consultation(
    profile: str,
    gross: float,
    gst_turnover: float,
    is_interstate: bool,
    deductions: float,
    hra: float,
    home_loan: float,
    stcg: float,
    ltcg_eq: float,
    ltcg_prop: float,
    has_car: bool,
    has_food_expenses: bool,
    digital_pct: float,
) -> dict:
    report: dict = {"sections": [], "risks": [], "savings": [], "numbers": {}}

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
        report["savings"].append(
            f"Section 87A / Surcharge Marginal Relief of {rupees(new['marginal_relief'])} applied automatically."
        )
    if new["taxable_income"] <= 1200000 and new["total_tax"] == 0:
        report["savings"].append(
            f"Taxable income {rupees(new['taxable_income'])} qualifies for 100% Section 87A rebate under New Regime (Rs 0 tax)."
        )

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
            report["risks"].append(
                f"GST Registration Check: Turnover {rupees(gst_turnover)} exceeds ₹20L services threshold (Sec 22 CGST Act)."
            )
        if gst_turnover > 10000000:
            report["risks"].append(
                "Tax Audit (Sec 44AB): Turnover exceeds ₹1Cr — verify audit applicability vs 44AD/44ADA conditions."
            )
        if gst_turnover > 50000000:
            report["risks"].append(
                "E-Invoicing Mandatory: Aggregate turnover exceeds ₹5Cr — IRN generation required for B2B supplies."
            )

    if has_car:
        bc = blocked_credit_17_5("motor vehicle")
        report["risks"].append(f"Blocked ITC (Motor Vehicle): {bc['reason']} (Section {bc['section']}).")
    if has_food_expenses:
        bc = blocked_credit_17_5("food catering")
        report["risks"].append(f"Blocked ITC (Food & Catering): {bc['reason']} (Section {bc['section']}).")

    total_tax = min(new["total_tax"], old["total_tax"]) + report["numbers"].get("capital_gains", {}).get("total_capital_gains_tax", 0)
    if total_tax > 10000:
        report["risks"].append(
            f"Advance Tax Requirement: Combined liability {rupees(total_tax)} exceeds ₹10,000 (Sections 208, 234B, 234C)."
        )

    rag_query = (
        f"{profile} income tax 115bac 87a "
        + ("44ada " if profile == "Freelancer / Professional" else "")
        + ("blocked itc 17(5) " if (has_car or has_food_expenses) else "")
        + ("capital gains 112a" if (stcg or ltcg_eq) else "")
    )
    report["rag_hits"] = search_hybrid(rag_query, top_k=3)
    return report


def _presumptive_statement_html(profile: str, gst_turnover: float, pres: dict) -> str:
    if profile == "Freelancer / Professional":
        rows = (
            f'<tr><td>Gross Receipts (Sec 44ADA)</td><td class="num">{rupees(gst_turnover)}</td></tr>'
            f'<tr class="fin-total"><td>Deemed Taxable Profit (50%)</td><td class="num">{rupees(pres["taxable_profit"])}</td></tr>'
        )
        title = "PRESUMPTIVE ASSESSMENT · SECTION 44ADA"
    else:
        rows = (
            f'<tr><td>Digital Receipts Profit (6%)</td><td class="num">{rupees(pres["digital_profit"])}</td></tr>'
            f'<tr><td>Cash Receipts Profit (8%)</td><td class="num">{rupees(pres["cash_profit"])}</td></tr>'
            f'<tr class="fin-total"><td>Total Deemed Profit (Sec 44AD)</td><td class="num">{rupees(pres["total_profit"])}</td></tr>'
        )
        title = "PRESUMPTIVE ASSESSMENT · SECTION 44AD"
    return (
        f'<div class="fin-stmt">'
        f'<div class="fin-stmt-head"><span class="fin-stmt-title">{title}</span>'
        f'<span class="fin-badge fin-badge-info">STATUTORY COMPUTATION</span></div>'
        f'<table class="fin-table"><thead><tr><th>Component</th><th class="num">Amount</th></tr></thead>'
        f'<tbody>{rows}</tbody></table></div>'
    )


def _render_notice_pair(savings: list[str], risks: list[str]) -> None:
    """Render Optimization and Risk notices cleanly in a 2-col responsive grid."""
    items: list[str] = []
    for tip in savings:
        items.append(f'<div class="notice-ok"><strong>Optimization:</strong> {html_lib.escape(tip)}</div>')
    for risk in risks:
        items.append(f'<div class="notice-risk"><strong>Compliance Risk:</strong> {html_lib.escape(risk)}</div>')
    if not items:
        return
    if len(items) == 1:
        st.html(items[0])
    else:
        st.html(f'<div class="notice-pair">{"".join(items)}</div>')


# ==================== WORKSPACES ====================


def overview_workspace() -> None:
    rstats = rag_stats()
    chain = verify_chain()
    backend = backend_info()
    online = bool(backend["online"])
    reg = list_documents()

    model_short = backend["short_label"]
    page_header(
        "CORE / OVERVIEW",
        "FinAI Enterprise Console",
        "Deterministic Indian Direct Tax & GST computation paired with Hybrid Vector + Weighted FTS5 RAG across Finance Act 2025/2026 & CBIC instruments.",
        chips=[
            (f"Catalog v{DATASET_VERSION}", False),
            (f"Corpus: {rstats['curated_statutes']} + {rstats['public_files']} Docs", False),
            (f"Model: {model_short}", online),
            (f"Ledger: {chain['total_records']} Blocks", "ok" if chain["valid"] else "risk"),
        ],
    )

    k1, k2, k3, k4 = st.columns(4)
    k1.html(kpi_html("Statutory Corpus", f"{rstats['curated_statutes']} + {rstats['public_files']}", "Curated + Public Docs"))
    k2.html(kpi_html("Dense Vector Index", f"{rstats['vector_count']:,}", rstats["vector_model"]))
    k3.html(kpi_html("Audit Ledger", f"{chain['total_records']} Blocks", "SHA-256 Verified" if chain["valid"] else "Tamper Alert", "ok" if chain["valid"] else "risk"))
    k4.html(kpi_html("Inference Mode", backend["display_name"], model_short, "ok" if online else ""))

    st.markdown("<div style='height:0.55rem'></div>", unsafe_allow_html=True)
    col_left, col_right = st.columns([1.42, 1.0], gap="large")
    with col_left:
        with st.container(border=True):
            st.markdown("**Direct Tax Liability Trajectory (₹4L – ₹30L Gross)**")
            st.caption("Sec 115BAC New vs Old Regime benchmark with Section 87A ₹12L/₹12.75L rebate window.")
            st.altair_chart(build_tax_curve_chart(user_gross=1250000.0, height=275), width="stretch", theme=None)

    with col_right:
        with st.container(border=True):
            st.markdown("**Indexed Statutory Coverage (Hybrid Store)**")
            st.caption("Chunk & vector distribution across primary statutes, precedents, and CBIC/Budget PDFs.")
            st.altair_chart(build_corpus_chart(reg, height=195), width="stretch", theme=None)
            c_cta1, c_cta2 = st.columns(2, gap="small")
            c_cta1.button(
                "Launch Advisory Chat",
                key="nav_chat",
                type="primary",
                on_click=navigate,
                args=("Advisory Chat (RAG)",),
                width="stretch",
            )
            c_cta2.button(
                "Open CA Consultation",
                key="nav_consult",
                on_click=navigate,
                args=("CA Consultation",),
                width="stretch",
            )

    st.markdown("<div style='height:0.45rem'></div>", unsafe_allow_html=True)
    quick_nav = [
        ("GST & Rule 88A", "Date-aware GST 2.0 invoice engine, RapidOCR scanner, and Rule 88A ITC optimizer."),
        ("Income Tax & HRA", "Section 115BAC slabs, 87A marginal relief, surcharges, and HRA Rule 2A calculator."),
        ("GSTR-2B Reconciliation", "Purchase vs 2B matching, Section 17(5) blocked credits, and Tally XML export."),
        ("Knowledge Base & Vectors", "Document registry, chunk inspector, and Hybrid Vector + Lexical ablation lab."),
    ]
    qcols = st.columns(4, gap="medium")
    for col, (target, desc) in zip(qcols, quick_nav):
        with col:
            with st.container(border=True):
                st.html(
                    f'<div class="ql-title">{html_lib.escape(target)}</div>'
                    f'<div class="ql-desc">{html_lib.escape(desc)}</div>'
                )
                st.button(f"Open {target}", key=f"ov_{target}", on_click=navigate, args=(target,), width="stretch")

    render_filing_portals("all")


def chatbot_workspace() -> None:
    backend = backend_info()
    online = bool(backend["online"])
    msg = str(backend["status_text"])
    rstats = rag_stats()
    page_header(
        "CORE / ADVISORY CHAT",
        "Advisory Chat",
        "Natural language Direct Tax & GST desk. Statutory authorities are retrieved via Hybrid RAG and all Rupee computations run in Decimal rule engines.",
        chips=[
            (f"Vectors: {rstats['vector_count']}", False),
            (backend["short_label"] if online else "Deterministic Mode", online),
        ],
    )

    if "finai_chat" not in st.session_state:
        st.session_state.finai_chat = []

    top_l, top_m, top_r = st.columns([2.8, 0.9, 0.7], vertical_alignment="center")
    with top_l:
        if online:
            st.caption(f"Inference Mode: **Active — {msg}**")
        elif backend["deploy_mode"] == "cloud":
            st.caption(f"Inference Mode: **Deterministic + Vector RAG** ({msg})")
        else:
            st.caption("Inference Mode: **Deterministic + Vector RAG Mode**")
    with top_m:
        use_llm = st.toggle(backend["toggle_label"], value=online, disabled=not online)
    with top_r:
        if st.session_state.finai_chat and st.button("Clear History", key="clear_chat", width="stretch"):
            st.session_state.finai_chat = []
            st.rerun()

    queued_prompt: str | None = None
    onboarding_prompts = [
        ("Income Tax 87A & Marginal Relief", "Sec 115BAC slab breakdown + marginal relief calculation", "Calculate my income tax on 12.2 lakh salary with marginal relief"),
        ("Interstate Laptop GST Split", "HSN 8471 classification with IGST statutory check", "I sold laptops for Rs 80,000 interstate"),
        ("Rule 88A Cross-Utilization", "Sequential IGST ITC exhaustion + cash ledger split", "Setoff IGST output 100000 CGST 80000 SGST 80000 with IGST ITC 150000 CGST 40000 SGST 20000"),
        ("Client Dinner ITC Eligibility", "CGST Sec 17(5)(b) statutory restriction lookup", "Can I claim GST ITC on a client restaurant dinner bill?"),
    ]

    if not st.session_state.finai_chat:
        st.markdown("**Ready for Statutory & Tax Analysis**")
        st.caption("Ask any Direct Tax, GST, Rule 88A, Capital Gains, or compliance question below — or launch a benchmark scenario:")
        st.html(
            '<div class="verify-strip">'
            '<span class="v-pill v-pill-det">DETERMINISTIC PYTHON DECIMALS</span>'
            '<span class="v-pill v-pill-rag">HYBRID BGE + FTS5 RAG</span>'
            '<span class="v-pill">SHA-256 BLOCK LOGGING</span>'
            '</div>'
        )
        r1c1, r1c2 = st.columns(2, gap="medium")
        r2c1, r2c2 = st.columns(2, gap="medium")
        for idx, (col, (title, sub, prompt_text)) in enumerate(zip([r1c1, r1c2, r2c1, r2c2], onboarding_prompts)):
            with col:
                with st.container(border=True):
                    st.html(
                        f'<div class="ql-title">{html_lib.escape(title)}</div>'
                        f'<div class="ql-desc">{html_lib.escape(sub)}</div>'
                    )
                    _, b_col = st.columns([1.4, 1.0])
                    if b_col.button("Run Query", key=f"onboard_{idx}", width="stretch"):
                        queued_prompt = prompt_text
    else:
        with st.expander("Sample Compliance Scenarios", expanded=False):
            scols = st.columns(4)
            for idx, (col, (title, _, prompt_text)) in enumerate(zip(scols, onboarding_prompts)):
                if col.button(title, key=f"pre_quick_{idx}", width="stretch"):
                    queued_prompt = prompt_text

    for idx, turn in enumerate(st.session_state.finai_chat):
        with st.chat_message("user"):
            st.write(turn["query"])
        with st.chat_message("assistant"):
            res = turn["response"]
            comp = res["computation"]
            rag_hits = res.get("rag_hits") or []
            lat = rag_hits[0].get("latency_ms", 0.0) if rag_hits else 0.0
            engine_label = comp.get("engine") or "HYBRID RAG Q&A"

            st.html(verify_strip_html(str(engine_label).upper(), len(rag_hits), float(lat), res.get("audit_record")))

            intent = comp.get("intent")
            rendered_card = False
            if intent == "income_tax_calculation":
                st.html(
                    tax_statement_card_html(
                        comp["new_regime"],
                        comp["old_regime"],
                        comp["winner"],
                        comp["savings"],
                    )
                )
                rendered_card = True
            elif intent == "gst_calculation":
                ri = comp["rate_info"]
                item = comp.get("item") or {}
                mode_lbl = "Reverse" if comp.get("engine") == "gst_reverse" else "Forward"
                st.html(
                    gst_invoice_card_html(
                        comp["calc"],
                        ri["code"],
                        ri["name"],
                        ri["rate"],
                        ri["source"],
                        item.get("effective_from", "2017-07-01"),
                        item.get("effective_to"),
                        ri["itc_eligible"],
                        ri.get("blocked_reason", ""),
                        bool(comp.get("interstate")),
                        mode_label=mode_lbl,
                    )
                )
                rendered_card = True
            elif intent == "rule_88a_setoff":
                inp = comp["inputs"]
                st.html(
                    rule88a_statement_html(
                        comp["calc"],
                        (inp["out_igst"], inp["out_cgst"], inp["out_sgst"]),
                    )
                )
                rendered_card = True
            elif intent == "capital_gains_calculation":
                st.html(capital_gains_statement_html(comp["calc"]))
                rendered_card = True

            if rendered_card:
                if res["llm_used"] and "#### Statutory Commentary" in res["answer"]:
                    commentary = res["answer"].split("#### Statutory Commentary", 1)[1].strip()
                    st.markdown(f"#### Statutory Commentary\n{commentary}")
                elif not res["llm_used"] and rag_hits:
                    st.caption(f"Top Authority: **{rag_hits[0]['title']}** — {rag_hits[0]['snippet']}")
            else:
                st.markdown(res["answer"])

            if intent == "gst_needs_classification" and comp.get("quick_picks"):
                qcols = st.columns(4)
                for qi, pick in enumerate(comp["quick_picks"]):
                    with qcols[qi % 4]:
                        if st.button(pick["label"], key=f"chat_qp_{idx}_{qi}", width="stretch"):
                            resolved_q = f"{turn['query']} ({pick['label']})"
                            new_res = answer_query(resolved_q, use_ollama=use_llm, auto_save=True)
                            st.session_state.finai_chat.append({"query": resolved_q, "response": new_res})
                            st.rerun()

            with st.expander("Statutory Trace, Retrieval Scores & Audit Hash"):
                if res["llm_used"] or rendered_card:
                    st.markdown("**Deterministic Proof Record:**")
                    st.markdown(res["deterministic_summary"])
                if rag_hits:
                    st.caption(f"Hybrid Retrieval Latency: {lat} ms | Vector Engine: {rag_stats()['vector_model']}")
                    rows = [
                        {
                            "Doc ID": h["doc_id"],
                            "Provision": h["title"],
                            "Lexical": h.get("lexical_score", 0.0),
                            "Vector": h.get("vector_score", 0.0),
                            "Score": h["score"],
                        }
                        for h in rag_hits
                    ]
                    st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)
                if res.get("audit_record"):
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
    page_header(
        "CORE / CA CONSULTATION",
        "CA Consultation",
        "Integrated direct & indirect tax memorandum computed deterministically with exportable statement schedules and audit trace.",
    )

    col_in, col_out = st.columns([0.88, 1.12], gap="large")

    with col_in:
        with st.container(border=True):
            st.html('<div class="form-sec-head" style="border-top:0;margin-top:0;padding-top:0;">01 · PROFILE &amp; REVENUE</div>')
            profile = st.selectbox("Taxpayer Classification", ["Salaried", "Freelancer / Professional", "Business Owner"], key="profile")
            p1, p2 = st.columns(2)
            gross = p1.number_input("Annual gross income (INR)", min_value=0.0, value=1250000.0, step=50000.0, key="c_gross")
            gst_turnover = p2.number_input("Business / gross receipts (INR)", min_value=0.0, value=0.0, step=100000.0, key="c_turnover")
            digital_pct = st.slider("Digital turnover share (%)", 0, 100, 80, key="c_digital") if profile != "Salaried" else 80.0

            st.html('<div class="form-sec-head">02 · DEDUCTIONS &amp; CAPITAL GAINS</div>')
            deductions = st.number_input("Ch VI-A Deductions (80C + 80D + NPS)", min_value=0.0, value=0.0, step=10000.0, key="c_ded")
            d1, d2 = st.columns(2)
            hra_val = d1.number_input("HRA Exemption u/s 10(13A)", min_value=0.0, value=0.0, step=10000.0, key="c_hra")
            home_loan = d2.number_input("Home Loan Interest u/s 24(b)", min_value=0.0, value=0.0, step=10000.0, key="c_home")
            cg1, cg2, cg3 = st.columns(3)
            stcg_val = cg1.number_input("STCG (111A)", min_value=0.0, value=0.0, step=10000.0, key="c_stcg")
            ltcg_eq_val = cg2.number_input("LTCG Eq (112A)", min_value=0.0, value=0.0, step=10000.0, key="c_ltcg_eq")
            ltcg_prop_val = cg3.number_input("LTCG Prop (112)", min_value=0.0, value=0.0, step=50000.0, key="c_ltcg_prop")

            st.html('<div class="form-sec-head">03 · GST &amp; ITC RISK FLAGS</div>')
            f1, f2 = st.columns(2)
            has_car = f1.checkbox("Motor vehicle purchase/lease", key="c_car")
            has_food = f2.checkbox("Food / catering expenses", key="c_food")
            interstate = st.checkbox("Primarily interstate supply (IGST)", key="c_inter")

            if st.button("Generate CA Advisory Memorandum", type="primary", width="stretch"):
                rep = run_consultation(
                    profile, gross, gst_turnover, interstate, deductions,
                    hra_val, home_loan, stcg_val, ltcg_eq_val, ltcg_prop_val,
                    has_car, has_food, digital_pct,
                )
                inputs = {
                    "profile": profile,
                    "gross_income": gross,
                    "gst_turnover": gst_turnover,
                    "deductions": deductions,
                    "hra": hra_val,
                    "home_loan": home_loan,
                }
                rec = save("ca_consultation", inputs, rep["numbers"])
                st.session_state.ca_report = rep
                st.session_state.ca_record = rec
                st.session_state.ca_meta = {"profile": profile, "gross": gross, "gst_turnover": gst_turnover}

    with col_out:
        report = st.session_state.get("ca_report")
        record = st.session_state.get("ca_record")
        meta = st.session_state.get("ca_meta") or {}

        if not report or not record:
            st.html(skeleton_statement_html("Configure profile, deductions & risk flags on the left, then generate your audited CA Advisory Memorandum."))
        else:
            it = report["numbers"]["income_tax"]
            k1, k2, k3 = st.columns(3)
            k1.html(kpi_html("Optimal Regime", it["winner"], "Lowest Liability", "ok"))
            k2.html(kpi_html("Annual Tax Savings", rupees(it["saved"]), "Vs Alternate Regime", "ok" if it["saved"] > 0 else ""))
            k3.html(kpi_html("Audit Ledger Block", f"#{record['id']}", f"{record['hash'][:10]}..."))

            _render_notice_pair(report["savings"], report["risks"])

            rep_profile = meta.get("profile", profile)
            rep_gross = float(meta.get("gross", gross))
            rep_turnover = float(meta.get("gst_turnover", gst_turnover))

            table_sections = [tax_statement_card_html(it["new"], it["old"], it["winner"], it["saved"])]
            if "capital_gains" in report["numbers"]:
                table_sections.append(capital_gains_statement_html(report["numbers"]["capital_gains"]))
            if "presumptive" in report["numbers"]:
                table_sections.append(_presumptive_statement_html(rep_profile, rep_turnover, report["numbers"]["presumptive"]))

            for html_tbl in table_sections:
                st.html(html_tbl)

            if report.get("rag_hits"):
                with st.expander("Supporting Statutory Authorities (RAG)"):
                    for h in report["rag_hits"]:
                        st.markdown(f"- **{h['title']}** ({h['act_title']}): {h['snippet']}")

            memo_md = (
                f"# FinAI CA Advisory Memorandum\n"
                f"Profile: {rep_profile} | Gross: {rupees(rep_gross)}\n"
                f"Audit Hash: {record['hash']}\n\n"
                + "\n\n".join(f"## {s['title']}\n{s['content']}" for s in report["sections"])
            )
            memo_html = build_ca_memorandum_html(
                rep_profile,
                rep_gross,
                DATASET_VERSION,
                record,
                report,
                table_sections,
            )
            dl1, dl2 = st.columns(2)
            dl1.download_button("Export Memorandum (Markdown)", memo_md, "finai_ca_advisory.md", "text/markdown", width="stretch")
            dl2.download_button("Export Print-Ready Report (HTML/PDF)", memo_html, "finai_ca_advisory.html", "text/html", width="stretch")

    render_filing_portals("all")


def gst_workspace() -> None:
    page_header(
        "TAX ENGINES / GST & RULE 88A",
        "GST Desk, OCR Scanner & Rule 88A",
        "Date-aware GST 2.0 rate resolution, scanned invoice OCR extraction, forward/reverse splits, and Rule 88A ITC optimization.",
        chips=[
            ("GST 2.0 Timeline", False),
            ("Rule 88A & Circular 98", False),
            ("RapidOCR On-Device" if ocr_available() else "OCR Optional", ocr_available()),
        ],
    )
    tab1, tab2, tab3 = st.tabs(["Invoice & Rate Engine", "Rule 88A ITC Set-Off Optimizer", "Scanned Bill OCR"])

    with tab1:
        text = st.text_area(
            "Natural Language Transaction Input",
            placeholder="Example: Sold Portland cement for Rs 1,20,000 interstate",
            height=70,
        )
        if text:
            st.session_state.gst_draft = parse_transaction(text)
        draft = st.session_state.get("gst_draft") or {
            "raw": "",
            "amount": None,
            "transaction_type": "sale",
            "interstate": False,
            "candidates": [],
            "needs_classification": False,
            "quick_picks": [],
        }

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

        left, right = st.columns([0.95, 1.05], gap="large")
        with left:
            with st.container(border=True):
                st.markdown("**Transaction Parameters**")
                mode = st.radio(
                    "Computation Mode",
                    ["Forward (Base to Total)", "Reverse (Tax-Inclusive Total to Base)"],
                    horizontal=True,
                )
                a_col, d_col = st.columns(2)
                amount = a_col.number_input("Amount (INR)", min_value=0.0, value=float(draft["amount"] or 50000.0), step=1000.0)
                tx_date = d_col.date_input("Invoice Date (GST 2.0)", value=date.today())
                c_dir, c_igst = st.columns(2, vertical_alignment="center")
                kind = c_dir.selectbox("Supply Direction", ["sale", "purchase"], index=0 if draft["transaction_type"] == "sale" else 1)
                interstate = c_igst.toggle("Interstate Supply (IGST)", value=draft["interstate"])

                candidates = draft["candidates"] or CATALOG
                unique_codes: list[str] = []
                seen: set[str] = set()
                for c in candidates:
                    if c["code"] not in seen:
                        seen.add(c["code"])
                        unique_codes.append(c["code"])
                iso_dt = tx_date.isoformat()
                options: dict[str, str] = {}
                for code in unique_codes:
                    resolved = resolve_rate(code, iso_dt, interstate)
                    options[f"{code} — {resolved.name} ({resolved.rate}%)"] = code
                selected_label = st.selectbox("HSN / SAC Classification", list(options))
                rate_res = resolve_rate(options[selected_label], iso_dt, interstate)

        with right:
            if not rate_res.is_valid_for_date:
                st.warning("Selected date precedes statutory GST effective window.")
            if amount > 0:
                result = gst_reverse(amount, rate_res.rate, interstate) if mode.startswith("Reverse") else gst(amount, rate_res.rate, interstate)
                head_tag = f"{rate_res.rate:g}% {'IGST' if interstate else 'CGST+SGST'}"
                k1, k2, k3 = st.columns(3)
                k1.html(kpi_html("Taxable Value", rupees(result["taxable_value"]), kind.upper()))
                k2.html(kpi_html("Total GST", rupees(result["gst_amount"]), head_tag))
                k3.html(kpi_html("Invoice Total", rupees(result["invoice_total"]), "ITC Eligible" if rate_res.itc_eligible else "ITC Blocked", "ok" if rate_res.itc_eligible else "risk"))

                st.html(
                    gst_invoice_card_html(
                        result,
                        rate_res.code,
                        rate_res.name,
                        rate_res.rate,
                        rate_res.source_notification,
                        rate_res.effective_from,
                        rate_res.effective_to,
                        rate_res.itc_eligible,
                        rate_res.blocked_reason,
                        interstate,
                        mode_label="Reverse" if mode.startswith("Reverse") else "Forward",
                    )
                )

                val = validate_gst(
                    result["taxable_value"],
                    result["gst_amount"],
                    result["cgst"],
                    result["sgst"],
                    result["igst"],
                    result["invoice_total"],
                    interstate,
                )
                with st.expander("Statutory Basis, Arithmetic Checks & RAG Citations"):
                    for chk in val["checks"]:
                        st.write(chk)
                    for h in search_hybrid(f"GST {rate_res.code} {rate_res.name}", top_k=2):
                        st.markdown(f"- **{h['title']}**: {h['snippet']}")

                if st.button("Confirm & Commit to Audit Ledger", type="primary", width="stretch"):
                    rec = save(
                        "gst_transaction",
                        {
                            "description": draft["raw"],
                            "direction": kind,
                            "amount": amount,
                            "date": iso_dt,
                            "mode": mode,
                            "code": rate_res.code,
                            "interstate": interstate,
                        },
                        result,
                    )
                    st.success(f"Saved as Audit Record #{rec['id']}")

    with tab2:
        st.caption("Mandatory utilization sequence per Rule 88A, Section 49A & Circular 98/17/2019-GST (IGST ITC exhausted first).")
        l_col, r_col = st.columns([0.85, 1.15], gap="large")
        with l_col:
            with st.container(border=True):
                st.html('<div class="form-sec-head" style="border-top:0;margin-top:0;padding-top:0;">01 · OUTPUT TAX LIABILITIES</div>')
                o_i = st.number_input("Output IGST Liability", min_value=0.0, value=100000.0, step=5000.0)
                o_c = st.number_input("Output CGST Liability", min_value=0.0, value=80000.0, step=5000.0)
                o_s = st.number_input("Output SGST Liability", min_value=0.0, value=80000.0, step=5000.0)
                st.html('<div class="form-sec-head">02 · AVAILABLE ELECTRONIC CREDIT LEDGER</div>')
                c_i = st.number_input("Available IGST Credit", min_value=0.0, value=150000.0, step=5000.0)
                c_c = st.number_input("Available CGST Credit", min_value=0.0, value=40000.0, step=5000.0)
                c_s = st.number_input("Available SGST Credit", min_value=0.0, value=20000.0, step=5000.0)

        r88 = rule_88a_setoff(o_i, o_c, o_s, c_i, c_c, c_s)
        v88 = validate_rule_88a(r88)
        with r_col:
            m1, m2, m3, m4 = st.columns(4)
            m1.html(kpi_html("Output Liability", rupees(r88["total_output_tax"])))
            m2.html(kpi_html("ITC Utilized", rupees(r88["total_itc_utilized"]), None, ""))
            m3.html(kpi_html("Net Cash Payable", rupees(r88["cash_payable"]["total"]), None, "warn" if r88["cash_payable"]["total"] > 0 else "ok"))
            m4.html(kpi_html("Closing ITC Carry-Fwd", rupees(r88["closing_itc"]["total"])))

            with st.container(border=True):
                st.markdown("**Credit Discharge & Cash Settlement Breakdown**")
                st.altair_chart(build_rule88a_chart(r88, height=175), width="stretch", theme=None)

            st.html(rule88a_statement_html(r88, (o_i, o_c, o_s)))

            with st.expander("Rule 88A Balance Verification"):
                for chk in v88["checks"]:
                    st.write(chk)
            if st.button("Save Rule 88A Schedule", type="primary", key="save_88a", width="stretch"):
                rec = save("rule_88a_setoff", {"output": [o_i, o_c, o_s], "itc": [c_i, c_c, c_s]}, r88)
                st.success(f"Saved as Audit Record #{rec['id']}")

    with tab3:
        st.caption(
            "On-device RapidOCR (ONNX Runtime) extracts GSTIN, Invoice No, Date, Amount & HSN matches offline. Review all extracted values before saving."
        )
        o_left, o_right = st.columns([0.9, 1.1], gap="large")
        with o_left:
            with st.container(border=True):
                st.markdown("**Invoice Document Upload**")
                inv_file = st.file_uploader(
                    "Upload Scanned Bill / Invoice (PNG, JPG, PDF)",
                    type=["png", "jpg", "jpeg", "webp", "pdf"],
                    key="ocr_upload",
                )
                ocr_res = None
                if inv_file is not None:
                    with st.spinner("Running local ONNX OCR extraction..."):
                        raw_bytes = inv_file.getvalue()
                        if inv_file.name.lower().endswith(".pdf"):
                            ocr_res = scan_invoice_pdf(raw_bytes)
                            st.info(f"PDF loaded: `{inv_file.name}` ({len(raw_bytes) / 1024:.1f} KB)")
                        else:
                            st.image(raw_bytes, caption=inv_file.name, width=360)
                            ocr_res = scan_invoice_image(raw_bytes)

        with o_right:
            if ocr_res is None:
                st.html(skeleton_statement_html("Upload a GST tax invoice (PNG, JPG, PDF) on the left to extract GSTIN, Invoice No, Date, Amount, and HSN candidates offline via RapidOCR."))
            else:
                o1, o2, o3, o4 = st.columns(4)
                o1.html(kpi_html("OCR Confidence", f"{ocr_res['avg_confidence']}%", f"{ocr_res['latency_ms']} ms", "ok"))
                o2.html(kpi_html("Detected Amount", rupees(ocr_res["amount"]) if ocr_res["amount"] else "Not Found"))
                o3.html(kpi_html("Invoice Number", ocr_res["invoice_no"] or "N/A"))
                o4.html(kpi_html("Invoice Date", ocr_res["invoice_date"] or "N/A"))

                if ocr_res["gstins"]:
                    st.html(f'<div class="notice-ok"><strong>Detected GSTIN(s):</strong> {", ".join(html_lib.escape(g) for g in ocr_res["gstins"])}</div>')
                if ocr_res["parsed"]["candidates"]:
                    cand_txt = ", ".join(f"{c['code']} ({c['name']})" for c in ocr_res["parsed"]["candidates"][:3])
                    st.info(f"Matched HSN/SAC Candidates: {cand_txt}")

                with st.expander("Raw Extracted Invoice Text"):
                    st.text(ocr_res["raw_text"] or "(No readable text detected)")

                if st.button("Load Extracted Bill into GST Invoice Engine", type="primary", key="ocr_apply", width="stretch"):
                    st.session_state.gst_draft = ocr_res["parsed"]
                    if ocr_res["amount"]:
                        st.session_state.gst_draft["amount"] = ocr_res["amount"]
                    st.success("Loaded extracted fields into Tab 1 (`Invoice & Rate Engine`). Switch to Tab 1 to review & save.")

    render_filing_portals("gst")


def tax_workspace() -> None:
    page_header(
        "TAX ENGINES / INCOME TAX & HRA",
        "Income Tax & HRA Engine",
        "Old vs New Regime (Sec 115BAC), Section 87A rebate cliff & marginal relief, high-income surcharges (>₹50L), and Rule 2A HRA exemption.",
        chips=[("Sec 115BAC", False), ("87A Ceiling: ₹12L + ₹75k Std Ded", True)],
    )

    st.session_state.setdefault("tax_hra_input", 0.0)
    left, right = st.columns([0.82, 1.18], gap="large")

    with left:
        with st.container(border=True):
            st.markdown("**Income & Old-Regime Inputs**")
            r1a, r1b = st.columns(2)
            gross = r1a.number_input("Gross Income (INR)", min_value=0.0, value=1250000.0, step=25000.0)
            deductions = r1b.number_input("Ch VI-A Deductions", min_value=0.0, value=0.0, step=10000.0)
            r2a, r2b = st.columns(2)
            hra = r2a.number_input("Eligible HRA Exempt", min_value=0.0, step=10000.0, key="tax_hra_input")
            home = r2b.number_input("Home Loan u/s 24(b)", min_value=0.0, value=0.0, step=10000.0)

        with st.expander("HRA Exemption Calculator (Sec 10(13A) / Rule 2A)"):
            hc1, hc2 = st.columns(2)
            basic = hc1.number_input("Annual Basic Salary", min_value=0.0, value=600000.0, step=25000.0, key="hb")
            hra_rec = hc2.number_input("Actual HRA Received", min_value=0.0, value=240000.0, step=10000.0, key="hr")
            hr1, hr2 = st.columns(2, vertical_alignment="bottom")
            rent = hr1.number_input("Annual Rent Paid", min_value=0.0, value=240000.0, step=10000.0, key="rp")
            metro = hr2.checkbox("Metro City (50% basic)", value=True, key="mt")
            h = hra_exemption(basic, hra_rec, rent, metro)
            st.html(
                f'<div class="notice-ok"><strong>Exempt HRA:</strong> {rupees(h["exempt_hra"])} | '
                f'<strong>Taxable HRA:</strong> {rupees(h["taxable_hra"])}</div>'
            )
            st.button(
                "Apply Exempt HRA to Comparison",
                key="apply_hra_btn",
                on_click=_apply_exempt_hra,
                args=(h["exempt_hra"],),
                width="stretch",
            )

    new = income_tax(gross, "new")
    old = income_tax(gross, "old", deductions, hra, home)
    winner = "New Regime" if new["total_tax"] <= old["total_tax"] else "Old Regime"
    savings = abs(new["total_tax"] - old["total_tax"])

    with right:
        k1, k2, k3 = st.columns(3)
        eff_new = f"Eff. {(new['total_tax'] / gross * 100):.1f}%" if gross > 0 else "0.0%"
        eff_old = f"Eff. {(old['total_tax'] / gross * 100):.1f}%" if gross > 0 else "0.0%"
        k1.html(kpi_html("New Regime Net Tax", rupees(new["total_tax"]), eff_new))
        k2.html(kpi_html("Old Regime Net Tax", rupees(old["total_tax"]), eff_old))
        k3.html(kpi_html("Recommended Regime", winner, f"Saves {rupees(savings)}", "ok" if savings > 0 else ""))

        with st.container(border=True):
            st.markdown("**Regime Comparison Trajectory (Red Pin = Your Income)**")
            st.altair_chart(
                build_tax_curve_chart(user_gross=gross, deductions=deductions, hra=hra, home_loan=home, height=265),
                width="stretch",
                theme=None,
            )

        st.html(tax_statement_card_html(new, old, winner, savings))

        v_new = validate_income_tax(new)
        f_left, f_right = st.columns([1.45, 0.85], vertical_alignment="top")
        with f_left:
            with st.expander("Arithmetic Guardrails & Retrieved Statutes"):
                for chk in v_new["checks"]:
                    st.write(chk)
                for hit in search_hybrid("115BAC 87A marginal relief surcharge", top_k=2):
                    st.markdown(f"- **{hit['title']}**: {hit['snippet']}")
        with f_right:
            if st.button("Save Tax Calculation", type="primary", width="stretch"):
                record = save(
                    "personal_tax",
                    {"gross_income": gross, "deductions": deductions, "hra": hra, "home_loan": home},
                    {"new": new, "old": old, "winner": winner, "savings": savings},
                )
                st.success(f"Saved as Audit Record #{record['id']}")

    render_filing_portals("it")


def capital_gains_workspace() -> None:
    page_header(
        "TAX ENGINES / CAPITAL GAINS",
        "Capital Gains Calculator",
        "Post-Finance Act 2024/2025 rates: STCG 20% u/s 111A, LTCG Equity 12.5% above ₹1.25L u/s 112A, Property 12.5% u/s 112.",
        chips=[("STCG: 20%", False), ("LTCG: 12.5%", False), ("112A Exempt: ₹1.25L", True)],
    )
    left, right = st.columns([0.8, 1.2], gap="large")
    with left:
        with st.container(border=True):
            st.markdown("**Realized Gains Input**")
            stcg_eq = st.number_input("STCG Equity (Sec 111A) [20%]", min_value=0.0, value=50000.0, step=10000.0)
            ltcg_eq = st.number_input("LTCG Equity (Sec 112A) [12.5%]", min_value=0.0, value=250000.0, step=10000.0)
            ltcg_prop = st.number_input("LTCG Property / Gold (Sec 112) [12.5%]", min_value=0.0, value=0.0, step=50000.0)
            if st.button("Save Capital Gains Record", type="primary", key="cg_save", width="stretch"):
                res_s = capital_gains(stcg_eq, ltcg_eq, ltcg_prop)
                record = save("capital_gains", {"stcg_equity": stcg_eq, "ltcg_equity": ltcg_eq, "ltcg_property": ltcg_prop}, res_s)
                st.success(f"Saved as Audit Record #{record['id']}")

    res = capital_gains(stcg_eq, ltcg_eq, ltcg_prop)
    with right:
        m1, m2, m3, m4 = st.columns(4)
        m1.html(kpi_html("STCG Tax", rupees(res["stcg_tax"])))
        m2.html(kpi_html("LTCG Equity Tax", rupees(res["ltcg_equity_tax"])))
        m3.html(kpi_html("Sec 112A Exemption", rupees(res["ltcg_equity_exemption"]), None, "ok"))
        m4.html(kpi_html("Total Tax (incl. Cess)", rupees(res["total_capital_gains_tax"])))

        with st.container(border=True):
            used_pct = min(1.0, ltcg_eq / 125000.0) if ltcg_eq > 0 else 0.0
            st.markdown(f"**Section 112A Exemption Utilization ({rupees(res['ltcg_equity_exemption'])} / ₹1,25,000.00)**")
            st.progress(used_pct)

        st.html(capital_gains_statement_html(res))

    render_filing_portals("it")


def msme_workspace() -> None:
    page_header(
        "TAX ENGINES / MSME & TDS",
        "Presumptive Tax, Rule 86B & TDS",
        "Deterministic presumptive profit computation (44ADA/44AD), 1% Rule 86B cash compliance check, and TDS deduction estimator.",
    )
    t1, t2 = st.tabs(["Presumptive Tax & Rule 86B", "TDS Withholding Calculator"])

    with t1:
        c1, c2 = st.columns(2, gap="large")
        with c1:
            with st.container(border=True):
                st.markdown("**Section 44ADA — Professionals (50%)**")
                p_rec = st.number_input("Gross Receipts (up to ₹75L)", min_value=0.0, max_value=7500000.0, value=3500000.0, step=50000.0)
                ada = presumptive_44ada(p_rec)
                st.html(kpi_html("Deemed Taxable Profit (44ADA)", rupees(ada["taxable_profit"]), "50% Presumptive"))
        with c2:
            with st.container(border=True):
                st.markdown("**Section 44AD — Business (6% Digital / 8% Cash)**")
                b1, b2 = st.columns(2)
                d_to = b1.number_input("Digital Turnover (6%)", min_value=0.0, value=8000000.0, step=100000.0)
                c_to = b2.number_input("Cash Turnover (8%)", min_value=0.0, value=1000000.0, step=100000.0)
                ad = presumptive_44ad(d_to, c_to)
                st.html(kpi_html("Deemed Taxable Profit (44AD)", rupees(ad["total_profit"]), "6% / 8% Blended"))

        with st.container(border=True):
            st.markdown("**Rule 86B Compliance Check (> ₹50L monthly taxable supply)**")
            rc1, rc2 = st.columns(2)
            out_tax = rc1.number_input("Monthly Output GST (INR)", min_value=0.0, value=500000.0, step=10000.0)
            cash_paid = rc2.number_input("Cash Ledger Payment (INR)", min_value=0.0, value=6000.0, step=1000.0)
            r86 = rule_86b_check(out_tax, cash_paid)
            if r86["compliant"]:
                st.html(
                    f'<div class="notice-ok"><strong>Rule 86B Compliant:</strong> Minimum 1% cash threshold ({rupees(r86["minimum_cash_required"])}) met.</div>'
                )
            else:
                st.html(
                    f'<div class="notice-risk"><strong>Rule 86B Violation:</strong> Pay at least {rupees(r86["minimum_cash_required"])} via Electronic Cash Ledger.</div>'
                )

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
        tl, tr = st.columns([0.85, 1.15], gap="large")
        with tl:
            with st.container(border=True):
                st.markdown("**Payment & Section Selection**")
                chosen_sec = st.selectbox("TDS Statutory Section", list(sec_map))
                gross_pay = st.number_input("Gross Invoice / Payment Amount (INR)", min_value=0.0, value=100000.0, step=5000.0)
                tres = tds_estimate(gross_pay, sec_map[chosen_sec])
                if st.button("Save TDS Record", type="primary", key="tds_save", width="stretch"):
                    rec = save("tds_calculation", {"amount": gross_pay, "section": tres["section"]}, tres)
                    st.success(f"Saved as Audit Record #{rec['id']}")
        with tr:
            m1, m2, m3 = st.columns(3)
            m1.html(kpi_html("TDS Rate", f"{tres['tds_rate_pct']:.1f}%", tres["section"]))
            m2.html(kpi_html("TDS Deducted", rupees(tres["tds_deducted"])))
            m3.html(kpi_html("Net Payable to Vendor", rupees(tres["net_payable"]), None, "ok"))
            st.html(
                f'<div class="fin-stmt">'
                f'<div class="fin-stmt-head"><span class="fin-stmt-title">TDS WITHHOLDING SLIP · {html_lib.escape(tres["section"])}</span>'
                f'<span class="fin-badge fin-badge-info">{tres["tds_rate_pct"]:.1f}% RATE</span></div>'
                f'<table class="fin-table"><thead><tr><th>Component ({html_lib.escape(tres["description"])})</th><th class="num">Amount</th></tr></thead>'
                f'<tbody>'
                f'<tr><td>Gross Vendor Invoice</td><td class="num">{rupees(tres["gross_payment"])}</td></tr>'
                f'<tr><td>Tax Deducted at Source (TDS)</td><td class="num">-{rupees(tres["tds_deducted"])}</td></tr>'
                f'<tr class="fin-total"><td>Net Remittance to Vendor</td><td class="num">{rupees(tres["net_payable"])}</td></tr>'
                f'</tbody></table></div>'
            )

    render_filing_portals("all")


def emi_workspace() -> None:
    page_header(
        "TAX ENGINES / LOAN AMORTIZATION",
        "Loan Amortization Calculator",
        "Exact reducing-balance Decimal EMI computation with year-by-year principal and interest amortization schedule.",
    )
    left, right = st.columns([0.75, 1.25], gap="large")
    with left:
        with st.container(border=True):
            st.markdown("**Facility Terms**")
            principal = st.number_input("Loan Principal (INR)", min_value=0.0, value=5000000.0, step=100000.0)
            rate = st.number_input("Annual Interest Rate (%)", min_value=0.0, max_value=30.0, value=8.5, step=0.25)
            tenure = st.number_input("Tenure (Months)", min_value=1, max_value=360, value=240, step=12)
            res = emi(principal, rate, tenure)
            if st.button("Save Loan Schedule", type="primary", key="emi_save", width="stretch"):
                record = save("emi_calculation", {"principal": principal, "rate": rate, "tenure": tenure}, res)
                st.success(f"Saved as Audit Record #{record['id']}")
    with right:
        m1, m2, m3 = st.columns(3)
        m1.html(kpi_html("Monthly EMI", rupees(res["monthly_emi"])))
        m2.html(kpi_html("Total Interest", rupees(res["total_interest"])))
        m3.html(kpi_html("Total Payment", rupees(res["total_payment"])))
        with st.container(border=True):
            st.markdown("**Annual Principal vs Interest Amortization Curve**")
            st.altair_chart(build_emi_schedule_chart(principal, rate, int(tenure), res["monthly_emi"], height=245), width="stretch", theme=None)


def reconciliation_workspace() -> None:
    page_header(
        "CONTROLS / GSTR-2B RECONCILIATION",
        "GSTR-2B Reconciliation & Tally XML",
        "Cross-verify purchase registers against GSTR-2B, isolate Section 17(5) blocked credits, inspect discrepancies, and export Tally XML.",
    )
    with st.container(border=True):
        h_left, h_right = st.columns([1.8, 1.0], vertical_alignment="center")
        h_left.markdown("**Invoice Register & GSTR-2B Sources**")
        use_demo = h_right.checkbox("Use built-in sample dataset (`demo_data/`)", value=True)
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

        def row_status(r: pd.Series) -> str:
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
        missing_amt = float(merged.loc[(merged.status != "Matched") & (~merged.itc_blocked), "tax_amount_purchase"].sum())
        missing_cnt = int((merged.status != "Matched").sum())

        m1, m2, m3 = st.columns(3)
        m1.html(kpi_html("Claimable Eligible ITC", rupees(eligible_itc), "Matched & Eligible", "ok"))
        m2.html(kpi_html("Blocked Credit u/s 17(5)", rupees(blocked_amt), "Disallowed u/s 17(5)", "risk" if blocked_amt > 0 else "ok"))
        m3.html(kpi_html("Unmatched / Mismatch", str(missing_cnt), f"Exposure {rupees(missing_amt)}", "warn" if missing_cnt > 0 else "ok"))

        with st.container(border=True):
            st.markdown("**GST ITC Exposure Breakdown**")
            st.altair_chart(build_recon_exposure_chart(eligible_itc, blocked_amt, missing_amt, height=115), width="stretch", theme=None)

        tb_filter, tb_csv, tb_xml = st.columns([2.2, 0.9, 0.9], vertical_alignment="center")
        with tb_filter:
            status_filter = st.radio(
                "Filter Reconciliation Status",
                ["All", "Matched", "Amount Mismatch", "Missing in GSTR-2B", "Blocked u/s 17(5)"],
                horizontal=True,
                label_visibility="collapsed",
            )
        tb_csv.download_button("Export CSV", merged.to_csv(index=False), "finai_gstr2b_reconciliation.csv", "text/csv", width="stretch")
        tb_xml.download_button("Export Tally XML", _build_tally_xml(merged), "finai_tally_recon.xml", "application/xml", width="stretch")

        view_df = merged.copy()
        if status_filter == "Blocked u/s 17(5)":
            view_df = view_df[view_df["itc_blocked"]]
        elif status_filter != "All":
            view_df = view_df[view_df["status"] == status_filter]

        st.dataframe(
            view_df,
            width="stretch",
            hide_index=True,
            column_config={
                "tax_amount_purchase": st.column_config.NumberColumn("Purchase Tax", format="₹%,.2f"),
                "tax_amount_2b": st.column_config.NumberColumn("GSTR-2B Tax", format="₹%,.2f"),
                "tax_variance": st.column_config.NumberColumn("Variance", format="₹%,.2f"),
                "itc_blocked": st.column_config.CheckboxColumn("17(5) Blocked"),
            },
        )

    render_filing_portals("gst")


def knowledge_workspace() -> None:
    rstats = rag_stats()
    page_header(
        "CONTROLS / KNOWLEDGE BASE",
        "Legal Knowledge Base & Corpus Manager",
        "Inspect indexed public documents, tune structural/vector retrieval weights, compare unweighted vs hybrid modes, and upload new statutory PDFs.",
        chips=[
            (f"Statutes: {rstats['curated_statutes']}", False),
            (f"Public PDFs: {rstats['public_files']}", False),
            (f"Vectors: {rstats['vector_count']}", True),
        ],
    )
    m1, m2, m3, m4 = st.columns(4)
    m1.html(kpi_html("Total Indexed Chunks", str(rstats["total_chunks"])))
    m2.html(kpi_html("Curated Statutes", str(rstats["curated_statutes"]), "Statutory Rules"))
    m3.html(kpi_html("Public / Custom Files", str(rstats["public_files"]), "rag_docs/ Folder"))
    m4.html(kpi_html("Vector Embeddings", str(rstats["vector_count"]), rstats["vector_model"]))

    st.markdown("<div style='height:0.45rem'></div>", unsafe_allow_html=True)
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
                        st.html(
                            f'<div class="verify-strip">'
                            f'<span class="v-pill v-pill-rag">SCORE: {m["score"]}</span>'
                            f'<span class="v-pill v-pill-det">VECTOR COSINE: {m["vector_score"]}</span>'
                            f'<span class="v-pill">LEXICAL: {m["lexical_score"]}</span>'
                            f'<span class="v-pill">{html_lib.escape(str(m["ay"]))}</span>'
                            f'</div>'
                        )
                        st.write(m["content"])
                        st.caption(f"Source: {m['url']}")

    with t_docs:
        reg = list_documents()
        col_files, col_actions = st.columns([1.45, 1.0], gap="large")
        with col_files:
            with st.container(border=True):
                st.markdown("**Public & Uploaded Corpus (`rag_docs/`)**")
                if reg["files"]:
                    st.dataframe(
                        pd.DataFrame(reg["files"]),
                        width="stretch",
                        hide_index=True,
                        column_config={
                            "Size (KB)": st.column_config.NumberColumn("Size (KB)", format="%.1f KB"),
                            "Chunks Indexed": st.column_config.NumberColumn("Chunks", format="%d"),
                        },
                    )
                else:
                    st.info("No external files found in `rag_docs/`.")

                uploaded_doc = st.file_uploader("Upload PDF / TXT / MD into Offline Vector Store", type=["pdf", "txt", "md"])
                if uploaded_doc is not None:
                    RAG_DOCS_DIR.mkdir(exist_ok=True)
                    (RAG_DOCS_DIR / uploaded_doc.name).write_bytes(uploaded_doc.getvalue())
                    info = ensure_indexed(force=True, build_vectors=True)
                    st.success(f"Indexed `{uploaded_doc.name}` ({info['total_chunks']} chunks, {info['vector_count']} vectors).")

        with col_actions:
            with st.container(border=True):
                st.markdown("**Index & Corpus Operations**")
                st.altair_chart(build_corpus_chart(reg, height=195), width="stretch", theme=None)
                b1, b2 = st.columns(2)
                if b1.button("Rebuild Vector Index", type="primary", width="stretch"):
                    with st.spinner("Re-indexing text chunks & ONNX vectors..."):
                        info = ensure_indexed(force=True, build_vectors=True)
                    st.success(f"Re-indexed {info['total_chunks']} chunks & {info['vector_count']} vectors.")
                if b2.button("Sync Govt Portals", width="stretch"):
                    with st.spinner("Downloading CBIC / Income Tax portal updates..."):
                        cnt, errs = refresh_legal_sources()
                    st.success(f"Synced {cnt} official portal source(s).")
                    for e in errs:
                        st.warning(e)

                file_names = [f["Document"] for f in reg["files"]]
                if file_names:
                    del_target = st.selectbox("Select Public/Uploaded File to Remove", file_names)
                    if st.button("Remove Selected File", width="stretch"):
                        if delete_document(del_target):
                            st.success(f"Removed `{del_target}` and updated index.")
                            st.rerun()

        st.markdown(f"**Curated Statutory Instruments ({len(reg['statutes'])} Primary Clauses)**")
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
            cols = st.columns(3, gap="medium")
            for col, (mode_name, hits) in zip(cols, comp.items()):
                with col:
                    st.markdown(f"**{mode_name}**")
                    for rank, h in enumerate(hits, 1):
                        with st.container(border=True):
                            st.html(
                                f'<div class="ablation-rank">#{rank} <span style="font-size:0.72rem;color:#64748B;">· {html_lib.escape(h["doc_id"])}</span></div>'
                            )
                            st.markdown(f"**{h['title'][:70]}**")
                            st.html(
                                f'<div class="verify-strip">'
                                f'<span class="v-pill v-pill-rag">Score: {h["score"]}</span>'
                                f'<span class="v-pill">Vec: {h["vector_score"]}</span>'
                                f'</div>'
                            )


def audit_workspace() -> None:
    chain_pre = verify_chain()
    page_header(
        "CONTROLS / AUDIT LEDGER",
        "SHA-256 Audit Ledger",
        "Append-only SQLite compliance ledger chaining every computation to its predecessor block hash from GENESIS.",
        chips=[
            (f"Total Blocks: {chain_pre['total_records']}", False),
            ("Chain Verified" if chain_pre["valid"] else "Tamper Alert", "ok" if chain_pre["valid"] else "risk"),
        ],
    )

    records = history()
    summary_rows = [
        {
            "ID": r["id"],
            "Timestamp (UTC)": r["created_at"][:19].replace("T", " "),
            "Engine Type": r["kind"],
            "Block Hash": r["audit_hash"][:16] + "...",
            "Previous Hash": r["previous_hash"][:16] + ("..." if r["previous_hash"] != "GENESIS" else ""),
        }
        for r in records
    ]
    summary_df = pd.DataFrame(summary_rows)
    kinds = ["All Engines"] + sorted({r["kind"] for r in records})

    tb1, tb2, tb3, tb4 = st.columns([1.2, 0.85, 0.85, 1.1], vertical_alignment="bottom")
    if tb1.button("Verify SHA-256 Chain", type="primary", width="stretch"):
        st.session_state.audit_verify_msg = verify_chain()
    if records:
        tb2.download_button("Export JSON", json.dumps(records, indent=2), "finai_audit_ledger.json", "application/json", width="stretch")
        tb3.download_button("Export CSV", summary_df.to_csv(index=False), "finai_audit_summary.csv", "text/csv", width="stretch")
    else:
        tb2.button("Export JSON", disabled=True, width="stretch")
        tb3.button("Export CSV", disabled=True, width="stretch")
    sel_kind = tb4.selectbox("Filter Engine Type", kinds)

    v_res = st.session_state.get("audit_verify_msg") or chain_pre
    head_txt = (
        f"Record #{records[0]['id']} · {records[0]['audit_hash'][:24]}..."
        if records else "No blocks recorded yet"
    )
    status_banner = (
        f'<div class="notice-ok"><strong>Chain Integrity:</strong> {html_lib.escape(v_res["message"])}</div>'
        if v_res["valid"]
        else f'<div class="notice-risk"><strong>Tamper Alert:</strong> {html_lib.escape(v_res["message"])}</div>'
    )
    head_banner = f'<div class="notice-ok" style="border-left-color:#1D4ED8;background:#F8FAFC;color:#0F172A;"><strong>Head Block Hash:</strong> <code>{html_lib.escape(head_txt)}</code></div>'
    st.html(f'<div class="notice-pair">{status_banner}{head_banner}</div>')

    if not records:
        st.info("No audit records saved yet.")
        return

    filtered_records = records if sel_kind == "All Engines" else [r for r in records if r["kind"] == sel_kind]
    filtered_df = summary_df if sel_kind == "All Engines" else summary_df[summary_df["Engine Type"] == sel_kind].reset_index(drop=True)

    m_col, d_col = st.columns([1.15, 0.85], gap="large")
    with m_col:
        with st.container(border=True):
            st.markdown("**Ledger Blocks (Click any row to inspect SHA-256 proof)**")
            event = st.dataframe(
                filtered_df,
                width="stretch",
                hide_index=True,
                on_select="rerun",
                selection_mode="single-row",
                key="audit_master_tbl",
            )
    sel_indices = getattr(getattr(event, "selection", None), "rows", [])
    chosen_idx = sel_indices[0] if sel_indices and sel_indices[0] < len(filtered_records) else 0
    chosen_rec = filtered_records[chosen_idx]

    with d_col:
        with st.container(border=True, key="audit_sticky"):
            st.markdown(f"**Block Inspector · Record #{chosen_rec['id']}**")
            st.caption(f"Engine: `{chosen_rec['kind']}` · UTC `{chosen_rec['created_at'][:19].replace('T', ' ')}`")
            st.html(
                f'<div class="audit-hash-box">'
                f'<strong>BLOCK:</strong> {html_lib.escape(chosen_rec["audit_hash"])}<br>'
                f'<strong>PREV :</strong> {html_lib.escape(chosen_rec["previous_hash"])}'
                f'</div>'
            )
            t_in, t_out = st.tabs(["Inputs Payload", "Verified Outputs"])
            with t_in:
                st.json(json.loads(chosen_rec["input_json"]))
            with t_out:
                st.json(json.loads(chosen_rec["result_json"]))


# ==================== ROUTING ====================

WORKSPACE_SPECS = [
    ("Overview", "overview", overview_workspace),
    ("Advisory Chat (RAG)", "advisory-chat", chatbot_workspace),
    ("CA Consultation", "ca-consultation", copilot_workspace),
    ("GST & Rule 88A", "gst-rule-88a", gst_workspace),
    ("Income Tax & HRA", "income-tax-hra", tax_workspace),
    ("Capital Gains", "capital-gains", capital_gains_workspace),
    ("MSME & TDS", "msme-tds", msme_workspace),
    ("Loan Amortization", "loan-amortization", emi_workspace),
    ("GSTR-2B Reconciliation", "gstr-2b-reconciliation", reconciliation_workspace),
    ("Knowledge Base & Vectors", "knowledge-base", knowledge_workspace),
    ("Audit Ledger", "audit-ledger", audit_workspace),
]

PAGES = {
    title: st.Page(fn, title=title, url_path=slug, default=(i == 0))
    for i, (title, slug, fn) in enumerate(WORKSPACE_SPECS)
}

current_page = st.navigation(list(PAGES.values()), position="hidden")

pending_target = st.session_state.pop("_pending_nav", None)
if pending_target and pending_target in PAGES and pending_target != current_page.title:
    st.switch_page(PAGES[pending_target])

st.html(THEME_CSS)
sidebar(current_page.title, PAGES)
current_page.run()
