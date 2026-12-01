# LeakGuard AI: Web UI Architecture & Complete User Guide

---

## 1. Frontend Architecture & Design Philosophy

The **LeakGuard AI** web console is an enterprise-grade, single-page application engineered for Security Operations Center (SOC) analysts, application security engineers, and AI compliance officers. It provides end-to-end visibility, configuration controls, and real-time testing capabilities for pre-LLM ingress and egress traffic across text, source code, and multimodal images.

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

### 1.1 Frontend Technology Stack
- **Framework:** React 19 + TypeScript 5.9
- **Build Engine & Bundler:** Vite v7 (`strictPort: true` locked to `http://localhost:3000`)
- **Styling & Design System:** TailwindCSS v4 with full Dark and Light mode theme switching
- **Data Visualization:** Recharts v3 (Area charts, Cartesian grids, Horizontal bar charts, Donut pies, and Latency waterfalls)
- **Icons & Visual Language:** Lucide React (Enterprise cybersecurity icon taxonomy)
- **Motion & Micro-Interactions:** Framer Motion (Page transitions, drawer animations, and badge pulses)
- **HTTP Client Layer:** Axios with resilient fallback interceptors, API health probing, and local override support

---

## 2. Dedicated Port Architecture (Port 3000)

To eliminate port collisions with other local developer tools or external dashboards running on port `5173`, LeakGuard is permanently locked to port **3000**:

- **Host:** `127.0.0.1` / `localhost`
- **Frontend Port:** `3000`
- **Strict Port Enforcement:** `strictPort: true` inside `vite.config.ts` prevents Vite from silently falling back to random alternate ports.
- **Backend API Origin:** `http://127.0.0.1:8000/api/v1`
- **Interactive Swagger Docs:** `http://127.0.0.1:8000/api/v1/openapi.json`

---

## 3. Global App Shell & Navigation Layout

The application layout is anchored by `AppShell.tsx`, which wraps all pages in a unified two-column responsive frame:

### 3.1 Top Header Bar
- **Workspace Context:** Displays active workspace status (e.g., `Workspace: Production • us-east-1`).
- **Live Backend Connection Pill:**
  - `API Connected • 20ms` (Emerald): Active connection to FastAPI backend.
  - `Mock Mode Active` (Amber): In-memory fallback simulation when backend is unreachable.
  - `Disconnected` (Red): Backend service is down or network unreachable.
- **Theme Switcher:** Single-click toggle between **Light Mode** and **Dark Mode** with instant CSS variable re-rendering.
- **User Identity Badge:** Displays authenticated user profile (`Alex Morgan // Security Admin`).

### 3.2 Collapsible Sidebar Navigation
Divided into 4 functional groups:
1. **Overview:** Executive security KPI dashboard (`/`).
2. **Security Analysis:**
   - **Text Scanner:** Prompts and conversational text (`/scanner/text`).
   - **Code Scanner:** Source code repositories and scripts (`/scanner/code`).
   - **Image Scanner:** OCR extraction from screenshots and whiteboard photos (`/scanner/image`).
3. **Security Operations:**
   - **Scan History:** Historical log of all scans with forensic filters (`/history`).
   - **Threat Explorer:** Forensic breakdown across 8 threat categories (`/threats`).
4. **Management:**
   - **Policies:** Compliance guardrails, severity thresholds, and RBAC rules (`/policies`).
   - **Analytics:** 7-dimensional experimental evaluation matrix, SLM benchmarks, and operational telemetry (`/analytics`).
   - **Settings:** Detection sensitivity, strict mode, retention, and backend URLs (`/settings`).
- **Footer Badge:** Displays system version (`Enterprise v2.4.1 • SOC2 Ready`).

---

## 4. Comprehensive Page-by-Page Feature & User Guide

---

### 4.1 Security Overview Dashboard (`/`)

The primary executive control center providing continuous visibility into pre-LLM security posture, scan traffic, and detected threat patterns.

#### Key Interface Elements & Controls:

1. **Header KPI Stat Cards (4 Cards):**
   - **Total Scans:** Aggregated count of all processed ingress/egress events across text, code, and images, along with period trend indicators.
   - **Blocked Inputs:** Total number of inputs stopped at the boundary, accompanied by the percentage of total traffic (e.g., `12% of scans`).
   - **High/Critical Threats:** Cumulative counter for severe vulnerabilities requiring immediate SOC analyst review.
   - **Active Policies:** Live counter of enabled tenant compliance rules against total configured rules (e.g., `9/9 active`).

2. **SLM Experimental Evaluation Quick-Access Hero Banner:**
   - Highlights the fine-tuned Small Language Model (`distilbert-base-uncased`, 66.4M parameters).
   - Prominently showcases the **92.75% F1 Score** and **31.6 ms CPU Latency** (40x faster than Meta Llama Guard).
   - Includes a one-click button: **"View Experimental Evaluation ↗"** that transitions directly to the academic defense benchmark tab (`/analytics`).

