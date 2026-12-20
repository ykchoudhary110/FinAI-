"""Test suite for FinAI deterministic rule engines."""
from __future__ import annotations

import pytest
from finai.rules import (
    gst, gst_reverse, rule_88a_setoff, tds_estimate, income_tax, capital_gains, emi, hra_exemption,
    presumptive_44ada, presumptive_44ad, blocked_credit_17_5, rule_86b_check,
)
from finai.gst_engine import resolve_rate
from finai.validators import validate_gst, validate_income_tax, validate_rule_88a
from finai.catalog import by_code, find_candidates, CATALOG
from finai.parser import parse_transaction
from finai.rag import search_hybrid, stats as rag_stats, list_documents, compare_retrieval_modes
from finai.chatbot import answer_query
from finai.ocr import extract_invoice_fields, scan_invoice_image
import finai.storage as storage


# ==================== GST rules ====================

class TestGST:
    def test_intrastate(self):
        r = gst(100000, 18, False)
        assert r["taxable_value"] == 100000.0
        assert r["gst_amount"] == 18000.0
        assert r["cgst"] == 9000.0
        assert r["sgst"] == 9000.0
        assert r["igst"] == 0.0
        assert r["invoice_total"] == 118000.0

    def test_interstate(self):
        r = gst(100000, 18, True)
        assert r["igst"] == 18000.0
        assert r["cgst"] == 0.0
        assert r["sgst"] == 0.0

    def test_exempt_zero_rate(self):
        r = gst(50000, 0, False)
        assert r["gst_amount"] == 0.0
        assert r["invoice_total"] == 50000.0

    def test_28_percent(self):
        r = gst(200000, 28, False)
        assert r["gst_amount"] == 56000.0
        assert r["cgst"] == 28000.0

    def test_5_percent(self):
        r = gst(100000, 5, True)
        assert r["gst_amount"] == 5000.0
        assert r["igst"] == 5000.0


# ==================== GST engine ====================

class TestGSTEngine:
    def test_valid_code(self):
        r = resolve_rate("9403")
        assert r.rate == 18.0
        assert r.name == "Office furniture"

    def test_unknown_code_raises(self):
        with pytest.raises(ValueError, match="Unrecognized"):
            resolve_rate("9999999")

    def test_interstate_split(self):
        r = resolve_rate("8703", is_interstate=True)
        assert r.igst == 28.0
        assert r.cgst == 0.0

    def test_date_valid(self):
        r = resolve_rate("9403", transaction_date="2024-06-15")
        assert r.is_valid_for_date is True

    def test_date_before_gst(self):
        r = resolve_rate("9403", transaction_date="2016-01-01")
        assert r.is_valid_for_date is False

    def test_blocked_credit_flag(self):
        r = resolve_rate("8703")
        assert r.itc_eligible is False


# ==================== Validators ====================

class TestValidators:
    def test_valid_intrastate(self):
        r = validate_gst(100000, 18000, 9000, 9000, 0, 118000, False)
        assert r["valid"] is True

    def test_valid_interstate(self):
        r = validate_gst(100000, 18000, 0, 0, 18000, 118000, True)
        assert r["valid"] is True

    def test_bad_split(self):
        r = validate_gst(100000, 18000, 5000, 5000, 0, 118000, False)
        assert r["valid"] is False

    def test_bad_total(self):
        r = validate_gst(100000, 18000, 9000, 9000, 0, 999999, False)
        assert r["valid"] is False

    def test_negative(self):
        r = validate_gst(-100, 18000, 9000, 9000, 0, 118000, False)
        assert r["valid"] is False


# ==================== Income tax ====================

class TestIncomeTax:
    def test_new_regime_below_rebate(self):
        t = income_tax(1200000, "new")
        assert t["total_tax"] == 0.0

    def test_new_regime_above_rebate(self):
        t = income_tax(2000000, "new")
        assert t["total_tax"] > 0

    def test_old_regime_with_deductions(self):
        t = income_tax(1200000, "old", deductions=150000, hra=100000, home_loan=200000)
        assert t["deductions_allowed"] > 50000

    def test_old_vs_new(self):
        new = income_tax(800000, "new")
        old = income_tax(800000, "old")
        assert new["total_tax"] == 0.0  # Both should be 0 under rebate


