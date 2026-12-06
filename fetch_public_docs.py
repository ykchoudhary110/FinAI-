import re
import html
import requests
from pathlib import Path
from pypdf import PdfReader

OUT_DIR = Path("rag_docs")
OUT_DIR.mkdir(exist_ok=True)
HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}


def fetch_clean_text(url: str) -> str:
    r = requests.get(url, timeout=20, headers=HEADERS)
    r.raise_for_status()
    raw = r.content.decode("utf-8", errors="ignore")
    raw = re.sub(r"<script.*?</script>", " ", raw, flags=re.S | re.I)
    raw = re.sub(r"<style.*?</style>", " ", raw, flags=re.S | re.I)
    clean = re.sub(r"<[^>]+>", " ", raw)
    clean = html.unescape(re.sub(r"\s+", " ", clean)).strip()
    return clean


def main():
    targets = [
        ("cbic_cgst_act_2017.txt", "https://cbic-gst.gov.in/hindi/CGST-bill-e.html"),
        ("cbic_igst_act_2017.txt", "https://cbic-gst.gov.in/hindi/IGST-bill-e.html"),
        ("cbic_cgst_rules.txt", "https://cbic-gst.gov.in/hindi/cgst-rules.html"),
        ("cbic_central_tax_notifications.txt", "https://cbic-gst.gov.in/hindi/central-tax-notifications.html"),
        ("cbic_circulars_gst.txt", "https://cbic-gst.gov.in/hindi/circulars.html"),
        ("cbic_sectoral_faq.txt", "https://cbic-gst.gov.in/hindi/sectoral-faq.html"),
        ("incometax_latest_news.txt", "https://www.incometax.gov.in/iec/foportal/latest-news"),
        ("incometax_returns_help.txt", "https://www.incometax.gov.in/iec/foportal/help/all-topics/e-filing-services/income-tax-returns"),
        ("incometax_individual_salaried.txt", "https://www.incometax.gov.in/iec/foportal/help/individual/return-applicable-1"),
        ("gst_council_home.txt", "https://gstcouncil.gov.in/"),
        ("gst_portal_gstr2b_advisory.pdf", "https://tutorial.gst.gov.in/offlineutilities/returns/GSTR2B/GSTR-2B_Advisory.pdf"),
        ("budget_2026_memo.pdf", "https://www.indiabudget.gov.in/doc/memo.pdf"),
        ("budget_2026_finance_bill.pdf", "https://www.indiabudget.gov.in/doc/Finance_Bill.pdf"),
        ("budget_2026_speech.pdf", "https://www.indiabudget.gov.in/doc/Budget_Speech.pdf"),
        ("budget_2026_key_features.pdf", "https://www.indiabudget.gov.in/doc/Key_to_Budget_Document_2026.pdf"),
        ("budget_2026_receipts.pdf", "https://www.indiabudget.gov.in/doc/rec/tr.pdf"),
    ]

    for fname, url in targets:
        dest = OUT_DIR / fname
        try:
            if fname.endswith(".pdf"):
                r = requests.get(url, timeout=25, headers=HEADERS)
                if r.status_code == 200 and b"%PDF" in r.content[:1024]:
                    dest.write_bytes(r.content)
                    pages = len(PdfReader(str(dest)).pages)
                    print(f"OK PDF : {fname} ({len(r.content)//1024} KB, {pages} pages)")
                else:
                    print(f"SKIP PDF: {fname} status={r.status_code}")
            else:
                txt = fetch_clean_text(url)
                if len(txt) > 300:
                    dest.write_text(f"SOURCE_URL: {url}\n\n{txt}", encoding="utf-8")
                    print(f"OK TXT : {fname} ({len(txt)} chars)")
                else:
                    print(f"SKIP TXT: {fname} too short ({len(txt)})")
        except Exception as e:
            print(f"FAIL   : {fname} -> {e}")


if __name__ == "__main__":
    main()
