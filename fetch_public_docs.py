import re
import html
import requests
from pathlib import Path
from pypdf import PdfReader

OUT_DIR = Path("rag_docs")
OUT_DIR.mkdir(exist_ok=True)
HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}

def test_budget_pdfs():
    try:
        r = requests.get("https://www.indiabudget.gov.in/", timeout=15, headers=HEADERS)
        print("IndiaBudget status:", r.status_code)
        pdfs = sorted(set(re.findall(r'href=["\']([^"\']+\.pdf)["\']', r.text, re.I)))
        print("Found PDFs on indiabudget:", pdfs[:20])
    except Exception as e:
        print("IndiaBudget err:", e)

    candidates = [
        ("budget_2026_highlights.pdf", "https://www.indiabudget.gov.in/doc/Budget_Highlights.pdf"),
        ("budget_2026_memo.pdf", "https://www.indiabudget.gov.in/doc/memo.pdf"),
        ("budget_2026_finance_bill.pdf", "https://www.indiabudget.gov.in/doc/Finance_Bill.pdf"),
        ("budget_2025_highlights.pdf", "https://www.indiabudget.gov.in/ub2025-26/bh/bh1.pdf"),
        ("budget_2025_memo.pdf", "https://www.indiabudget.gov.in/ub2025-26/memo/memo.pdf"),
        ("cbic_cgst_act_en.html", "https://cbic-gst.gov.in/english/CGST-bill-e.html"),
        ("cbic_cgst_act_root.html", "https://cbic-gst.gov.in/CGST-bill-e.html"),
    ]
    for name, url in candidates:
        try:
            r = requests.get(url, timeout=20, headers=HEADERS)
            ct = r.headers.get("Content-Type", "")
            print(f"{name}: status={r.status_code}, len={len(r.content)}, ctype={ct}")
            if r.status_code == 200 and len(r.content) > 5000:
                if name.endswith(".pdf") and b"%PDF" in r.content[:1024]:
                    (OUT_DIR / name).write_bytes(r.content)
                    reader = PdfReader(str(OUT_DIR / name))
                    print(f"  -> Saved PDF {name} ({len(reader.pages)} pages)")
                elif name.endswith(".html"):
                    raw = r.content.decode("utf-8", errors="ignore")
                    raw = re.sub(r"<script.*?</script>", " ", raw, flags=re.S | re.I)
                    raw = re.sub(r"<style.*?</style>", " ", raw, flags=re.S | re.I)
                    clean = re.sub(r"<[^>]+>", " ", raw)
                    clean = html.unescape(re.sub(r"\s+", " ", clean)).strip()
                    txt_name = name.replace(".html", ".txt")
                    (OUT_DIR / txt_name).write_text(f"SOURCE_URL: {url}\n\n{clean}", encoding="utf-8")
                    print(f"  -> Saved TXT {txt_name} ({len(clean)} chars)")
        except Exception as e:
            print(f"{name}: ERR {e}")

if __name__ == "__main__":
    test_budget_pdfs()