# ==================== Capital gains ====================

class TestCapitalGains:
    def test_stcg(self):
        cg = capital_gains(100000, 0, 0)
        assert cg["stcg_tax"] == 20000.0

    def test_ltcg_exemption(self):
        cg = capital_gains(0, 125000, 0)
        assert cg["ltcg_equity_tax"] == 0.0  # Fully exempt

    def test_ltcg_above_exemption(self):
        cg = capital_gains(0, 225000, 0)
        assert cg["taxable_ltcg_equity"] == 100000.0
        assert cg["ltcg_equity_tax"] == 12500.0

    def test_cess_applied(self):
        cg = capital_gains(100000, 0, 0)
        assert cg["cess"] > 0


# ==================== EMI ====================

class TestEMI:
    def test_basic_emi(self):
        e = emi(5000000, 8.5, 240)
        assert e["monthly_emi"] > 0
        assert e["total_payment"] > e["principal"]

    def test_zero_rate(self):
        e = emi(1200000, 0, 12)
        assert e["monthly_emi"] == 100000.0

    def test_total_interest(self):
        e = emi(1000000, 10, 120)
        assert e["total_interest"] > 0
        assert abs(e["total_payment"] - (e["principal"] + e["total_interest"])) < 0.02


# ==================== HRA ====================

class TestHRA:
    def test_metro(self):
        h = hra_exemption(600000, 240000, 240000, True)
        assert h["exempt_hra"] > 0
        assert h["exempt_hra"] <= h["actual_hra"]

    def test_non_metro(self):
        h = hra_exemption(600000, 240000, 240000, False)
        assert h["percent_of_basic"] == 240000.0  # 40% of 600k

    def test_zero_rent(self):
        h = hra_exemption(600000, 240000, 0, True)
        assert h["exempt_hra"] == 0.0  # rent - 10% basic = negative → 0


# ==================== Presumptive tax ====================

class TestPresumptive:
    def test_44ada(self):
        r = presumptive_44ada(5000000)
        assert r["taxable_profit"] == 2500000.0

    def test_44ad(self):
        r = presumptive_44ad(8000000, 2000000)
        assert r["digital_profit"] == 480000.0
        assert r["cash_profit"] == 160000.0
        assert r["total_profit"] == 640000.0


# ==================== Blocked credit ====================

class TestBlockedCredit:
    def test_motor_vehicle(self):
        r = blocked_credit_17_5("motor vehicle")
        assert r["is_blocked"] is True
        assert "17(5)(a)" in r["section"]

    def test_food(self):
        r = blocked_credit_17_5("restaurant catering")
        assert r["is_blocked"] is True

    def test_eligible(self):
        r = blocked_credit_17_5("office supplies")
        assert r["is_blocked"] is False


# ==================== Rule 86B ====================

class TestRule86B:
    def test_compliant(self):
        r = rule_86b_check(500000, 10000)
        assert r["compliant"] is True

    def test_non_compliant(self):
        r = rule_86b_check(500000, 100)
        assert r["compliant"] is False


# ==================== Catalog ====================

class TestCatalog:
    def test_catalog_size(self):
        assert len(CATALOG) >= 20

    def test_by_code(self):
        item = by_code("9403")
        assert item is not None
        assert item["kind"] == "HSN"

    def test_find_candidates(self):
        results = find_candidates("laptop computer")
        assert len(results) > 0


# ==================== Parser ====================

