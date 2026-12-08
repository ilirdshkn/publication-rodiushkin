"""Нормализация идентификаторов DOI и ISSN."""

import re

ISSN_PATTERN = re.compile(r"[0-9]{7}[0-9X]")
DOI_PATTERN = re.compile(r"10\.[0-9]{4,9}/\S+")
DOI_PREFIXES = (
    "https://doi.org/",
    "http://doi.org/",
    "https://dx.doi.org/",
    "http://dx.doi.org/",
    "doi:",
)


def normalize_issn(value: str | None) -> str | None:
    """Приводит ISSN к восьми символам или возвращает None."""
    if not value:
        return None
    chars = "".join(c for c in value.upper() if c.isalnum())
    return chars if ISSN_PATTERN.fullmatch(chars) else None


def normalize_doi(value: str | None) -> str | None:
    """Приводит DOI к каноническому виду или возвращает None."""
    if value is None or value == "":
        return None
    text = value.strip().lower()
    for prefix in DOI_PREFIXES:
        if text.startswith(prefix):
            text = text[len(prefix) :]
            break
    return text if DOI_PATTERN.fullmatch(text) else None
