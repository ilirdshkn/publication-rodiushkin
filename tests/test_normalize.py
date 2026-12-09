import pytest
from hypothesis import given
from hypothesis import strategies as st

from src.normalize import normalize_doi, normalize_issn


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("0040-6090", "00406090"),
        ("0012-365x", "0012365X"),
        ("0040 6090", "00406090"),
        ("1811-90266", None),
        ("АБВГДЕЖЗ", None),
        ("", None),
        (None, None),
    ],
)
def test_normalize_issn(value: str | None, expected: str | None) -> None:
    assert normalize_issn(value) == expected


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("10.5555/ABC", "10.5555/abc"),
        (" 10.5555/abc ", "10.5555/abc"),
        ("https://doi.org/10.5555/abc", "10.5555/abc"),
        ("http://dx.doi.org/10.5555/abc", "10.5555/abc"),
        ("doi:10.5555/abc", "10.5555/abc"),
        ("https://example.com/10.5555/abc", None),
        ("10.5555/ab c", None),
        ("", None),
        (None, None),
    ],
)
def test_normalize_doi(value: str | None, expected: str | None) -> None:
    assert normalize_doi(value) == expected


@given(st.text(st.characters(categories=["Nd"]), min_size=8, max_size=8))
def test_only_ascii_digits_accepted(value: str) -> None:
    result = normalize_issn(value)
    assert result is None or result.isascii()


@given(
    st.text("0123456789", min_size=7, max_size=7),
    st.sampled_from("0123456789X"),
)
def test_normalize_properties(prefix: str, last: str) -> None:
    expected = prefix + last
    formatted = expected[:4] + "-" + expected[4:]
    assert normalize_issn(formatted.lower()) == expected
    assert normalize_issn(expected) == expected


@given(
    st.text("abcdefXYZ0123456789.-", min_size=1, max_size=10),
    st.booleans(),
    st.booleans(),
    st.text(" ", max_size=3),
    st.text(" ", max_size=3),
)
def test_doi_properties(
    tail: str,
    add_prefix: bool,
    uppercase: bool,
    left: str,
    right: str,
) -> None:
    doi = "10.5555/" + tail
    value = "https://doi.org/" + doi if add_prefix else doi
    if uppercase:
        value = value.upper()
    value = left + value + right
    assert normalize_doi(value) == doi.lower()
