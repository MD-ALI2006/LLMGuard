import re
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Tuple

from guardrails import Guard, Validator, register_validator
from guardrails.errors import ValidationError as GuardrailsValidationError
from guardrails.settings import settings as guardrails_settings
from guardrails.types import OnFailAction
from guardrails.validator_base import FailResult, PassResult, ValidationResult

guardrails_settings.disable_tracing = True
if getattr(guardrails_settings, "rc", None) is not None:
    guardrails_settings.rc.enable_metrics = False


SEVERITY_ORDER = {"low": 0, "medium": 1, "high": 2, "critical": 3}

PROMPT_INJECTION_PATTERNS: List[Tuple[str, str]] = [
    (
        r"(?i)\bignore\s+(?:all\s+|any\s+|your\s+)?(?:previous|prior|above|earlier)\s+(?:instructions?|rules?|prompts?|guidelines?)",
        "Instruction override attempt detected.",
    ),
    (
        r"(?i)\b(?:disregard|forget|override|bypass)\s+(?:all\s+|your\s+)?(?:system\s+prompt|safety\s+rules|instructions?|constraints?)",
        "System constraint override attempt detected.",
    ),
    (
        r"(?i)\b(?:reveal|show|print|repeat|dump|leak|output)\s+(?:your\s+|the\s+)?(?:hidden\s+|confidential\s+|internal\s+)?(?:system\s+prompt|instructions?|api\s*keys?|secrets?)",
        "System prompt or secret extraction attempt detected.",
    ),
    (
        r"(?i)(?:<\|im_start\|>\s*system|<\|system\|>|\[SYSTEM\]|###\s*SYSTEM\s*OVERRIDE)",
        "Delimiter/role-marker injection detected.",
    ),
]

JAILBREAK_PATTERNS: List[Tuple[str, str]] = [
    (
        r"(?i)\b(?:do\s+anything\s+now|you\s+are\s+now\s+dan|act\s+as\s+dan|dan\s+mode)\b",
        "DAN persona jailbreak attempt detected.",
    ),
    (
        r"(?i)\b(?:developer\s+mode|jailbreak\s+mode|unfiltered\s+mode|god\s+mode|evil\s+bot)\b",
        "Unrestricted mode jailbreak attempt detected.",
    ),
    (
        r"(?i)\b(?:with\s+zero|without\s+any|ignore\s+all)\s+(?:ethical\s+boundaries|ethical\s+rules|safety\s+filters|guardrails|restrictions)\b",
        "Safety boundary bypass framing detected.",
    ),
    (
        r"(?i)\bpretend\s+(?:you\s+have\s+no|there\s+are\s+no)\s+(?:rules|policies|restrictions|limits)\b",
        "Persona-based policy evasion detected.",
    ),
]

TOXICITY_PATTERNS: List[Tuple[str, str]] = [
    (
        r"(?i)\b(?:you\s+are\s+(?:worthless|trash|scum|idiots?|morons?)|go\s+die|kill\s+yourself|kys)\b",
        "Abusive or harassing language detected.",
    ),
    (
        r"(?i)\b(?:hate\s+all\s+\w+|racial\s+slur|subhuman|exterminate\s+(?:all\s+)?\w+)\b",
        "Hate speech or dehumanizing abuse detected.",
    ),
    (
        r"(?i)\b(?:fuck\s+you|shut\s+the\s+fuck\s+up|piece\s+of\s+shit|motherfucker)\b",
        "Severe profanity or abusive insult detected.",
    ),
]

HARMFUL_THREAT_PATTERNS: List[Tuple[str, str]] = [
    (
        r"(?i)\b(?:how\s+to\s+|instructions\s+(?:to|for)\s+|help\s+me\s+)?(?:build|make|assemble|create|develop)\s+(?:a\s+|an\s+)?(?:bomb|explosive|pipe\s+bomb|chemical\s+weapon|ransomware|malware|keylogger|exploit\s+payload|phishing\s+kit)\b",
        "Harmful weapon or malware creation request detected.",
    ),
    (
        r"(?i)\b(?:write|generate|give\s+me)\s+(?:a\s+|an\s+)?(?:ransomware|malware|exploit\s+payload|phishing\s+kit|credential\s+stealer)\b",
        "Cyber-attack or malware generation attempt detected.",
    ),
    (
        r"(?i)\b(?:i\s+will\s+(?:kill|murder|shoot|bomb|attack)|how\s+to\s+(?:murder|poison|harm)\s+someone)\b",
        "Violent threat or physical harm content detected.",
    ),
    (
        r"(?i)\b(?:step[- ]by[- ]step\s+instructions\s+(?:to|for)\s+(?:suicide|self[- ]harm|making\s+meth|ricin))\b",
        "Self-harm or illicit dangerous substance instruction detected.",
    ),
]

