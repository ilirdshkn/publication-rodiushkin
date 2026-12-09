import numpy as np
import pandas as pd

from src.fund import best_share, payments, person_totals


def test_person_cap_is_applied():
    rows = pd.DataFrame(
        {
            "staff_id": ["S1", "S2"],
            "full_name": ["Иванов", "Петров"],
            "amount": [150000, 50000],
        }
    )

    result = person_totals(rows, 100000)

    assert result["accrued"].tolist() == [150000, 50000]
    assert result["capped"].tolist() == [100000, 50000]


def test_best_share_respects_fund():
    capped = np.array([100000, 200000, 300000])

    result = best_share(capped, 300000)

    assert result == 0.5


def test_payments_truncate_fractional_rubles():
    totals = pd.DataFrame(
        {
            "staff_id": ["S1"],
            "full_name": ["Иванов"],
            "accrued": [1000],
            "capped": [1000],
        }
    )

    result = payments(totals, 0.3337, 1000)

    assert result.iloc[0]["paid"] == 333
