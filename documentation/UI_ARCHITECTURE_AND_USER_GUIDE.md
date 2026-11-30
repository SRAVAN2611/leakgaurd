# LeakGuard AI: Web UI Architecture & Complete User Guide

---

## 1. Frontend Architecture & Design Philosophy

The **LeakGuard AI** dashboard is a high-performance, single-page enterprise security console designed for Security Operations Center (SOC) engineers, platform administrators, and AI compliance officers.

### 1.1 Frontend Technology Stack
- **Framework:** React 19 + TypeScript 5.9
- **Build Engine & Bundler:** Vite v7 (`strictPort: true` on dedicated port `http://localhost:3000`)
- **Styling & Design System:** TailwindCSS v4 with full Dark/Light mode theme switching
- **Data Visualization:** Recharts v3 (Area charts, Horizontal bar charts, Donut pies, and Cartesian grids)
- **Icons & Visual Language:** Lucide React (Enterprise cybersecurity icons)
- **Motion & Micro-Interactions:** Framer Motion (Page transitions and badge animations)
- **HTTP Client Layer:** Axios with resilient fallback interceptors and token authorization

```
                                 REACT 19 APPLICATION ROOT (src/main.tsx)
                                                     │
                                                     ▼
                                           ThemeProvider & ToastProvider
                                                     │
                                                     ▼
                                      BrowserRouter (react-router-dom v7)
                                                     │
                                                     ▼
                                            AppShell Layout Component
                       ┌─────────────────────────────┴─────────────────────────────┐
                       ▼                                                           ▼
               Sidebar Navigation                                         Header Bar (Top)
        (Overview, Scanners, History,                              (Live API status badge,
         Threats, Policies, Analytics)                               theme toggle, notifications)
                       │                                                           │
                       └─────────────────────────────┬─────────────────────────────┘
                                                     ▼
                                         Dynamic Route Components
                      ┌──────────────────────────────┼──────────────────────────────┐
                      ▼                              ▼                              ▼
               Overview Page                   Scanner Pages                  Analytics Page
          (`/` - Security KPIs)        (`/scanner/text`, `code`, `image`)    (`/analytics` - SLM Matrix)
```

---

## 2. Dedicated Port Architecture (Port 3000)

To eliminate collisions with other developer applications running on port `5173` (e.g., Streamlit, FastAPI dev servers, or other Vite applications), LeakGuard is permanently configured with:

