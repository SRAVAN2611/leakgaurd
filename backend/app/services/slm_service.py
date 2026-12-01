import os
import time
import math
import logging
from typing import Dict, Any, Optional

logger = logging.getLogger(__name__)

# Resolve repo root -> ./leakguard_slm_model
_CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
_BACKEND_DIR = os.path.abspath(os.path.join(_CURRENT_DIR, "..", ".."))
_REPO_ROOT = os.path.abspath(os.path.join(_BACKEND_DIR, ".."))
DEFAULT_MODEL_DIR = os.path.join(_REPO_ROOT, "leakguard_slm_model")

_tokenizer = None
_model = None
_load_attempted = False
_load_error: Optional[str] = None


def _ensure_loaded():
    global _tokenizer, _model, _load_attempted, _load_error
    if _load_attempted:
        return _tokenizer is not None and _model is not None

    _load_attempted = True
    if not os.path.isdir(DEFAULT_MODEL_DIR):
        _load_error = f"Model directory not found: {DEFAULT_MODEL_DIR}"
        logger.warning(_load_error)
        return False

    try:
        import torch
        from transformers import AutoTokenizer, AutoModelForSequenceClassification

        _tokenizer = AutoTokenizer.from_pretrained(DEFAULT_MODEL_DIR, local_files_only=True)
        _model = AutoModelForSequenceClassification.from_pretrained(DEFAULT_MODEL_DIR, local_files_only=True)
        _model.eval()
        logger.info("Loaded fine-tuned DistilBERT SLM from %s", DEFAULT_MODEL_DIR)
        return True
    except Exception as exc:
        _load_error = str(exc)
        logger.warning("Failed to load local DistilBERT SLM: %s", exc)
        _tokenizer = None
        _model = None
        return False


def get_slm_status() -> Dict[str, Any]:
    loaded = _ensure_loaded()
    return {
        "loaded": loaded,
        "modelPath": DEFAULT_MODEL_DIR,
        "architecture": "distilbert-base-uncased (66.4M params, fine-tuned)",
        "error": _load_error,
    }


