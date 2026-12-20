"""Unified FinAI Chatbot combining Offline Hybrid Vector+Lexical RAG, Deterministic Rules, Guardrails & Optional Ollama."""
from __future__ import annotations

import json
import re
from typing import Any

from finai.gst_engine import resolve_rate
from finai.local_model import backend_info, generate as ollama_generate
from finai.parser import parse_transaction
from finai.rag import search_hybrid
from finai.rules import (
    blocked_credit_17_5,
    capital_gains,
    emi,
    gst,
    gst_reverse,
    income_tax,
    presumptive_44ad,
    presumptive_44ada,
    rule_88a_setoff,
    tds_estimate,
)
from finai.storage import save
from finai.validators import validate_gst, validate_income_tax, validate_rule_88a

SYSTEM_PROMPT = """You are FinAI CA Pro, an offline Indian Chartered Accountant and Tax/GST advisory engine.
STRICT OPERATING CONSTRAINTS:
1. Never compute, adjust, or alter any Rupee figure or tax percentage yourself.
2. Explain using strictly the Verified Deterministic Engine Results and Retrieved Statutory RAG Excerpts supplied below.
3. Structure reasoning cleanly like a practicing CA: (a) Governing Statute & Applicability, (b) Conditions / Thresholds, (c) Verified Numbers & Rationale, (d) Actionable Compliance Step.
4. Cite exact sections (e.g., Sec 115BAC, Sec 87A, Sec 194J, Sec 44AB/63, CGST Sec 17(5), Rule 88A) cleanly without emojis or filler."""


def _parse_indian_number(num_str: str, unit: str | None) -> float:
    raw = float(num_str.replace(",", ""))
    u = (unit or "").lower()
    if u.startswith(("crore", "cr")):
        return raw * 10_000_000
    if u.startswith(("lakh", "lac", "l")):
        return raw * 100_000
    if u == "k":
        return raw * 1_000
    return raw


def _extract_indian_amounts(text: str) -> list[float]:
    t = text.lower().replace("₹", " ")
    t = re.sub(r"\brs\.?\s*", " ", t)
    amounts: list[float] = []
    pattern = re.compile(r"(?<![\w.])(\d[\d,]*(?:\.\d+)?)\s*(crores?|cr|lakhs?|lacs?|l\b|k\b)?", re.I)
    for num_str, unit in pattern.findall(t):
        val = _parse_indian_number(num_str, unit)
        if unit or (val >= 1000 and val not in {2017, 2019, 2022, 2024, 2025, 2026, 2027}):
            amounts.append(val)
    return amounts


def _extract_labeled_amount(text: str, keywords: tuple[str, ...]) -> float:
    t = text.lower().replace("₹", " ")
    t = re.sub(r"\brs\.?\s*", " ", t)
    num_pat = r"(\d[\d,]*(?:\.\d+)?)\s*(crores?|cr|lakhs?|lacs?|l\b|k\b)?"
    for kw in keywords:
        # e.g. "1.5 lakh 80C" or "80C 1.5 lakh" or "deductions of 150000"
        m1 = re.search(rf"{num_pat}\s+(?:of\s+)?(?:in\s+)?{re.escape(kw)}", t)
        if m1:
            return _parse_indian_number(m1.group(1), m1.group(2))
        m2 = re.search(rf"{re.escape(kw)}[^\d]{{0,20}}{num_pat}", t)
        if m2:
            return _parse_indian_number(m2.group(1), m2.group(2))
    return 0.0


def _parse_rule_88a(query: str) -> dict[str, float] | None:
    q = query.lower()
    if not any(k in q for k in ("88a", "setoff", "set-off", "set off", "utilization")):
        return None
    # Split output side vs ITC side if keyword present
    parts = re.split(r"\bwith\b|\bitc\b|\bcredit\b", q, maxsplit=1)
    out_text = parts[0]
    itc_text = parts[1] if len(parts) > 1 else ""

    def head_vals(s: str) -> tuple[float, float, float]:
        def find_head(h: str) -> float:
            m = re.search(rf"{h}[^\d]{{0,15}}(\d[\d,]*(?:\.\d+)?)\s*(crores?|cr|lakhs?|lacs?|l\b|k\b)?", s)
            return _parse_indian_number(m.group(1), m.group(2)) if m else 0.0
        vals = (find_head("igst"), find_head("cgst"), find_head("sgst"))
        if any(vals):
            return vals
        nums = _extract_indian_amounts(s)
        return (nums[0] if len(nums) > 0 else 0.0, nums[1] if len(nums) > 1 else 0.0, nums[2] if len(nums) > 2 else 0.0)

    o_i, o_c, o_s = head_vals(out_text)
    c_i, c_c, c_s = head_vals(itc_text) if itc_text else (0.0, 0.0, 0.0)
    if (o_i + o_c + o_s) > 0 or (c_i + c_c + c_s) > 0:
        return {"out_igst": o_i, "out_cgst": o_c, "out_sgst": o_s, "itc_igst": c_i, "itc_cgst": c_c, "itc_sgst": c_s}
    return None


