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
        ("pib_gst2_56th_recommendations.txt", "https://pib.gov.in/PressReleasePage.aspx?PRID=2163555"),
        ("pib_gst2_56th_faqs.txt", "https://pib.gov.in/PressReleasePage.aspx?PRID=2163560"),
        ("pib_gst2_coal_cess_2025.txt", "https://pib.gov.in/PressReleasePage.aspx?PRID=2165754"),
        ("it_2026_interplay_transitions_faq.pdf", "https://www.incometaxindia.gov.in/documents/81799/11848482/Updated-FQAs-on-Interplay%26Transitions.pdf/e10ad2b6-9495-de90-58d3-20606d8954ae?t=1775128640970"),
        ("it_2026_tola_faqs.pdf", "https://www.incometaxindia.gov.in/documents/81799/15520974/FAQs-TOLA-2026+%281%29.pdf/e77ad21b-77b1-e373-5870-f39d9cd04c8e?t=1785835602798"),
        ("it_portal_taxpayer_charter.pdf", "https://www.incometax.gov.in/iec/foportal/sites/default/files/2024-04/taxpayer-charter-english.pdf"),
        ("cbic_gst_comprehensive_update.pdf", "https://cbic-gst.gov.in/pdf/01062019-GST-An-Update.pdf"),
        ("gstc_flyer_itc_mechanism.pdf", "https://gstcouncil.gov.in/sites/default/files/e-version-gst-flyers/Input%20Tax%20Credit%20Mechanism-050819.pdf"),
        ("gstc_flyer_reverse_charge_rcm.pdf", "https://gstcouncil.gov.in/sites/default/files/e-version-gst-flyers/Reverse%20charge%20Mechanism.pdf"),
        ("gstc_flyer_tax_invoice.pdf", "https://gstcouncil.gov.in/sites/default/files/e-version-gst-flyers/Tax_Invoice_and_other_new.pdf"),
        ("gstc_flyer_time_of_supply.pdf", "https://gstcouncil.gov.in/sites/default/files/e-version-gst-flyers/Time%20of%20supply%20in%20GST.pdf"),
        ("gstc_flyer_valuation_gst.pdf", "https://gstcouncil.gov.in/sites/default/files/e-version-gst-flyers/Valution_in_GST_new.pdf"),
        ("gstc_flyer_composition_scheme.pdf", "https://gstcouncil.gov.in/sites/default/files/e-version-gst-flyers/composition-levy-scheme.pdf"),
        ("gstc_flyer_annual_return_gstr9.pdf", "https://gstcouncil.gov.in/sites/default/files/e-version-gst-flyers/gst-annual-return.pdf"),
        ("gstc_flyer_credit_note.pdf", "https://gstcouncil.gov.in/sites/default/files/e-version-gst-flyers/Credit%20Note%20under%20GST.pdf"),
        ("gstc_flyer_debit_note.pdf", "https://gstcouncil.gov.in/sites/default/files/e-version-gst-flyers/Debit%20Notes%20in%20GST.pdf"),
        ("gstc_flyer_composite_mixed_supply.pdf", "https://gstcouncil.gov.in/sites/default/files/e-version-gst-flyers/Composite%20supply%20&%20Mixed%20Supply-050819.pdf"),
        ("gstc_flyer_accounts_records_audit.pdf", "https://gstcouncil.gov.in/sites/default/files/e-version-gst-flyers/accounts-and-records-rules.pdf"),
        ("gstc_flyer_gst_tds_mechanism.pdf", "https://gstcouncil.gov.in/sites/default/files/e-version-gst-flyers/TDS_Mechanism_Under_GST07032018.pdf"),
        ("gstc_flyer_gst_tcs_mechanism.pdf", "https://gstcouncil.gov.in/sites/default/files/e-version-gst-flyers/TCS%20MECHANISM.pdf"),
        ("gstc_flyer_refund_mechanism.pdf", "https://gstcouncil.gov.in/sites/default/files/e-version-gst-flyers/refund-in-gst.pdf"),
        ("gstc_flyer_zero_rated_exports.pdf", "https://gstcouncil.gov.in/sites/default/files/e-version-gst-flyers/Zero%20ratings%20of%20suplies.pdf"),
        ("gstc_flyer_works_contracts.pdf", "https://gstcouncil.gov.in/sites/default/files/e-version-gst-flyers/Work%20Contracts%20in%20GST.pdf"),
        ("gstc_flyer_electronic_cash_credit_ledger.pdf", "https://gstcouncil.gov.in/sites/default/files/e-version-gst-flyers/Electronic%20Cash%20Ledgers-050819.pdf"),
        ("gstc_flyer_registration.pdf", "https://gstcouncil.gov.in/sites/default/files/e-version-gst-flyers/Registration_under_GST_Law_new.pdf"),
        ("gstc_flyer_advance_ruling.pdf", "https://gstcouncil.gov.in/sites/default/files/e-version-gst-flyers/Advance_Ruling_Mechanism.pdf"),
        ("gstc_flyer_appeals_review.pdf", "https://gstcouncil.gov.in/sites/default/files/e-version-gst-flyers/Appeals_Review_Mechanism.pdf"),
        ("gstc_flyer_compensation_cess.pdf", "https://gstcouncil.gov.in/sites/default/files/e-version-gst-flyers/Compensation%20Cess-050819.pdf"),
        ("icai_2026_finance_bill_proposals.pdf", "https://resource.cdn.icai.org/90654dtc-aps4061.pdf"),
        ("icai_2026_finance_bill_suggestions.pdf", "https://resource.cdn.icai.org/90672dtc-aps4081.pdf"),
        ("icai_2025_tax_audit_limits_guidelines.pdf", "https://resource.cdn.icai.org/87307dtc-aps1799-gazette-notification.pdf"),
        ("icai_2026_tax_times_may.pdf", "https://resource.cdn.icai.org/92053dtc-aps4900.pdf"),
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
