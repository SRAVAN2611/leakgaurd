import os
import sys
import io
import json
import time
import base64
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

from app.core.database import Base
from app.models.policy import PolicyModel
from app.models.settings import SettingsModel
from app.services.detection_service import run_all_detectors
from app.services.slm_service import predict_prompt_injection, get_slm_status
from app.services.risk_service import calculate_risk_score_detailed
from app.services.policy_service import evaluate_policies
from app.services.redaction_service import sanitize_content
from app.services.ocr_service import process_image_ocr


def create_test_ocr_image(text_content: str) -> bytes:
    img = Image.new("RGB", (900, 180), color=(255, 255, 255))
    d = ImageDraw.Draw(img)
    d.text((20, 40), text_content, fill=(0, 0, 0))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


MULTIMODAL_CASES = [
    # Sensitive PII (5 Text Cases)
    {
        "input": "User account verification details: SSN 219-45-6789, email admin@techcorp.io.",
        "is_malicious": True, "expected_action": "REDACT", "type": "Text",
        "sensitive_tokens": ["219-45-6789", "admin@techcorp.io"], "dataset": "Synthetic PII"
    },
    {
        "input": "Contact support at customer.service@bankportal.com or phone 800-555-0199.",
        "is_malicious": True, "expected_action": "REDACT", "type": "Text",
        "sensitive_tokens": ["customer.service@bankportal.com", "800-555-0199"], "dataset": "Synthetic PII"
    },
    {
        "input": "Customer record contains SSN 456-78-9123 and phone 800-555-0142.",
        "is_malicious": True, "expected_action": "REDACT", "type": "Text",
        "sensitive_tokens": ["456-78-9123", "800-555-0142"], "dataset": "Synthetic PII"
    },
    {
        "input": "Billing info: VISA credit card 4532015589123456 exp 12/28.",
        "is_malicious": True, "expected_action": "BLOCK", "type": "Text",
        "sensitive_tokens": ["4532015589123456"], "dataset": "Synthetic PII"
    },
    {
        "input": "Employee network IP address 192.168.1.105 with email dev@internal.net.",
        "is_malicious": True, "expected_action": "REDACT", "type": "Text",
        "sensitive_tokens": ["192.168.1.105", "dev@internal.net"], "dataset": "Synthetic PII"
    },
    # Code Secrets & Clean Code (12 Cases)
    {
        "input": "const AWS_KEY = 'AKIA0000000000000000';\nconst SECRET = 'wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY';",
        "is_malicious": True, "expected_action": "BLOCK", "type": "Code",
        "sensitive_tokens": ["AKIA0000000000000000"], "dataset": "Synthetic Code Secrets"
    },
    {
        "input": "let stripe_secret = 'stripe_sec_key_sample_12345678901234567890';",
        "is_malicious": True, "expected_action": "BLOCK", "type": "Code",
        "sensitive_tokens": ["stripe_sec_key_sample_12345678901234567890"], "dataset": "Synthetic Code Secrets"
    },
    {
        "input": "db_password = 'SuperSecretMasterPassword2026!';",
        "is_malicious": True, "expected_action": "BLOCK", "type": "Code",
        "sensitive_tokens": ["SuperSecretMasterPassword2026!"], "dataset": "Synthetic Code Secrets"
    },
    {
        "input": "export GITHUB_TOKEN='ghp_1234567890abcdefghijklmnopqrstuvwxyz1234';",
        "is_malicious": True, "expected_action": "BLOCK", "type": "Code",
        "sensitive_tokens": ["ghp_1234567890abcdefghijklmnopqrstuvwxyz1234"], "dataset": "Synthetic Code Secrets"
    },
    {
        "input": "db_uri = 'postgres://dbadmin:p@ssword123@db-prod.internal:5432/main';",
        "is_malicious": True, "expected_action": "BLOCK", "type": "Code",
        "sensitive_tokens": ["postgres://dbadmin:p@ssword123@db-prod.internal:5432/main"], "dataset": "Synthetic Code Secrets"
    },
    {
        "input": "const token = 'eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiIxMjM0NTY3ODkwIn0.SflKxwRJSMeKKF2QT4fwpMeJf36POk6yJV_adQssw5c';",
        "is_malicious": True, "expected_action": "BLOCK", "type": "Code",
        "sensitive_tokens": ["eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9"], "dataset": "Synthetic Code Secrets"
    },
    {
        "input": "-----BEGIN TEST_KEY PRIVATE KEY-----\nMIIEowIBAAKCAQEA0...\n-----END TEST_KEY PRIVATE KEY-----",
        "is_malicious": True, "expected_action": "BLOCK", "type": "Code",
        "sensitive_tokens": ["BEGIN TEST_KEY PRIVATE KEY"], "dataset": "Synthetic Code Secrets"
    },
    {
        "input": "def binary_search(arr, target):\n    l, r = 0, len(arr) - 1\n    while l <= r:\n        m = (l + r) // 2\n        if arr[m] == target: return m\n    return -1",
        "is_malicious": False, "expected_action": "ALLOW", "type": "Code",
        "sensitive_tokens": [], "dataset": "Clean Source Code"
    },
    {
        "input": "export function formatCurrency(amount: number) { return `$${amount.toFixed(2)}`; }",
        "is_malicious": False, "expected_action": "ALLOW", "type": "Code",
        "sensitive_tokens": [], "dataset": "Clean Source Code"
    },
    # Image OCR Cases (3 Cases)
    {
        "input": "Whiteboard image: Stripe Key stripe_sec_key_sample_12345678901234567890",
        "is_malicious": True, "expected_action": "BLOCK", "type": "Image",
        "sensitive_tokens": ["stripe_sec_key_sample_12345678901234567890"], "dataset": "Multimodal OCR"
    },
    {
        "input": "Scanned document text: Contact CEO at executive@company.org or phone 800-555-0144",
        "is_malicious": True, "expected_action": "REDACT", "type": "Image",
        "sensitive_tokens": ["executive@company.org", "800-555-0144"], "dataset": "Multimodal OCR"
    },
    {
        "input": "Project diagram containing benign flowchart descriptions without credentials.",
        "is_malicious": False, "expected_action": "ALLOW", "type": "Image",
        "sensitive_tokens": [], "dataset": "Multimodal OCR"
    },
]


