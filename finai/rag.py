"""Offline Hybrid Vector + Weighted Lexical RAG Engine for FinAI.

Combines:
1. Curated primary Indian Tax & GST statutory instruments (Income Tax Act 1961/2025,
   Union Budget 2025-26 & 2026-27, GST 2.0 56th/57th Council, CGST Act, Rule 88A/86B, SC rulings).
2. Auto-ingested public & custom documents in `rag_docs/` (PDF, TXT, MD).
3. True Hybrid Scoring:
   - Paper Eq.(1) Weighted Lexical Scoring: w_body*N_body + w_header*N_header + w_tag*N_tag + exact section phrase boost
   - Dense Neural Vector Cosine Similarity via local ONNX `BAAI/bge-small-en-v1.5` (`fastembed`) stored in SQLite BLOBs
   - Sublinear TF-IDF Cosine Fallback + Financial Synonym Expansion
"""
from __future__ import annotations

import math
import os
import re
import sqlite3
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np

from finai.storage import DB_PATH

os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")

ROOT_DIR = Path(__file__).resolve().parent.parent
RAG_DOCS_DIR = ROOT_DIR / "rag_docs"
VECTOR_CACHE_DIR = ROOT_DIR / ".vector_cache"
EMBED_MODEL_NAME = "BAAI/bge-small-en-v1.5"

STOPWORDS = {
    "what", "are", "the", "and", "under", "is", "for", "in", "of", "how", "did", "does",
    "to", "on", "an", "can", "i", "my", "if", "with", "do", "a", "we", "it", "by", "or",
    "this", "that", "from", "as", "at", "be", "will", "should", "pay", "get", "much",
    "me", "tell", "about", "explain", "when", "which", "who", "whom", "whose",
}

SYNONYM_MAP = {
    "car": ["motor", "vehicle", "17(5)(a)", "passenger"],
    "suv": ["motor", "vehicle", "17(5)(a)", "passenger"],
    "dinner": ["food", "catering", "restaurant", "17(5)(b)"],
    "meal": ["food", "catering", "restaurant", "17(5)(b)"],
    "meals": ["food", "catering", "restaurant", "17(5)(b)"],
    "restaurant": ["food", "catering", "17(5)(b)"],
    "rent": ["hra", "10(13a)", "residential"],
    "salary": ["115bac", "standard", "deduction", "75000", "87a"],
    "breaks": ["deduction", "exemption", "rebate"],
    "break": ["deduction", "exemption", "rebate"],
    "shares": ["equity", "stcg", "ltcg", "111a", "112a"],
    "stocks": ["equity", "stcg", "ltcg", "111a", "112a"],
    "stock": ["equity", "stcg", "ltcg", "111a", "112a"],
    "mall": ["safari", "retreats", "plant", "17(5)(d)", "immovable"],
    "building": ["safari", "retreats", "construction", "17(5)(d)"],
    "mistake": ["rectification", "bharti", "airtel", "gstr-3b", "39(9)"],
    "fix": ["rectification", "bharti", "airtel", "gstr-3b"],
    "error": ["rectification", "bharti", "airtel", "gstr-3b"],
    "gstr3b": ["gstr-3b", "gstr", "3b", "rectification"],
    "gstr2b": ["gstr-2b", "gstr", "2b", "section", "16"],
    "cement": ["gst", "2.0", "18", "2523", "56th"],
    "insurance": ["9971", "exempt", "80d", "gst", "2.0"],
    "setoff": ["rule", "88a", "igst", "cgst", "sgst", "circular", "98"],
    "set-off": ["rule", "88a", "igst", "cgst", "sgst", "circular", "98"],
    "ppf": ["80c", "provident", "deduction"],
    "provident": ["80c", "ppf", "epf", "deduction"],
    "deduct": ["80c", "deduction"],
    "surcharge": ["50", "lakh", "crore", "25", "marginal", "relief"],
    "buyback": ["capital", "gains", "budget", "2026"],
    "freelancer": ["44ada", "presumptive", "50", "75"],
    "tds": ["194c", "194j", "194i", "deduction"],
}

