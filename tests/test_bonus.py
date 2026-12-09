"""Тесты расчёта предварительного премирования."""

import pandas as pd
import pytest
from pandera.errors import SchemaErrors

from src.bonus import (
    BonusRows,
    accepted_publications,
    bonus_table,
    department_staff,
    normalize_orcid_column,
    summary_by_person,
)
from src.criteria import Bonus, Criteria


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("0000-0001-0472-7707", "0000000104727707"),
        ("https://orcid.org/0000-0002-1825-0097", "0000000218250097"),
        ("0000-0002-1694-233x", "000000021694233X"),
        ("0000-0001-0472-7708", None),
        ("12345", None),
        (None, None),
    ],
)
def test_normalize_orcid(value: str | None, expected: str | None) -> None:
    result = normalize_orcid_column(pd.Series([value], dtype="str")).iloc[0]

    if expected is None:
        assert pd.isna(result)
    else:
        assert result == expected


def sample_criteria() -> Criteria:
    return Criteria(
        basis="Учебное положение",
        year_from=2025,
        year_to=2025,
        max_level=2,
        registry_version="2026",
    )


def sample_bonus() -> Bonus:
    return Bonus(
        basis="Учебное положение",
        department="АСУБП",
        level_1=60000,
        level_2=30000,
        person_cap=100000,
        fund=600000,
    )


def sample_staff() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "staff_id": ["S001", "S002", "S003"],
            "full_name": ["Иванов Иван", "Петров Пётр", "Сидоров Сидор"],
            "orcid": [
                "0000-0001-0472-7707",
                "0000-0002-1694-233X",
                "0000-0002-1825-0097",
            ],
            "department": ["АСУБП", "АСУБП", "Другая кафедра"],
        }
    )


def test_department_staff() -> None:
    result = department_staff(sample_staff(), "АСУБП")

    assert len(result) == 2
    assert set(result["staff_id"]) == {"S001", "S002"}
    assert result["orcid"].str.len().eq(16).all()
    assert not result["orcid"].duplicated().any()


def test_department_staff_duplicate_orcid() -> None:
    staff = sample_staff()
    staff["orcid"] = [
        "0000-0001-0472-7707",
        "0000-0001-0472-7707",
        "0000-0002-1825-0097",
    ]

    with pytest.raises(ValueError, match="повтор ORCID"):
        department_staff(staff, "АСУБП")


def test_department_staff_ignores_invalid_orcid() -> None:
    staff = sample_staff()
    staff["orcid"] = [
        "0000-0001-0472-7708",
        "0000-0002-1694-233X",
        "0000-0002-1825-0097",
    ]

    result = department_staff(staff, "АСУБП")

    assert len(result) == 1
    assert result.iloc[0]["staff_id"] == "S002"


def test_accepted_publications() -> None:
    matched = pd.DataFrame(
        {
            "doi": ["a", "b", "c", "d"],
            "year": [2025, 2025, 2024, 2025],
            "level": [1, 2, 1, 3],
        }
    )

    result = accepted_publications(matched, sample_criteria(), sample_bonus())

    assert result["doi"].tolist() == ["a", "b"]
    assert result["pub_amount"].tolist() == [60000, 30000]


def sample_authorships() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "doi": ["a", "a", "a", "a", "b", "b"],
            "position": [1, 2, 3, 4, 1, 2],
            "author": [
                "Иванов",
                "Автор 2",
                "Автор 3",
                "Автор 4",
                "Петров",
                "Автор 5",
            ],
            "orcid": [
                "0000-0001-0472-7707",
                "0000-0002-1825-0097",
                None,
                "0000-0001-0472-7708",
                "0000-0002-1694-233X",
                "0000-0002-1825-0097",
            ],
        }
    )


def sample_matched() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "doi": ["a", "b", "c", "d"],
            "year": [2025, 2025, 2024, 2025],
            "level": [1, 2, 1, 3],
        }
    )


def test_bonus_table() -> None:
    result = bonus_table(
        sample_matched(),
        sample_authorships(),
        sample_staff(),
        sample_criteria(),
        sample_bonus(),
    )

    assert len(result) == 2
    assert result["doi"].tolist() == ["a", "b"]
    assert result["n_authors"].tolist() == [4, 2]
    assert result["amount"].tolist() == [15000, 15000]
    assert result["staff_id"].tolist() == ["S001", "S002"]


def test_bonus_table_does_not_count_external_authors_as_staff() -> None:
    result = bonus_table(
        sample_matched(),
        sample_authorships(),
        sample_staff(),
        sample_criteria(),
        sample_bonus(),
    )

    assert result["staff_id"].tolist() == ["S001", "S002"]
    assert result["amount"].sum() == 30000


def test_summary_by_person() -> None:
    rows = pd.DataFrame(
        {
            "doi": ["a", "b", "c"],
            "staff_id": ["S001", "S001", "S002"],
            "full_name": ["Иванов Иван", "Иванов Иван", "Петров Пётр"],
            "amount": [15000, 20000, 30000],
        }
    )

    result = summary_by_person(rows)

    ivanov = result[result["full_name"] == "Иванов Иван"].iloc[0]

    assert ivanov["publications"] == 2
    assert ivanov["amount"] == 35000


def test_bonus_rows_schema_valid() -> None:
    rows = bonus_table(
        sample_matched(),
        sample_authorships(),
        sample_staff(),
        sample_criteria(),
        sample_bonus(),
    )

    result = BonusRows.validate(rows, lazy=True)

    assert len(result) == 2


def test_bonus_rows_schema_invalid() -> None:
    rows = pd.DataFrame(
        {
            "doi": ["a", "a"],
            "year": [2025, 2025],
            "level": [1, 5],
            "n_authors": [2, 0],
            "staff_id": ["S001", "S001"],
            "full_name": ["Иванов Иван", "Иванов Иван"],
            "amount": [10000, 0],
        }
    )

    with pytest.raises(SchemaErrors):
        BonusRows.validate(rows, lazy=True)
