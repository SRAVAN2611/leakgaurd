# LeakGuard AI – Pre-LLM Security Gateway

**LeakGuard AI** is an enterprise-grade pre-LLM security gateway designed to intercept, detect, rate, and sanitize sensitive data and prompt injection attacks in real time before inputs reach external Large Language Models (LLMs).

---

## 📚 Complete Project Documentation

All detailed testing, UI architecture, empirical benchmarks, and technical research dossiers are available in the [`documentation/`](./documentation/) directory:

- 🧪 **[End-to-End Testing & Verification Guide](./documentation/TESTING_AND_VERIFICATION_GUIDE.md)**: Full step-by-step testing manual with ready-to-run `curl` commands, multi-modal test inputs, and standalone SLM inference verification.
- 🖥️ **[UI Architecture & User Guide](./documentation/UI_ARCHITECTURE_AND_USER_GUIDE.md)**: Detailed page-by-page operational manual for all 7 UI pages, component trees, state management, and dedicated port 3000 architecture.
- 🔬 **[Technical Specifications & Research Dossier](./documentation/TECHNICAL_SPECIFICATIONS_AND_RESEARCH.md)**: Comprehensive technical documentation covering mathematical formulations, 6-tier pipeline, DistilBERT fine-tuning on `deepset/prompt-injections`, comparative baselines, and 18 IEEE references.

---

## ⚡ Quick Start: 1-Line Execution

To launch both the **FastAPI Security Gateway** (port `8000`) and the **React Dashboard** (port `3000`) in a single command:

```powershell
npm run leakguard
```
*(Or simply `npm start`)*

Access points:
- **Web Dashboard:** `http://localhost:3000`
- **FastAPI Gateway:** `http://127.0.0.1:8000/api/v1`
- **Interactive Swagger Docs:** `http://127.0.0.1:8000/api/v1/openapi.json`

---

## Key Features

- **Fine-Tuned Small Language Model (SLM)**: In-memory `distilbert-base-uncased` (66.4M parameters) calibrated on `deepset/prompt-injections` + contrastive everyday/PII anchors, wired directly into `scan_service.py` and `/api/v1/analytics/slm-predict`.
- **Transparent Confidence & Risk Calculations**: Displays exact mathematical calculations per finding (`Softmax` logits/probabilities for SLM; Shannon entropy `H(S)` + prefix/Luhn structural validators for deterministic detectors) and risk scoring formulas live in the UI.
- **Deterministic Multi-Category Detection**:
  - **PII**: Social Security Numbers (SSN), Email Addresses, Phone Numbers, Credit Cards, IPv4/IPv6 Addresses.
  - **Secrets & API Keys**: AWS Access/Secret Keys, GitHub PATs, Stripe Secret Keys, OpenAI Keys, Slack Tokens, Google API Keys.
  - **Credentials & Passwords**: Hardcoded password/secret variable assignments and authentication tokens.
  - **JWT Tokens**: Three-part JWT bearer token structures.
  - **Private Keys**: RSA, OPENSSH, EC, and DSA private key blocks.
  - **Database Connection Strings**: Connection URLs for PostgreSQL, MySQL, MongoDB, Redis, RabbitMQ.
  - **Prompt Injection & Safety**: Instruction overrides, system prompt extraction attempts, DAN/jailbreak roleplay, and suspicious directives.
- **Multimodal Scanner**: Support for Text Prompts, Source Code, and Screenshots/Documents (EasyOCR with auto-downscaling).
- **Deterministic Risk Scoring Engine**: Calculates normalized 0–100 risk score and severity level (`Low`, `Medium`, `High`, `Critical`) with non-bypassable critical threat floors.
- **Database-Driven Policy Engine**: Real-time evaluation against configurable security policies with action precedence (`BLOCK` > `REDACT` > `WARN` > `ALLOW`).
- **Context-Aware Sanitization**: High-fidelity masking of sensitive matches (`[REDACTED_<CATEGORY>]`) while preserving sentence structure and intent for upstream LLMs.

---

## Tech Stack

- **Backend Gateway**: Python 3.13, FastAPI, SQLAlchemy 2.0, Pydantic v2, EasyOCR, Pillow (PIL), Pytest
- **AI / Deep Learning**: PyTorch 2.15, Hugging Face Transformers 5.24, Hugging Face Datasets 5.20, Scikit-Learn
- **Frontend Console**: React 19, TypeScript 5.9, Vite 7, TailwindCSS v4, Recharts, Lucide Icons, Axios
- **Database**: SQLite (default `sqlite:///./leakguard.db`) or PostgreSQL

---

## Running Automated Tests

To execute the full backend unit test and REST API test suite:

```powershell
cd backend
python -m pytest tests -v
cd ..
```

---

## API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/health` | Health check & database connection status |
| `POST` | `/api/v1/scans/text` | Scan text prompt for security threats |
| `POST` | `/api/v1/scans/code` | Scan source code for hardcoded secrets |
| `POST` | `/api/v1/scans/image` | Scan image via OCR for embedded text/secrets |
| `GET` | `/api/v1/scans` | List paginated security scans with filters |
| `GET` | `/api/v1/scans/{id}` | Get detailed scan record by ID |
| `GET` | `/api/v1/policies` | Get all security policies |
| `POST` | `/api/v1/policies` | Create new security policy |
| `PUT` | `/api/v1/policies/{id}` | Update existing security policy |
| `DELETE` | `/api/v1/policies/{id}` | Delete security policy |
| `GET` | `/api/v1/analytics/overview` | Get live scan telemetry overview |
| `GET` | `/api/v1/analytics/evaluation` | Get empirical 7-metric dataset & gateway evaluation summary |
| `POST` | `/api/v1/analytics/slm-predict` | Run live DistilBERT SLM inference with logits & softmax formula |
| `GET` | `/api/v1/settings` | Get system sensitivity & detector settings |
| `PUT` | `/api/v1/settings` | Update system sensitivity & detector settings |

---

## License

MIT License. Built for enterprise AI protection and research.