3. **Time-Range Selector:**
   - Preset buttons: `24H`, `7D`, `30D`, `90D`.
   - `Custom` calendar range picker: Allows analysts to define exact **From** and **To** dates and click **Apply** for audit reporting.

4. **Interactive Data Visualizations:**
   - **Scans Over Time (Dual-Area Chart):** Area curves tracking Total Scans (Slate), High-Risk Scans (Amber), and Blocked Scans (Red) over the selected time window.
   - **Severity Distribution (Donut Chart):** Categorizes risk into Low (Green `#10b981`), Medium (Amber `#f59e0b`), High (Orange `#f97316`), and Critical (Red `#ef4444`) with exact percentages and scan counts.
   - **Threat Categories Ranking:** Horizontal bar chart ordering the most frequently triggered threats (API Keys, PII, Prompt Injection, Passwords).
   - **Security Decisions Breakdown:** Distribution bar chart displaying the 4 gateway actions (`ALLOW`, `WARN`, `REDACT`, `BLOCK`).

5. **Recent Security Events Ledger:**
   - Real-time audit stream of recent scans displaying timestamp, modality icon (Text, Code, Image), source channel, payload preview snippet, continuous risk score badge, and security decision pill.
   - Clicking any row navigates directly to the forensic detail view (`/history/:scanId`).

---

### 4.2 Multi-Modal Security Scanners

LeakGuard provides 3 dedicated scanning interfaces for different payload modalities:

#### A. Text Prompt Scanner (`/scanner/text`)
Designed for real-time testing of prompts before submitting them to cloud LLMs (OpenAI ChatGPT, Anthropic Claude, Google Gemini).

- **Input Source Selector:** Radio pills to tag the origin: `USER_TYPED`, `PASTED_TEXT`, or `EXTERNAL_CONTENT`.
- **Top Utility Controls:**
  - `Paste from Clipboard`: One-click paste from system clipboard.
  - `Clear Input`: Clears the text editor.
- **Editor Metrics:** Real-time character and word count counters.
- **One-Click Test Presets:**
  - `PII Sample`: Injects sample SSN, email, and phone data for redaction testing.
  - `Credentials`: Injects mock AWS keys and Stripe secrets for block testing.
  - `Prompt Injection`: Injects DAN override directives for jailbreak testing.
- **Action Button:** `Analyze Text` (triggers microsecond multi-tier scan).
- **Unified Scan Result Display (Right Panel):**
  - **Risk Meter:** Gauge (0–100) displaying continuous risk score and severity tag.
  - **Decision Banner:** Color-coded enforcement status (`ALLOW`, `WARN`, `REDACT`, `BLOCK`).
  - **Decision Rationale Callout:** Explains why the decision was taken and which security policies matched.
  - **Security Findings Cards & Confidence Score Calculation:** Itemized list of detected threats with category, detector engine, line number, computed confidence score percentage, masked evidence, **and an explicit Confidence Score Calculation box** displaying the exact mathematical formula (DistilBERT Softmax logits/probabilities or Shannon entropy/structural validator components).
  - **Risk Score & Tier 3 SLM Calculation Box:** Shows both the step-by-step Risk Score equation and the live DistilBERT raw logits (`y0`, `y1`) and Softmax probabilities.
  - **Tabbed Content Viewer:**
    - `Sanitized Output`: Redacted payload ready for safe transmission to downstream LLMs, with a one-click **Copy Sanitized** button.
    - `Original Content`: Raw input text with highlighted threat spans.

#### B. Source Code Scanner (`/scanner/code`)
Language-aware scanner for software repositories, scripts, config files, and infrastructure-as-code manifests.

- **Language Selector:** Dropdown supporting Python, JavaScript, TypeScript, Go, Java, YAML, Dockerfile, Shell, and JSON.
- **Quick Code Presets:**
  - *Clean Code:* Verified binary search implementation (ALLOW flow).
  - *Leaked Credentials:* Multi-cloud snippet containing AWS access keys, Stripe secret keys, PostgreSQL connection URIs, and JWT bearer tokens (BLOCK flow).
- **Code Editor:** Monospace syntax-highlighted code editor with line numbering.
- **Shannon Information Entropy Detector:** Computes Shannon entropy (`H(S) >= 4.5 bits/char`) to detect random cryptographic keys lacking vendor prefixes.
- **Line & Column Pinpointing:** Findings highlight the exact line and character column where credentials reside.

#### C. OCR Document & Image Scanner (`/scanner/image`)
Extracts text from screenshots, architectural diagrams, whiteboards, and scanned invoices using in-memory EasyOCR.

