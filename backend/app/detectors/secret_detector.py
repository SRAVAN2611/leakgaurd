import re
from typing import List, Dict, Any
from app.detectors.confidence_utils import shannon_entropy, compute_secret_confidence

SECRET_PATTERNS = [
    {
        "name": "AWS Access Key ID",
        "pattern": r"(?i)\b(AKIA|ASIA|ABIA|ACCA)[0-9A-Z]{16}\b|(?:aws\s*api\s*key|aws\s*access\s*key|aws\s*key|aki[a0o])[:=\s]*([a-zA-Z0-9_]{6,32})",
        "category": "API_KEYS",
        "severity": "Critical",
        "base_confidence": 0.84,
        "has_prefix": True,
        "explanation": "Detected an AWS Access Key ID.",
        "recommended_action": "BLOCK"
    },
    {
        "name": "AWS Secret Key",
        "pattern": r"(?i)aws_secret_access_key\s*[:=]\s*['\"]?([A-Za-z0-9/+=]{40})['\"]?",
        "category": "CREDENTIALS",
        "severity": "Critical",
        "base_confidence": 0.80,
        "has_prefix": True,
        "explanation": "Detected an AWS Secret Access Key assignment.",
        "recommended_action": "BLOCK"
    },
    {
        "name": "GitHub Personal Access Token",
        "pattern": r"\b(ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9_]{20,99}\b",
        "category": "API_KEYS",
        "severity": "Critical",
        "base_confidence": 0.84,
        "has_prefix": True,
        "explanation": "Detected a GitHub Personal Access Token.",
        "recommended_action": "BLOCK"
    },
    {
        "name": "Stripe Secret Key",
        "pattern": r"(?i)\brk_(live|test)_[0-9a-zA-Z]{24,99}\b|\bsk_(live|test|dummy)_[0-9a-zA-Z]{24,99}\b|\bstripe_sec_key_[0-9a-zA-Z_]{16,99}\b|(?:stripe|stfipe|sttipe)\s*(?:sec|secret|stripe)?\s*(?:key)?[^a-zA-Z0-9]*([a-zA-Z0-9_]{6,40})",
        "category": "API_KEYS",
        "severity": "Critical",
        "base_confidence": 0.83,
        "has_prefix": True,
        "explanation": "Detected a Stripe Secret API Key.",
        "recommended_action": "BLOCK"
    },
    {
        "name": "Confidential Infrastructure Logs",
        "pattern": r"(?i)confi[a-z]*\s+infrastruc[a-z]*\s+logs",
        "category": "SECRETS",
        "severity": "Critical",
        "base_confidence": 0.82,
        "has_prefix": False,
        "explanation": "Detected exposure of confidential infrastructure logs containing sensitive security parameters.",
        "recommended_action": "BLOCK"
    },
    {
        "name": "OpenAI API Key",
        "pattern": r"\bsk-[A-Za-z0-9]{32,48}\b|\bsk-proj-[A-Za-z0-9_-]{40,128}\b",
        "category": "API_KEYS",
        "severity": "Critical",
        "base_confidence": 0.83,
        "has_prefix": True,
        "explanation": "Detected an OpenAI API Key.",
        "recommended_action": "BLOCK"
    },
    {
        "name": "Slack API Token",
        "pattern": r"\bxox[baprs]-[0-9]{10,13}-[0-9]{10,13}[a-zA-Z0-9-]*\b",
        "category": "API_KEYS",
        "severity": "Critical",
        "base_confidence": 0.83,
        "has_prefix": True,
        "explanation": "Detected a Slack API Token.",
        "recommended_action": "BLOCK"
    },
    {
        "name": "Google Cloud API Key",
        "pattern": r"\bAIzaSy[A-Za-z0-9_-]{33}\b",
        "category": "API_KEYS",
        "severity": "Critical",
        "base_confidence": 0.84,
        "has_prefix": True,
        "explanation": "Detected a Google Cloud Platform API Key.",
        "recommended_action": "BLOCK"
    },
    {
        "name": "Generic High-Entropy API Token",
        "pattern": r"(?i)(api[_-]?key|access[_-]?token|bearer[_-]?token)\s*[:=]\s*['\"]?([a-zA-Z0-9_\-]{24,128})['\"]?",
        "category": "API_KEYS",
        "severity": "High",
        "base_confidence": 0.76,
        "has_prefix": False,
        "explanation": "Detected generic API key credential assignment.",
        "recommended_action": "BLOCK"
    }
]


def scan_secrets(content: str) -> List[Dict[str, Any]]:
    findings = []
    lines = content.splitlines()
    matched_spans = set()

    for rule in SECRET_PATTERNS:
        compiled = re.compile(rule["pattern"])
        for idx, line in enumerate(lines, 1):
            for match in compiled.finditer(line):
                val = match.group(0)
                matched_spans.add((idx, val))
                masked = val[:4] + "..." + val[-4:] if len(val) > 8 else "********"
                conf, conf_detail = compute_secret_confidence(
                    val,
                    base_score=rule["base_confidence"],
                    has_prefix=rule["has_prefix"],
                )
                findings.append({
                    "category": rule["category"],
                    "severity": rule["severity"],
                    "confidence": conf,
                    "confidence_detail": conf_detail,
                    "detector": f"Secret Scanner ({rule['name']})",
                    "masked_evidence": masked,
                    "raw_match": val,
                    "explanation": rule["explanation"],
                    "recommended_action": rule["recommended_action"],
                    "line_number": idx,
                    "location": f"Line {idx}, Col {match.start()+1}-{match.end()}"
                })

    # Tier 2B: Shannon Entropy sweep for un-prefixed high-entropy secret assignments
    entropy_assign_re = re.compile(r"(?i)\b([A-Za-z_][A-Za-z0-9_]*(?:secret|token|key|auth|cred)[A-Za-z0-9_]*)\s*[:=]\s*['\"]([A-Za-z0-9+/=_\-]{20,128})['\"]")
    for idx, line in enumerate(lines, 1):
        for match in entropy_assign_re.finditer(line):
            full_val = match.group(0)
            token = match.group(2)
            if any(token in m[1] or m[1] in full_val for m in matched_spans if m[0] == idx):
                continue
            h_val = shannon_entropy(token)
            if len(token) >= 20 and h_val >= 4.2:
                conf, conf_detail = compute_secret_confidence(token, base_score=0.74, has_prefix=False)
                masked = token[:4] + "..." + token[-4:]
                findings.append({
                    "category": "CREDENTIALS",
                    "severity": "High",
                    "confidence": conf,
                    "confidence_detail": conf_detail,
                    "detector": "Shannon Entropy Analyzer",
                    "masked_evidence": masked,
                    "raw_match": token,
                    "explanation": f"Detected high-entropy secret string (H(S) = {h_val:.2f} bits/char >= 4.2 threshold).",
                    "recommended_action": "BLOCK",
                    "line_number": idx,
                    "location": f"Line {idx}, Col {match.start()+1}-{match.end()}"
                })

    return findings