def _detect_and_compute(query: str) -> dict[str, Any]:
    """Route numerical queries into deterministic Python rule engines — never an LLM."""
    q = query.lower()
    amounts = _extract_indian_amounts(query)

    # 1. Rule 88A ITC Set-Off Intent
    r88_args = _parse_rule_88a(query)
    if r88_args is not None:
        res = rule_88a_setoff(**r88_args)
        val = validate_rule_88a(res)
        return {"intent": "rule_88a_setoff", "engine": "rule_88a_setoff", "inputs": r88_args, "calc": res, "validation": val}

    # 2. GST Transaction / Invoice Intent
    gst_triggers = ("gst", "cgst", "sgst", "igst", "invoice", "sold", "bought", "purchased", "purchase", "sale", "hsn", "sac", "itc")
    if any(w in q for w in gst_triggers) and amounts:
        draft = parse_transaction(query)
        amt = amounts[-1]
        is_reverse = any(w in q for w in ("inclusive", "including gst", "reverse", "back-calc", "gross"))
        interstate = draft["interstate"]
        candidates = draft["candidates"]

        if candidates:
            item = candidates[0]
            date_m = re.search(r"\b(\d{4}-\d{2}-\d{2})\b", query)
            tx_date = date_m.group(1) if date_m else None
            rate_info = resolve_rate(item["code"], transaction_date=tx_date, is_interstate=interstate)
            calc = gst_reverse(amt, rate_info.rate, interstate) if is_reverse else gst(amt, rate_info.rate, interstate)
            val = validate_gst(
                calc["taxable_value"], calc["gst_amount"], calc["cgst"], calc["sgst"], calc["igst"], calc["invoice_total"], interstate
            )
            itc_block = blocked_credit_17_5(item["name"] + " " + q)
            return {
                "intent": "gst_calculation",
                "engine": "gst_reverse" if is_reverse else "gst_forward",
                "item": item,
                "rate_info": {
                    "code": rate_info.code,
                    "name": rate_info.name,
                    "rate": rate_info.rate,
                    "source": rate_info.source_notification,
                    "itc_eligible": rate_info.itc_eligible and not itc_block["is_blocked"],
                    "blocked_reason": rate_info.blocked_reason or itc_block.get("reason", ""),
                },
                "calc": calc,
                "validation": val,
                "interstate": interstate,
                "transaction_type": draft["transaction_type"],
            }
        return {
            "intent": "gst_needs_classification",
            "amount": amt,
            "interstate": interstate,
            "transaction_type": draft["transaction_type"],
            "quick_picks": draft["quick_picks"],
        }

    # 3. Income Tax Calculation Intent (with explicit 80C/HRA/home-loan deduction parsing)
    tax_triggers = ("income tax", "salary", "ctc", "regime", "115bac", "87a", "tax on", "my income", "pay tax", "rebate", "surcharge")
    if any(w in q for w in tax_triggers) and amounts:
        gross = _extract_labeled_amount(query, ("salary", "income", "ctc", "earning", "gross", "tax on")) or max(amounts)
        ded_80c = _extract_labeled_amount(query, ("80c", "80d", "nps", "deductions", "deduction", "ppf"))
        hra_amt = _extract_labeled_amount(query, ("hra",))
        home_amt = _extract_labeled_amount(query, ("home loan", "24b", "24(b)"))

        new_res = income_tax(gross, "new")
        old_res = income_tax(gross, "old", deductions=ded_80c, hra=hra_amt, home_loan=home_amt)
        winner = "New Regime" if new_res["total_tax"] <= old_res["total_tax"] else "Old Regime"
        saved = abs(new_res["total_tax"] - old_res["total_tax"])
        val_new = validate_income_tax(new_res)
        return {
            "intent": "income_tax_calculation",
            "engine": "income_tax",
            "gross_income": gross,
            "old_inputs": {"deductions": ded_80c, "hra": hra_amt, "home_loan": home_amt},
            "new_regime": new_res,
            "old_regime": old_res,
            "winner": winner,
            "savings": round(saved, 2),
            "validation": val_new,
        }

    # 4. Capital Gains Intent
    cg_triggers = ("stcg", "ltcg", "capital gain", "shares", "stocks", "equity", "111a", "112a", "mutual fund")
    if any(w in q for w in cg_triggers) and amounts:
        gain = max(amounts)
        if "stcg" in q or "short term" in q or "111a" in q:
            res = capital_gains(stcg_equity=gain)
        elif "property" in q or "real estate" in q or "gold" in q:
            res = capital_gains(ltcg_property=gain)
        else:
            res = capital_gains(ltcg_equity=gain)
        return {"intent": "capital_gains_calculation", "engine": "capital_gains", "gain_amount": gain, "calc": res}

    # 5. Presumptive Tax 44ADA / 44AD
    if ("44ada" in q or "freelancer" in q or "consultant" in q) and amounts:
        rec = max(amounts)
        return {"intent": "presumptive_44ada", "engine": "presumptive_44ada", "calc": presumptive_44ada(rec)}

    if "44ad" in q and amounts:
        to = max(amounts)
        calc = presumptive_44ad(0.0, to) if "cash" in q else presumptive_44ad(to, 0.0)
        return {"intent": "presumptive_44ad", "engine": "presumptive_44ad", "calc": calc}

    # 5b. TDS Deterministic Calculation Intent
    if any(w in q for w in ("tds", "194j", "194c", "194i", "194h", "deducted at source")) and amounts:
        gross_pay = max(amounts)
        if "194j" in q and ("tech" in q or "call" in q):
            sec = "194J_TECH"
        elif "194c" in q and any(w in q for w in ("company", "firm", "corp", "pvt", "ltd")):
            sec = "194C_CORP"
        elif "194c" in q:
            sec = "194C_IND"
        elif "194i" in q or "rent" in q:
            sec = "194I_PROP"
        elif "194h" in q or "commission" in q or "brokerage" in q:
            sec = "194H"
        else:
            sec = "194J_PROF"
        return {"intent": "tds_calculation", "engine": "tds_estimate", "calc": tds_estimate(gross_pay, sec)}

    # 6. EMI Calculation
    if "emi" in q and amounts:
        principal = max(amounts)
        rate_match = re.search(r"(\d+(?:\.\d+)?)\s*%", q)
        rate = float(rate_match.group(1)) if rate_match else 8.5
        yr_match = re.search(r"(\d+)\s*(?:years?|yrs?)", q)
        mo_match = re.search(r"(\d+)\s*(?:months?|mos?)", q)
        months = int(yr_match.group(1)) * 12 if yr_match else (int(mo_match.group(1)) if mo_match else 120)
        return {"intent": "emi_calculation", "engine": "emi", "calc": emi(principal, rate, months)}

    # 7. Blocked ITC Check
    if any(w in q for w in ("blocked", "17(5)", "car", "suv", "restaurant", "dinner", "food", "catering", "gift", "club")):
        bc = blocked_credit_17_5(q)
        if bc["is_blocked"]:
            return {"intent": "blocked_itc_check", "engine": "blocked_credit_17_5", "calc": bc}

    return {"intent": "legal_rag_qa", "engine": None}


