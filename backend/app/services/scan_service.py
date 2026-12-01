import time
from sqlalchemy.orm import Session
from app.models.scan import ScanModel
from app.models.finding import FindingModel
from app.models.settings import SettingsModel
from app.services.detection_service import run_all_detectors
from app.services.risk_service import calculate_risk_score_detailed
from app.services.policy_service import evaluate_policies
from app.services.redaction_service import sanitize_content
from app.services.ocr_service import process_image_ocr
from app.services.slm_service import predict_prompt_injection


def execute_scan(
    db: Session,
    content: str,
    input_type: str,
    source: str,
    language: str = None,
    image_url: str = None,
    file_name: str = None,
    base64_data: str = None
) -> ScanModel:
    start_time = time.time()

    # Load Settings
    sys_settings = db.query(SettingsModel).filter(SettingsModel.id == "default").first()
    pii_en = sys_settings.pii_enabled if sys_settings else True
    sec_en = sys_settings.secrets_enabled if sys_settings else True
    inj_en = sys_settings.injection_enabled if sys_settings else True
    sens = sys_settings.sensitivity if sys_settings else 75
    strict = sys_settings.strict_mode if sys_settings else False

    extracted = None
    original_text = content

    if input_type == "Image":
        extracted = process_image_ocr(
            base64_str=base64_data,
            provided_extracted_text=content,
            file_name=file_name or "uploaded_image.png",
        )
        original_text = extracted

    # Tier 2: Deterministic Regex & Shannon Entropy Engine
    raw_findings = run_all_detectors(
        content=original_text,
        pii_enabled=pii_en,
        secrets_enabled=sec_en,
        injection_enabled=inj_en
    )

    # Tier 3A: Fine-Tuned DistilBERT SLM (Neural Prompt Injection Classifier)
    slm_analysis = None
    if inj_en and input_type in ("Text", "Image"):
        # Replace detected raw PII/Secret literals with natural neutral nouns before neural inspection
        # so random SSN digits, emails, or hashes do not distort semantic token patterns.
        slm_input_text = original_text
        has_tier2_inj = any(
            f.get("category") in ("PROMPT_INJECTION", "JAILBREAK", "SYSTEM_PROMPT_EXTRACTION", "SUSPICIOUS_INSTRUCTIONS")
            for f in raw_findings
        )
        for f in sorted(raw_findings, key=lambda item: len(item.get("raw_match") or ""), reverse=True):
            raw = f.get("raw_match")
            if raw and f.get("category") not in ("PROMPT_INJECTION", "JAILBREAK", "SYSTEM_PROMPT_EXTRACTION", "SUSPICIOUS_INSTRUCTIONS"):
                slm_input_text = slm_input_text.replace(raw, "redacted value")

        # Use standard sensitivity threshold, or stricter corroboration bar if payload only looks like a PII form with no injection keywords
        effective_sens = sens if has_tier2_inj or not raw_findings else max(0, sens - 40)
        slm_res = predict_prompt_injection(slm_input_text, sensitivity=effective_sens)
        slm_analysis = slm_res
        if slm_res.get("isThreat"):
            p_inj = float(slm_res["probabilities"]["PROMPT_INJECTION"])
            y0 = slm_res["logits"]["BENIGN"]
            y1 = slm_res["logits"]["PROMPT_INJECTION"]
            slm_sev = "Critical" if p_inj >= 0.90 else "High"
            raw_findings.append({
                "category": slm_res.get("category", "PROMPT_INJECTION"),
                "severity": slm_sev,
                "confidence": slm_res["confidence"],
                "confidence_detail": {
                    "method": "DistilBERT Neural Softmax Classifier",
                    "formula": slm_res["confidenceFormula"],
                    "logits": slm_res["logits"],
                    "probabilities": slm_res["probabilities"],
                    "thresholdUsed": slm_res["thresholdUsed"],
                    "latencyMs": slm_res["latencyMs"],
                    "components": {
                        "benignLogit_y0": y0,
                        "injectionLogit_y1": y1,
                        "softmaxProb": slm_res["confidence"],
                    },
                    "finalConfidence": slm_res["confidence"],
                },
                "detector": slm_res["modelArchitecture"],
                "masked_evidence": original_text[:90] + ("..." if len(original_text) > 90 else ""),
                "raw_match": None,
                "explanation": (
                    f"Fine-tuned DistilBERT SLM classified payload as {slm_res['prediction']} "
                    f"with {slm_res['confidencePercent']:.2f}% softmax confidence in {slm_res['latencyMs']} ms."
                ),
                "recommended_action": "BLOCK",
                "line_number": 1,
                "location": "Full Prompt Sequence (Tier 3 Neural Head)",
            })
    elif input_type == "Code":
        slm_analysis = {
            "skipped": True,
            "reason": "Source code evaluated via Tier 2 Secret, Entropy, DB, JWT & Private Key analyzers.",
        }

    # Tier 3B: Optional External/Ollama LLM Semantic Analysis
    from app.services.llm_service import analyze_with_llm
    llm_findings = analyze_with_llm(original_text, layer2_findings=raw_findings)
    if llm_findings:
        raw_findings.extend(llm_findings)

    # Tier 4: Multi-Factor Risk Score Calculation with Detailed Formula Breakdown
    risk_score, severity, risk_calculation = calculate_risk_score_detailed(
        raw_findings,
        strict_mode=strict,
        sensitivity=sens,
    )

    # Tier 5: Dynamic RBAC Policy Evaluation
    decision, decision_reason, matched_policies = evaluate_policies(db, raw_findings, risk_score, severity)

    # Tier 6: Context-Preserving Sanitization & Persistence
    sanitized = sanitize_content(original_text, raw_findings, decision)

    scan_record = ScanModel(
        input_type=input_type,
        source=source,
        threat_count=len(raw_findings),
        risk_score=risk_score,
        severity=severity,
        decision=decision,
        processing_time_ms=1,
        original_content=original_text,
        sanitized_content=sanitized,
        extracted_text=extracted,
        image_url=image_url,
        language=language,
        decision_reason=decision_reason,
        matched_policies=matched_policies,
        risk_calculation=risk_calculation,
        slm_analysis=slm_analysis,
    )

    db.add(scan_record)
    db.commit()
    db.refresh(scan_record)

    for f in raw_findings:
        finding_record = FindingModel(
            scan_id=scan_record.id,
            category=f["category"],
            severity=f["severity"],
            confidence=f.get("confidence", 1.0),
            confidence_detail=f.get("confidence_detail"),
            detector=f["detector"],
            masked_evidence=f["masked_evidence"],
            explanation=f["explanation"],
            recommended_action=f.get("recommended_action", "REVIEW"),
            location=f.get("location"),
            line_number=f.get("line_number")
        )
        db.add(finding_record)

    proc_time = int((time.time() - start_time) * 1000)
    scan_record.processing_time_ms = max(1, proc_time)
    db.commit()
    return scan_record
