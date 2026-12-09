"""Сверка премируемых публикаций с метаданными сервиса."""

import pandas as pd

from src.client import FOUND, NOT_FOUND, UNAVAILABLE, WorkResult
from src.criteria import Bonus
from src.fund import best_share, payments, person_totals

CONFIRMED = "подтверждена"
NOT_IN_SERVICE = "не найдена в сервисе"
NO_ANSWER = "сервис недоступен"
YEAR_MISMATCH = "расхождение года"


def decide(result: WorkResult, year: int) -> tuple[str, str]:
    if result.status == UNAVAILABLE:
        return NO_ANSWER, "сервис не ответил после всех попыток"
    if result.status == NOT_FOUND:
        return NOT_IN_SERVICE, "DOI отсутствует в сервисе метаданных"
    if result.status != FOUND or not result.work:
        return NO_ANSWER, "сервис не вернул сведения о публикации"
    try:
        actual = int(result.work["issued"]["date-parts"][0][0])
    except (KeyError, IndexError, TypeError, ValueError):
        return YEAR_MISMATCH, "в ответе сервиса не указан год публикации"
    if actual != year:
        return (
            YEAR_MISMATCH,
            f"год в сервисе {actual}, в исходных данных {year}",
        )
    return CONFIRMED, ""


def verify_rows(rows: pd.DataFrame, results: list[WorkResult]) -> pd.DataFrame:
    years = rows.drop_duplicates("doi").set_index("doi")["year"]
    return pd.DataFrame(
        [(r.doi, *decide(r, int(years[r.doi]))) for r in results],
        columns=["doi", "decision", "reason"],
    )


def confirmed_rows(
    rows: pd.DataFrame, decisions: pd.DataFrame
) -> pd.DataFrame:
    accepted = decisions.loc[decisions.decision == CONFIRMED, ["doi"]]
    return rows.merge(accepted, on="doi", how="inner", validate="many_to_one")


def review_rows(rows: pd.DataFrame, decisions: pd.DataFrame) -> pd.DataFrame:
    return decisions[decisions.decision != CONFIRMED].merge(
        rows, on="doi", validate="one_to_many"
    )


def distribute(rows: pd.DataFrame, bonus: Bonus) -> pd.DataFrame:
    if rows.empty:
        return pd.DataFrame(
            columns=[
                "staff_id",
                "full_name",
                "accrued",
                "capped",
                "share",
                "paid",
                "publications",
            ]
        )
    totals = person_totals(rows, bonus.person_cap)
    share = best_share(totals.capped.to_numpy(), bonus.fund)
    paid = payments(totals, share, bonus.fund)
    counts = (
        rows.groupby(["staff_id", "full_name"])
        .size()
        .rename("publications")
        .reset_index()
    )
    return paid.merge(
        counts, on=["staff_id", "full_name"], validate="one_to_one"
    )
