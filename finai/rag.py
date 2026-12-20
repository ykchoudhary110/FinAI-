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
import threading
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
    "crypto": ["vda", "115bbh", "194s", "30"],
    "vda": ["crypto", "115bbh", "194s", "30"],
    "ims": ["invoice", "management", "gstr-2b", "accept", "reject"],
    "amnesty": ["128a", "spl-01", "waiver", "248"],
    "treds": ["msme", "43b", "cpse", "payment"],
    "eway": ["e-way", "138", "50000"],
    "ewb": ["e-way", "138", "50000"],
    "nps": ["80ccd", "pension", "14"],
    "audit": ["44ab", "63", "3cd", "turnover", "icai"],
    "44ab": ["audit", "63", "3cd", "turnover"],
    "rcm": ["reverse", "charge", "9(3)", "9(4)"],
    "composition": ["levy", "10", "cmp", "turnover"],
    "gstr9": ["annual", "return", "44", "gstr-9", "9c"],
    "gstr-9": ["annual", "return", "44", "9c"],
    "works": ["contract", "17(5)(c)", "valuation"],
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
    {
        "doc_id": "DOC_20",
        "section_header": "TDS Section 194J - Professional and Technical Services Deduction Rates",
        "act_title": "Income Tax Act, 1961 / Income Tax Act, 2025",
        "topic_tags": "tds section 194j professional fees technical services 10 percent 2 percent ca fees consultant audit threshold",
        "ay": "AY 2025-26 / 2026-27",
        "source_url": "https://www.incometax.gov.in",
        "body_text": (
            "Section 194J mandates TDS deduction on fees for professional services (legal, medical, CA, engineering, architectural, consultancy) "
            "at 10%, and at 2% for fees for technical services (FTS) or call-centre businesses, subject to statutory annual threshold limits."
        ),
    },
    {
        "doc_id": "DOC_21",
        "section_header": "TDS Section 194C - Contractor Payments & Budget 2026 Manpower Supply Rule",
        "act_title": "Finance Bill, 2026 / Income Tax Act, 2025",
        "topic_tags": "tds section 194c contractor subcontractor manpower supply 1 percent 2 percent individual huf company budget 2026",
        "ay": "Tax Year 2026-27",
        "source_url": "https://pib.gov.in",
        "body_text": (
            "Section 194C levies TDS at 1% for payments to resident individual/HUF contractors and 2% for corporate/firm contractors above Rs 30,000 "
            "single or Rs 1,00,000 aggregate annual threshold. Union Budget 2026-27 explicitly brought manpower supply services within the contractor "
            "ambit under TDS rules to prevent rate disputes."
        ),
    },
    {
        "doc_id": "DOC_22",
        "section_header": "TDS Section 194I and Section 194IB - Commercial & Residential Rent Deduction",
        "act_title": "Income Tax Act, 1961 / Income Tax Act, 2025",
        "topic_tags": "tds section 194i 194ib rent land building machinery 10 percent 2 percent 50000 monthly tenant",
        "ay": "AY 2025-26 / 2026-27",
        "source_url": "https://www.incometax.gov.in",
        "body_text": (
            "Section 194I mandates TDS at 10% on rent of land, building, or furniture and 2% on plant/machinery when annual rent exceeds the threshold. "
            "Individuals/HUFs not subject to tax audit paying monthly rent above Rs 50,000 must deduct 2% TDS under Section 194IB."
        ),
    },
    {
        "doc_id": "DOC_23",
        "section_header": "TDS Section 194H (2% Commission) and Section 194Q (0.1% Goods Purchase)",
        "act_title": "Income Tax Act (Amended by Finance Act 2024/2025)",
        "topic_tags": "tds section 194h commission brokerage 2 percent section 194q purchase of goods 0.1 percent 50 lakh turnover 10 crore",
        "ay": "AY 2025-26 / 2026-27",
        "source_url": "https://www.incometax.gov.in",
        "body_text": (
            "Section 194H TDS rate on commission or brokerage was reduced from 5% to 2%. Under Section 194Q, buyers with prior-year turnover "
            "exceeding Rs 10 crore purchasing goods above Rs 50 lakh from a resident seller must deduct 0.1% TDS on the excess amount."
        ),
    },
    {
        "doc_id": "DOC_24",
        "section_header": "TCS Section 206C(1G) - LRS Education/Medical (2%), Overseas Tour (2%) & Motor Cars",
        "act_title": "Finance Bill, 2026 / Income Tax Act, 2025",
        "topic_tags": "tcs section 206c lrs remittance education medical overseas tour package 2 percent luxury car 10 lakh budget 2026",
        "ay": "Tax Year 2026-27",
        "source_url": "https://www.indiabudget.gov.in",
        "body_text": (
            "Under Union Budget 2026-27 rationalizations, TCS under LRS for foreign education and medical treatment is reduced to 2%, TCS on "
            "overseas tour program packages is reduced to a flat 2%, and TCS on scrap/minerals is 2%. Sale of motor vehicles above Rs 10 lakh attracts 1% TCS u/s 206C(1F)."
        ),
    },
    {
        "doc_id": "DOC_25",
        "section_header": "Virtual Digital Assets (Crypto / NFT) - Section 115BBH (30% Tax) & Section 194S (1% TDS)",
        "act_title": "Income Tax Act, 1961 / Income Tax Act, 2025",
        "topic_tags": "crypto vda virtual digital assets bitcoin nft section 115bbh 30 percent tax section 194s 1 percent tds no loss setoff",
        "ay": "AY 2025-26 / 2026-27",
        "source_url": "https://www.incometax.gov.in",
        "body_text": (
            "Income from transfer of Virtual Digital Assets (cryptocurrency, NFTs) is taxed at a flat 30% plus 4% cess under Section 115BBH without "
            "any deduction except cost of acquisition; VDA losses cannot be set off against other income or carried forward. Section 194S mandates 1% TDS on VDA transfers."
        ),
    },
    {
        "doc_id": "DOC_26",
        "section_header": "NPS Retirement Deductions - Section 80CCD(1B) (Rs 50K) & Employer 80CCD(2) (14% New Regime)",
        "act_title": "Income Tax Act, 1961 / Finance (No. 2) Act, 2024",
        "topic_tags": "nps national pension system section 80ccd 1b 50000 80ccd 2 employer contribution 14 percent new tax regime allowed",
        "ay": "AY 2025-26 / 2026-27",
        "source_url": "https://www.incometax.gov.in",
        "body_text": (
            "Section 80CCD(2) allows salaried employees under the default New Tax Regime (Section 115BAC) to deduct employer NPS contributions up to "
            "14% of basic + DA (10% under Old Regime). Additional Rs 50,000 employee contribution under Section 80CCD(1B) is allowed exclusively in the Old Regime."
        ),
    },
    {
        "doc_id": "DOC_27",
        "section_header": "MSME Delayed Payment Disallowance (Section 43B(h)) & Mandatory CPSE TReDS Settlement (2026)",
        "act_title": "Income Tax Act & Ministry of MSME Policy (2026)",
        "topic_tags": "msme section 43bh 43b h delayed payment 15 days 45 days udyam micro small enterprise treds invoice discounting 2026",
        "ay": "AY 2025-26 / 2026-27",
        "source_url": "https://pib.gov.in",
        "body_text": (
            "Under Section 43B(h), sums payable to registered Micro and Small Enterprises beyond the 15-day (no agreement) or 45-day (written agreement) "
            "MSMED Act limit are disallowed as business expenses in that year and allowed only on actual payment. Budget 2026-27 further mandated CPSEs to settle MSME invoices via TReDS."
        ),
    },
    {
        "doc_id": "DOC_28",
        "section_header": "ITR Return Forms (ITR-1 to ITR-4) & Updated Return Form ITR-U (Section 139(8A))",
        "act_title": "Income Tax Portal / Finance Act 2025-26",
        "topic_tags": "itr 1 sahaj itr 2 itr 3 itr 4 sugam itr u updated return section 139 8a due date july 31",
        "ay": "AY 2025-26 / 2026-27",
        "source_url": "https://www.incometax.gov.in",
        "body_text": (
            "ITR-1 (Sahaj) covers residents with salary, one house property, other sources up to Rs 50L and small LTCG u/s 112A. ITR-2 covers capital gains "
            "and multiple properties; ITR-3 covers business/F&O; ITR-4 (Sugam) covers 44AD/44ADA presumptive taxpayers. Section 139(8A) permits filing ITR-U updated returns with additional tax."
        ),
    },
    {
        "doc_id": "DOC_29",
        "section_header": "Capital Gains Rollover Exemptions - Section 54, Section 54F & Section 54EC Bonds",
        "act_title": "Income Tax Act, 1961 / Income Tax Act, 2025",
        "topic_tags": "capital gains exemption section 54 54f 54ec residential house reinvestment 10 crore cgas bonds 50 lakh",
        "ay": "AY 2025-26 / 2026-27",
        "source_url": "https://www.incometax.gov.in",
        "body_text": (
            "Section 54 exempts LTCG on residential property reinvested in another residential house (up to Rs 10 crore cap) within 1 year before or "
            "2 years after sale (3 years for construction). Section 54F grants exemption on non-house long-term assets (like shares) reinvested in a residential house. Section 54EC exempts up to Rs 50L invested in NHAI/REC bonds within 6 months."
        ),
    },
    {
        "doc_id": "DOC_30",
        "section_header": "Advance Tax Schedule & Penal Interest (Sections 208, 211, 234B, 234C)",
        "act_title": "Income Tax Act, 1961 / Income Tax Act, 2025",
        "topic_tags": "advance tax installments june 15 september 15 december 15 march 15 section 208 211 234b 234c 1 percent interest",
        "ay": "AY 2025-26 / 2026-27",
        "source_url": "https://www.incometax.gov.in",
        "body_text": (
            "Taxpayers with estimated net tax liability of Rs 10,000 or more must pay Advance Tax in four quarterly installments: 15% by June 15, "
            "45% by September 15, 75% by December 15, and 100% by March 15 (presumptive 44AD/44ADA taxpayers pay 100% by March 15). Shortfalls trigger 1% monthly interest u/s 234B and 234C."
        ),
    },
    {
        "doc_id": "DOC_31",
        "section_header": "House Property Income, Municipal Tax, 30% Standard Deduction & Let-Out Interest",
        "act_title": "Income Tax Act (Section 23 & Section 24)",
        "topic_tags": "rental income let out house property section 23 24a 30 percent standard deduction municipal tax loss setoff 2 lakh",
        "ay": "AY 2025-26 / 2026-27",
        "source_url": "https://www.incometax.gov.in",
        "body_text": (
            "For let-out property, Net Annual Value (rent minus municipal taxes paid) receives a flat 30% standard deduction u/s 24(a) plus full actual "
            "home loan interest u/s 24(b) under both regimes (though loss set-off against salary is disallowed under New Regime Section 115BAC)."
        ),
    },
    {
        "doc_id": "DOC_32",
        "section_header": "Education Loan (Sec 80E), Savings/Senior Interest (80TTA/80TTB) & Donations (80G)",
        "act_title": "Income Tax Act (Old Regime Chapter VI-A)",
        "topic_tags": "section 80e education loan interest 80tta 10000 80ttb 50000 senior citizen fd interest 80g charity donation",
        "ay": "AY 2025-26 / 2026-27",
        "source_url": "https://www.incometax.gov.in",
        "body_text": (
            "Under the Old Regime: Section 80E allows 100% education loan interest deduction for up to 8 years; Section 80TTA exempts Rs 10,000 savings interest; "
            "Section 80TTB exempts Rs 50,000 savings/FD interest for resident senior citizens; Section 80G provides 50%/100% deduction for approved donations."
        ),
    },
    {
        "doc_id": "DOC_33",
        "section_header": "Residential Status Rules (Section 6) - Resident (ROR), RNOR & Non-Resident (NRI)",
        "act_title": "Income Tax Act, 1961 / Income Tax Act, 2025",
        "topic_tags": "residential status section 6 nri ror rnor 182 days 60 days 120 days deemed resident global income",
        "ay": "AY 2025-26 / 2026-27",
        "source_url": "https://www.incometax.gov.in",
        "body_text": (
            "An individual is Resident in India if present for >=182 days in the year (or >=60 days in the year and >=365 days in prior 4 years; relaxed to 182/120 days "
            "for Indian citizens visiting/working abroad). ROR pays tax on global income; NRIs and RNORs pay tax only on Indian-sourced/received income."
        ),
    },
    {
        "doc_id": "DOC_34",
        "section_header": "Budget 2026 Direct Tax Relief - MACT Interest Exemption & Automated Lower TDS Certificates",
        "act_title": "Finance Bill, 2026 (Union Budget 2026-27)",
        "topic_tags": "mact motor accident claims tribunal interest exempt tds lower nil deduction certificate rule based automated budget 2026",
        "ay": "Tax Year 2026-27",
        "source_url": "https://pib.gov.in",
        "body_text": (
            "Union Budget 2026-27 exempted Motor Accidents Claims Tribunal (MACT) interest awarded to natural persons from both income tax and TDS, "
            "and introduced a rule-based automated digital workflow for small taxpayers to obtain lower/nil TDS deduction certificates."
        ),
    },
    {
        "doc_id": "DOC_35",
        "section_header": "Budget 2026 Capital Markets - Single-Window Forms 15G/15H & 0.05% Futures STT",
        "act_title": "Finance Bill, 2026 (Union Budget 2026-27)",
        "topic_tags": "form 15g 15h single window depository stt futures 0.05 percent dividend tds exemption budget 2026",
        "ay": "Tax Year 2026-27",
        "source_url": "https://www.indiabudget.gov.in",
        "body_text": (
            "Budget 2026-27 enabled single-window filing of Forms 15G and 15H directly with depositories for dividends and bond interest across multiple issuers, "
            "while revising Securities Transaction Tax (STT) on equity futures contracts to 0.05%."
        ),
    },
    {
        "doc_id": "DOC_36",
        "section_header": "Invoice Management System (IMS) - Accept, Reject & Pending Actions Before GSTR-2B",
        "act_title": "GSTN Portal Advisory & GST Council Process Reform (2025-2026)",
        "topic_tags": "ims invoice management system accept reject pending deemed acceptance gstr 2b gstr 3b table 4",
        "ay": "FY 2025-26 / 2026-27",
        "source_url": "https://www.gst.gov.in",
        "body_text": (
            "The GSTN Invoice Management System (IMS) lets buyers Accept, Reject, or mark Pending each supplier inward invoice before monthly GSTR-2B generation. "
            "Accepted/no-action (deemed accepted) invoices populate GSTR-2B and GSTR-3B Table 4 ITC; Rejected invoices alert suppliers to amend via GSTR-1A."
        ),
    },
    {
        "doc_id": "DOC_37",
        "section_header": "Form GSTR-1A - Pre-3B Outward Supply Amendment & Rectification Window",
        "act_title": "CGST Rules & GSTN Advisory",
        "topic_tags": "gstr 1a gstr-1a outward supply correction amendment table 3.1 gstr 3b 11th to 20th",
        "ay": "FY 2025-26 / 2026-27",
        "source_url": "https://www.gst.gov.in",
        "body_text": (
            "Form GSTR-1A provides an optional amendment window between filing GSTR-1 (11th) and filing GSTR-3B (20th) to add omitted outward invoices "
            "or rectify GSTIN/taxable value errors in the same tax period so liability auto-populates accurately in GSTR-3B."
        ),
    },
    {
        "doc_id": "DOC_38",
        "section_header": "Section 128A GST Amnesty Scheme & CBIC Circular 248/05/2025-GST (SPL-01 / SPL-02)",
        "act_title": "CGST Act, 2017 & CBIC Circular 248/05/2025-GST",
        "topic_tags": "section 128a amnesty waiver interest penalty section 73 spl 01 spl 02 circular 248 05 2025 drc 03 gstr 3b",
        "ay": "FY 2017-18 to 2019-20",
        "source_url": "https://cbic-gst.gov.in",
        "body_text": (
            "Section 128A read with Rule 164 waives interest and penalties on non-fraud Section 73 tax demands for FY 2017-18 to 2019-20 upon full principal payment "
            "and application in Forms SPL-01/SPL-02. Circular 248/05/2025-GST clarified eligibility even where principal tax was discharged via GSTR-3B instead of DRC-03."
        ),
    },
    {
        "doc_id": "DOC_39",
        "section_header": "Reverse Charge Mechanism (RCM) - Section 9(3)/9(4), Rule 86D & Cash Payment Mandate",
        "act_title": "CGST Act, 2017 & GST Council Reforms",
        "topic_tags": "rcm reverse charge mechanism section 9 3 gta advocate legal sponsorship electronic rcm statement rule 86d cash ledger",
        "ay": "FY 2025-26 / 2026-27",
        "source_url": "https://cbic-gst.gov.in",
        "body_text": (
            "Under Sections 9(3) and 9(4), recipients pay GST under Reverse Charge Mechanism (RCM) on notified supplies (such as GTA services at 5%, advocate legal services, "
            "sponsorships, and commercial rent from unregistered persons) strictly in cash via Electronic Cash Ledger, tracked via Electronic RCM Statement, before claiming ITC."
        ),
    },
    {
        "doc_id": "DOC_40",
        "section_header": "Place of Supply Rules - Sections 10 & 12 IGST Act (CGST+SGST vs IGST Split)",
        "act_title": "Integrated Goods and Services Tax (IGST) Act, 2017",
        "topic_tags": "place of supply igst act section 10 goods section 12 services intrastate interstate supplier location",
        "ay": "FY 2025-26 / 2026-27",
        "source_url": "https://cbic-gst.gov.in",
        "body_text": (
            "Under Sections 10 (goods) and 12 (services) of the IGST Act, if supplier location and place of supply fall in the same State/UT, the supply is intra-state "
            "(CGST + SGST); if in different States/UTs or SEZ/exports, it is inter-state (IGST). Delivery termination or recipient billing state governs standard B2B supplies."
        ),
    },
    {
        "doc_id": "DOC_41",
        "section_header": "Composition Levy Scheme - Section 10 CGST Act (1%, 5% & 6% Flat Turnover Tax)",
        "act_title": "CGST Act, 2017 (Section 10 & CMP-08)",
        "topic_tags": "composition scheme section 10 gst 1.5 crore 1 percent 5 percent 6 percent cmp 08 no itc bill of supply",
        "ay": "FY 2025-26 / 2026-27",
        "source_url": "https://cbic-gst.gov.in",
        "body_text": (
            "Small businesses up to Rs 1.5 crore turnover (Rs 75L in special category states) may opt into Composition Scheme u/s 10 paying 1% (traders/manufacturers) or "
            "5% (restaurants), while small service providers up to Rs 50L pay 6% u/s 10(2A). Composition taxpayers issue a Bill of Supply and cannot collect GST or claim ITC."
        ),
    },
    {
        "doc_id": "DOC_42",
        "section_header": "E-Way Bill Compliance - Rule 138 CGST Rules (Rs 50,000 Consignment Threshold)",
        "act_title": "CGST Rules, 2017 (Rule 138)",
        "topic_tags": "e-way bill ewb rule 138 50000 consignment value part a part b vehicle number validity 200 km",
        "ay": "FY 2025-26 / 2026-27",
        "source_url": "https://cbic-gst.gov.in",
        "body_text": (
            "Rule 138 mandates an electronic E-Way Bill (EWB-01) for movement of goods exceeding Rs 50,000 consignment value (Part A for invoice/HSN, Part B for vehicle details). "
            "Standard validity is 1 day per 200 km (20 km for over-dimensional cargo). Missing EWB attracts Section 129 detention penalties."
        ),
    },
    {
        "doc_id": "DOC_43",
        "section_header": "ITC Time Limit (Section 16(4) Nov 30 Cutoff) & GST Credit/Debit Notes (Section 34)",
        "act_title": "CGST Act, 2017 (Sections 16(4) & 34)",
        "topic_tags": "section 16 4 time limit itc november 30 credit note debit note section 34 annual return",
        "ay": "FY 2025-26 / 2026-27",
        "source_url": "https://cbic-gst.gov.in",
        "body_text": (
            "Under Section 16(4), ITC for any invoice or debit note must be claimed in GSTR-3B on or before November 30 following the end of the financial year (or annual return filing, "
            "whichever is earlier). Under Section 34, outward Credit Notes reducing tax liability follow the same November 30 deadline."
        ),
    },
    {
        "doc_id": "DOC_44",
        "section_header": "Annual Return (GSTR-9) & GSTR-9C Reconciliation - Circular 246/03/2025-GST",
        "act_title": "CBIC Circular No. 246/03/2025-GST & CGST Section 44",
        "topic_tags": "gstr 9 gstr 9c annual return reconciliation 2 crore 5 crore circular 246 03 2025 late fee section 47",
        "ay": "FY 2024-25 / 2025-26",
        "source_url": "https://cbic-gst.gov.in",
        "body_text": (
            "GSTR-9 Annual Return is optional for aggregate turnover up to Rs 2 crore, while self-certified GSTR-9C reconciliation statement is mandatory above Rs 5 crore. "
            "CBIC Circular 246/03/2025-GST clarified late fee applicability under Section 47 when GSTR-9 is filed on time while GSTR-9C is furnished belatedly."
        ),
    },
    {
        "doc_id": "DOC_45",
        "section_header": "Unified Adjudication Section 74A & Voluntary Payment Form DRC-03",
        "act_title": "CGST Act, 2017 (Section 74A inserted via Finance (No. 2) Act, 2024)",
        "topic_tags": "section 74a section 73 74 show cause notice drc 03 drc 03a voluntary tax penalty 42 months",
        "ay": "FY 2024-25 onwards",
        "source_url": "https://cbic-gst.gov.in",
        "body_text": (
            "From FY 2024-25 onwards, Section 74A merges Sections 73 (non-fraud) and 74 (fraud) into a unified determination timeline (notice within 42 months from annual return due date), "
            "retaining differentiated penalties and allowing penalty-free closure on voluntary tax+interest payment via Form GST DRC-03 before/within 60 days of notice."
        ),
    },
    {
        "doc_id": "DOC_46",
        "section_header": "Zero-Rated Exports & SEZ Supplies - Section 16 IGST Act (LUT vs IGST Refund)",
        "act_title": "IGST Act, 2017 (Section 16 & Rule 96A)",
        "topic_tags": "zero rated supply export lut letter of undertaking rfd 11 igst refund sez software export ites",
        "ay": "FY 2025-26 / 2026-27",
        "source_url": "https://cbic-gst.gov.in",
        "body_text": (
            "Exports of goods/services and supplies to SEZ units/developers are zero-rated u/s 16 IGST Act. Exporters may supply without tax under an annual Letter of Undertaking (LUT, Form RFD-11) "
            "and claim unutilized ITC refund u/s 54, or pay IGST and claim refund (for notified categories)."
        ),
    },
    {
        "doc_id": "DOC_47",
        "section_header": "CBIC Circulars 244, 245, 247 & 250/2025-GST - Co-Insurance, Services & CAA Orders",
        "act_title": "CBIC Circulars 2025-GST Series",
        "topic_tags": "circular 244 245 247 250 2025 gst coinsurance reinsurance dggi caa common adjudicating authority",
        "ay": "FY 2025-26",
        "source_url": "https://cbic-gst.gov.in",
        "body_text": (
            "2025 CBIC Circulars clarified GST treatment across key sectors: Circular 244 regularized co-insurance/reinsurance commissions; Circulars 245 & 247 operationalized 55th Council clarifications "
            "on penal charges and vouchers; Circular 250/07/2025-GST standardized appellate review authorities for Common Adjudicating Authority (CAA) orders on DGGI notices."
        ),
    },
    {
        "doc_id": "DOC_48",
        "section_header": "Mandatory GST Registration (Sec 24), Aadhaar Authentication & Small E-Commerce Sellers",
        "act_title": "CGST Act (Sec 22/24) & 57th GST Council Reform (Oct 2026)",
        "topic_tags": "section 24 compulsory registration ecommerce operator meesho amazon aadhaar authentication small seller threshold",
        "ay": "FY 2026-27",
        "source_url": "https://pib.gov.in",
        "body_text": (
            "Section 24 lists cases requiring compulsory registration regardless of threshold (inter-state taxable goods, RCM payers, e-commerce operators u/s 52). Following the 56th/57th GST Council, "
            "small intra-state goods sellers via e-commerce portals up to threshold turnover and automated risk-based registration timelines were streamlined."
        ),
    },
    {
        "doc_id": "DOC_49",
        "section_header": "GST TDS (Section 51 @ 2%) & E-Commerce TCS (Section 52 @ 0.5%)",
        "act_title": "CGST Act, 2017 (Sections 51 & 52)",
        "topic_tags": "gst tds section 51 2 percent 2.5 lakh government contract ecommerce tcs section 52 0.5 percent gstr 7 gstr 8",
        "ay": "FY 2025-26 / 2026-27",
        "source_url": "https://cbic-gst.gov.in",
        "body_text": (
            "Section 51 requires government departments and PSUs to deduct 2% GST TDS (1% CGST + 1% SGST or 2% IGST) on taxable contracts exceeding Rs 2,50,000 and file GSTR-7. "
            "Section 52 requires e-commerce operators to collect 0.5% TCS (reduced from 1%) on net taxable supplies and report in GSTR-8."
        ),
    },
    {
        "doc_id": "DOC_50",
        "section_header": "Blocked ITC on Construction & Works Contract Services - Section 17(5)(c) & 17(5)(d)",
        "act_title": "CGST Act, 2017 (Section 17(5)(c)-(d))",
        "topic_tags": "section 17 5 c d works contract immovable property construction repairs capitalized plant machinery",
        "ay": "FY 2025-26 / 2026-27",
        "source_url": "https://cbic-gst.gov.in",
        "body_text": (
            "Section 17(5)(c) blocks ITC on works contract services for construction of immovable property (except plant & machinery or further supply of works contract), "
            "and Section 17(5)(d) blocks goods/services received on own account for constructing immovable property when capitalized in books."
        ),
    },
    {
        "doc_id": "DOC_51",
        "section_header": "180-Day Vendor Payment Rule (Rule 37) & Rule 42/43 Exempt Supply ITC Reversal",
        "act_title": "CGST Rules, 2017 (Rules 37, 42 & 43)",
        "topic_tags": "rule 37 180 days vendor payment itc reversal interest rule 42 rule 43 exempt taxable proportionate credit",
        "ay": "FY 2025-26 / 2026-27",
        "source_url": "https://cbic-gst.gov.in",
        "body_text": (
            "Under the second proviso to Section 16(2) read with Rule 37, a buyer who fails to pay supplier invoice value + GST within 180 days from invoice date must reverse ITC "
            "claimed with 18% interest in GSTR-3B (re-claimable once paid). Rules 42 & 43 govern proportionate reversal of common ITC used for both taxable and exempt supplies."
        ),
    },
    {
        "doc_id": "DOC_52",
        "section_header": "Electronic Cash/Credit Ledgers (Sec 49), Rule 61(1A) & 72-Month Retention (Sec 36)",
        "act_title": "CGST Act, 2017 (Sections 36 & 49) & Audit Standards",
        "topic_tags": "electronic cash ledger credit ledger liability register section 49 section 36 72 months 6 years audit trail books",
        "ay": "FY 2025-26 / 2026-27",
        "source_url": "https://cbic-gst.gov.in",
        "body_text": (
            "Section 49 establishes Electronic Cash, Credit, and Liability Ledgers on the portal, with Rule 61(1A) tightening automated GSTR-1/1A to GSTR-3B outflow alignment. "
            "Under Section 36, registered taxpayers must retain tax invoices, ledgers, and audit trails for 72 months (6 years) from the due date of the annual return."
        ),
    },
]