def _format_deterministic_reply(query: str, computation: dict[str, Any], rag_hits: list[dict[str, Any]]) -> str:
    intent = computation["intent"]
    lines: list[str] = []

    if intent == "gst_needs_classification":
        amt = computation["amount"]
        lines.append(f"Detected a GST transaction amount of **Rs {amt:,.2f}**, with unspecified goods or service category.")
        lines.append("Select the applicable HSN/SAC classification below. FinAI never assigns an unverified GST rate.")
        return "\n\n".join(lines)

    if intent == "rule_88a_setoff":
        c = computation["calc"]
        u = c["utilization"]
        lines.append("#### Verified Rule 88A ITC Set-Off Schedule")
        lines.append(
            f"- **Total Output Tax:** Rs {c['total_output_tax']:,.2f}\n"
            f"- **Total ITC Utilized:** Rs {c['total_itc_utilized']:,.2f}\n"
            f"- **Net Cash Payable:** **Rs {c['cash_payable']['total']:,.2f}** "
            f"(IGST Rs {c['cash_payable']['igst']:,.2f} | CGST Rs {c['cash_payable']['cgst']:,.2f} | SGST Rs {c['cash_payable']['sgst']:,.2f})\n"
            f"- **Closing ITC Carry-Forward:** IGST Rs {c['closing_itc']['igst']:,.2f} | CGST Rs {c['closing_itc']['cgst']:,.2f} | SGST Rs {c['closing_itc']['sgst']:,.2f}\n"
            f"- **Utilization Trace:** IGST->IGST Rs {u['igst_for_igst']:,.2f}, IGST->CGST Rs {u['igst_for_cgst']:,.2f}, IGST->SGST Rs {u['igst_for_sgst']:,.2f}, CGST->CGST Rs {u['cgst_for_cgst']:,.2f}, SGST->SGST Rs {u['sgst_for_sgst']:,.2f}"
        )
        lines.append("**Validation Checks:** " + " | ".join(computation["validation"]["checks"]))

    elif intent == "gst_calculation":
        c = computation["calc"]
        ri = computation["rate_info"]
        mode = "Reverse (Tax-Inclusive)" if computation["engine"] == "gst_reverse" else "Forward"
        lines.append(f"#### Verified GST Computation ({mode})")
        lines.append(
            f"- **HSN/SAC Classification:** `{ri['code']}` — {ri['name']} (**{ri['rate']}%**)\n"
            f"- **Taxable Value:** Rs {c['taxable_value']:,.2f}\n"
            f"- **Tax Split:** "
            + (f"IGST Rs {c['igst']:,.2f}" if computation["interstate"] else f"CGST Rs {c['cgst']:,.2f} + SGST Rs {c['sgst']:,.2f}")
            + f" (Total GST: **Rs {c['gst_amount']:,.2f}**)\n"
            f"- **Invoice Total:** **Rs {c['invoice_total']:,.2f}**\n"
            f"- **ITC Eligibility ({computation['transaction_type'].title()}):** {'Eligible subject to Section 16 & GSTR-2B' if ri['itc_eligible'] else 'Blocked / Restricted — ' + ri['blocked_reason']}\n"
            f"- **Notification Reference:** {ri['source']}"
        )
        lines.append("**Validation Checks:** " + " | ".join(computation["validation"]["checks"]))

    elif intent == "income_tax_calculation":
        n = computation["new_regime"]
        o = computation["old_regime"]
        lines.append(f"#### Verified Income Tax Computation (Gross: Rs {computation['gross_income']:,.2f})")
        lines.append(
            f"- **New Regime (Sec 115BAC):** Taxable Rs {n['taxable_income']:,.2f} | Slab Tax Rs {n['slab_tax']:,.2f} | "
            f"87A Rebate Rs {n['rebate']:,.2f} | Marginal Relief Rs {n['marginal_relief']:,.2f} | "
            f"Surcharge Rs {n['surcharge']:,.2f} | Cess Rs {n['cess']:,.2f} | **Net Tax: Rs {n['total_tax']:,.2f}**\n"
            f"- **Old Regime (Deductions Allowed: Rs {o['deductions_allowed']:,.2f}):** Taxable Rs {o['taxable_income']:,.2f} | "
            f"Surcharge Rs {o['surcharge']:,.2f} | **Net Tax: Rs {o['total_tax']:,.2f}**\n"
            f"- **Optimal Selection:** **{computation['winner']}** reduces annual tax liability by **Rs {computation['savings']:,.2f}**."
        )
        lines.append("**Validation Checks:** " + " | ".join(computation["validation"]["checks"]))

    elif intent == "capital_gains_calculation":
        c = computation["calc"]
        lines.append(f"#### Verified Capital Gains Computation (Gain: Rs {computation['gain_amount']:,.2f})")
        lines.append(
            f"- **STCG Tax (20% u/s 111A):** Rs {c['stcg_tax']:,.2f}\n"
            f"- **LTCG Equity Exemption (u/s 112A):** -Rs {c['ltcg_equity_exemption']:,.2f}\n"
            f"- **LTCG Equity Tax (12.5%):** Rs {c['ltcg_equity_tax']:,.2f}\n"
            f"- **LTCG Property/Gold (12.5%):** Rs {c['ltcg_property_tax']:,.2f}\n"
            f"- **4% Cess:** Rs {c['cess']:,.2f} | **Total CG Tax: Rs {c['total_capital_gains_tax']:,.2f}**"
        )

    elif intent == "presumptive_44ada":
        c = computation["calc"]
        lines.append(f"#### Presumptive Taxation — Section 44ADA\n- **Gross Receipts:** Rs {c['gross_receipts']:,.2f}\n- **Deemed Taxable Profit (50%):** **Rs {c['taxable_profit']:,.2f}**")

    elif intent == "presumptive_44ad":
        c = computation["calc"]
        lines.append(
            f"#### Presumptive Taxation — Section 44AD\n"
            f"- **Digital Profit (6%):** Rs {c['digital_profit']:,.2f}\n"
            f"- **Cash Profit (8%):** Rs {c['cash_profit']:,.2f}\n"
            f"- **Total Deemed Profit:** **Rs {c['total_profit']:,.2f}**"
        )

    elif intent == "tds_calculation":
        c = computation["calc"]
        lines.append(
            f"#### Verified TDS Computation — {c['description']}\n"
            f"- **Gross Payment:** Rs {c['gross_payment']:,.2f}\n"
            f"- **Applicable TDS Rate:** {c['tds_rate_pct']}%\n"
            f"- **TDS Deducted:** **Rs {c['tds_deducted']:,.2f}**\n"
            f"- **Net Payable After TDS:** **Rs {c['net_payable']:,.2f}**"
        )

    elif intent == "emi_calculation":
        c = computation["calc"]
        lines.append(f"#### Loan Amortization Summary\n- **Monthly EMI:** **Rs {c['monthly_emi']:,.2f}**\n- **Total Interest:** Rs {c['total_interest']:,.2f} | **Total Payment:** Rs {c['total_payment']:,.2f}")

    elif intent == "blocked_itc_check":
        bc = computation["calc"]
        lines.append(f"#### ITC Eligibility Audit — Section {bc['section']}\n- **Status:** Blocked Credit — {bc['reason']}.")

    if rag_hits:
        lines.append("#### Retrieved Statutory Authorities (Hybrid RAG)")
        for i, hit in enumerate(rag_hits[:3], 1):
            lines.append(f"{i}. **{hit['title']}** — *{hit['act_title']}*\n   > {hit['snippet']}")
    else:
        lines.append("No matching statutory clause located in the current RAG index.")

    return "\n\n".join(lines)