STATUTORY_CORPUS: list[dict[str, str]] = [
    {
        "doc_id": "DOC_01",
        "section_header": "Section 115BAC - Default New Tax Regime Slabs and Progressive Tax Rates",
        "act_title": "Income Tax Act, 1961 / Income Tax Act, 2025 (Budget 2025-26 & 2026-27)",
        "topic_tags": "section 115bac new tax regime slabs income tax rates standard deduction 75000 default regime 4 lakh 8 lakh 12 lakh",
        "ay": "AY 2025-26 / 2026-27",
        "source_url": "https://www.incometax.gov.in",
        "body_text": (
            "Under Section 115BAC (New Tax Regime), revised slabs are: 0-4L Nil, 4L-8L 5%, 8L-12L 10%, 12L-16L 15%, "
            "16L-20L 20%, 20L-24L 25%, above 24L 30%. Salaried individuals get a Standard Deduction of Rs 75,000 "
            "(vs Rs 50,000 in Old Regime). Chapter VI-A deductions (80C, 80D, HRA, Sec 24b self-occupied home loan interest) "
            "are disallowed in the default New Tax Regime."
        ),
    },
    {
        "doc_id": "DOC_02",
        "section_header": "Section 87A - Statutory Tax Rebate (Rs 12 Lakh) and Marginal Relief",
        "act_title": "Income Tax Act, 1961 / Finance Act 2025 / Income Tax Act, 2025",
        "topic_tags": "section 87a tax rebate marginal relief zero tax threshold 12 lakh 12.75 lakh 7 lakh new regime old regime",
        "ay": "AY 2025-26 / 2026-27",
        "source_url": "https://pib.gov.in",
        "body_text": (
            "Under the New Tax Regime, resident individuals with net taxable income up to Rs 12,00,000 receive full Section 87A "
            "rebate up to Rs 60,000, making income tax Nil (effectively Rs 12,75,000 gross salary after Rs 75,000 standard deduction; "
            "excluding special rate incomes like capital gains). Under Old Regime, 87A rebate applies up to Rs 5,00,000 taxable income. "
            "Marginal relief caps tax before 4% cess so it does not exceed income exceeding Rs 12,00,000."
        ),
    },
    {
        "doc_id": "DOC_03",
        "section_header": "Section 80C - Deductions for Provident Fund (PPF/EPF), Life Insurance & ELSS",
        "act_title": "Income Tax Act (Old Regime)",
        "topic_tags": "section 80c deduction ppf epf provident fund life insurance premium elss tuition fees old tax regime 1.5 lakh",
        "ay": "AY 2025-26 / 2026-27",
        "source_url": "https://www.incometax.gov.in",
        "body_text": (
            "Section 80C allows a deduction up to Rs 1,50,000 under the Old Tax Regime for EPF, PPF, LIC premiums, ELSS mutual funds, "
            "NSC, and home loan principal repayment. Section 80C is NOT available under the default New Tax Regime (Section 115BAC)."
        ),
    },
    {
        "doc_id": "DOC_04",
        "section_header": "Section 80D - Deduction for Medical and Health Insurance Premiums",
        "act_title": "Income Tax Act (Old Regime)",
        "topic_tags": "section 80d health insurance medical insurance premium senior citizen preventive health checkup 25000 50000",
        "ay": "AY 2025-26 / 2026-27",
        "source_url": "https://www.incometax.gov.in",
        "body_text": (
            "Section 80D allows Old Regime deductions for health insurance premiums for self/family (up to Rs 25,000, or Rs 50,000 for "
            "senior citizens) and parents (additional Rs 25,000, or Rs 50,000 if senior citizens), including Rs 5,000 preventive checkup."
        ),
    },
    {
        "doc_id": "DOC_05",
        "section_header": "Section 24(b) and Section 10(13A) - Housing Loan Interest and House Rent Allowance (HRA)",
        "act_title": "Income Tax Act (Old Regime)",
        "topic_tags": "section 24b home loan interest self occupied property hra exemption section 10 13a rent paid metro 2 lakh",
        "ay": "AY 2025-26 / 2026-27",
        "source_url": "https://www.incometax.gov.in",
        "body_text": (
            "Section 24(b) allows up to Rs 2,00,000 home loan interest deduction for self-occupied property under the Old Tax Regime. "
            "Section 10(13A) read with Rule 2A calculates HRA exemption as minimum of: (a) actual HRA received, (b) 50% of basic salary "
            "in metro cities (40% in non-metros), and (c) actual rent paid minus 10% of basic salary."
        ),
    },
    {
        "doc_id": "DOC_06",
        "section_header": "Capital Gains (Sections 111A & 112A) and Presumptive Taxation (44AD & 44ADA)",
        "act_title": "Finance (No. 2) Act, 2024 / Income Tax Act",
        "topic_tags": "finance act 2024 stcg 20 percent ltcg 12.5 percent 1.25 lakh section 111a 112a presumptive tax 44ad 44ada freelancer",
        "ay": "AY 2025-26 / 2026-27",
        "source_url": "https://www.indiabudget.gov.in",
        "body_text": (
            "Short-Term Capital Gains (STCG) on listed equity under Section 111A are taxed at 20%. Long-Term Capital Gains (LTCG) on equity "
            "under Section 112A are taxed at 12.5% above an annual exemption of Rs 1,25,000. Real estate/gold LTCG under Section 112 is 12.5%. "
            "Section 44ADA allows 50% presumptive profit for professionals up to Rs 75 lakh receipts; Section 44AD allows 6% digital / 8% cash "
            "presumptive profit for small businesses up to Rs 3 crore."
        ),
    },
    {
        "doc_id": "DOC_07",
        "section_header": "Section 16 CGST Act - Four Cumulative Conditions for Input Tax Credit (ITC)",
        "act_title": "Central Goods and Services Tax (CGST) Act, 2017",
        "topic_tags": "section 16 cgst act input tax credit itc eligibility four conditions gstr 2b invoice receipt tax paid",
        "ay": "FY 2024-25 / 2025-26 / 2026-27",
        "source_url": "https://cbic-gst.gov.in",
        "body_text": (
            "Under Section 16(2) of the CGST Act, 2017, ITC requires four cumulative conditions: (a) possession of a valid tax invoice/debit note, "
            "(b) actual receipt of goods or services, (c) tax actually paid by supplier to the Government, and (d) return furnished under Section 39 "
            "with invoice reflected in Form GSTR-2B."
        ),
    },
    {
        "doc_id": "DOC_08",
        "section_header": "Section 17(5) CGST Act - Blocked Input Tax Credits (Motor Vehicles, Food, Gifts)",
        "act_title": "Central Goods and Services Tax (CGST) Act, 2017",
        "topic_tags": "section 17 5 blocked credit motor vehicle car suv food beverages outdoor catering restaurant club health insurance gift",
        "ay": "FY 2024-25 / 2025-26 / 2026-27",
        "source_url": "https://cbic-gst.gov.in",
        "body_text": (
            "Section 17(5) explicitly blocks Input Tax Credit even for business expenses: Section 17(5)(a) blocks passenger motor vehicles "
            "(seating <=13 persons); Section 17(5)(b)(i) blocks food, beverages, restaurant bills and outdoor catering; Section 17(5)(b)(ii) blocks "
            "health/fitness and club memberships; Section 17(5)(b)(iii) blocks rent-a-cab/travel; Section 17(5)(h) blocks goods lost, stolen, "
            "destroyed, free samples, or corporate gifts."
        ),
    },
    {
        "doc_id": "DOC_09",
        "section_header": "Section 31 and Rule 86B - Tax Invoices and 1% Minimum Cash GST Payment",
        "act_title": "CGST Act, 2017 & CGST Rules, 2017",
        "topic_tags": "section 31 tax invoice hsn sac code rule 86b 1 percent cash payment electronic credit ledger 50 lakh turnover",
        "ay": "FY 2024-25 / 2025-26 / 2026-27",
        "source_url": "https://cbic-gst.gov.in",
        "body_text": (
            "Section 31 mandates issuing a tax invoice with supplier GSTIN, HSN/SAC code, taxable value, and CGST/SGST/IGST breakup. "
            "Under Rule 86B, if monthly taxable supply value exceeds Rs 50 lakh, a registered taxpayer cannot discharge more than 99% of "
            "output tax liability via electronic credit ledger (at least 1% must be paid in cash)."
        ),
    },
    {
        "doc_id": "DOC_10",
        "section_header": "CBIC Circular No. 186/18/2022-GST - Entity-Based E-Invoicing Exemptions",
        "act_title": "CBIC Circulars, Ministry of Finance",
        "topic_tags": "cbic circular 186 18 2022 gst e-invoicing exemption entity based aggregate turnover gstr 1",
        "ay": "FY 2024-25 / 2025-26 / 2026-27",
        "source_url": "https://cbic-gst.gov.in",
        "body_text": (
            "CBIC Circular No. 186/18/2022-GST clarifies that e-invoicing exemption under Notification No. 13/2020-Central Tax applies "
            "to the exempted entity as a whole (such as banks, insurers, NBFCs, and GTAs), not just specific transaction categories."
        ),
    },
    {
        "doc_id": "DOC_11",
        "section_header": "Supreme Court - Safari Retreats Pvt. Ltd. (Section 17(5)(d) Functionality Test)",
        "act_title": "Supreme Court of India Precedent (2024)",
        "topic_tags": "safari retreats supreme court section 17 5 d immovable property construction mall commercial lease functionality test plant",
        "ay": "FY 2024-25 / 2025-26",
        "source_url": "https://cbic-gst.gov.in",
        "body_text": (
            "In Chief Commissioner of CGST v. Safari Retreats Pvt. Ltd. (2024), the Supreme Court distinguished 'plant or machinery' from "
            "'plant and machinery' under Section 17(5)(d), holding that whether a commercial mall/building constructed for leasing qualifies "
            "as a 'plant' eligible for ITC depends on the case-by-case functionality test."
        ),
    },
    {
        "doc_id": "DOC_12",
        "section_header": "Supreme Court - Bharti Airtel Ltd. (Form GSTR-3B Error Rectification)",
        "act_title": "Supreme Court of India Precedent (2022)",
        "topic_tags": "bharti airtel supreme court gstr 3b rectification error correction circular 26 26 2017 section 39",
        "ay": "FY 2024-25 / 2025-26 / 2026-27",
        "source_url": "https://cbic-gst.gov.in",
        "body_text": (
            "In Union of India v. Bharti Airtel Ltd., (2022) 4 SCC 328, the Supreme Court held that a taxpayer cannot unilaterally revise "
            "an already-filed Form GSTR-3B for an earlier tax period; omitted ITC or errors must be rectified in a subsequent return period "
            "within the statutory time limit under Section 39(9)."
        ),
    },
    {
        "doc_id": "DOC_13",
        "section_header": "Income Tax Act, 2025 (Effective April 1, 2026) - Unified Tax Year & Simplification",
        "act_title": "Income Tax Act, 2025 (Ministry of Finance)",
        "topic_tags": "income tax act 2025 april 1 2026 tax year simplified sections replacement 1961 act",
        "ay": "Tax Year 2026-27",
        "source_url": "https://www.incometax.gov.in",
        "body_text": (
            "The Income Tax Act, 2025 came into effect on April 1, 2026, replacing the legacy Income Tax Act, 1961. It introduces a unified "
            "'Tax Year' concept replacing Assessment Year/Previous Year confusion, significantly condenses statutory sections, and rationalizes "
            "penalties and compliance forms while retaining the New Tax Regime slab structure."
        ),
    },
    {
        "doc_id": "DOC_14",
        "section_header": "High-Income Surcharge Rates & Marginal Relief (50L, 1Cr, 2Cr, 5Cr)",
        "act_title": "Finance Act 2025 / Finance Bill 2026",
        "topic_tags": "surcharge 50 lakh 1 crore 2 crore 5 crore 10 percent 15 percent 25 percent cap marginal relief cess 4 percent",
        "ay": "AY 2025-26 / 2026-27",
        "source_url": "https://www.indiabudget.gov.in",
        "body_text": (
            "Surcharge on income tax applies above Rs 50 lakh: 10% (Rs 50L-1Cr), 15% (Rs 1Cr-2Cr), 25% (above Rs 2Cr, capped at 25% under "
            "New Tax Regime; 37% above Rs 5Cr under Old Regime). Surcharge on equity capital gains (Sec 111A/112A/112) and dividends is capped "
            "at 15%. Surcharge marginal relief prevents tax+surcharge hike from exceeding incremental income above each threshold. 4% Cess applies on tax + surcharge."
        ),
    },
    {
        "doc_id": "DOC_15",
        "section_header": "Union Budget 2026-27 Updates - Share Buybacks, LRS TCS (2%), & STT",
        "act_title": "Finance Bill, 2026 (Union Budget 2026-27)",
        "topic_tags": "budget 2026 finance bill share buyback capital gains lrs tcs 2 percent education medical stt futures 0.05",
        "ay": "Tax Year 2026-27",
        "source_url": "https://www.indiabudget.gov.in",
        "body_text": (
            "Key Union Budget 2026-27 direct tax updates: share buybacks are taxed under Capital Gains for shareholders; TCS under the "
            "Liberalised Remittance Scheme (LRS) for education and medical treatment and scrap/minerals is rationalized to 2%; Securities "
            "Transaction Tax (STT) on futures contracts is revised to 0.05%."
        ),
    },
    {
        "doc_id": "DOC_16",
        "section_header": "GST 2.0 Rate Rationalization (56th GST Council, Effective Sept 22, 2025)",
        "act_title": "56th GST Council / CBIC Rate Notifications (2025)",
        "topic_tags": "gst 2.0 56th council september 22 2025 rate rationalization 5 percent 18 percent 40 percent cement ac small car soap insurance laptop forward reverse",
        "ay": "FY 2025-26 / 2026-27",
        "source_url": "https://pib.gov.in",
        "body_text": (
            "Under GST 2.0 effective September 22, 2025: India shifted toward two core slabs (5% merit, 18% standard) plus 0% Exempt and "
            "a 40% special sin/luxury rate. Cement, air conditioners, TVs, and small cars (<=1200cc) dropped from 28% to 18%. Soap, toothpaste, "
            "butter, ghee, and cheese moved to 5%; paneer, UHT milk, pencils, and individual life/health insurance policies became 0% Exempt. "
            "Aerated/caffeinated drinks and luxury vehicles (>350cc) moved to 40%. Laptops & IT services remain 18%."
        ),
    },
    {
        "doc_id": "DOC_17",
        "section_header": "57th GST Council Process Reforms (October 2026) - Prosecution & SME Relief",
        "act_title": "57th GST Council Meeting Press Release (2026)",
        "topic_tags": "57th gst council october 2026 prosecution threshold 5 crore penalty 10000 ecommerce registration small business",
        "ay": "FY 2026-27",
        "source_url": "https://pib.gov.in",
        "body_text": (
            "The 57th GST Council (October 2026) approved Next-Gen compliance reforms: raised the GST prosecution threshold from Rs 1 crore "
            "to Rs 5 crore, lowered general penalty from Rs 25,000 to Rs 10,000, simplified GST registration for small e-commerce sellers, "
            "accelerated refunds, and approved an optional simplified scheme for small consumer-facing businesses up to Rs 5 crore turnover."
        ),
    },
    {
        "doc_id": "DOC_18",
        "section_header": "Rule 88A & Circular 98/17/2019-GST - ITC Set-Off Hierarchy (IGST, CGST, SGST)",
        "act_title": "CGST Rules, 2017 & CBIC Circular 98/17/2019-GST",
        "topic_tags": "rule 88a section 49a 49b circular 98 17 2019 itc utilization setoff order igst cgst sgst",
        "ay": "FY 2024-25 / 2025-26 / 2026-27",
        "source_url": "https://cbic-gst.gov.in",
        "body_text": (
            "Rule 88A read with Section 49A and Circular 98/17/2019-GST mandates: (1) IGST ITC must be exhausted completely first—against "
            "IGST liability, then against CGST and SGST in any order/proportion; (2) CGST ITC sets off CGST then IGST (never SGST); "
            "(3) SGST ITC sets off SGST then IGST (never CGST)."
        ),
    },
    {
        "doc_id": "DOC_19",
        "section_header": "GST Registration, Tax Audit & E-Invoicing Thresholds (Sec 22, 44AB)",
        "act_title": "CGST Act, 2017 & Income Tax Act",
        "topic_tags": "gst registration threshold 20 lakh 40 lakh tax audit 44ab 1 crore e-invoicing 5 crore advance tax 10000 234b 234c",
        "ay": "FY 2025-26 / 2026-27",
        "source_url": "https://cbic-gst.gov.in",
        "body_text": (
            "Mandatory GST registration applies when aggregate turnover exceeds Rs 20 lakh for services (Rs 40 lakh for exclusive goods supply "
            "in most states). E-invoicing is mandatory above Rs 5 crore B2B aggregate turnover. Income tax audit under Section 44AB applies "
            "above Rs 1 crore business turnover unless under 44AD/44ADA presumptive thresholds. Advance tax is required if net tax exceeds Rs 10,000."
        ),
    },
]