_EMBEDDER = None
_VEC_CACHE: dict[str, Any] = {"ids": [], "matrix": None, "count": 0}
_VEC_BG_LOCK = threading.Lock()
_VEC_BG_RUNNING = False


def _prefer_background_vectors() -> bool:
    from finai.local_model import is_deployment_site
    return is_deployment_site()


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
            char_budget = 0
            for i, page in enumerate(reader.pages[:120]):
                ptxt = page.extract_text() or ""
                if len(ptxt.strip()) > 60:
                    entry = f"[Page {i+1}] " + ptxt
                    pages_txt.append(entry)
                    char_budget += len(entry)
                    # Chunk loop retains at most 60 chunks (~52k chars) plus up to 25k header trim
                    if char_budget >= 85000:
                        break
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
    clean_slug = re.sub(r"[^a-zA-Z0-9_]+", "_", path.stem).strip("_")[:48]
    while idx < len(text) and c_no < max_chunks:
        part = text[idx:idx + chunk_size].strip()
        if len(part) >= 80:
            c_no += 1
            chunks.append({
                "doc_id": f"FILE_{clean_slug}_{c_no:02d}",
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
    conn = sqlite3.connect(DB_PATH, timeout=30.0)
    conn.execute("PRAGMA journal_mode=WAL")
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


def _build_missing_vectors() -> int:
    """Compute BGE-small dense vectors without holding a SQLite write lock during CPU inference."""
    embedder = _get_embedder()
    if embedder is None:
        return 0
    with _conn() as conn:
        rows = conn.execute("SELECT doc_id, section_header, topic_tags, body_text FROM rag_chunks").fetchall()
    if not rows:
        return 0
    texts = [f"{r[1]} | {r[2]} | {r[3]}" for r in rows]
    embeddings = list(embedder.embed(texts, batch_size=32))
    records = []
    for (doc_id, _, _, _), emb in zip(rows, embeddings):
        arr = np.asarray(emb, dtype=np.float32)
        norm = float(np.linalg.norm(arr)) or 1.0
        records.append((doc_id, EMBED_MODEL_NAME, (arr / norm).tobytes()))
    with _conn() as conn:
        conn.execute("DELETE FROM rag_vectors")
        conn.executemany("INSERT INTO rag_vectors (doc_id, model, vec) VALUES (?, ?, ?)", records)
    _invalidate_vector_cache()
    return len(records)


def _start_background_vector_build() -> None:
    global _VEC_BG_RUNNING
    with _VEC_BG_LOCK:
        if _VEC_BG_RUNNING:
            return
        _VEC_BG_RUNNING = True

    def _worker() -> None:
        global _VEC_BG_RUNNING
        try:
            _build_missing_vectors()
        except Exception:
            pass
        finally:
            with _VEC_BG_LOCK:
                _VEC_BG_RUNNING = False

    threading.Thread(target=_worker, name="finai-vector-warmup", daemon=True).start()


def ensure_indexed(
    force: bool = False,
    build_vectors: bool = True,
    background_vectors: bool = False,
) -> dict[str, Any]:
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

    if build_vectors and vec_count != existing_count:
        if background_vectors:
            _start_background_vector_build()
        else:
            built = _build_missing_vectors()
            if built:
                vec_count = built

    return {"total_chunks": existing_count, "files_indexed": len(disk_files), "vector_count": vec_count}


def _dense_vector_scores(query: str) -> dict[str, float]:
    """Compute exact cosine similarity across ALL indexed chunks using precomputed BGE-small ONNX vectors."""
    if _VEC_CACHE["matrix"] is None:
        with _conn() as conn:
            rows = conn.execute("SELECT doc_id, vec FROM rag_vectors WHERE model = ?", (EMBED_MODEL_NAME,)).fetchall()
            if not rows:
                return {}
            _VEC_CACHE["ids"] = [r[0] for r in rows]
            _VEC_CACHE["matrix"] = np.vstack([np.frombuffer(r[1], dtype=np.float32) for r in rows])
            _VEC_CACHE["count"] = len(_VEC_CACHE["ids"])

    ids = _VEC_CACHE["ids"]
    mat = _VEC_CACHE["matrix"]
    if mat is None or len(ids) == 0:
        return {}

    embedder = _get_embedder()
    if embedder is None:
        return {}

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
    ensure_indexed(background_vectors=_prefer_background_vectors())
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
    ensure_indexed(background_vectors=_prefer_background_vectors())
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
    ensure_indexed(background_vectors=_prefer_background_vectors())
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
    info = ensure_indexed(background_vectors=_prefer_background_vectors())
    if info["vector_count"] > 0:
        vec_model = EMBED_MODEL_NAME
    elif _VEC_BG_RUNNING:
        vec_model = "Building BGE-small vectors..."
    else:
        vec_model = "FTS5 + TF-IDF Hybrid"
    return {
        "total_chunks": info["total_chunks"],
        "curated_statutes": len(STATUTORY_CORPUS),
        "public_files": info["files_indexed"],
        "vector_count": info["vector_count"],
        "vector_model": vec_model,
        "rag_docs_dir": str(RAG_DOCS_DIR),
    }