class TestParser:
    def test_amount_extraction(self):
        r = parse_transaction("I sold goods for Rs 50,000")
        assert r["amount"] == 50000.0

    def test_purchase_detection(self):
        r = parse_transaction("I purchased a laptop for 45000")
        assert r["transaction_type"] == "purchase"

    def test_interstate_detection(self):
        r = parse_transaction("sold to customer in Mumbai interstate")
        assert r["interstate"] is True

    def test_needs_classification(self):
        r = parse_transaction("I made a sale of 200000")
        assert r["needs_classification"] is True
        assert len(r["quick_picks"]) > 0

    def test_no_classification_needed(self):
        r = parse_transaction("sold 5 office chairs for 45000")
        assert r["needs_classification"] is False


# ==================== Upgraded Rules (Marginal Relief, Surcharge, Reverse GST, Rule 88A) ====================

class TestUpgradedRules:
    def test_section_87a_marginal_relief(self):
        # Gross 12,85,000 - 75,000 std ded = 12,10,000 taxable (10,000 excess over 12L)
        t = income_tax(1285000, "new")
        assert t["taxable_income"] == 1210000.0
        assert t["marginal_relief"] > 0
        assert t["total_tax"] == 10400.0  # 10,000 + 4% cess
        assert validate_income_tax(t)["valid"] is True

    def test_high_income_surcharge(self):
        t = income_tax(8000000, "new")
        assert t["surcharge"] > 0
        assert validate_income_tax(t)["valid"] is True

    def test_reverse_gst(self):
        r = gst_reverse(118000, 18, False)
        assert r["taxable_value"] == 100000.0
        assert r["gst_amount"] == 18000.0
        assert r["cgst"] == 9000.0
        assert validate_gst(r["taxable_value"], r["gst_amount"], r["cgst"], r["sgst"], r["igst"], r["invoice_total"], False)["valid"] is True

    def test_date_aware_gst_2_0_cement(self):
        pre = resolve_rate("2523", transaction_date="2025-09-21")
        post = resolve_rate("2523", transaction_date="2025-09-22")
        assert pre.rate == 28.0
        assert post.rate == 18.0

    def test_rule_88a_setoff(self):
        res = rule_88a_setoff(100000, 80000, 80000, 150000, 40000, 20000)
        assert res["cash_payable"]["total"] == 50000.0
        assert res["igst_exhausted_first"] is True
        assert validate_rule_88a(res)["valid"] is True


# ==================== Hybrid RAG, Chatbot & Audit Chain ====================

