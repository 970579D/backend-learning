import re

EMAIL_PATTERN = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")


def normalize_email(raw: str) -> str | None:
    value: str = raw.strip().lower()
    if len(value) > 255 or not EMAIL_PATTERN.fullmatch(value):
        return None
    return value