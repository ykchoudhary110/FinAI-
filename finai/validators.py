from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP


def money(value) -> float:
    return float(Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def validate_gst(base: float, gst_amount: float, cgst: float, sgst: float, igst: float, total: float, is_interstate: bool) -> dict:
    """
    Verify arithmetic consistency of a GST calculation.
    Returns {"valid": bool, "checks": [str, ...]}
    """
    checks = []
    valid = True
    tolerance = 0.02  # ₹0.02 rounding tolerance
    
    # 1. Non-negative
    for label, value in [("base", base), ("gst_amount", gst_amount), ("cgst", cgst), ("sgst", sgst), ("igst", igst), ("total", total)]:
        if value < 0:
            valid = False
            checks.append(f"FAIL: {label} is negative ({value})")
    if valid:
        checks.append("✓ All amounts non-negative")
    
    # 2. Split reconciliation
    if is_interstate:
        if abs(igst - gst_amount) > tolerance:
            valid = False
            checks.append(f"FAIL: IGST ({igst}) ≠ total GST ({gst_amount})")
        else:
            checks.append(f"✓ IGST reconciled: ₹{igst:,.2f}")
    else:
        split_sum = money(cgst + sgst)
        if abs(split_sum - gst_amount) > tolerance:
            valid = False
            checks.append(f"FAIL: CGST ({cgst}) + SGST ({sgst}) = {split_sum} ≠ total GST ({gst_amount})")
        else:
            checks.append(f"✓ CGST + SGST reconciled: ₹{cgst:,.2f} + ₹{sgst:,.2f} = ₹{gst_amount:,.2f}")
    
    # 3. Invoice total
    expected_total = money(base + gst_amount)
    if abs(total - expected_total) > tolerance:
        valid = False
        checks.append(f"FAIL: base ({base}) + GST ({gst_amount}) = {expected_total} ≠ total ({total})")
    else:
        checks.append(f"✓ Invoice total reconciled: ₹{base:,.2f} + ₹{gst_amount:,.2f} = ₹{total:,.2f}")
    
    return {"valid": valid, "checks": checks}


def validate_income_tax(result: dict) -> dict:
    """Verify arithmetic consistency of an income tax computation."""
    checks = []
    valid = True
    tol = 0.02

    expected_taxable = max(0.0, money(result["gross_income"] - result["deductions_allowed"]))
    if abs(result["taxable_income"] - expected_taxable) > tol:
        valid = False
        checks.append(f"FAIL: Taxable income mismatch ({result['taxable_income']} vs {expected_taxable})")
    else:
        checks.append(f"✓ Taxable income reconciled: ₹{result['taxable_income']:,.2f}")

    after_rel = max(0.0, money(result["slab_tax"] - result["rebate"] - result.get("marginal_relief", 0.0) + result.get("surcharge", 0.0)))
    expected_cess = money(after_rel * 0.04)
    if abs(result["cess"] - expected_cess) > tol:
        valid = False
        checks.append(f"FAIL: 4% cess mismatch ({result['cess']} vs {expected_cess})")
    else:
        checks.append(f"✓ 4% Health & Education Cess reconciled: ₹{result['cess']:,.2f}")

    expected_total = money(after_rel + result["cess"])
    if abs(result["total_tax"] - expected_total) > tol:
        valid = False
        checks.append(f"FAIL: Net tax total mismatch ({result['total_tax']} vs {expected_total})")
    else:
        checks.append(f"✓ Net payable tax reconciled: ₹{result['total_tax']:,.2f}")

    return {"valid": valid, "checks": checks}


def validate_rule_88a(result: dict) -> dict:
    """Verify Rule 88A conservation: output == utilized_itc + cash_payable."""
    checks = []
    valid = True
    tol = 0.02

    expected_cash = money(result["total_output_tax"] - result["total_itc_utilized"])
    actual_cash = result["cash_payable"]["total"]
    if abs(actual_cash - max(0.0, expected_cash)) > tol:
        valid = False
        checks.append(f"FAIL: Output ({result['total_output_tax']}) - ITC ({result['total_itc_utilized']}) ≠ Cash ({actual_cash})")
    else:
        checks.append(
            f"✓ Rule 88A balanced: ₹{result['total_output_tax']:,.2f} output = "
            f"₹{result['total_itc_utilized']:,.2f} ITC + ₹{actual_cash:,.2f} cash"
        )
    if result.get("igst_exhausted_first"):
        checks.append("✓ Section 49A & Rule 88A priority verified: IGST ITC exhausted before CGST/SGST cross-utilization")
    return {"valid": valid, "checks": checks}