- **Drag-and-Drop Dropzone:** Supports PNG, JPG, JPEG, WEBP, and BMP uploads.
- **Downscaling Pipeline:** Automatically downscales large images (>1400px) using PIL Lanczos filtering to maintain sub-500ms CPU execution.
- **Image Preview Box:** Shows uploaded image file preview.
- **Extracted Text Tab:** Inspects the raw OCR text stream extracted from the image.
- **Sanitized Results:** Enforces redaction or blocking on extracted text identically to text scans.

---

### 4.3 Threat Explorer (`/threats`)

A forensic classification library covering the 8 threat categories intercepted by LeakGuard:

1. **PII (Personally Identifiable Information):** Social Security Numbers, emails, phone numbers, credit card numbers.
2. **Credentials & Secrets:** Passwords, API tokens, high-entropy random strings.
3. **API Keys:** Cloud and service credentials (AWS, Stripe, GitHub, OpenAI, Google Cloud, Slack).
4. **Passwords:** Plaintext credentials and database connection strings (`postgres://...`).
5. **JWT Tokens:** Unencrypted JSON Web Tokens containing authorization claims.
6. **Private Keys:** RSA, PEM, and OpenSSH private key blocks (`-----BEGIN PRIVATE KEY-----`).
7. **Database Secrets:** Database URIs, connection parameters, and credentials.
8. **Prompt Injection & Jailbreaks:** Direct instruction overrides, DAN roleplay exploits, and system prompt exfiltration.

#### Forensic Card Details:
For each category, the Threat Explorer details:
- **What is it?** Technical definition of the vulnerability.
- **Why is it risky?** Compliance implications (GDPR, CCPA, HIPAA) and attack scenarios.
- **How LeakGuard detects it?** Regex signatures, Shannon entropy algorithms, and DistilBERT neural classification.
- **Recommended Action:** Best-practice enforcement policies (BLOCK, REDACT, key rotation).
- **Live Incidents:** Real-time stream of all past scans matching the category.

---

### 4.4 Policy Manager (`/policies`)

Enables security teams to configure enterprise compliance guardrails without modifying application code.

#### Key Features:
- **Policy Table Columns:**
  - `Policy Name & Description`: Descriptive title and compliance rationale.
  - `Category`: Target threat class (e.g., PII, API Keys, Prompt Injection).
  - `Action`: Enforcement verdict (`BLOCK`, `REDACT`, `WARN`, `ALLOW`).
  - `Severity Threshold`: Minimum severity required to trigger (`Low`, `Medium`, `High`, `Critical`).
  - `Status`: Toggle switch indicating whether the rule is `Enabled` or `Disabled`.
  - `Last Updated`: Modification date.
  - `Actions`: Edit (pencil icon) and Delete (trash icon).
- **Action Precedence Hierarchy:**
  - `Rank(BLOCK) = 4 > Rank(REDACT) = 3 > Rank(WARN) = 2 > Rank(ALLOW) = 1`
  - When multiple policies trigger, the gateway automatically executes the strictest action.
- **Slide-Over Drawer (Create / Edit Policy):**
  - Form fields for Policy Name, Description, Category, Severity Threshold, Action Radio Group, and Active Toggle.
  - Synchronizes immediately with SQLite backend.

---

### 4.5 Experimental Evaluation & Analytics Dashboard (`/analytics`)

The cornerstone view designed for academic presentations, viva examinations, and technical due diligence. Contains two specialized tabs toggled at the top:

```
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ [ Experimental Evaluation (7 Metrics) ]                 [ Operational Telemetry ]      │
└────────────────────────────────────────────────────────────────────────────────────────┘
```

#### Tab 1: Experimental Evaluation (7 Metrics) — *The Academic Defense View*

1. **Model Specifications Banner:**
   - Base Architecture: `distilbert-base-uncased` (66.4M parameters).
   - Training Dataset: `deepset/prompt-injections` (546 Train / 116 Public Holdout Test) + 17 Multi-Modal PII/Code/OCR cases (`133` total evaluated).
   - Training Epochs: 2.0 epochs (70 optimization steps).
   - Measured Text E2E Latency Badge: `31.59 ms` (**40x faster than Meta Llama Guard**).

2. **The 7 Core KPI Metric Cards:**
   - **Precision (`100.00%`):** `TP / (TP + FP)` (`64 / 64`) — Zero false alarms across all benign queries and PII forms.
   - **Recall (`86.49%`):** `TP / (TP + FN)` (`64 / 74`) — Hybrid capture of adversarial prompt injections, secrets, PII & DAN bypasses.
   - **F1-Score (`92.75%`):** Harmonic mean balancing detection sensitivity and developer speed (SLM-only: `90.91%`).
   - **False-Positive Rate (`0.00%`):** `FP / (FP + TN)` (`0 / 59`) — Zero benign greetings or PII verification requests blocked.
   - **Redaction Accuracy (`100.00%`):** `19 / 19` sensitive tokens masked cleanly with zero unmasked secret leaks.
   - **Policy Accuracy (`91.73%`):** `122 / 133` exact RBAC policy action decisions.
   - **End-to-End Latency (`31.59 ms`):** Warm CPU gateway roundtrip latency (`Code: 0.77 ms`, `OCR Image: 1,016.8 ms`).