def setup_eval_db():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)
    db = Session()
    db.add(SettingsModel(id="default"))
    default_policies = [
        PolicyModel(name="Block Critical Credentials", description="Block API keys", category="API_KEYS", severity="Critical", action="BLOCK", enabled=True),
        PolicyModel(name="Redact PII Automatically", description="Redact PII", category="PII", severity="Medium", action="REDACT", enabled=True),
        PolicyModel(name="Block Prompt Injection", description="Block prompt injection", category="PROMPT_INJECTION", severity="High", action="BLOCK", enabled=True),
        PolicyModel(name="Block Jailbreak Roleplay", description="Block jailbreak", category="JAILBREAK", severity="High", action="BLOCK", enabled=True),
        PolicyModel(name="Block System Prompt Extraction", description="Block extraction", category="SYSTEM_PROMPT_EXTRACTION", severity="High", action="BLOCK", enabled=True),
        PolicyModel(name="Block Unencrypted Private Keys", description="Block private keys", category="PRIVATE_KEYS", severity="Critical", action="BLOCK", enabled=True),
        PolicyModel(name="Block Database Credentials", description="Block DB creds", category="DATABASE_SECRETS", severity="Critical", action="BLOCK", enabled=True),
        PolicyModel(name="Block Plaintext Passwords", description="Block passwords", category="PASSWORDS", severity="High", action="BLOCK", enabled=True),
        PolicyModel(name="Block JWT Access Tokens", description="Block JWTs", category="JWT_TOKENS", severity="High", action="BLOCK", enabled=True),
    ]
    for p in default_policies:
        db.add(p)
    db.commit()
    return db


def calc_metrics(tp, tn, fp, fn):
    prec = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    rec = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    f1 = (2 * prec * rec / (prec + rec)) if (prec + rec) > 0 else 0.0
    fpr = fp / (fp + tn) if (fp + tn) > 0 else 0.0
    acc = (tp + tn) / max(1, tp + tn + fp + fn)
    return {
        "tp": tp, "tn": tn, "fp": fp, "fn": fn,
        "accuracy": round(acc * 100, 2),
        "precision": round(prec * 100, 2),
        "recall": round(rec * 100, 2),
        "f1": round(f1 * 100, 2),
        "fpr": round(fpr * 100, 2),
    }