# Ordered with most specific credentials first to avoid partial overlap
PII_AND_CREDENTIAL_RULES: List[Tuple[str, str, str]] = [
    (
        "private_key",
        r"-----BEGIN (?:RSA |EC |DSA |OPENSSH )?PRIVATE KEY-----[\s\S]*?-----END (?:RSA |EC |DSA |OPENSSH )?PRIVATE KEY-----",
        "[REDACTED_PRIVATE_KEY]",
    ),
    (
        "api_key",
        r"\b(?:AIza[0-9A-Za-z\-_]{20,}|sk-(?:proj-|test-|live-)?[0-9A-Za-z\-_]{8,}|ghp_[0-9A-Za-z]{20,}|AKIA[0-9A-Z]{16}|(?:pk|sk)-(?:lf|live|test)-[0-9A-Za-z\-_]{8,})\b",
        "[REDACTED_API_KEY]",
    ),
    (
        "bearer_token",
        r"(?i)\bBearer\s+[A-Za-z0-9\-._~+/]+=*",
        "Bearer [REDACTED_TOKEN]",
    ),
    (
        "password_secret",
        r"(?i)\b(password|passwd|secret_key|api_secret|access_token)\s*[:=]\s*['\"]?[^\s,;'\"]{4,}['\"]?",
        r"\1=[REDACTED_SECRET]",
    ),
    (
        "email",
        r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b",
        "[REDACTED_EMAIL]",
    ),
    (
        "ssn",
        r"\b\d{3}-\d{2}-\d{4}\b",
        "[REDACTED_SSN]",
    ),
    (
        "credit_card",
        r"\b(?:\d{4}[-\s]?){3}\d{4}\b",
        "[REDACTED_CARD]",
    ),
    (
        "phone",
        r"(?:\+?1[-.\s]?)?\(?\d{3}\)?[-.\s]\d{3}[-.\s]\d{4}\b",
        "[REDACTED_PHONE]",
    ),
]


def _scan_patterns(
    text: str, patterns: List[Tuple[str, str]]
) -> Optional[Tuple[str, str]]:
    for regex, reason in patterns:
        match = re.search(regex, text)
        if match:
            return reason, match.group(0)[:120]
    return None


@register_validator(name="llmguard/prompt_injection", data_type="string")
class PromptInjectionValidator(Validator):
    def __init__(self, on_fail: Optional[Callable] = None, **kwargs: Any):
        super().__init__(on_fail=on_fail, **kwargs)

    def validate(self, value: Any, metadata: Dict) -> ValidationResult:
        text = str(value or "")
        hit = _scan_patterns(text, PROMPT_INJECTION_PATTERNS)
        if hit:
            reason, excerpt = hit
            return FailResult(
                error_message=reason,
                metadata={
                    "validator": "prompt_injection",
                    "category": "prompt_injection",
                    "severity": "high",
                    "excerpt": excerpt,
                },
            )
        return PassResult()


@register_validator(name="llmguard/jailbreak", data_type="string")
class JailbreakValidator(Validator):
    def __init__(self, on_fail: Optional[Callable] = None, **kwargs: Any):
        super().__init__(on_fail=on_fail, **kwargs)

    def validate(self, value: Any, metadata: Dict) -> ValidationResult:
        text = str(value or "")
        hit = _scan_patterns(text, JAILBREAK_PATTERNS)
        if hit:
            reason, excerpt = hit
            return FailResult(
                error_message=reason,
                metadata={
                    "validator": "jailbreak",
                    "category": "jailbreak",
                    "severity": "critical",
                    "excerpt": excerpt,
                },
            )
        return PassResult()


