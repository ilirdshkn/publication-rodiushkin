"""Сведение выгрузки публикаций со справочником изданий."""

import logging
from pathlib import Path

import pandas as pd
import pandera.pandas as pa
from pandera.typing import Series

logger = logging.getLogger("publications")

ISSN = r"[0-9]{7}[0-9X]"


def normalize_issn_column(issn: pd.Series) -> pd.Series:
    """Нормализует столбец ISSN."""
    chars = issn.str.upper().str.replace(r"[^0-9A-Z]", "", regex=True)
    valid = chars.str.fullmatch(ISSN)
    return chars.where(valid)


def read_registry(path: Path) -> pd.DataFrame:
    """Читает справочник изданий; ISSN читаются как строки."""
    registry = pd.read_csv(path, dtype={"issn_print": str, "issn_online": str})
    for column in ("issn_print", "issn_online"):
        registry[column] = normalize_issn_column(registry[column])
    logger.info("строк справочника: %d", len(registry))
    return registry


def journal_levels(registry: pd.DataFrame) -> pd.DataFrame:
    """Таблица уровней: по одной строке на издание."""
    return registry.drop_duplicates("journal_id")[["journal_id", "level"]]


def issn_keys(registry: pd.DataFrame) -> pd.DataFrame:
    """Таблица «ISSN → издание»: по строке на каждый ISSN издания."""
    unique = registry.drop_duplicates("journal_id")

    keys = unique.melt(
        id_vars=["journal_id"],
        value_vars=["issn_print", "issn_online"],
        value_name="issn",
    )

    keys = (
        keys[["issn", "journal_id"]].dropna(subset=["issn"]).drop_duplicates()
    )

    if keys["issn"].duplicated().any():
        raise ValueError("один ISSN относится к разным изданиям")

    return keys


def merge_registry(
    publications: pd.DataFrame, registry: pd.DataFrame
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Сводит публикации со справочником: сопоставленные и без пары."""
    merged = publications.merge(
        issn_keys(registry),
        on="issn",
        how="left",
        validate="many_to_one",
        indicator=True,
    )

    found = merged["_merge"] == "both"
    matched = merged[found].drop(columns="_merge")
    unmatched = merged[~found].drop(columns=["_merge", "journal_id"])

    matched = matched.merge(
        journal_levels(registry),
        on="journal_id",
        how="left",
        validate="many_to_one",
    )

    return matched, unmatched.reset_index(drop=True)


def check_share(n_matched: int, total: int, limit: float) -> float:
    """Доля сопоставленных публикаций с проверкой порога."""
    share = n_matched / total

    if share < limit:
        raise ValueError(f"сопоставлено {share:.1%}, порог {limit:.0%}")

    return share


class MatchedPublications(pa.DataFrameModel):
    """Требования к сведённой таблице публикаций."""

    doi: Series[str] = pa.Field(unique=True)
    year: Series[int] = pa.Field(ge=2021, le=2026)
    issn: Series[str] = pa.Field(str_matches=rf"^{ISSN}$")
    journal_id: Series[str]
    level: Series[int] = pa.Field(isin=[1, 2, 3, 4])
