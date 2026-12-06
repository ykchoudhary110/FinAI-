# FinAI Enterprise — Architecture & Safety Rules

```text
User natural language / guided form
        |
        +---> Hybrid Offline RAG (SQLite FTS5 2.0x/1.5x + BGE-small ONNX Vectors)
        |             |
        v             v
Deterministic Intent & Slot Parser ---- optional Local Ollama (qwen2.5:1.5b)
        |
        v
Smart Clarification (needs_classification -> quick-pick chips)
        |
        v
Versioned HSN/SAC Catalog (GST 2.0) + Date-Aware Rate Engine (resolve_rate)
        |
        v
Deterministic Rule Engines (Income Tax + 87A Relief + Surcharge, Forward/Reverse GST,
                            Rule 88A Set-Off, Capital Gains, 44ADA/44AD, EMI, TDS)
        |
        v
Math Validation Guardrails (validate_gst, validate_income_tax, validate_rule_88a)
        |
        v
Statutory Trace ("Why This Answer?") + Local Advisory Synthesis
        |
        v
Append-Only SQLite Record + SHA-256 Hash Chain (verify_chain) + CSV / Tally XML / HTML
```

## Neuro-Symbolic Principle

- **Neuro & Vector Layers**:
  - **Dense Vector Model**: `BAAI/bge-small-en-v1.5` (384-dim quantized ONNX via `fastembed`, cached in `.vector_cache/` and stored as SQLite BLOBs in `rag_vectors`).
  - **Invoice OCR Scanner (Optional Lazy-Load)**: `rapidocr-onnxruntime` (`finai/ocr.py`) extracts text, GSTIN, invoice numbers, dates & totals from scanned bills offline on CPU (~6.5–8s per scan, 0 MB idle RAM).
  - **Local LLM (Optional)**: Local Ollama (`qwen2.5:1.5b` default for CPU speed, `qwen2.5:3b` supported) handles ONLY grounded natural language commentary strictly bound to deterministic outputs and retrieved RAG chunks.
- **Symbolic Layer (Mandatory)**: Deterministic Python `Decimal` rule engines execute ALL tax, GST, surcharge, marginal relief, Rule 88A, capital gains, TDS, and EMI arithmetic.

## Non-Negotiable Safety Rules

1. A model never performs money calculations.
2. A model never silently guesses an unspecified HSN/SAC classification.
3. Every saved computation is cryptographically chained (`previous_hash -> SHA-256`) and verifiable via `verify_chain()`.
4. Outputs are verified compliance drafts and exports (Markdown, Print HTML, CSV, Tally XML), not direct GSTN/Income Tax portal filings.
5. Every GST rate lookup validates transaction date against `effective_from` / `effective_to` windows (e.g., pre- vs post-Sept 22, 2025 GST 2.0 rates).

## Dataset Version

Current: `2026.12` — includes **31 HSN/SAC rate records** across **29 unique codes** (covering pre/post GST 2.0 transitions), **52 curated statutory instruments**, and **16 downloaded official public documents** in `rag_docs/` (**68 total documents**).
