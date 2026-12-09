"""Распределение фонда премирования с учётом ограничений."""

import numpy as np
import pandas as pd

SCALE = 10_000


def person_totals(rows: pd.DataFrame, cap: int) -> pd.DataFrame:
    """Начислено каждому сотруднику и начисленное с учётом предела."""
    totals = rows.groupby(["staff_id", "full_name"], as_index=False).agg(
        accrued=("amount", "sum")
    )
    totals["capped"] = totals["accrued"].clip(upper=cap)
    return totals.sort_values("full_name").reset_index(drop=True)


def best_share(capped: np.ndarray, fund: int) -> float:
    """Наибольшая доля t: каждому не меньше t от начисленного."""
    if fund < 0:
        raise ValueError("фонд не может быть отрицательным")

    if np.any(capped < 0):
        raise ValueError("начисления не могут быть отрицательными")

    total = int(np.sum(capped))

    if total == 0:
        return 1.0

    share = min(1.0, fund / total)

    return np.floor(share * SCALE) / SCALE


def payments(totals: pd.DataFrame, share: float, fund: int) -> pd.DataFrame:
    """Выплаты: доля в десятитысячных, дробная часть рубля отбрасывается."""
    result = totals.copy()

    actual_share = np.floor(share * SCALE) / SCALE

    result["share"] = actual_share
    result["paid"] = (result["capped"] * actual_share).astype("int64")

    if result["paid"].sum() > fund:
        raise ValueError("выплаты превышают фонд")

    return result
