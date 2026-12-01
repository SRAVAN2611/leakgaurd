import math
from typing import Dict, Any, Tuple


def shannon_entropy(s: str) -> float:
    """Compute Shannon information entropy H(S) in bits/char."""
    if not s:
        return 0.0
    length = len(s)
    prob = [float(s.count(c)) / length for c in set(s)]
    return -sum(p * math.log(p, 2) for p in prob)


def luhn_check(digits_str: str) -> bool:
    """Validate credit card numbers using the Luhn mod-10 checksum."""
    digits = [int(d) for d in digits_str if d.isdigit()]
    if len(digits) < 13:
        return False
    checksum = 0
    reverse_digits = digits[::-1]
    for idx, d in enumerate(reverse_digits):
        if idx % 2 == 1:
            d *= 2
            if d > 9:
                d -= 9
        checksum += d
    return checksum % 10 == 0


def compute_secret_confidence(
    token: str,
    base_score: float = 0.78,
    has_prefix: bool = True,
) -> Tuple[float, Dict[str, Any]]:
    """
    Compute dynamic secret confidence score combining rule specificity,
    Shannon entropy H(S), token length, and known vendor prefix validation.
    """
    entropy = round(shannon_entropy(token), 4)
    entropy_bonus = round(min(0.15, max(0.0, (entropy - 2.5) * 0.06)), 4)
    length_bonus = round(min(0.04, len(token) / 500.0), 4)
    prefix_bonus = 0.03 if has_prefix else 0.0
    raw = base_score + entropy_bonus + length_bonus + prefix_bonus
    final = min(0.99, round(raw, 4))

    formula = (
        f"min(0.99, {base_score:.2f} [base] + {entropy_bonus:.4f} [H(S)={entropy:.2f} bits/ch] "
        f"+ {length_bonus:.4f} [len={len(token)}] + {prefix_bonus:.2f} [prefix]) = {final:.4f}"
    )
    return final, {
        "method": "Pattern + Shannon Entropy",
        "formula": formula,
        "entropyBitsPerChar": entropy,
        "components": {
            "baseRuleWeight": base_score,
            "entropyBonus": entropy_bonus,
            "lengthBonus": length_bonus,
            "prefixBonus": prefix_bonus,
        },
        "finalConfidence": final,
    }


def compute_pii_confidence(
    pii_type: str,
    value: str,
    base_score: float = 0.80,
) -> Tuple[float, Dict[str, Any]]:
    """
    Compute dynamic PII confidence using format validation and structural bonuses.
    """
    format_bonus = 0.0
    validator_note = "regex match"

    if "Credit Card" in pii_type:
        if luhn_check(value):
            format_bonus = 0.16
            validator_note = "Luhn mod-10 valid (+0.16)"
        else:
            format_bonus = 0.04
            validator_note = "16-digit card format (+0.04)"
    elif "SSN" in pii_type:
        if "-" in value:
            format_bonus = 0.15
            validator_note = "Canonical XXX-XX-XXXX delimiter (+0.15)"
        else:
            format_bonus = 0.08
            validator_note = "9-digit SSN pattern (+0.08)"
    elif "Email" in pii_type:
        domain = value.split("@")[-1] if "@" in value else ""
        if "." in domain and len(domain) >= 4:
            format_bonus = 0.16
            validator_note = "RFC local@domain.tld valid (+0.16)"
        else:
            format_bonus = 0.06
            validator_note = "Email syntax match (+0.06)"
    elif "Phone" in pii_type:
        if any(ch in value for ch in ["-", "(", ")"]):
            format_bonus = 0.10
            validator_note = "Delimited phone format (+0.10)"
        else:
            format_bonus = 0.05
            validator_note = "10-digit phone format (+0.05)"
    else:
        format_bonus = 0.05
        validator_note = "Standard structural validation (+0.05)"

    final = min(0.99, round(base_score + format_bonus, 4))
    formula = f"min(0.99, {base_score:.2f} [base] + {format_bonus:.2f} [{validator_note}]) = {final:.4f}"
    return final, {
        "method": "Deterministic PII Structural Validator",
        "formula": formula,
        "components": {
            "baseRuleWeight": base_score,
            "structuralBonus": format_bonus,
            "validatorNote": validator_note,
        },
        "finalConfidence": final,
    }


def compute_injection_regex_confidence(
    matched_text: str,
    full_line: str,
    base_score: float = 0.80,
) -> Tuple[float, Dict[str, Any]]:
    """Compute heuristic confidence for Tier 2 injection regex rules."""
    density = len(matched_text) / max(1, len(full_line.strip()))
    density_bonus = round(min(0.14, density * 0.25), 4)
    final = min(0.98, round(base_score + density_bonus, 4))
    formula = (
        f"min(0.98, {base_score:.2f} [rule] + {density_bonus:.4f} "
        f"[span_density={density:.2f}]) = {final:.4f}"
    )
    return final, {
        "method": "Signature + Span Density Heuristic",
        "formula": formula,
        "components": {
            "baseRuleWeight": base_score,
            "spanDensityBonus": density_bonus,
            "spanRatio": round(density, 4),
        },
        "finalConfidence": final,
    }