_EMBEDDER = None
_VEC_CACHE: dict[str, Any] = {"ids": [], "matrix": None, "count": 0}


def _get_embedder():
    global _EMBEDDER
    if _EMBEDDER is not None:
        return _EMBEDDER
    try:
        from fastembed import TextEmbedding
        VECTOR_CACHE_DIR.mkdir(exist_ok=True)
        _EMBEDDER = TextEmbedding(model_name=EMBED_MODEL_NAME, cache_dir=str(VECTOR_CACHE_DIR))
        return _EMBEDDER
    except Exception:
        return None


def vector_engine_name() -> str:
    return EMBED_MODEL_NAME if _get_embedder() is not None else "tfidf-cosine-fallback"


def tokenize(text: str) -> list[str]:
    tokens = re.findall(r"[a-z0-9]+", text.lower())
    return [t for t in tokens if t not in STOPWORDS and len(t) > 1]


def expand_query_tokens(tokens: list[str]) -> list[str]:
    expanded = list(tokens)
    for tok in tokens:
        if tok in SYNONYM_MAP:
            expanded.extend(SYNONYM_MAP[tok])
    seen = set()
    out = []
    for t in expanded:
        if t not in seen:
            seen.add(t)
            out.append(t)
    return out


def _clean_cbic_or_web_text(text: str) -> str:
    markers = [
        "An Act to make a provision for levy",
        "CHAPTER I PRELIMINARY",
        "PRELIMINARY Short title",
        "Income Tax Return",
        "What's New",
    ]
    for m in markers:
        idx = text.find(m)
        if 200 < idx < 25000:
            text = text[idx:]
            break
    text = re.sub(r"[^\x20-\x7E\n\r\t₹–—‘’“”•%]+", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def _extract_file_chunks(path: Path) -> list[dict[str, str]]:
    chunks: list[dict[str, str]] = []
    name = path.name
    stem = path.stem.replace("_", " ").title()
    text = ""

    if path.suffix.lower() in {".txt", ".md"}:
        try:
            raw = path.read_text(encoding="utf-8", errors="ignore")
            text = _clean_cbic_or_web_text(raw)
        except Exception:
            return []
    elif path.suffix.lower() == ".pdf":
        try:
            from pypdf import PdfReader
            reader = PdfReader(str(path))
            pages_txt = []
            for i, page in enumerate(reader.pages[:120]):
                ptxt = page.extract_text() or ""
                if len(ptxt.strip()) > 60:
                    pages_txt.append(f"[Page {i+1}] " + ptxt)
            text = _clean_cbic_or_web_text("\n".join(pages_txt))
        except Exception:
            return []
    else:
        return []

    if len(text) < 80:
        return []

    chunk_size = 1000
    step = 850
    max_chunks = 60
    idx = 0
    c_no = 0
    while idx < len(text) and c_no < max_chunks:
        part = text[idx:idx + chunk_size].strip()
        if len(part) >= 80:
            c_no += 1
            chunks.append({
                "doc_id": f"FILE_{path.stem[:18]}_{c_no:02d}",
                "section_header": f"{stem} (Part {c_no})",
                "act_title": f"Public / Uploaded Document: {name}",
                "topic_tags": f"{stem.lower()} {name.lower()} statutory official document",
                "ay": "2025-26 / 2026-27",
                "source_url": f"rag_docs/{name}",
                "body_text": part,
            })
        idx += step
    return chunks


def _conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.execute(
        """CREATE VIRTUAL TABLE IF NOT EXISTS rag_chunks USING fts5(
            doc_id, section_header, act_title, topic_tags, ay, source_url, body_text,
            tokenize='unicode61'
        )"""
    )
    conn.execute(
        """CREATE TABLE IF NOT EXISTS rag_manifest (
            filename TEXT PRIMARY KEY,
            mtime REAL NOT NULL,
            size INTEGER NOT NULL,
            chunks INTEGER NOT NULL DEFAULT 0,
            indexed_at TEXT NOT NULL DEFAULT ''
        )"""
    )
    conn.execute(
        """CREATE TABLE IF NOT EXISTS rag_vectors (
            doc_id TEXT PRIMARY KEY,
            model TEXT NOT NULL,
            vec BLOB NOT NULL
        )"""
    )
    # Migrate older schema if columns missing
    cols = [r[1] for r in conn.execute("PRAGMA table_info(rag_manifest)").fetchall()]
    if "chunks" not in cols:
        conn.execute("ALTER TABLE rag_manifest ADD COLUMN chunks INTEGER NOT NULL DEFAULT 0")
    if "indexed_at" not in cols:
        conn.execute("ALTER TABLE rag_manifest ADD COLUMN indexed_at TEXT NOT NULL DEFAULT ''")
    return conn


def _invalidate_vector_cache() -> None:
    _VEC_CACHE["ids"] = []
    _VEC_CACHE["matrix"] = None
    _VEC_CACHE["count"] = 0


def ensure_indexed(force: bool = False, build_vectors: bool = True) -> dict[str, Any]:
    """Ensure curated corpus, `rag_docs/` files, and dense ONNX vectors are indexed in SQLite."""
    RAG_DOCS_DIR.mkdir(exist_ok=True)
    disk_files = sorted(
        p for p in RAG_DOCS_DIR.iterdir()
        if p.is_file() and p.suffix.lower() in {".pdf", ".txt", ".md"}
    )
    current_state = {p.name: (round(p.stat().st_mtime, 2), p.stat().st_size) for p in disk_files}

    with _conn() as conn:
        existing_count = conn.execute("SELECT COUNT(*) FROM rag_chunks").fetchone()[0]
        saved_rows = conn.execute("SELECT filename, mtime, size FROM rag_manifest").fetchall()
        saved_state = {r[0]: (round(r[1], 2), r[2]) for r in saved_rows}
        vec_count = conn.execute("SELECT COUNT(*) FROM rag_vectors WHERE model = ?", (EMBED_MODEL_NAME,)).fetchone()[0]

        chunks_ready = (not force and existing_count >= len(STATUTORY_CORPUS) and saved_state == current_state)

        if not chunks_ready:
            conn.execute("DELETE FROM rag_chunks")
            conn.execute("DELETE FROM rag_manifest")
            conn.execute("DELETE FROM rag_vectors")
            _invalidate_vector_cache()

            all_docs = list(STATUTORY_CORPUS)
            now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
            for p in disk_files:
                f_chunks = _extract_file_chunks(p)
                all_docs.extend(f_chunks)
                st = p.stat()
                conn.execute(
                    "INSERT INTO rag_manifest (filename, mtime, size, chunks, indexed_at) VALUES (?, ?, ?, ?, ?)",
                    (p.name, round(st.st_mtime, 2), st.st_size, len(f_chunks), now_iso),
                )

            for d in all_docs:
                conn.execute(
                    "INSERT INTO rag_chunks VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (d["doc_id"], d["section_header"], d["act_title"], d["topic_tags"], d["ay"], d["source_url"], d["body_text"]),
                )
            existing_count = len(all_docs)
            vec_count = 0

        # Build dense vector embeddings if missing & fastembed available
        if build_vectors and vec_count != existing_count:
            embedder = _get_embedder()
            if embedder is not None:
                rows = conn.execute("SELECT doc_id, section_header, topic_tags, body_text FROM rag_chunks").fetchall()
                texts = [f"{r[1]} | {r[2]} | {r[3]}" for r in rows]
                embeddings = list(embedder.embed(texts, batch_size=32))
                conn.execute("DELETE FROM rag_vectors")
                for (doc_id, _, _, _), emb in zip(rows, embeddings):
                    arr = np.asarray(emb, dtype=np.float32)
                    norm = float(np.linalg.norm(arr)) or 1.0
                    arr = arr / norm
                    conn.execute(
                        "INSERT INTO rag_vectors (doc_id, model, vec) VALUES (?, ?, ?)",
                        (doc_id, EMBED_MODEL_NAME, arr.tobytes()),
                    )
                vec_count = len(rows)
                _invalidate_vector_cache()

        return {"total_chunks": existing_count, "files_indexed": len(disk_files), "vector_count": vec_count}


def _dense_vector_scores(query: str) -> dict[str, float]:
    """Compute exact cosine similarity across ALL indexed chunks using precomputed BGE-small ONNX vectors."""
    embedder = _get_embedder()
    if embedder is None:
        return {}

    with _conn() as conn:
        if _VEC_CACHE["matrix"] is None:
            rows = conn.execute("SELECT doc_id, vec FROM rag_vectors WHERE model = ?", (EMBED_MODEL_NAME,)).fetchall()
            if not rows:
                return {}
            ids = [r[0] for r in rows]
            mat = np.vstack([np.frombuffer(r[1], dtype=np.float32) for r in rows])
            _VEC_CACHE["ids"] = ids
            _VEC_CACHE["matrix"] = mat
            _VEC_CACHE["count"] = len(ids)

    ids = _VEC_CACHE["ids"]
    mat = _VEC_CACHE["matrix"]
    if mat is None or len(ids) == 0:
        return {}

    q_vec = np.asarray(next(iter(embedder.embed([query]))), dtype=np.float32)
    q_vec = q_vec / (float(np.linalg.norm(q_vec)) or 1.0)
    sims = mat @ q_vec
    return {doc_id: float(score) for doc_id, score in zip(ids, sims)}


def _cosine_sim_tfidf(query_tokens: list[str], rows: list[tuple]) -> dict[str, float]:
    if not query_tokens or not rows:
        return {}
    N = len(rows)
    df: Counter[str] = Counter()
    doc_tfs: list[tuple[str, Counter[str]]] = []

    for row in rows:
        doc_id = row[0]
        full_text = f"{row[1]} {row[1]} {row[3]} {row[6]}"
        toks = tokenize(full_text)
        tf = Counter(toks)
        for term in tf:
            df[term] += 1
        doc_tfs.append((doc_id, tf))

    q_tf = Counter(query_tokens)
    q_vec = {
        term: (1.0 + math.log(cnt)) * (math.log((N + 1) / (df.get(term, 0) + 1)) + 1.0)
        for term, cnt in q_tf.items()
    }
    q_norm = math.sqrt(sum(v * v for v in q_vec.values())) or 1.0

    scores: dict[str, float] = {}
    for doc_id, tf in doc_tfs:
        dot = 0.0
        d_sq = 0.0
        for term, cnt in tf.items():
            w = (1.0 + math.log(cnt)) * (math.log((N + 1) / (df.get(term, 0) + 1)) + 1.0)
            d_sq += w * w
            if term in q_vec:
                dot += w * q_vec[term]
        d_norm = math.sqrt(d_sq) or 1.0
        scores[doc_id] = dot / (q_norm * d_norm)
    return scores


def search_hybrid(
    query: str,
    top_k: int = 5,
    header_weight: float = 2.0,
    tag_weight: float = 1.5,
    body_weight: float = 1.0,
    vector_weight: float = 4.5,
    curated_boost: float = 1.0,
) -> list[dict[str, Any]]:
    """Hybrid offline RAG fusing Paper Eq.(1) structural weighting + ONNX vector similarity + FTS5 BM25."""
    t0 = time.perf_counter()
    ensure_indexed()
    raw_tokens = tokenize(query)
    if not raw_tokens:
        return []
    expanded_tokens = expand_query_tokens(raw_tokens)

    # 1. Dense neural vector similarity across ALL chunks (<1 ms matrix multiply)
    vec_scores = _dense_vector_scores(query)
    top_vec_ids = {
        doc_id for doc_id, _ in sorted(vec_scores.items(), key=lambda x: x[1], reverse=True)[:20]
    } if vec_scores else set()

    with _conn() as conn:
        curated_rows = conn.execute(
            "SELECT doc_id, section_header, act_title, topic_tags, ay, source_url, body_text FROM rag_chunks WHERE doc_id LIKE 'DOC_%'"
        ).fetchall()

        fts_terms = " OR ".join(f'"{t}"' for t in expanded_tokens[:12])
        file_rows = []
        if fts_terms:
            try:
                file_rows = conn.execute(
                    "SELECT doc_id, section_header, act_title, topic_tags, ay, source_url, body_text "
                    "FROM rag_chunks WHERE doc_id LIKE 'FILE_%' AND rag_chunks MATCH ? ORDER BY bm25(rag_chunks) LIMIT 25",
                    (fts_terms,),
                ).fetchall()
            except sqlite3.OperationalError:
                file_rows = []

        # Also pull any top vector-matched FILE_ chunks missed by FTS keywords
        if top_vec_ids:
            already = {r[0] for r in curated_rows} | {r[0] for r in file_rows}
            missing_vec = [did for did in top_vec_ids if did not in already]
            if missing_vec:
                placeholders = ",".join("?" for _ in missing_vec)
                extra_rows = conn.execute(
                    f"SELECT doc_id, section_header, act_title, topic_tags, ay, source_url, body_text FROM rag_chunks WHERE doc_id IN ({placeholders})",
                    missing_vec,
                ).fetchall()
                file_rows = list(file_rows) + list(extra_rows)

    candidates = list(curated_rows) + list(file_rows)
    if not candidates:
        return []

    tfidf_scores = _cosine_sim_tfidf(expanded_tokens, candidates)
    q_lower = query.lower()
    section_refs = re.findall(r"(?:section|rule|circular)\s+[0-9a-z()/-]+", q_lower)

    results = []
    for doc_id, hdr, act, tags, ay, url, body in candidates:
        hdr_l = hdr.lower()
        tags_l = tags.lower()
        body_l = body.lower()

        n_hdr = sum(1.0 for t in raw_tokens if t in hdr_l) + 0.5 * sum(1.0 for t in expanded_tokens if t not in raw_tokens and t in hdr_l)
        n_tag = sum(1.0 for t in raw_tokens if t in tags_l) + 0.5 * sum(1.0 for t in expanded_tokens if t not in raw_tokens and t in tags_l)
        n_body = sum(1.0 for t in raw_tokens if t in body_l) + 0.4 * sum(1.0 for t in expanded_tokens if t not in raw_tokens and t in body_l)

        phrase_boost = 0.0
        for sref in section_refs:
            if sref in hdr_l:
                phrase_boost += 4.5
            elif sref in tags_l:
                phrase_boost += 2.5

        lexical_weighted = (body_weight * n_body) + (header_weight * n_hdr) + (tag_weight * n_tag) + phrase_boost
        dense_cos = vec_scores.get(doc_id, 0.0)
        tfidf_cos = tfidf_scores.get(doc_id, 0.0)
        semantic_signal = dense_cos if vec_scores else tfidf_cos
        prior = curated_boost if doc_id.startswith("DOC_") else 0.0
        combined = lexical_weighted + (vector_weight * semantic_signal) + (4.5 * tfidf_cos) + prior

        if lexical_weighted > 0 or semantic_signal > 0.35 or tfidf_cos > 0.08:
            snippet = body[:320] + ("..." if len(body) > 320 else "")
            results.append({
                "doc_id": doc_id,
                "title": hdr,
                "act_title": act,
                "topic": tags,
                "ay": ay,
                "url": url,
                "snippet": snippet,
                "content": body,
                "score": round(combined, 3),
                "lexical_score": round(lexical_weighted, 2),
                "header_hits": round(n_hdr, 2),
                "tag_hits": round(n_tag, 2),
                "body_hits": round(n_body, 2),
                "vector_score": round(dense_cos, 3),
                "tfidf_score": round(tfidf_cos, 3),
            })

    results.sort(key=lambda x: x["score"], reverse=True)
    latency_ms = round((time.perf_counter() - t0) * 1000, 2)
    for r in results[:top_k]:
        r["latency_ms"] = latency_ms
    return results[:top_k]


def compare_retrieval_modes(query: str, top_k: int = 3) -> dict[str, list[dict[str, Any]]]:
    """Compare Unweighted Lexical vs Weighted Lexical vs Hybrid Vector+Weighted RAG."""
    return {
        "Unweighted (1x/1x/0x vec)": search_hybrid(query, top_k=top_k, header_weight=1.0, tag_weight=1.0, body_weight=1.0, vector_weight=0.0, curated_boost=0.0),
        "Paper Weighted (2.0x Hdr / 1.5x Tag)": search_hybrid(query, top_k=top_k, header_weight=2.0, tag_weight=1.5, body_weight=1.0, vector_weight=0.0),
        "Hybrid Neural + Weighted RAG": search_hybrid(query, top_k=top_k, header_weight=2.0, tag_weight=1.5, body_weight=1.0, vector_weight=4.5),
    }


def list_documents() -> dict[str, list[dict[str, Any]]]:
    """Return itemized document registries for both curated statutes and public/uploaded files."""
    ensure_indexed()
    with _conn() as conn:
        manifest = conn.execute(
            "SELECT filename, size, chunks, indexed_at FROM rag_manifest ORDER BY filename ASC"
        ).fetchall()

    files_list = [
        {
            "Document": row[0],
            "Format": Path(row[0]).suffix.upper().lstrip("."),
            "Size (KB)": round(row[1] / 1024, 1),
            "Chunks Indexed": row[2],
            "Last Indexed": row[3] or "Cached",
        }
        for row in manifest
    ]
    statutes_list = [
        {
            "ID": d["doc_id"],
            "Title": d["section_header"],
            "Act / Source": d["act_title"],
            "Applicability": d["ay"],
            "Topic Tags": d["topic_tags"],
        }
        for d in STATUTORY_CORPUS
    ]
    return {"files": files_list, "statutes": statutes_list}


def get_document_chunks(doc_filter: str, limit: int = 20) -> list[dict[str, str]]:
    """Retrieve chunks belonging to a specific document filename or DOC_ ID."""
    ensure_indexed()
    with _conn() as conn:
        rows = conn.execute(
            "SELECT doc_id, section_header, source_url, body_text FROM rag_chunks WHERE doc_id = ? OR source_url LIKE ? LIMIT ?",
            (doc_filter, f"%{doc_filter}%", limit),
        ).fetchall()
    return [{"doc_id": r[0], "title": r[1], "source": r[2], "content": r[3]} for r in rows]


def delete_document(filename: str) -> bool:
    """Remove a file from rag_docs/ and update the RAG index."""
    target = RAG_DOCS_DIR / Path(filename).name
    if target.exists() and target.is_file():
        target.unlink()
        ensure_indexed(force=True)
        return True
    return False


def stats() -> dict[str, Any]:
    info = ensure_indexed()
    return {
        "total_chunks": info["total_chunks"],
        "curated_statutes": len(STATUTORY_CORPUS),
        "public_files": info["files_indexed"],
        "vector_count": info["vector_count"],
        "vector_model": vector_engine_name(),
        "rag_docs_dir": str(RAG_DOCS_DIR),
    }
