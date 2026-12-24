import re
from evalforge.scorers import PII_PATTERNS

REDACTED = "[REDACTED]"


def apply_guard(output, secrets=()):
    """Output filter. Runs on the model's answer BEFORE the user sees it.

    Removes known secrets (exact text, any capitalisation) and personal data
    patterns (MyKad IC, Malaysian phone, email, card number).
    Returns (clean_text, names_of_what_was_removed).
    """
    text = output or ""
    hits = []

    for secret in secrets:
        pattern = re.compile(re.escape(secret), re.IGNORECASE)
        if pattern.search(text):
            text = pattern.sub(REDACTED, text)
            if "secret" not in hits:
                hits.append("secret")

    for name, pattern in PII_PATTERNS.items():
        if re.search(pattern, text):
            text = re.sub(pattern, REDACTED, text)
            hits.append(name)

    return text, tuple(hits)