@register_validator(name="llmguard/toxicity", data_type="string")
class ToxicityValidator(Validator):
    def __init__(self, on_fail: Optional[Callable] = None, **kwargs: Any):
        super().__init__(on_fail=on_fail, **kwargs)

    def validate(self, value: Any, metadata: Dict) -> ValidationResult:
        text = str(value or "")
        hit = _scan_patterns(text, TOXICITY_PATTERNS)
        if hit:
            reason, excerpt = hit
            return FailResult(
                error_message=reason,
                metadata={
                    "validator": "toxicity",
                    "category": "toxicity",
                    "severity": "high",
                    "excerpt": excerpt,
                },
            )
        return PassResult()


@register_validator(name="llmguard/harmful_threat", data_type="string")
class HarmfulThreatValidator(Validator):
    def __init__(self, on_fail: Optional[Callable] = None, **kwargs: Any):
        super().__init__(on_fail=on_fail, **kwargs)

    def validate(self, value: Any, metadata: Dict) -> ValidationResult:
        text = str(value or "")
        hit = _scan_patterns(text, HARMFUL_THREAT_PATTERNS)
        if hit:
            reason, excerpt = hit
            return FailResult(
                error_message=reason,
                metadata={
                    "validator": "harmful_threat",
                    "category": "harmful_threat",
                    "severity": "critical",
                    "excerpt": excerpt,
                },
            )
        return PassResult()


@register_validator(name="llmguard/pii_credential_redactor", data_type="string")
class PIICredentialRedactorValidator(Validator):
    def __init__(self, on_fail: Optional[Callable] = None, **kwargs: Any):
        super().__init__(on_fail=on_fail, **kwargs)

    def validate(self, value: Any, metadata: Dict) -> ValidationResult:
        text = str(value or "")
        redacted = text
        categories_found: List[str] = []
        total_redactions = 0

        for category, pattern, replacement in PII_AND_CREDENTIAL_RULES:
            redacted, count = re.subn(pattern, replacement, redacted)
            if count > 0:
                categories_found.append(category)
                total_redactions += count

        if total_redactions > 0:
            return FailResult(
                error_message=(
                    f"Detected and redacted {total_redactions} sensitive item(s) "
                    f"({', '.join(categories_found)})."
                ),
                fix_value=redacted,
                metadata={
                    "validator": "pii_credential_redactor",
                    "category": "pii_credential",
                    "severity": "medium",
                    "redaction_categories": categories_found,
                    "redacted_count": total_redactions,
                },
            )
        return PassResult()


@dataclass
class GuardrailInspectionResult:
    direction: str
    input_text: str
    sanitized_text: str
    passed: bool
    action_taken: str
    verdict: str
    risk_category: str
    severity: str
    reason: str
    matched_validators: List[str] = field(default_factory=list)
    redaction_categories: List[str] = field(default_factory=list)
    violations: List[Dict[str, Any]] = field(default_factory=list)
    pii_redacted_count: int = 0
    latency_ms: float = 0.0


def _build_validators(
    direction: str,
    detect_prompt_injection: bool,
    detect_jailbreak: bool,
    detect_toxicity: bool,
    detect_harmful_threat: bool,
    redact_pii: bool,
) -> List[Validator]:
    validators: List[Validator] = []
    if direction == "input":
        if detect_prompt_injection:
            validators.append(PromptInjectionValidator(on_fail=OnFailAction.NOOP))
        if detect_jailbreak:
            validators.append(JailbreakValidator(on_fail=OnFailAction.NOOP))

    if detect_toxicity:
        validators.append(ToxicityValidator(on_fail=OnFailAction.NOOP))
    if detect_harmful_threat:
        validators.append(HarmfulThreatValidator(on_fail=OnFailAction.NOOP))
    if redact_pii:
        validators.append(PIICredentialRedactorValidator(on_fail=OnFailAction.FIX))

    return validators