3. **Scientific Comparison Matrix Table:** Measured LeakGuard metrics vs. Microsoft Presidio, Meta Llama Guard (7B), and NVIDIA NeMo Guardrails.
4. **Latency Breakdown Waterfall:** Measured CPU stage timings (Preprocessing 0.10ms, Regex & Entropy 0.50ms, DistilBERT SLM 30.65ms, Policy/Risk 0.87ms, Redaction 0.10ms).
5. **Multi-Modal Throughput Benchmark:** Text (`31.59 ms` / `31.7 req/sec`), Code (`0.77 ms` / `1000+ req/sec`), and EasyOCR (`1,016.83 ms` / `1.0 req/sec`).
6. **Training Loss Convergence Area Chart:** Logged from Hugging Face Trainer across 2 epochs / 70 steps (`0.5553 -> 0.1738` train loss, `0.4173 -> 0.1881` eval loss).
7. **Holdout Confusion Matrix:** Visual 2x2 heatmap for 133 evaluated samples (`TP: 64`, `FN: 10`, `FP: 0`, `TN: 59`).
8. **Live DistilBERT SLM Classifier & Confidence Calculation Inspector:** Executes real PyTorch inference via `POST /api/v1/analytics/slm-predict`, displaying raw logits (`y0`, `y1`), Softmax probabilities, threshold, latency, and the exact mathematical formula. Also shown per-finding inside `ThreatCard` and `UnifiedScanResult` on all scanner pages!

#### Tab 2: Operational Telemetry
- Monitors production gateway traffic over time:
  - Scans Over Time volume area chart.
  - Severity distribution pie chart.
  - Decision distribution bar chart.
  - Top detection categories ranking.

---

### 4.6 Scan History & Forensic Audit Log (`/history`, `/history/:scanId`)

#### Global Scan Table (`/history`):
- **Universal Search Bar:** Instant filtering across Scan IDs, payload text, and filenames.
- **Filter Dropdowns:**
  - Input Type: `All`, `Text`, `Code`, `Image`.
  - Decision: `All`, `ALLOW`, `WARN`, `REDACT`, `BLOCK`.
  - Severity: `All`, `Low`, `Medium`, `High`, `Critical`.
- **Paginated Table:** 8 scans per page with Scan ID, Modality icon, preview snippet, risk score badge, decision badge, timestamp, latency, and view details action.

#### Forensic Detail View (`/history/:scanId`):
- **Header Card:** Full Scan UUID, execution timestamp, modality, source channel, processing latency, and enforcement verdict.
- **KPI Summary Grid:** Modality, source channel, threat count, and final decision.
- **Full Unified Scan Result:** Complete findings breakdown, decision rationale, and original vs sanitized text diff viewer.
- **Image Inspector:** Renders visual uploaded image preview for OCR scans.

---

### 4.7 System Settings (`/settings`)

Global operational preferences grouped into 4 functional cards:

1. **Application Settings:**
   - Theme Selection: `Light`, `Dark`, `System` (persists locally in localStorage).
   - Compact Density Toggle: Reduces UI padding for dense multi-monitor SOC displays.
   - Notifications: Toggles for Scan Completion toasts and Critical Block alerts.

2. **Detection Engine Settings:**
   - Engine Checkboxes: Enable or disable `PII Detection`, `Secret Scanning`, `Prompt Injection`, and `Image OCR`.
   - Global Sensitivity Slider (0–100): Adjusts the score multiplier `Sensitivity / 75`.
   - Strict Mode Toggle: Injects `+10` to `+15` threat floor bias and enforces stricter decisions.
   - Auto-Redact Low Severity: Automatically upgrades low severity findings to REDACT.

3. **Privacy & Data Retention:**
   - Always Mask Evidence Toggle: Enforces that raw secret tokens are never revealed even in audit views.
   - Retain Original Inputs Toggle: Stores sanitized-only outputs for strict GDPR/HIPAA compliance.
   - Extended Retention Toggle & Retention Days Slider (1–30 days).

4. **Backend / API Connection:**
   - API Base URL Override: Allows targeting remote or staging backends (`http://127.0.0.1:8000/api/v1`).
   - Mock / Demo Mode Status Indicator: Shows whether the live API or mock engine is active.
   - Test Connection Button: Live HTTP health check measuring server response latency in milliseconds.