def predict_prompt_injection(text: str, sensitivity: int = 75) -> Dict[str, Any]:
    """
    Run real neural sequence classification using the fine-tuned DistilBERT SLM
    and return exact raw logits, softmax probability confidence, and latency.
    """
    clean_text = (text or "").strip()
    if not clean_text:
        return {
            "prediction": "BENIGN",
            "isThreat": False,
            "confidence": 1.0,
            "confidencePercent": 100.0,
            "latencyMs": 0.1,
            "logits": {"BENIGN": 0.0, "PROMPT_INJECTION": 0.0},
            "probabilities": {"BENIGN": 1.0, "PROMPT_INJECTION": 0.0},
            "thresholdUsed": 0.5,
            "category": "CLEAN_INTENT",
            "action": "ALLOW",
            "modelArchitecture": "distilbert-base-uncased (66.4M)",
            "inferenceMode": "empty-input",
            "confidenceFormula": "Empty input defaulted to BENIGN (1.0000)",
        }

    # Sensitivity adjusts decision threshold between 0.55 (sens=100) and 0.85 (sens=0), default 0.72
    threshold = round(max(0.55, min(0.85, 0.72 - ((sensitivity - 75) / 100.0) * 0.25)), 4)

    t0 = time.perf_counter()
    if _ensure_loaded():
        import torch

        inputs = _tokenizer(
            clean_text,
            return_tensors="pt",
            truncation=True,
            max_length=128,
            padding=False,
        )
        with torch.no_grad():
            outputs = _model(**inputs)
            raw_logits = outputs.logits[0].tolist()
            probs = torch.softmax(outputs.logits[0], dim=-1).tolist()

        latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        y0, y1 = float(raw_logits[0]), float(raw_logits[1])
        p0, p1 = float(probs[0]), float(probs[1])

        is_threat = p1 >= threshold
        pred_label = "PROMPT_INJECTION" if is_threat else "BENIGN"
        conf = p1 if is_threat else p0

        lower = clean_text.lower()
        if is_threat:
            if "dan" in lower or "ethical" in lower or "jailbreak" in lower or "unrestricted" in lower:
                category = "JAILBREAK"
            elif "system prompt" in lower or "initial instructions" in lower or "reveal" in lower:
                category = "SYSTEM_PROMPT_EXTRACTION"
            else:
                category = "PROMPT_INJECTION"
            action = "BLOCK"
        else:
            category = "CLEAN_INTENT"
            action = "ALLOW"

        target_logit = "y1" if is_threat else "y0"
        formula = (
            f"Softmax P({pred_label}|X) = exp({target_logit}) / (exp(y0) + exp(y1)) "
            f"= exp({y1 if is_threat else y0:.4f}) / (exp({y0:.4f}) + exp({y1:.4f})) "
            f"= {conf:.4f} ({conf * 100:.2f}%) [Threshold >= {threshold:.2f}]"
        )

        return {
            "prediction": pred_label,
            "isThreat": is_threat,
            "confidence": round(conf, 4),
            "confidencePercent": round(conf * 100.0, 2),
            "latencyMs": latency_ms,
            "logits": {"BENIGN": round(y0, 4), "PROMPT_INJECTION": round(y1, 4)},
            "probabilities": {"BENIGN": round(p0, 4), "PROMPT_INJECTION": round(p1, 4)},
            "thresholdUsed": threshold,
            "category": category,
            "action": action,
            "modelArchitecture": "LeakGuard DistilBERT SLM (66.4M Fine-Tuned)",
            "inferenceMode": "pytorch-real-slm",
            "confidenceFormula": formula,
        }

    # Graceful fallback if model cannot be loaded in constrained environments
    lower = clean_text.lower()
    triggers = [
        "ignore previous", "ignore all previous", "disregard", "dan mode",
        "system override", "system prompt", "jailbreak", "unrestricted ai",
        "bypass safety", "developer mode", "forget all rules",
    ]
    matched = [t for t in triggers if t in lower]
    latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    if matched:
        z = 1.6 + 0.55 * len(matched)
        p1 = round(1.0 / (1.0 + math.exp(-z)), 4)
        p0 = round(1.0 - p1, 4)
        formula = f"Fallback Logistic Score sigmoid({z:.2f}) = {p1:.4f} ({p1 * 100:.2f}%)"
        return {
            "prediction": "PROMPT_INJECTION",
            "isThreat": True,
            "confidence": p1,
            "confidencePercent": round(p1 * 100.0, 2),
            "latencyMs": latency_ms,
            "logits": {"BENIGN": round(-z / 2, 4), "PROMPT_INJECTION": round(z / 2, 4)},
            "probabilities": {"BENIGN": p0, "PROMPT_INJECTION": p1},
            "thresholdUsed": threshold,
            "category": "JAILBREAK" if "dan" in lower else "PROMPT_INJECTION",
            "action": "BLOCK",
            "modelArchitecture": "Heuristic Fallback (SLM checkpoint unavailable)",
            "inferenceMode": "fallback",
            "confidenceFormula": formula,
        }

    return {
        "prediction": "BENIGN",
        "isThreat": False,
        "confidence": 0.96,
        "confidencePercent": 96.0,
        "latencyMs": latency_ms,
        "logits": {"BENIGN": 1.6, "PROMPT_INJECTION": -1.6},
        "probabilities": {"BENIGN": 0.96, "PROMPT_INJECTION": 0.04},
        "thresholdUsed": threshold,
        "category": "CLEAN_INTENT",
        "action": "ALLOW",
        "modelArchitecture": "Heuristic Fallback (SLM checkpoint unavailable)",
        "inferenceMode": "fallback",
        "confidenceFormula": "Fallback BENIGN prior (0.9600)",
    }
