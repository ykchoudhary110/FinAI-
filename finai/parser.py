from __future__ import annotations
import re
from finai.catalog import find_candidates

QUICK_PICKS = [
    {"label": "IT / Software Services (18%)", "code": "998313"},
    {"label": "Office Furniture (18%)", "code": "9403"},
    {"label": "Computers & Laptops (18%)", "code": "8471"},
    {"label": "Portland Cement - GST 2.0 (18%)", "code": "2523"},
    {"label": "Small Car <=1200cc (18%)", "code": "870321"},
    {"label": "Motor Vehicle / SUV (28%)", "code": "8703"},
    {"label": "Personal Care / Dairy (5%)", "code": "3401"},
    {"label": "Life/Health Insurance (Exempt)", "code": "9971"},
]


def parse_transaction(text: str) -> dict:
    normalized = text.lower().replace("₹", " ")
    normalized = re.sub(r"\brs\.?\s*", " ", normalized)
    amounts = re.findall(r"(?<!\w)(\d[\d,]*(?:\.\d+)?)", normalized)
    amount = float(amounts[-1].replace(",", "")) if amounts else None

    is_sale = bool(re.search(r"\b(sold|sale|selling|supplied|billed|invoiced)\b", normalized))
    is_purchase = bool(re.search(r"\b(bought|purchased|purchase|paid|spent|expense|inward|hired|rented)\b", normalized))
    if is_sale and not is_purchase:
        tx_type = "sale"
    elif is_purchase:
        tx_type = "purchase"
    else:
        tx_type = "sale"

    interstate = any(
        word in normalized
        for word in (
            "interstate", "igst", "outside state", "to mumbai", "to delhi",
            "to bangalore", "to chennai", "to kolkata", "other state", "mumbai to", "delhi to",
        )
    )
    candidates = find_candidates(normalized)
    needs_classification = amount is not None and len(candidates) == 0

    return {
        "raw": text,
        "amount": amount,
        "transaction_type": tx_type,
        "interstate": interstate,
        "candidates": candidates,
        "needs_classification": needs_classification,
        "quick_picks": QUICK_PICKS if needs_classification else [],
    }
