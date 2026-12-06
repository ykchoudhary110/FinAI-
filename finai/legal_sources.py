"""Official-source registry for the local legal knowledge base.

Integrates the Offline Hybrid RAG engine (`finai.rag`) so search works offline
immediately with curated statutes + downloaded `rag_docs/` files, while still
supporting one-click live web refresh from official government portals.
"""
from __future__ import annotations

import html
import re
from pathlib import Path
import urllib.request

from finai.rag import RAG_DOCS_DIR, ensure_indexed, search_hybrid

SOURCES = [
    {"title": "Income Tax Department — Current e-filing updates", "url": "https://www.incometax.gov.in/iec/foportal/latest-news", "filename": "incometax_latest_news.txt"},
    {"title": "Income Tax Department — Income tax returns guidance", "url": "https://www.incometax.gov.in/iec/foportal/help/all-topics/e-filing-services/income-tax-returns", "filename": "incometax_returns_help.txt"},
    {"title": "Income Tax Department — Salaried return applicability", "url": "https://www.incometax.gov.in/iec/foportal/help/individual/return-applicable-1", "filename": "incometax_individual_salaried.txt"},
    {"title": "CBIC — CGST Act, 2017", "url": "https://cbic-gst.gov.in/hindi/CGST-bill-e.html", "filename": "cbic_cgst_act_2017.txt"},
    {"title": "CBIC — IGST Act, 2017", "url": "https://cbic-gst.gov.in/hindi/IGST-bill-e.html", "filename": "cbic_igst_act_2017.txt"},
    {"title": "CBIC — CGST Rules", "url": "https://cbic-gst.gov.in/hindi/cgst-rules.html", "filename": "cbic_cgst_rules.txt"},
    {"title": "CBIC — Central Tax notifications", "url": "https://cbic-gst.gov.in/hindi/central-tax-notifications.html", "filename": "cbic_central_tax_notifications.txt"},
    {"title": "CBIC — GST Circulars", "url": "https://cbic-gst.gov.in/hindi/circulars.html", "filename": "cbic_circulars_gst.txt"},
    {"title": "CBIC — Sectoral GST FAQs", "url": "https://cbic-gst.gov.in/hindi/sectoral-faq.html", "filename": "cbic_sectoral_faq.txt"},
    {"title": "GST Council Portal", "url": "https://gstcouncil.gov.in/", "filename": "gst_council_home.txt"},
    {"title": "GST Portal — GSTR-2B advisory", "url": "https://tutorial.gst.gov.in/offlineutilities/returns/GSTR2B/GSTR-2B_Advisory.pdf", "filename": "gst_portal_gstr2b_advisory.pdf"},
    {"title": "India Budget 2026 — Finance Bill Memorandum", "url": "https://www.indiabudget.gov.in/doc/memo.pdf", "filename": "budget_2026_memo.pdf"},
    {"title": "India Budget 2026 — Finance Bill", "url": "https://www.indiabudget.gov.in/doc/Finance_Bill.pdf", "filename": "budget_2026_finance_bill.pdf"},
    {"title": "India Budget 2026 — Budget Speech", "url": "https://www.indiabudget.gov.in/doc/Budget_Speech.pdf", "filename": "budget_2026_speech.pdf"},
    {"title": "India Budget 2026 — Key Features", "url": "https://www.indiabudget.gov.in/doc/Key_to_Budget_Document_2026.pdf", "filename": "budget_2026_key_features.pdf"},
    {"title": "India Budget 2026 — Tax Receipts", "url": "https://www.indiabudget.gov.in/doc/rec/tr.pdf", "filename": "budget_2026_receipts.pdf"},
]


def refresh() -> tuple[int, list[str]]:
    """Fetch fresh public government pages/PDFs into rag_docs/ and re-index FTS5."""
    RAG_DOCS_DIR.mkdir(exist_ok=True)
    saved, errors = 0, []
    for source in SOURCES:
        dest = RAG_DOCS_DIR / source["filename"]
        try:
            request = urllib.request.Request(source["url"], headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"})
            with urllib.request.urlopen(request, timeout=20) as response:
                data = response.read()
            if source["filename"].endswith(".pdf"):
                if len(data) < 500:
                    raise ValueError("Empty PDF response")
                dest.write_bytes(data)
            else:
                raw = data.decode("utf-8", errors="ignore")
                raw = re.sub(r"<script.*?</script>", " ", raw, flags=re.S | re.I)
                raw = re.sub(r"<style.*?</style>", " ", raw, flags=re.S | re.I)
                clean = re.sub(r"<[^>]+>", " ", raw)
                clean = html.unescape(re.sub(r"\s+", " ", clean)).strip()
                if len(clean) < 100:
                    raise ValueError("No readable text returned")
                dest.write_text(f"SOURCE_URL: {source['url']}\n\n{clean}", encoding="utf-8")
            saved += 1
        except Exception as exc:
            errors.append(f"{source['title']}: {exc}")
    ensure_indexed(force=True)
    return saved, errors


def search(query: str, top_k: int = 5) -> list[dict]:
    """Offline hybrid RAG search returning ranked statutory + official document chunks."""
    rows = search_hybrid(query, top_k=top_k)
    return [
        {
            "doc_id": r["doc_id"],
            "title": r["title"],
            "topic": r["topic"],
            "url": r["url"],
            "snippet": r["snippet"],
            "content": r["content"],
            "fetched_at": r["ay"],
            "score": r["score"],
            "latency_ms": r.get("latency_ms", 0.0),
        }
        for r in rows
    ]
