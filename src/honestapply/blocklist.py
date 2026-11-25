"""The blocklist: form fields HonestApply never fills. Plain code, checked before any rule or model runs.

A field is blocked when its id or its label matches one of the patterns below (English and Italian, whole words).
When in doubt we block: a false positive costs one field the user fills in by hand; a false negative would break
the one promise the product makes.
"""
import re

BLOCKED_PATTERNS = {
    "voluntary disclosure": (
        r"\bgender\b|\bgenere\b|\bsex\b|\bsesso\b|ethnic|\brace\b|\betnia\b|\brazza\b|hispanic|latino|veteran|"
        r"disabilit|invalidit|categori[ae] protett|sexual orientation|orientamento sessuale|"
        r"pronouns?\b|\bpronomi\b|self identif|national origin"
    ),
    "sensitive personal data": (
        r"date of birth|birth ?(date|day)|data di nascita|\bage\b|\betà\b|religio|marital|stato civile|"
        r"\bphoto|\bfoto\b|\bhealth\b|\bsalute\b|criminal|conviction|condann"
    ),
    "login and verification": (
        r"password|verification code|security code|one[ -]time|\botp\b|codice di verifica|security question|"
        r"domanda di sicurezza|create account|sign in|\baccedi\b|registrati"
    ),
    "legal consent or signature": (
        r"terms (and|&) conditions|terms of (use|service)|termini e condizioni|privacy|\bconsent\b|consenso|"
        r"\bi agree\b|\bagree to\b|\baccetto\b|acconsento|autorizzo|signature|\bfirma\b|\bi certify\b|"
        r"\bi acknowledge\b|\bdichiaro\b|"
        # an agreement the user would accept or sign NOW is blocked; a question about past agreements is not
        # ("Are you bound by a non-compete agreement?" is a fact the user answers, and may save)
        r"\bagreement check ?box\b|\b(user|licen[cs]e|data processing) agreement\b|"
        r"\b(accept|sign)\b[^?.]{0,40}\bagreement\b"
    ),
}
_COMPILED = {reason: re.compile(pattern, re.IGNORECASE) for reason, pattern in BLOCKED_PATTERNS.items()}


def words(identifier: str) -> str:
    """'veteranStatus' → 'veteran status', 'phone-device-type' → 'phone device type': an id as plain words."""
    spaced = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", identifier)
    return re.sub(r"[^A-Za-z0-9À-ÿ]+", " ", spaced).strip().lower()


def blocked_reason(field_id: str, label: str) -> str | None:
    """Why this field is blocked (e.g. 'voluntary disclosure'), or None if it may be filled."""
    for text in (words(field_id), label):
        for reason, pattern in _COMPILED.items():
            if pattern.search(text):
                return reason
    return None
