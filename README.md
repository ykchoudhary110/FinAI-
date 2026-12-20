---
title: FinAI Enterprise
emoji: ⚖️
colorFrom: blue
colorTo: indigo
sdk: docker
app_port: 7860
pinned: false
---

# FinAI — Offline Neuro-Symbolic RAG & Indian Tax/GST Assistant

> **Authors**: Yash Kumar Choudhary¹, Vaibhav Saini¹, Utkarsh Kumar¹, Dr. Shelja Sharma²

An offline-first, neuro-symbolic Indian finance, income tax, and GST assistant combining **Hybrid Offline RAG** (`SQLite FTS5` + `BAAI/bge-small-en-v1.5` vector search + financial synonym expansion), **deterministic Python statutory rule engines** (`decimal.Decimal` precision), **SHA-256 tamper-evident audit chaining**, and **local Ollama LLM (`qwen2.5:1.5b`)** grounding.

---

## ⚡ 1-Click Windows App Installer (`FinAI-Enterprise-Setup.exe`)

Run FinAI Enterprise on **any Windows 10 / 11 (64-bit) PC** — no manual Python, Git, or terminal setup required.

### Download & Install (3 Steps)
1. **Download the installer:**  
   👉 [**Download `FinAI-Enterprise-Setup.exe` (~8 MB)**](https://github.com/ykchoudhary110/FinAI-/raw/main/FinAI-Enterprise-Setup.exe)  
   *(Or open `FinAI-Enterprise-Setup.exe` in this repo and click **Download raw file**.)*
2. **Run `FinAI-Enterprise-Setup.exe`:**
   - Double-click the downloaded `.exe` file.  
   - *(If Windows SmartScreen shows **"Windows protected your PC"** because the EXE is unsigned for academic distribution, click **More info -> Run anyway**.)*
   - No Administrator rights are required; it installs cleanly into `%LOCALAPPDATA%\FinAI-Enterprise`.
3. **Click `Install FinAI Enterprise`:**
   - Automatically provisions isolated **Python 3.12** (`uv`) and installs all required dependencies.
   - Extracts all **102 statutory Indian Tax, GST & ICAI Audit documents** and pre-builds the local `BAAI/bge-small-en-v1.5` vector index (`1,456` chunks/vectors).
   - Installs **Ollama for Windows** and pulls the **`qwen2.5:1.5b`** local AI model *(uncheck if you prefer Deterministic + Vector RAG only or offline installation)*.
   - Creates **Desktop** & **Start Menu** shortcuts (**FinAI Enterprise**) and registers a clean Windows uninstaller under **Settings -> Apps -> Installed apps**.

### Launching & Uninstalling
- **Every launch after setup:** Double-click **FinAI Enterprise** on your Desktop (opens in a dedicated native app window — no black terminal window).
- **Silent / automated install flags (optional):** `FinAI-Enterprise-Setup.exe --silent [--no-ollama] [--dir="C:\Path"]`
- **Uninstall cleanly anytime:** Uninstall **FinAI Enterprise** from Windows **Installed Apps**, or run `"%LOCALAPPDATA%\FinAI-Enterprise\FinAI-Enterprise.exe" --uninstall`.
- **Rebuild the installer from source (for developers):**
  ```powershell
  powershell -ExecutionPolicy Bypass -File .\installer\build_installer.ps1
  ```

---

## Key Features

### 🤖 Unified FinAI Chatbot (`finai/chatbot.py`)
- Automatically retrieves top relevant statutory clauses via **Hybrid Offline RAG** (`finai/rag.py`).
- Routes all numbers strictly to deterministic Python rule engines (never lets an LLM do tax math).
- Grounds local **Ollama (`qwen2.5:1.5b`)** explanations on retrieved clauses + verified math (or runs cleanly in deterministic + RAG mode if Ollama is off).
- Shows expandable **"Why This Answer?"** proof with retrieved chunks, retrieval latency, guardrail checks, and SHA-256 audit hash.

### 📚 Offline Hybrid RAG (`finai/rag.py`, `rag_docs/`) — 102 Documents Indexed (`1,456` Chunks)
- Pre-indexed curated corpus of **52 primary statutory instruments** covering **Income Tax Act 1961 / 2025**, **Union Budget 2025–26 & 2026–27** (Sec 115BAC, Sec 87A ₹12L rebate & marginal relief, high-income surcharges, TDS 194C/194J/194I/194H/194Q, TCS LRS 2%, Crypto VDA 115BBH, MSME 43B(h) + TReDS), **GST 2.0 (56th & 57th GST Council)**, **IMS & GSTR-1A**, **Section 128A Amnesty**, **CGST Sec 16 / 17(5) / 31 / 74A**, **Rule 88A / 86B / 37**, and Supreme Court rulings (*Safari Retreats*, *Bharti Airtel*).
- Includes **50 downloaded official public government & ICAI CA guidance documents** inside `rag_docs/` (Finance Bill 2026 Memorandum PDF, Finance Bill 2026 PDF, Budget 2026 Speech, Key Features & Receipts PDFs, Income Tax Act 2025 Transitions & TOLA 2026 FAQs, PIB 56th GST Council GST 2.0 Recommendations & FAQs, CGST/IGST Acts & Rules, CBIC Notifications/Circulars/Sectoral FAQs, 21 GST Council CA Flyers covering ITC/RCM/GSTR-9/TDS/TCS/Audit/Valuation/Refunds, GSTR-2B Advisory, and 6 ICAI Direct Taxes Committee Tax Audit & Budget 2026 publications).
- Drop any additional `.pdf`, `.txt`, or `.md` document into `rag_docs/` (or upload via UI) to index it offline automatically.

### 📊 Deterministic Workspaces (`app.py`, `finai/rules.py`)
- **CA Consultation (`CA Copilot`):** Multi-statute advisory memorandum + downloadable Markdown report.
- **GST Desk, Scanned Bill OCR & Rule 88A Optimizer:** NLP transaction parser, quick-pick chips, **date-aware GST 2.0 rate resolution** (`finai/gst_engine.py`), forward/reverse GST, Section 17(5) blocked credit alerts, **on-device RapidOCR ONNX bill scanner** (`finai/ocr.py`), and **Rule 88A ITC set-off optimizer**.
- **Official Portal Redirects:** One-click links to the Income Tax e-Filing Portal and GST Login Portal for direct taxpayer submission.
- **Income Tax Desk:** Old vs New Regime, **Section 87A marginal relief**, **high-income surcharges (>₹50L)**, and HRA exemption.
- **Capital Gains, Freelancer/MSME (44ADA/44AD/Rule 86B), EMI Calculator.**
- **GSTR-2B Reconciliation:** Built-in `demo_data/` loader, Sec 17(5) blocking check, CSV & **Tally XML** export.
- **Audit History:** SHA-256 hash-chained ledger (`finai.db`) with 1-click **Verify Chain Integrity** check and JSON export.

## Run From Source (Developers)

For local development from the cloned repo:

```powershell
.venv\Scripts\python.exe -m streamlit run app.py
python -m pytest tests -v
```

## Online Web Deployment (Hugging Face Spaces + Free Gemini API)

FinAI automatically routes inference based on environment:
- **Local / Desktop App:** Always uses local **Ollama** (`qwen2.5:1.5b`) and keeps all tax data 100% on-device.
- **Online Deployment Site (`FINAI_DEPLOY_MODE=cloud` / `SPACE_ID`):** Uses the **Google AI Studio Gemini Free Tier** when `GEMINI_API_KEY` is configured as a Space Secret (`Settings -> Variables and secrets -> New secret -> GEMINI_API_KEY`). If no key is set or rate limits occur, all statutory engines and Hybrid Vector RAG remain active deterministically.
