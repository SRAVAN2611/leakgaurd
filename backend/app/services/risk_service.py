from typing import List, Dict, Any, Tuple

SEVERITY_WEIGHTS = {
    "Critical": 45,
    "High": 25,
    "Medium": 15,
    "Low": 5
}


def calculate_risk_score_detailed(
    findings: List[Dict[str, Any]],
    strict_mode: bool = False,
    sensitivity: int = 75
) -> Tuple[int, str, Dict[str, Any]]:
    sensitivity_factor = round(sensitivity / 75.0, 4)

    if not findings:
        return 0, "Low", {
            "formula": "RawScore = Sum(W_severity * Confidence * (Sensitivity / 75)) + StrictBias = 0",
            "sensitivity": sensitivity,
            "sensitivityFactor": sensitivity_factor,
            "strictMode": strict_mode,
            "strictBias": 0,
            "rawScore": 0.0,
            "floorApplied": None,
            "finalRiskScore": 0,
            "severity": "Low",
            "terms": [],
        }

    raw_score = 0.0
    terms = []
    has_critical = any(f.get("severity") == "Critical" for f in findings)
    has_high = any(f.get("severity") == "High" for f in findings)

    for f in findings:
        sev = f.get("severity", "Low")
        weight = SEVERITY_WEIGHTS.get(sev, 5)
        confidence = float(f.get("confidence", 1.0))
        contribution = round(weight * confidence * sensitivity_factor, 2)
        raw_score += contribution
        terms.append({
            "detector": f.get("detector", "Detector"),
            "category": f.get("category", "UNKNOWN"),
            "severity": sev,
            "weight": weight,
            "confidence": round(confidence, 4),
            "contribution": contribution,
        })

    strict_bias = 15 if strict_mode else 0
    raw_with_strict = round(raw_score + strict_bias, 2)

    floor_applied = None
    floored_score = raw_with_strict
    if has_critical and floored_score < 75:
        floored_score = 75.0
        floor_applied = "Critical severity minimum floor (75)"
    elif has_high and not has_critical and floored_score < 50:
        floored_score = 50.0
        floor_applied = "High severity minimum floor (50)"

    final_score = min(100, int(round(floored_score)))

    if final_score >= 75:
        severity = "Critical"
    elif final_score >= 50:
        severity = "High"
    elif final_score >= 25:
        severity = "Medium"
    else:
        severity = "Low"

    sum_expr = " + ".join(
        f"({t['weight']} * {t['confidence']:.2f} * {sensitivity_factor:.2f})"
        for t in terms[:4]
    )
    if len(terms) > 4:
        sum_expr += f" + ... ({len(terms) - 4} more)"
    formula = f"Raw = {sum_expr}" + (f" + 15 [strict]" if strict_mode else "") + f" = {raw_with_strict:.2f}"
    if floor_applied:
        formula += f" -> {floor_applied} -> Final = {final_score}"
    else:
        formula += f" -> Clamp(0, 100) = {final_score}"

    return final_score, severity, {
        "formula": formula,
        "sensitivity": sensitivity,
        "sensitivityFactor": sensitivity_factor,
        "strictMode": strict_mode,
        "strictBias": strict_bias,
        "rawScore": raw_with_strict,
        "floorApplied": floor_applied,
        "finalRiskScore": final_score,
        "severity": severity,
        "terms": terms,
    }


def calculate_risk_score(findings: List[Dict[str, Any]], strict_mode: bool = False, sensitivity: int = 75) -> Tuple[int, str]:
    final_score, severity, _ = calculate_risk_score_detailed(findings, strict_mode=strict_mode, sensitivity=sensitivity)
    return final_score, severity
