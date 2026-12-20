"""Lightweight On-Device Invoice & Receipt OCR using RapidOCR (ONNX Runtime).

Lazy-loads quantized PP-OCR ONNX models only when an invoice scan is requested,
keeping idle memory minimal while extracting text, GSTIN, invoice numbers, dates,
and amounts from scanned bills or screenshots offline.
"""
from __future__ import annotations

import io
import re
import time
from typing import Any

from PIL import Image
import numpy as np

from finai.parser import parse_transaction

_OCR_ENGINE = None


def _get_ocr():
    global _OCR_ENGINE
    if _OCR_ENGINE is not None:
        return _OCR_ENGINE
    from rapidocr_onnxruntime import RapidOCR
    _OCR_ENGINE = RapidOCR(use_angle_cls=False)
    return _OCR_ENGINE


def ocr_available() -> bool:
    try:
        import rapidocr_onnxruntime  # noqa: F401
        return True
    except ImportError:
        return False


def extract_invoice_fields(raw_text: str) -> dict[str, Any]:
    """Extract GSTIN, invoice no, date, amount, and catalog matches from OCR text."""
    # Direct GSTIN matches plus tolerance for single-space OCR splits on GSTIN lines
    gstins = re.findall(r"\b\d{2}[A-Z]{5}\d{4}[A-Z][A-Z\d]Z[A-Z\d]\b", raw_text.upper())
    for line in raw_text.splitlines():
        if "gstin" in line.lower() or "gst" in line.lower():
            compact = re.sub(r"[^A-Z0-9]", "", line.upper())
            gstins.extend(re.findall(r"\d{2}[A-Z]{5}\d{4}[A-Z][A-Z\d]Z[A-Z\d]", compact))

    # Single-line invoice number match (compact single kerning spaces inside serial suffixes)
    inv_pat = r"(?:inv(?:oice)?|bill|receipt)[^\S\r\n]*(?:no\.?|number|#|id)[^\S\r\n]*[:\-]?[^\S\r\n]*([A-Z0-9][A-Z0-9\-/]{2,24})"
    inv_match = None
    for line in raw_text.splitlines():
        if re.search(r"\b(?:inv(?:oice)?|bill|receipt)\b", line, re.I):
            compacted_line = re.sub(r"(?<=[A-Z0-9\-/])\s+(?=\d{1,3}\b)", "", line.strip())
            inv_match = re.search(inv_pat, compacted_line, re.I)
            if inv_match:
                break
    if inv_match is None:
        inv_match = re.search(inv_pat, raw_text, re.I)
    date_match = re.search(r"\b(\d{4}-\d{2}-\d{2}|\d{2}[/-]\d{2}[/-]\d{4})\b", raw_text)

    # Prefer total/grand total line for invoice amount if present
    total_match = re.search(
        r"(?:grand\s*total|total\s*amount|net\s*payable|invoice\s*total|total)[^\S\r\n]*[:\-]?[^\S\r\n]*(?:rs\.?|inr|₹)?[^\S\r\n]*(\d[\d,]*(?:\.\d{1,2})?)",
        raw_text,
        re.I,
    )
    parsed = parse_transaction(raw_text)
    detected_amount = float(total_match.group(1).replace(",", "")) if total_match else parsed["amount"]

    return {
        "gstins": list(dict.fromkeys(gstins)),
        "invoice_no": inv_match.group(1) if inv_match else None,
        "invoice_date": date_match.group(1) if date_match else None,
        "amount": detected_amount,
        "is_tax_inclusive": bool(total_match),
        "parsed": parsed,
    }


def scan_invoice_image(image_bytes: bytes) -> dict[str, Any]:
    """Run on-device RapidOCR on an uploaded image (PNG/JPG/WEBP) and parse GST fields."""
    t0 = time.perf_counter()
    img = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    img_np = np.array(img)
    engine = _get_ocr()
    result, _ = engine(img_np)

    lines: list[str] = []
    confs: list[float] = []
    if result:
        for item in result:
            if len(item) >= 3:
                lines.append(str(item[1]).strip())
                confs.append(float(item[2]))

    raw_text = "\n".join(lines)
    latency_ms = round((time.perf_counter() - t0) * 1000, 1)
    avg_conf = round((sum(confs) / len(confs)) * 100, 1) if confs else 0.0
    fields = extract_invoice_fields(raw_text)

    return {
        "raw_text": raw_text,
        "line_count": len(lines),
        "avg_confidence": avg_conf,
        "latency_ms": latency_ms,
        **fields,
    }


def scan_invoice_pdf(pdf_bytes: bytes) -> dict[str, Any]:
    """Extract text from a digital PDF invoice and parse GST fields."""
    t0 = time.perf_counter()
    from pypdf import PdfReader
    reader = PdfReader(io.BytesIO(pdf_bytes))
    raw_text = "\n".join((p.extract_text() or "") for p in reader.pages[:5]).strip()
    latency_ms = round((time.perf_counter() - t0) * 1000, 1)
    fields = extract_invoice_fields(raw_text)
    return {
        "raw_text": raw_text,
        "line_count": len(raw_text.splitlines()),
        "avg_confidence": 100.0 if raw_text else 0.0,
        "latency_ms": latency_ms,
        **fields,
    }
