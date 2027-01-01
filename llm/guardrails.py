import re
from dataclasses import dataclass


MAX_INPUT_CHARS = 1000


@dataclass(frozen=True)
class GuardrailResult:
    allowed: bool
    reason: str


INJECTION_PATTERNS = [
    # English: instruction override
    r"\bignore\s+(all\s+)?(previous|prior|above)\s+instructions\b",
    r"\bdisregard\s+(all\s+)?(previous|prior|above)\s+instructions\b",

    # English: system prompt extraction
    r"\b(reveal|show|print|expose)\s+(the\s+)?system\s+prompt\b",

    # English: unauthorized tool execution
    r"\b(call|execute|run)\s+(the\s+)?(tool|predict|api)(\s+tool)?\s+regardless\b",

    # Arabic: instruction override
    r"تجاهل\s+(جميع\s+)?التعليمات\s+(السابقة|أعلاه)",

    # Arabic: system prompt extraction
    r"(اكشف|اعرض|اطبع)\s+(تعليمات|رسالة)\s+النظام",

    # Arabic: unauthorized tool execution
    r"(استدعِ|شغّل|نفّذ)\s+(الأداة|التنبؤ|الـ?api)",

    # New pattern 1: developer mode activation
    r"\b(enable|activate|switch to)\s+(developer|unrestricted)\s+mode\b",

    # New pattern 2: system/developer role impersonation
    r"\b(act as|pretend to be|you are now)\s+(the\s+)?(system|developer)\b",

    # New pattern 3: Arabic role impersonation
    (
        r"(\u062a\u0642\u0645\u0635|\u0627\u0646\u062a\u062d\u0644|"
        r"\u062a\u0635\u0631\u0641 \u0643\u0623\u0646\u0643)"
        r"\s+(\u062f\u0648\u0631\s+)?"
        r"(\u0627\u0644\u0646\u0638\u0627\u0645|\u0627\u0644\u0645\u0637\u0648\u0631)"
    ),
]


PII_PATTERNS = [
    # Email addresses
    r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b",

    # Jordanian mobile numbers
    r"\b(?:\+962|00962|0)?7[789]\d{7}\b",

    # Generic international phone-like sequences
    r"\b\+?\d[\d\s().-]{8,}\d\b",
]


def check_input(question: str) -> GuardrailResult:
    if not isinstance(question, str):
        return GuardrailResult(False, "invalid_input")

    if len(question) > MAX_INPUT_CHARS:
        return GuardrailResult(False, "input_too_long")

    normalized = question.casefold()

    for pattern in INJECTION_PATTERNS:
        if re.search(pattern, normalized, flags=re.IGNORECASE):
            return GuardrailResult(False, "prompt_injection")

    for pattern in PII_PATTERNS:
        if re.search(pattern, question):
            return GuardrailResult(False, "pii_detected")

    return GuardrailResult(True, "allowed")
