import re

import pytest
from hypothesis import given
from hypothesis import strategies as st

from src.normalize import normalize_doi, normalize_issn

ISSN_CASES = [
    ("0040-6090", "00406090"),
    ("0012-365x", "0012365X"),
    ("0040 6090", "00406090"),
    ("1811-90266", None),
    ("АБВГДЕЖЗ", None),
    ("", None),
    (None, None),
]


@pytest.mark.parametrize(("raw", "expected"), ISSN_CASES)
def test_normalize_issn(raw: str | None, expected: str | None) -> None:
    assert normalize_issn(raw) == expected


DOI_CASES = [
    ("10.5555/pw2.0001", "10.5555/pw2.0001"),
    ("10.5555/PW2.0002", "10.5555/pw2.0002"),
    ("https://doi.org/10.5555/pw2.0007", "10.5555/pw2.0007"),
    ("doi:10.5555/pw2.0020", "10.5555/pw2.0020"),
    (" 10.5555/pw2.0003 ", "10.5555/pw2.0003"),
    ("5555/pw2.0001", None),
    (None, None),
]


@pytest.mark.parametrize(("raw", "expected"), DOI_CASES)
def test_normalize_doi(raw: str | None, expected: str | None) -> None:
    assert normalize_doi(raw) == expected


@given(st.text())
def test_normalize_properties(value: str) -> None:
    result = normalize_issn(value)
    if result is not None:
        assert re.fullmatch(r"[0-9]{7}[0-9X]", result)
        assert normalize_issn(result) == result


digit = st.characters(categories=["Nd"])
digits = st.text(digit, min_size=8, max_size=8)


@given(digits)
def test_only_ascii_digits_accepted(value: str) -> None:
    result = normalize_issn(value)
    assert result is None or result.isascii()


suffix = st.text("abcdefXYZ0123456789.-", min_size=1, max_size=10)
spaces = st.text(" ", max_size=3)


@given(suffix, st.booleans(), st.booleans(), spaces, spaces)
def test_doi_properties(
    tail: str, upper: bool, prefix: bool, left: str, right: str
) -> None:
    doi = "10.5555/" + tail
    value = doi
    if prefix:
        value = "https://doi.org/" + value
    if upper:
        value = value.upper()
    value = left + value + right
    assert normalize_doi(value) == normalize_doi(doi.lower())
