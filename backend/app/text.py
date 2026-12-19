import re

# Input length caps (request bodies); over-limit -> 422 invalid_input.
MAX_EMAIL_LENGTH = 320
MAX_NAME_LENGTH = 200


def normalize_email(s: str) -> str:
    return s.strip().lower()


def name_key(s: str) -> str:
    """Turkish-aware case-insensitive key: I->ı, İ->i, lower, trim, collapse spaces."""
    s = s.replace("I", "ı").replace("İ", "i").lower()
    return re.sub(r"\s+", " ", s.strip())
