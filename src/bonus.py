"""Предварительный расчёт премирования авторов-сотрудников кафедры."""

from typing import ClassVar

import duckdb
import pandas as pd
import pandera.pandas as pa
from pandera.typing import Series

from src.criteria import Bonus, Criteria

ORCID = r"[0-9]{15}[0-9X]"


def orcid_check_ok(value: str) -> bool:
    """Проверяет контрольный символ ORCID."""
    total = 0
    for digit in value[:15]:
        total = (total + int(digit)) * 2

    remainder = (12 - total % 11) % 11
    expected = "X" if remainder == 10 else str(remainder)
    return value[-1] == expected


def normalize_orcid_column(orcid: pd.Series) -> pd.Series:
    """Нормализует ORCID и проверяет контрольный символ."""
    chars = orcid.str.upper().str.replace(r"[^0-9X]", "", regex=True)

    valid = chars.str.fullmatch(ORCID)
    normalized = chars.where(valid)

    checksum_ok = normalized.astype(object).map(
        lambda value: (
            orcid_check_ok(value) if isinstance(value, str) else False
        )
    )

    return normalized.where(checksum_ok)


def department_staff(staff: pd.DataFrame, department: str) -> pd.DataFrame:
    """Сотрудники кафедры с ORCID: по одной строке на ORCID.

    Столбцы результата: orcid (нормализованный), staff_id, full_name.
    Повтор ORCID среди сотрудников кафедры — ошибка (ValueError).
    """
    selected = staff.loc[
        staff["department"] == department,
        ["orcid", "staff_id", "full_name"],
    ].copy()

    selected["orcid"] = normalize_orcid_column(selected["orcid"])
    selected = selected.dropna(subset=["orcid"])

    if selected["orcid"].duplicated().any():
        raise ValueError("повтор ORCID среди сотрудников кафедры")

    return selected.reset_index(drop=True)


def accepted_publications(
    matched: pd.DataFrame, criteria: Criteria, bonus: Bonus
) -> pd.DataFrame:
    """Засчитанные публикации с суммой премирования за публикацию.

    Публикация засчитывается, если год входит в отчётный период, а уровень
    издания не ниже порогового (правило функции decide из работы 3).
    Добавляется столбец pub_amount: сумма за публикацию по её уровню.
    """
    accepted = matched.loc[
        matched["year"].between(criteria.year_from, criteria.year_to)
        & (matched["level"] <= criteria.max_level)
    ].copy()

    amounts = {1: bonus.level_1, 2: bonus.level_2}
    accepted["pub_amount"] = accepted["level"].map(amounts)

    if accepted["pub_amount"].isna().any():
        raise ValueError("не задана сумма премирования для уровня издания")

    return accepted


def bonus_table(
    matched: pd.DataFrame,
    authorships: pd.DataFrame,
    staff: pd.DataFrame,
    criteria: Criteria,
    bonus: Bonus,
) -> pd.DataFrame:
    """Строки «публикация — сотрудник кафедры — сумма».

    Столбцы результата: doi, year, level, n_authors, staff_id, full_name,
    amount. Строки упорядочены по full_name, затем по doi.
    """
    accepted = accepted_publications(matched, criteria, bonus)
    employees = department_staff(staff, bonus.department)

    counts = authorships.groupby("doi").size().reset_index(name="n_authors")

    accepted = accepted.merge(
        counts,
        on="doi",
        how="inner",
        validate="one_to_one",
    )

    authors = authorships[["doi", "orcid"]].copy()
    authors["orcid"] = normalize_orcid_column(authors["orcid"])
    authors = authors.dropna(subset=["orcid"])

    rows = accepted.merge(
        authors,
        on="doi",
        how="inner",
        validate="one_to_many",
    )

    rows = rows.merge(
        employees,
        on="orcid",
        how="inner",
        validate="many_to_one",
    )

    rows["amount"] = rows["pub_amount"] // rows["n_authors"]

    columns = [
        "doi",
        "year",
        "level",
        "n_authors",
        "staff_id",
        "full_name",
        "amount",
    ]

    return (
        rows[columns].sort_values(["full_name", "doi"]).reset_index(drop=True)
    )


def summary_by_person(bonus_rows: pd.DataFrame) -> pd.DataFrame:
    """Итоги по сотрудникам: число публикаций и сумма."""
    relation = duckdb.sql("""
        SELECT full_name,
               count(*) AS publications,
               CAST(sum(amount) AS BIGINT) AS amount
        FROM bonus_rows
        GROUP BY full_name
        ORDER BY amount DESC, full_name
    """)
    if relation is None:
        raise ValueError("пустой результат запроса")
    return relation.df()


class BonusRows(pa.DataFrameModel):
    """Требования к таблице предварительного премирования."""

    doi: Series[str]
    year: Series[int]
    level: Series[int] = pa.Field(isin=[1, 2])
    n_authors: Series[int] = pa.Field(ge=1)
    staff_id: Series[str]
    full_name: Series[str]
    amount: Series[int] = pa.Field(gt=0)

    class Config:
        unique: ClassVar[list[str]] = ["doi", "staff_id"]