class TestRAGChatbotAndAudit:
    def test_hybrid_rag_colloquial_and_gst2(self):
        assert rag_stats()["total_chunks"] >= 19
        hits_dinner = search_hybrid("can i claim gst back on client restaurant dinner", top_k=3)
        assert hits_dinner and hits_dinner[0]["doc_id"] == "DOC_08"
        hits_gst2 = search_hybrid("GST 2.0 rate on cement and ACs", top_k=3)
        assert hits_gst2 and any(h["doc_id"] == "DOC_16" for h in hits_gst2)

    def test_chatbot_deterministic_grounding(self):
        res = answer_query("I sold laptops for Rs 80,000 interstate", use_ollama=False, auto_save=False)
        assert res["computation"]["intent"] == "gst_calculation"
        assert res["computation"]["calc"]["igst"] == 14400.0
        assert len(res["rag_hits"]) > 0

    def test_audit_chain_tamper_detection(self, tmp_path, monkeypatch):
        test_db = tmp_path / "test_finai.db"
        monkeypatch.setattr(storage, "DB_PATH", test_db)
        storage.save("test_tx", {"a": 1}, {"b": 2})
        storage.save("test_tx", {"a": 3}, {"b": 4})
        assert storage.verify_chain()["valid"] is True
        # Tamper with record #1
        with storage.connection() as conn:
            conn.execute("UPDATE transactions SET result_json = '{\"b\":999}' WHERE id = 1")
        v = storage.verify_chain()
        assert v["valid"] is False
        assert len(v["tampered_ids"]) >= 1

    def test_tds_and_document_registry_and_ablation(self):
        t = tds_estimate(100000, "194J_PROF")
        assert t["tds_deducted"] == 10000.0
        assert t["net_payable"] == 90000.0

        s = rag_stats()
        assert s["vector_count"] >= 50
        reg = list_documents()
        assert len(reg["statutes"]) >= 52
        assert len(reg["files"]) >= 16
        assert (len(reg["statutes"]) + len(reg["files"])) >= 60

        modes = compare_retrieval_modes("client restaurant dinner gst", top_k=2)
        assert len(modes) == 3
        assert modes["Hybrid Neural + Weighted RAG"][0]["doc_id"] == "DOC_08"

        # Verify 2025-2026 newly added corpus docs retrieve cleanly
        assert search_hybrid("How does GST Invoice Management System IMS accept reject work?", top_k=1)[0]["doc_id"] == "DOC_36"
        assert search_hybrid("Section 128A GST amnesty interest penalty waiver SPL-01", top_k=1)[0]["doc_id"] == "DOC_38"
        assert search_hybrid("Crypto VDA Bitcoin 30% tax Section 115BBH", top_k=1)[0]["doc_id"] == "DOC_25"
        assert search_hybrid("MSME delayed payment 45 days Section 43B(h) TReDS", top_k=1)[0]["doc_id"] == "DOC_27"

    def test_parser_paid_expenses_and_rule88a_chat(self):
        p = parse_transaction("Paid 25000 for client restaurant dinner")
        assert p["transaction_type"] == "purchase"
        assert p["candidates"][0]["code"] == "2106"

        p2 = parse_transaction("Sold Portland cement for 1,20,000")
        assert p2["candidates"][0]["code"] == "2523"

        r88 = answer_query(
            "Setoff IGST output 100000 CGST 80000 SGST 80000 with IGST ITC 150000 CGST 40000 SGST 20000",
            use_ollama=False,
            auto_save=False,
        )
        assert r88["computation"]["intent"] == "rule_88a_setoff"
        assert r88["computation"]["calc"]["cash_payable"]["total"] == 50000.0

    def test_rag_benchmark_formal_and_colloquial_100pct(self):
        from run_real_benchmark import QUERIES
        for qid, qtype, target_doc, qtext in QUERIES:
            hits = search_hybrid(qtext, top_k=1)
            assert hits and hits[0]["doc_id"] == target_doc, f"{qid} ({qtype}) missed: expected {target_doc}, got {hits}"

    def test_all_ui_workspaces_render(self):
        from pathlib import Path
        from streamlit.testing.v1 import AppTest
        app_path = Path(__file__).resolve().parent.parent / "app.py"
        at = AppTest.from_file(str(app_path), default_timeout=20)
        at.run()
        assert not at.exception
        for ws in list(at.sidebar.radio[0].options):
            at.sidebar.radio[0].set_value(ws).run()
            assert not at.exception, f"UI error in workspace {ws}: {at.exception}"

    def test_invoice_ocr_extraction(self):
        import io
        from PIL import Image, ImageDraw
        sample_text = (
            "TAX INVOICE\nSupplier: TechMart India\nGSTIN: 27AAACT2727Q1ZW\n"
            "Invoice No: INV-2026-409\nDate: 2026-10-15\nItem: 2 Laptops\nGrand Total: Rs 118000"
        )
        fields = extract_invoice_fields(sample_text)
        assert "27AAACT2727Q1ZW" in fields["gstins"]
        assert fields["invoice_no"] == "INV-2026-409"
        assert fields["amount"] == 118000.0
        assert fields["parsed"]["candidates"][0]["code"] == "8471"

        img = Image.new("RGB", (600, 260), "white")
        d = ImageDraw.Draw(img)
        d.text((20, 20), "TAX INVOICE\nGSTIN: 27AAACT2727Q1ZW\nInvoice No: INV-99\nItem: Laptop\nGrand Total: Rs 59000", fill="black")
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        res = scan_invoice_image(buf.getvalue())
        assert res["avg_confidence"] > 50.0
        assert res["amount"] == 59000.0


