"""Тесты обработки табличных данных."""

import pandas as pd
import pytest
from pandera.errors import SchemaErrors

from src.tables import (
    MatchedPublications,
    check_share,
    issn_keys,
    merge_registry,
    normalize_issn_column,
)


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("0040-6090", "00406090"),
        ("0012-365x", "0012365X"),
        ("0040 6090", "00406090"),
        ("0040\u20116090", "00406090"),
        (" 0040-6090 ", "00406090"),
        ("1811-90266", None),
        ("АБВГДЕЖЗ", None),
        ("", None),
        (None, None),
    ],
)
def test_normalize_issn(value: str | None, expected: str | None) -> None:
    result = normalize_issn_column(pd.Series([value], dtype="str")).iloc[0]

    if expected is None:
        assert pd.isna(result)
    else:
        assert result == expected


def sample_registry() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "journal_id": ["J1", "J1", "J1"],
            "issn_print": ["00406090"] * 3,
            "issn_online": ["0012365X"] * 3,
            "level": [1, 1, 1],
        }
    )


def test_issn_keys() -> None:
    keys = issn_keys(sample_registry())

    assert len(keys) == 2
    assert set(keys["issn"]) == {"00406090", "0012365X"}
    assert set(keys["journal_id"]) == {"J1"}


def test_duplicate_issn() -> None:
    registry = pd.DataFrame(
        {
            "journal_id": ["J1", "J2"],
            "issn_print": ["00406090", "00406090"],
            "issn_online": [None, None],
            "level": [1, 2],
        }
    )

    with pytest.raises(ValueError):
        issn_keys(registry)


def test_merge_registry() -> None:
    publications = pd.DataFrame(
        {
            "doi": ["10.1000/a", "10.1000/b"],
            "year": [2025, 2025],
            "issn": ["0012365X", None],
        }
    )

    matched, unmatched = merge_registry(publications, sample_registry())

    assert len(matched) == 1
    assert len(unmatched) == 1
    assert matched.iloc[0]["journal_id"] == "J1"
    assert matched.iloc[0]["level"] == 1
    assert unmatched.iloc[0]["doi"] == "10.1000/b"
    assert len(matched) + len(unmatched) == len(publications)


def test_check_share_pass() -> None:
    assert check_share(95, 100, 0.9) == pytest.approx(0.95)


def test_check_share_boundary() -> None:
    assert check_share(90, 100, 0.9) == pytest.approx(0.9)


def test_check_share_fail() -> None:
    with pytest.raises(ValueError):
        check_share(85, 100, 0.9)


def sample_matched() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "doi": ["10.1000/a", "10.1000/b"],
            "year": [2025, 2025],
            "issn": ["00406090", "0012365X"],
            "journal_id": ["J1", "J1"],
            "level": [1, 2],
        }
    )


def test_matched_schema_valid() -> None:
    frame = sample_matched()
    result = MatchedPublications.validate(frame, lazy=True)
    assert len(result) == 2


def test_matched_schema_invalid() -> None:
    frame = sample_matched()
    frame["doi"] = ["10.1000/a", "10.1000/a"]
    frame["level"] = [1, 5]

    with pytest.raises(SchemaErrors) as error:
        MatchedPublications.validate(frame, lazy=True)

    columns = set(error.value.failure_cases["column"])
    assert {"doi", "level"} <= columns
