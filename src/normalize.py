"""Нормализация идентификаторов публикаций."""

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
    """Удаляет разделители, приводит ISSN к верхнему регистру."""
    if not value:
        return None
    chars = "".join(char for char in value.upper() if char.isalnum())
    return chars if ISSN_PATTERN.fullmatch(chars) else None


def normalize_doi(value: str | None) -> str | None:
    """Нормализует DOI по правилам практической работы № 2."""
    if value is None:
        return None
    result = value.strip().lower()
    if not result:
        return None
    for prefix in DOI_PREFIXES:
        if result.startswith(prefix):
            result = result[len(prefix) :]
            break
    return result if DOI_PATTERN.fullmatch(result) else None