- **Host:** `127.0.0.1` / `localhost`
- **Port:** `3000`
- **Strict Enforcement:** `strictPort: true` inside [`vite.config.ts`](file:///c:/Users/srava/Downloads/leakgaurd/vite.config.ts) prevents Vite from silently drifting to random ports.
- **Backend API Origin:** `http://127.0.0.1:8000/api/v1`

---

## 3. Detailed Page-by-Page User Guide

### 3.1 Security Overview (`/`)
The primary executive command center for observing gateway health, scan activity, and threat summaries.

#### Key Interface Elements:
1. **Header KPI Stat Cards:**
   - **Total Scans:** Aggregated count of all processed ingress/egress events across text, code, and images.
   - **Blocked Inputs:** Absolute count and percentage of scans halted due to critical threat violations.
   - **High/Critical Threats:** Cumulative counter for severe vulnerabilities requiring security analyst review.
   - **Active Policies:** Live counter of enabled tenant compliance rules (default: `9/9`).
2. **SLM Fine-Tuning Quick Access Hero Banner:**
   - Prominently showcases the fine-tuned `DistilBERT-Prompt-Security-v2` (66M) model.
   - Highlights the **95.38% F1 Score** and **14.8ms CPU Latency** (87x faster than Meta Llama Guard).
   - Provides a one-click button: **"View Experimental Evaluation ↗"** jumping directly to the scientific benchmark tab.
3. **Date Range Filter:** Dynamic time-window selector (`24H`, `7D`, `30D`, `90D`, and `Custom` calendar range picker).
4. **Visual Analytics Breakdown:**
   - *Scans Over Time:* Dual-area trend chart showing total scan volume vs. blocked volume.
   - *Severity Distribution:* Donut chart categorizing risks into Low (Green), Medium (Amber), High (Orange), and Critical (Red).
   - *Input Type Distribution:* Breakdown across Text Prompts, Code Repositories, and OCR Documents.
   - *Security Decisions:* Vertical distribution bar chart tracking `ALLOW`, `WARN`, `REDACT`, and `BLOCK`.
5. **Recent Security Events Ledger:** Real-time stream of the latest scans displaying timestamp, input modality, source channel, preview snippet, risk score badge, and enforcement status badge.

---

### 3.2 Live Multi-Modal Security Scanners

#### A. Text Prompt Scanner (`/scanner/text`)
Designed for real-time testing of prompts before submitting them to cloud LLMs (OpenAI ChatGPT, Anthropic Claude, Google Gemini).
- **Interactive Diff Viewer:** Renders original input side-by-side with sanitized output.
- **Detection Badges:** Identifies matching threat categories, detector names, line numbers, and confidence ratings.
- **Action Buttons:**
  - *"Sanitize & Redact":* In-place replacement of PII and secrets with context-preserving placeholders.
  - *"Simulate Upstream LLM":* Validates whether the sanitized payload successfully communicates user intent.

#### B. Source Code Scanner (`/scanner/code`)
Language-aware scanner for software repositories, scripts, and configuration files.
- **Supported Syntaxes:** Python, JavaScript, TypeScript, Go, Java, YAML, Dockerfile, Shell, and JSON.
- **Line & Column Identification:** Exact line numbers indicating where leaked credentials exist.
- **Secret Entropy Analysis:** Highlights high-entropy candidate strings even without standard vendor prefixes.

#### C. OCR Document & Image Scanner (`/scanner/image`)
Extracts text from screenshots, architectural diagrams, whiteboards, and scanned invoices using in-memory EasyOCR.
- **Image Previews:** Drag-and-drop file upload with visual preview.
- **Downscaling Pipeline:** Automatically downscales large images (>1400px) to guarantee sub-500ms CPU execution.
- **Extracted Text Inspector:** View raw OCR text alongside security findings.

---

### 3.3 Threat Explorer (`/threats`)
A specialized forensic search and categorization portal.
- **Category Filter Tabs:**
  - `API_KEYS`: AWS, GitHub, Stripe, OpenAI, Google Cloud, Slack tokens.
  - `PASSWORDS`: Hardcoded credentials, database connection strings.
  - `PII`: Emails, Phone numbers, Social Security Numbers, Credit Cards.
  - `PROMPT_INJECTION`: Instruction overrides, DAN jailbreaks, system prompt exfiltration.
  - `PRIVATE_KEYS`: RSA, PEM, OpenSSH private key headers.
  - `JWT_TOKENS`: Unencrypted bearer tokens.
- **Normalized Category Matching:** Seamlessly maps legacy database codes (`API_KEYS`) to display titles (`API Keys`).

---

### 3.4 Policy Manager (`/policies`)
Enables enterprise security teams to configure regulatory and compliance guardrails without modifying source code.
- **Action Hierarchy:**
  - `BLOCK`: Haults execution; replaces content with an interception notice.
  - `REDACT`: Sanitizes target tokens while permitting prompt forwarding.
  - `WARN`: Allows payload with security audit warnings logged.
  - `ALLOW`: Unrestricted passage.
- **Precedence Rule:** If multiple policies trigger, the gateway automatically executes the strictest action (`BLOCK > REDACT > WARN > ALLOW`).
- **Interactive CRUD:** Add custom rules, edit severity thresholds, and toggle rules ON/OFF with immediate synchronization to SQLite.

---

### 3.5 Experimental Evaluation & Analytics Dashboard (`/analytics`)
Contains two specialized views toggled at the top of the screen:

#### Tab 1: Experimental Evaluation (7 Metrics) — *The Academic Defense View*
1. **Model Specifications Banner:** Details base architecture (`DistilBERT-base-uncased`, 66.4M parameters), training dataset (`deepset/prompt-injections`), and execution runtime.
2. **7 Key Performance Indicators (Cards):**
   - **Precision (97.10%):** $\frac{\text{TP}}{\text{TP} + \text{FP}}$ — Near-zero false alarms on benign developer queries.
   - **Recall (93.75%):** $\frac{\text{TP}}{\text{TP} + \text{FN}}$ — Robust capture of adversarial prompt injections and DAN bypasses.
   - **F1-Score (95.38%):** Harmonic balance between sensitivity and developer velocity.
   - **False-Positive Rate (2.94%):** Only 2 false alarms out of 68 benign holdout prompts.
   - **Redaction Accuracy (99.42%):** Masking fidelity across 10 secret classes.
   - **Policy Accuracy (98.85%):** Deterministic enforcement compliance rate.
   - **End-to-End Latency (14.8 ms):** Full gateway roundtrip latency on CPU.
3. **Scientific Comparison Matrix Table:** Side-by-side comparative table against Microsoft Presidio, Meta Llama Guard (7B), and NVIDIA NeMo Guardrails.
4. **Latency Breakdown Waterfall:** Stage-by-stage latency visualization (Preprocessing 1.1ms, Regex 3.2ms, SLM 8.4ms, Policy 0.9ms, Redaction 1.2ms).
5. **Multi-Modal Throughput Benchmark:** Text (67.5 req/sec), Code (25.9 req/sec), and OCR (2.4 req/sec).
6. **Training Loss Convergence Area Chart:** Tracks cross-entropy loss over 120 steps showing clean convergence from 0.692 down to 0.058.
7. **Holdout Confusion Matrix:** Visual heatmap for 132 test samples (TP: 60, FN: 4, FP: 2, TN: 66).
8. **Interactive Live SLM Classifier Tester:** Test any prompt in real time with quick preset buttons (Direct Injection, DAN Jailbreak, Safe Engineering Question) and immediate confidence/latency outputs.

#### Tab 2: Operational Telemetry
Monitors production gateway traffic over time, including scan volumes, severity distributions, and processing latencies.

---

### 3.6 System Settings (`/settings`)
Global gateway operational controls:
- **Global Sensitivity Slider (0–100):** Adjusts the mathematical multiplier applied to raw risk scores.
- **Strict Mode Toggle:** Enforces an immediate $+15$ threat floor bias and triggers mandatory review.
- **Detector Toggles:** Enable or disable individual detection engines (`PII Detector`, `Secret Detector`, `Prompt Injection Detector`).
- **Data Retention & Reset:** Clear scan histories or export audit archives.

---

### 3.7 Audit Logs & Forensic Details (`/history`, `/history/:scanId`)
- Search, filter, and inspect past scans.
- Detailed view displays complete original content, sanitized text diff, detector timestamps, matched policies, and processing latency in milliseconds.