class TestCloudVsLocalModelRouting:
    def test_local_mode_isolates_from_gemini_even_with_key(self, monkeypatch):
        import finai.local_model as lm

        for var in ("SPACE_ID", "SPACE_HOST", "HF_SPACE", "STREAMLIT_SHARING_MODE", "IS_STREAMLIT_CLOUD", "FINAI_DEPLOY_MODE"):
            monkeypatch.delenv(var, raising=False)
        monkeypatch.setenv("GEMINI_API_KEY", "AIzaShouldNotBeUsedLocally")
        lm.reset_runtime_cache()

        assert lm.is_deployment_site() is False
        info = lm.backend_info()
        assert info["deploy_mode"] == "local"
        assert info["provider"] == "ollama"
        assert info["toggle_label"] == "Ollama Synthesis"

    def test_cloud_mode_graceful_fallback_when_key_missing(self, monkeypatch):
        import finai.local_model as lm

        monkeypatch.setenv("SPACE_ID", "ykchoudhary110/finai-enterprise")
        monkeypatch.delenv("GEMINI_API_KEY", raising=False)
        monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
        monkeypatch.delenv("FINAI_DEPLOY_MODE", raising=False)
        lm.reset_runtime_cache()

        assert lm.is_deployment_site() is True
        online, msg = lm.status()
        assert online is False
        assert "GEMINI_API_KEY" in msg
        info = lm.backend_info()
        assert info["deploy_mode"] == "cloud"
        assert info["provider"] == "gemini"
        assert info["toggle_label"] == "Gemini Synthesis"

    def test_cloud_gemini_discovery_429_fallback_and_ui_label(self, monkeypatch):
        import io
        import json
        import urllib.error
        import urllib.request
        import finai.local_model as lm

        monkeypatch.setenv("FINAI_DEPLOY_MODE", "cloud")
        monkeypatch.setenv("GEMINI_API_KEY", "AIzaFakeCloudTestKey")
        monkeypatch.delenv("GEMINI_MODEL", raising=False)
        lm.reset_runtime_cache()

        class _FakeResponse:
            def __init__(self, body: dict):
                self._raw = json.dumps(body).encode("utf-8")

            def read(self):
                return self._raw

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

        calls = []

        def fake_urlopen(req, timeout=10):
            url = req.full_url
            calls.append(url)
            if url.endswith("/models?pageSize=100"):
                return _FakeResponse(
                    {
                        "models": [
                            {"name": "models/gemini-4-carbon", "supportedGenerationMethods": ["generateContent"]},
                            {"name": "models/gemini-3.8-flash-lite-tts", "supportedGenerationMethods": ["generateContent"]},
                            {"name": "models/gemini-3.5-flash-lite", "supportedGenerationMethods": ["generateContent"]},
                            {"name": "models/gemini-3.8-flash", "supportedGenerationMethods": ["generateContent"]},
                        ]
                    }
                )
            if "gemini-3.8-flash:generateContent" in url:
                raise urllib.error.HTTPError(url, 429, "Too Many Requests", {}, io.BytesIO(b"rate limit"))
            if "gemini-3.5-flash-lite:generateContent" in url:
                return _FakeResponse(
                    {
                        "candidates": [
                            {
                                "content": {
                                    "parts": [
                                        {"text": "internal thought", "thought": True},
                                        {"text": "Sec 87A rebate applies cleanly under Finance Act 2025."},
                                    ]
                                }
                            }
                        ]
                    }
                )
            raise AssertionError(f"Unexpected URL {url}")

        monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)

        models = lm.list_models()
        assert models == ["gemini-3.8-flash", "gemini-3.5-flash-lite"]
        assert lm.backend_info()["short_label"] == "gemini-3.8-flash"

        reply = lm.generate("Explain Sec 87A rebate", system="Be concise.")
        assert reply == "Sec 87A rebate applies cleanly under Finance Act 2025."
        # After 429 fallback to gemini-3.5-flash-lite, top-page backend indicator tracks it cleanly
        info_after = lm.backend_info()
        assert info_after["online"] is True
        assert info_after["short_label"] == "gemini-3.5-flash-lite"

        from pathlib import Path
        from streamlit.testing.v1 import AppTest

        app_file = Path(__file__).resolve().parent.parent / "app.py"
        at = AppTest.from_file(str(app_file)).run(timeout=30)
        assert not at.exception
        rendered_html = " ".join(str(getattr(el.proto, "body", "")) for el in at.get("html"))
        assert "gemini-3.5-flash-lite" in rendered_html
        lm.reset_runtime_cache()

    def test_cloud_cold_boot_non_blocking_indexing(self, monkeypatch, tmp_path):
        import time
        import finai.rag as rag

        cold_db = tmp_path / "cold_cloud.db"
        monkeypatch.setattr(rag, "DB_PATH", cold_db)
        monkeypatch.setattr(rag, "_VEC_CACHE", {"ids": [], "matrix": None, "count": 0})
        monkeypatch.setenv("FINAI_DEPLOY_MODE", "cloud")

        bg_calls = []
        monkeypatch.setattr(rag, "_start_background_vector_build", lambda: bg_calls.append(True))
        monkeypatch.setattr(
            rag,
            "_build_missing_vectors",
            lambda: (_ for _ in ()).throw(AssertionError("Vector build should not run synchronously in cloud cold boot")),
        )

        info = rag.ensure_indexed(build_vectors=True, background_vectors=True)

        assert info["total_chunks"] >= 52
        assert info["vector_count"] == 0
        assert bg_calls == [True]

        hits = rag.search_hybrid("section 87a rebate marginal relief", top_k=3)
        assert hits and any("87A" in (h["title"] + h["content"]) for h in hits)
        monkeypatch.setattr(rag, "_VEC_CACHE", {"ids": [], "matrix": None, "count": 0})

    def test_ocr_invoice_no_kerning_recovery(self):
        from finai.ocr import extract_invoice_fields

        sample = (
            "TAX INVOICE\n"
            "GSTIN: 27ABCDE1234F1Z5\n"
            "Invoice No: INV-2026-10 1\n"
            "Date: 2025-09-22\n"
            "Grand Total: Rs 1,18,000.00\n"
        )
        res = extract_invoice_fields(sample)
        assert res["invoice_no"] == "INV-2026-101"
        assert res["gstins"] == ["27ABCDE1234F1Z5"]
        assert res["amount"] == 118000.0

    def test_chatbot_tds_and_temporal_gst(self):
        from finai.chatbot import answer_query

        tds_r = answer_query("Calculate TDS 194J on Rs 1,50,000 professional fees", use_ollama=False, auto_save=False)
        assert tds_r["computation"]["intent"] == "tds_calculation"
        assert tds_r["computation"]["calc"]["net_payable"] == 135000.0

        pre_r = answer_query("Sold cement Rs 1,00,000 on 2025-09-21", use_ollama=False, auto_save=False)
        post_r = answer_query("Sold cement Rs 1,00,000 on 2025-09-22", use_ollama=False, auto_save=False)
        assert pre_r["computation"]["rate_info"]["rate"] == 28.0
        assert post_r["computation"]["rate_info"]["rate"] == 18.0

    def test_rag_unique_doc_ids_for_similar_filenames(self, tmp_path):
        from finai.rag import _extract_file_chunks

        f1 = tmp_path / "gstc_flyer_composite_mixed_supply.txt"
        f2 = tmp_path / "gstc_flyer_composition_scheme.txt"
        f1.write_text("Composite supply taxability rules under CGST Act section 8 " * 8, encoding="utf-8")
        f2.write_text("Composition levy scheme threshold under CGST Act section 10 " * 8, encoding="utf-8")
        c1 = _extract_file_chunks(f1)
        c2 = _extract_file_chunks(f2)
        assert c1 and c2
        assert c1[0]["doc_id"] != c2[0]["doc_id"]

