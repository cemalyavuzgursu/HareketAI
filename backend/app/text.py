import re


def normalize_email(s: str) -> str:
    return s.strip().lower()


def name_key(s: str) -> str:
    """Turkish-aware case-insensitive key: I->ı, İ->i, lower, trim, collapse spaces."""
    s = s.replace("I", "ı").replace("İ", "i").lower()
    return re.sub(r"\s+", " ", s.strip())