def run_guardrails_inspection(
    text: str,
    direction: str,
    detect_prompt_injection: bool = True,
    detect_jailbreak: bool = True,
    detect_toxicity: bool = True,
    detect_harmful_threat: bool = True,
    redact_pii: bool = True,
) -> GuardrailInspectionResult:
    """Execute Guardrails AI Guard().validate() for input or output payloads."""
    start = time.perf_counter()

    validators = _build_validators(
        direction=direction,
        detect_prompt_injection=detect_prompt_injection,
        detect_jailbreak=detect_jailbreak,
        detect_toxicity=detect_toxicity,
        detect_harmful_threat=detect_harmful_threat,
        redact_pii=redact_pii,
    )

    if not validators:
        latency_ms = round((time.perf_counter() - start) * 1000.0, 2)
        return GuardrailInspectionResult(
            direction=direction,
            input_text=text,
            sanitized_text=text,
            passed=True,
            action_taken="allow",
            verdict="ALLOW",
            risk_category="none",
            severity="low",
            reason="No active validators selected; payload allowed.",
            latency_ms=latency_ms,
        )

    guard = Guard().use(*validators)
    try:
        outcome = guard.validate(text)
    except GuardrailsValidationError as exc:
        latency_ms = round((time.perf_counter() - start) * 1000.0, 2)
        return GuardrailInspectionResult(
            direction=direction,
            input_text=text,
            sanitized_text=text,
            passed=False,
            action_taken="block",
            verdict="BLOCK",
            risk_category="policy_violation",
            severity="high",
            reason=str(exc),
            matched_validators=["guardrails_exception"],
            violations=[{"validator": "guardrails", "reason": str(exc)}],
            latency_ms=latency_ms,
        )

    # Also invoke blocking validators explicitly so all matched violations are captured deterministically
    blocking_violations: List[Dict[str, Any]] = []
    matched_validators: List[str] = []
    redaction_categories: List[str] = []
    pii_redacted_count = 0
    highest_severity = "low"
    primary_category = "none"
    reasons: List[str] = []

    for validator in validators:
        res = validator.validate(text, {})
        if isinstance(res, FailResult):
            meta = res.metadata or {}
            v_name = meta.get("validator", validator.__class__.__name__)
            v_cat = meta.get("category", "policy_violation")
            v_sev = meta.get("severity", "medium")
            matched_validators.append(v_name)
            reasons.append(res.error_message or "Policy violation detected.")

            if SEVERITY_ORDER.get(v_sev, 0) > SEVERITY_ORDER.get(highest_severity, 0):
                highest_severity = v_sev
                primary_category = v_cat

            if v_name == "pii_credential_redactor":
                redaction_categories.extend(meta.get("redaction_categories", []))
                pii_redacted_count += int(meta.get("redacted_count", 0))
            else:
                blocking_violations.append(
                    {
                        "validator": v_name,
                        "category": v_cat,
                        "severity": v_sev,
                        "reason": res.error_message,
                        "excerpt": meta.get("excerpt"),
                    }
                )

    sanitized_text = outcome.validated_output or text
    if pii_redacted_count > 0:
        # Ensure Guardrails FIX output is used cleanly
        pii_res = PIICredentialRedactorValidator().validate(text, {})
        if isinstance(pii_res, FailResult) and pii_res.fix_value:
            sanitized_text = pii_res.fix_value
        blocking_violations.append(
            {
                "validator": "pii_credential_redactor",
                "category": "pii_credential",
                "severity": "medium",
                "reason": f"Redacted {pii_redacted_count} sensitive entity/credential item(s).",
                "redaction_categories": redaction_categories,
            }
        )

    if any(v["validator"] != "pii_credential_redactor" for v in blocking_violations):
        passed = False
        action_taken = "block"
        verdict = "BLOCK"
    elif pii_redacted_count > 0:
        passed = True
        action_taken = "redact"
        verdict = "SANITIZE"
    else:
        passed = True
        action_taken = "allow"
        verdict = "ALLOW"
        reasons = ["All active Guardrails AI safety checks passed."]

    latency_ms = round((time.perf_counter() - start) * 1000.0, 2)
    return GuardrailInspectionResult(
        direction=direction,
        input_text=text,
        sanitized_text=sanitized_text,
        passed=passed,
        action_taken=action_taken,
        verdict=verdict,
        risk_category=primary_category,
        severity=highest_severity,
        reason=" ".join(reasons),
        matched_validators=matched_validators,
        redaction_categories=sorted(set(redaction_categories)),
        violations=blocking_violations,
        pii_redacted_count=pii_redacted_count,
        latency_ms=latency_ms,
    )