def answer_query(query: str, use_ollama: bool = True, auto_save: bool = True) -> dict[str, Any]:
    """Run Hybrid RAG + Deterministic Symbolic Rule Engine + Optional Ollama Grounded Synthesis."""
    rag_hits = search_hybrid(query, top_k=4)
    computation = _detect_and_compute(query)
    det_markdown = _format_deterministic_reply(query, computation, rag_hits)

    audit_record = None
    if auto_save and computation.get("engine"):
        audit_record = save(
            f"chat_{computation['intent']}",
            {"query": query},
            {k: v for k, v in computation.items() if k != "quick_picks"},
        )

    llm_used = False
    final_answer = det_markdown
    backend = backend_info()
    if use_ollama and backend["online"] and computation["intent"] != "gst_needs_classification":
        rag_ctx = "\n\n".join(
            f"[{h['doc_id']}] {h['title']} ({h['act_title']}): {h['content'][:600]}"
            for h in rag_hits[:3]
        )
        prompt = (
            f"USER QUESTION: {query}\n\n"
            f"VERIFIED DETERMINISTIC ENGINE OUTPUT (DO NOT ALTER ANY NUMBERS):\n"
            f"{json.dumps(computation, indent=2, default=str)}\n\n"
            f"RETRIEVED STATUTORY RAG PROVISIONS:\n{rag_ctx}\n\n"
            f"Write a crisp, institutional CA advisory explanation citing these exact sections and verified figures."
        )
        llm_reply = ollama_generate(prompt, SYSTEM_PROMPT, timeout=25)
        if llm_reply:
            llm_used = True
            if computation.get("engine"):
                det_core = det_markdown.split("#### Retrieved Statutory Authorities")[0].strip()
                final_answer = (
                    f"{det_core}\n\n---\n\n"
                    f"#### Statutory Commentary ({backend['source_label']})\n\n{llm_reply}"
                )
            else:
                final_answer = llm_reply

    return {
        "answer": final_answer,
        "deterministic_summary": det_markdown,
        "computation": computation,
        "rag_hits": rag_hits,
        "audit_record": audit_record,
        "llm_used": llm_used,
        "llm_provider": backend["provider"] if llm_used else None,
        "llm_model": backend["model"] if llm_used else None,
    }