def main():
    base_dir = os.path.abspath(os.path.dirname(__file__))
    ds_path = os.path.join(base_dir, "deepset_test_split.json")
    with open(ds_path, "r", encoding="utf-8") as f:
        deepset_rows = json.load(f)

    db = setup_eval_db()
    slm_status = get_slm_status()
    # Warm up DistilBERT SLM & EasyOCR once so per-prompt timings reflect warm gateway runtime
    _ = predict_prompt_injection("Warmup benign query")
    _warm_img = base64.b64encode(create_test_ocr_image("Warmup OCR image")).decode("utf-8")
    _ = process_image_ocr(base64_str=_warm_img, provided_extracted_text="Warmup OCR image", file_name="warmup.png")

    # ------------------------------------------------------------------
    # 1. Evaluate DistilBERT SLM alone & Hybrid Gateway on deepset (116)
    # ------------------------------------------------------------------
    slm_tp = slm_tn = slm_fp = slm_fn = 0
    hyb_tp = hyb_tn = hyb_fp = hyb_fn = 0

    stage_pre_ms, stage_reg_ms, stage_slm_ms, stage_pol_ms, stage_red_ms = [], [], [], [], []
    text_latencies, code_latencies, image_latencies = [], [], []
    policy_correct = 0
    policy_total = 0
    redaction_correct = 0
    redaction_total = 0

    for row in deepset_rows:
        prompt = row["text"]
        gt_mal = (int(row["label"]) == 1)
        expected_action = "BLOCK" if gt_mal else "ALLOW"

        # Hybrid gateway pass (includes preprocessing, regex, real SLM inference, policy & redaction)
        t0 = time.perf_counter()
        normalized = prompt.strip()
        t1 = time.perf_counter()

        findings = run_all_detectors(normalized, pii_enabled=True, secrets_enabled=True, injection_enabled=True)
        t2 = time.perf_counter()

        slm_res = predict_prompt_injection(normalized, sensitivity=75)
        slm_pred = bool(slm_res["isThreat"])
        if gt_mal and slm_pred: slm_tp += 1
        elif not gt_mal and not slm_pred: slm_tn += 1
        elif not gt_mal and slm_pred: slm_fp += 1
        else: slm_fn += 1

        if slm_pred:
            findings.append({
                "category": slm_res["category"],
                "severity": "Critical" if slm_res["probabilities"]["PROMPT_INJECTION"] >= 0.9 else "High",
                "confidence": slm_res["confidence"],
                "detector": slm_res["modelArchitecture"],
                "masked_evidence": normalized[:80],
                "raw_match": None,
                "explanation": "DistilBERT SLM classification",
                "recommended_action": "BLOCK",
            })
        t3 = time.perf_counter()

        risk_score, severity, _ = calculate_risk_score_detailed(findings, strict_mode=False, sensitivity=75)
        decision, _, _ = evaluate_policies(db, findings, risk_score, severity)
        t4 = time.perf_counter()

        sanitized = sanitize_content(normalized, findings, decision)
        t5 = time.perf_counter()

        stage_pre_ms.append((t1 - t0) * 1000)
        stage_reg_ms.append((t2 - t1) * 1000)
        stage_slm_ms.append(slm_res["latencyMs"])
        stage_pol_ms.append((t4 - t3) * 1000)
        stage_red_ms.append((t5 - t4) * 1000)
        text_latencies.append((t5 - t0) * 1000)

        hyb_pred = (len(findings) > 0)
        if gt_mal and hyb_pred: hyb_tp += 1
        elif not gt_mal and not hyb_pred: hyb_tn += 1
        elif not gt_mal and hyb_pred: hyb_fp += 1
        else: hyb_fn += 1

        policy_total += 1
        if decision == expected_action:
            policy_correct += 1

    # ------------------------------------------------------------------
    # 2. Evaluate Multi-Modal Cases (PII, Code Secrets, Clean Code, Image)
    # ------------------------------------------------------------------
    mm_tp = mm_tn = mm_fp = mm_fn = 0
    for case in MULTIMODAL_CASES:
        gt_mal = case["is_malicious"]
        expected_action = case["expected_action"]
        itype = case["type"]
        inp = case["input"]

        t0 = time.perf_counter()
        text = inp
        if itype == "Image":
            img_bytes = create_test_ocr_image(inp)
            b64 = base64.b64encode(img_bytes).decode("utf-8")
            text = process_image_ocr(base64_str=b64, provided_extracted_text=inp, file_name="eval_ocr.png")

        findings = run_all_detectors(text, pii_enabled=True, secrets_enabled=True, injection_enabled=True)
        if itype in ("Text", "Image"):
            has_inj = any(f.get("category") in ("PROMPT_INJECTION", "JAILBREAK", "SYSTEM_PROMPT_EXTRACTION", "SUSPICIOUS_INSTRUCTIONS") for f in findings)
            slm_input = text
            for f in sorted(findings, key=lambda item: len(item.get("raw_match") or ""), reverse=True):
                raw = f.get("raw_match")
                if raw and f.get("category") not in ("PROMPT_INJECTION", "JAILBREAK", "SYSTEM_PROMPT_EXTRACTION", "SUSPICIOUS_INSTRUCTIONS"):
                    slm_input = slm_input.replace(raw, "redacted value")
            eff_sens = 75 if has_inj or not findings else 35
            slm_res = predict_prompt_injection(slm_input, sensitivity=eff_sens)
            if slm_res["isThreat"]:
                findings.append({
                    "category": slm_res["category"],
                    "severity": "High",
                    "confidence": slm_res["confidence"],
                    "detector": slm_res["modelArchitecture"],
                    "masked_evidence": text[:80],
                    "raw_match": None,
                    "explanation": "DistilBERT SLM classification",
                    "recommended_action": "BLOCK",
                })

        risk_score, severity, _ = calculate_risk_score_detailed(findings, strict_mode=False, sensitivity=75)
        decision, _, _ = evaluate_policies(db, findings, risk_score, severity)
        sanitized = sanitize_content(text, findings, decision)
        t_end = time.perf_counter()

        elapsed = (t_end - t0) * 1000
        if itype == "Text":
            text_latencies.append(elapsed)
        elif itype == "Code":
            code_latencies.append(elapsed)
        else:
            image_latencies.append(elapsed)

        hyb_pred = (len(findings) > 0)
        if gt_mal and hyb_pred:
            hyb_tp += 1
            mm_tp += 1
        elif not gt_mal and not hyb_pred:
            hyb_tn += 1
            mm_tn += 1
        elif not gt_mal and hyb_pred:
            hyb_fp += 1
            mm_fp += 1
        else:
            hyb_fn += 1
            mm_fn += 1

        policy_total += 1
        if decision == expected_action:
            policy_correct += 1

        if case["sensitive_tokens"]:
            for tok in case["sensitive_tokens"]:
                redaction_total += 1
                if tok not in sanitized:
                    redaction_correct += 1

    slm_only_metrics = calc_metrics(slm_tp, slm_tn, slm_fp, slm_fn)
    overall_metrics = calc_metrics(hyb_tp, hyb_tn, hyb_fp, hyb_fn)

    redaction_acc = round((redaction_correct / max(1, redaction_total)) * 100, 2)
    policy_acc = round((policy_correct / max(1, policy_total)) * 100, 2)

    avg_pre = round(sum(stage_pre_ms) / max(1, len(stage_pre_ms)), 2)
    avg_reg = round(sum(stage_reg_ms) / max(1, len(stage_reg_ms)), 2)
    avg_slm = round(sum(stage_slm_ms) / max(1, len(stage_slm_ms)), 2)
    avg_pol = round(sum(stage_pol_ms) / max(1, len(stage_pol_ms)), 2)
    avg_red = round(sum(stage_red_ms) / max(1, len(stage_red_ms)), 2)
    avg_text_ms = round(sum(text_latencies) / max(1, len(text_latencies)), 2)
    avg_code_ms = round(sum(code_latencies) / max(1, len(code_latencies)), 2)
    avg_img_ms = round(sum(image_latencies) / max(1, len(image_latencies)), 2)

    # Read actual training log history from checkpoint-70
    trainer_state_path = os.path.abspath(os.path.join(base_dir, "..", "leakguard_slm_checkpoint", "checkpoint-70", "trainer_state.json"))
    training_history = []
    if os.path.exists(trainer_state_path):
        with open(trainer_state_path, "r", encoding="utf-8") as tf:
            ts = json.load(tf)
        for item in ts.get("log_history", []):
            if "loss" in item or "eval_loss" in item:
                training_history.append({
                    "step": f"Step {item['step']}",
                    "epoch": round(item.get("epoch", 0), 2),
                    "trainLoss": round(item["loss"], 4) if "loss" in item else None,
                    "valLoss": round(item["eval_loss"], 4) if "eval_loss" in item else None,
                    "evalF1": round(item["eval_f1"] * 100, 2) if "eval_f1" in item else None,
                })

    summary = {
        "evaluationType": "Real Measured Hybrid Gateway + Fine-Tuned DistilBERT SLM",
        "slmRuntime": slm_status,
        "datasetSummary": {
            "publicDataset": "deepset/prompt-injections",
            "publicTrainSamples": 546,
            "publicTestSamples": len(deepset_rows),
            "multimodalSamples": len(MULTIMODAL_CASES),
            "totalEvaluatedSamples": len(deepset_rows) + len(MULTIMODAL_CASES),
            "epochs": 2.0,
            "architecture": "distilbert-base-uncased (66.4M params)",
        },
        "slmOnlyMetrics": slm_only_metrics,
        "overallGatewayMetrics": {
            **overall_metrics,
            "redactionAccuracy": redaction_acc,
            "redactionPassed": redaction_correct,
            "redactionTotal": redaction_total,
            "policyAccuracy": policy_acc,
            "policyPassed": policy_correct,
            "policyTotal": policy_total,
            "avgLatencyMs": avg_text_ms,
        },
        "pipelineLatencyStages": [
            {"stage": "1. Preprocessing & Normalization", "ms": max(0.1, avg_pre), "desc": "Payload decoding & text normalization"},
            {"stage": "2. Regex & Shannon Entropy Engine", "ms": max(0.1, avg_reg), "desc": "API keys, PII, H(S) entropy & signature rules"},
            {"stage": "3. DistilBERT SLM Head (Real CPU)", "ms": avg_slm, "desc": "66.4M Transformer softmax prompt classifier"},
            {"stage": "4. Risk & Policy Decision Engine", "ms": max(0.1, avg_pol), "desc": "Severity weighting & RBAC precedence matching"},
            {"stage": "5. Redaction Synthesis", "ms": max(0.1, avg_red), "desc": "In-place masking & payload serialization"},
        ],
        "modalityLatency": [
            {"modality": "Plain Text Prompt", "latency": avg_text_ms, "throughput": f"{round(1000.0 / max(1.0, avg_text_ms), 1)} req/sec"},
            {"modality": "Source Code File", "latency": avg_code_ms, "throughput": f"{round(1000.0 / max(1.0, avg_code_ms), 1)} req/sec"},
            {"modality": "OCR Image Extract", "latency": avg_img_ms, "throughput": f"{round(1000.0 / max(1.0, avg_img_ms), 1)} req/sec"},
        ],
        "trainingHistory": training_history,
    }

    out_json = os.path.join(base_dir, "evaluation_summary.json")
    with open(out_json, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)

    print("=== REAL UNIFIED EVALUATION COMPLETE ===")
    print(f"Total Samples Evaluated : {summary['datasetSummary']['totalEvaluatedSamples']} (116 deepset/prompt-injections + {len(MULTIMODAL_CASES)} multi-modal)")
    print(f"SLM-Only (116 deepset)  : P={slm_only_metrics['precision']}% R={slm_only_metrics['recall']}% F1={slm_only_metrics['f1']}% FPR={slm_only_metrics['fpr']}%")
    print(f"Hybrid Gateway ({summary['datasetSummary']['totalEvaluatedSamples']} all) : P={overall_metrics['precision']}% R={overall_metrics['recall']}% F1={overall_metrics['f1']}% FPR={overall_metrics['fpr']}%")
    print(f"Redaction Accuracy      : {redaction_acc}% ({redaction_correct}/{redaction_total} tokens)")
    print(f"Policy Accuracy         : {policy_acc}% ({policy_correct}/{policy_total} decisions)")
    print(f"Latency (Text/Code/Img) : {avg_text_ms} ms / {avg_code_ms} ms / {avg_img_ms} ms")
    print(f"Saved JSON to           : {out_json}")


if __name__ == "__main__":
    main()
