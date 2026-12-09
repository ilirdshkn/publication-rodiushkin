"""Служебная записка о премировании по DOCX-шаблону."""

from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

import pandas as pd

from src.criteria import Bonus, Criteria, Memo

PUBLICATIONS = ("публикация", "публикации", "публикаций")
EMPLOYEES = ("сотрудник", "сотрудника", "сотрудников")
RUBLES = ("рубль", "рубля", "рублей")


@dataclass
class MemoInfo:
    memo: Memo
    criteria: Criteria
    bonus: Bonus
    run_id: int
    registry_sha256: str
    review: int
    today: date


def plural(number: int, forms: tuple[str, str, str]) -> str:
    n = abs(number) % 100
    if 11 <= n <= 14:
        return forms[2]
    n %= 10
    if n == 1:
        return forms[0]
    if 2 <= n <= 4:
        return forms[1]
    return forms[2]


def format_amount(amount: int) -> str:
    return f"{amount:,}".replace(",", " ")


def rubles(amount: int) -> str:
    return f"{format_amount(amount)} {plural(amount, RUBLES)}"


def period_text(criteria: Criteria) -> str:
    return (
        f"{criteria.year_from} год"
        if criteria.year_from == criteria.year_to
        else f"{criteria.year_from}–{criteria.year_to} годы"
    )


def table_rows(paid: pd.DataFrame) -> list[dict[str, Any]]:
    out = []
    for i, row in enumerate(paid.itertuples(index=False), 1):
        count = int(
            getattr(row, "publications", getattr(row, "n_publications", 0))
        )
        amount = int(str(row.paid))
        out.append(
            {
                "number": i,
                "no": i,
                "full_name": row.full_name,
                "name": row.full_name,
                "publications": count,
                "count": count,
                "accrued": format_amount(int(str(row.accrued))),
                "capped": format_amount(int(str(row.capped))),
                "paid": format_amount(amount),
                "amount": format_amount(amount),
            }
        )
    return out


def memo_context(paid: pd.DataFrame, info: MemoInfo) -> dict[str, Any]:
    rows = table_rows(paid)

    total_paid = int(paid["paid"].sum()) if not paid.empty else 0
    total_accrued = int(paid["accrued"].sum()) if not paid.empty else 0
    total_publications = (
        int(paid["publications"].sum())
        if not paid.empty and "publications" in paid.columns
        else 0
    )

    share = float(paid["share"].iloc[0]) if not paid.empty else 0.0

    today = info.today.strftime("%d.%m.%Y")
    review = f"{info.review} {plural(info.review, PUBLICATIONS)}"

    return {
        "recipient": info.memo.recipient,
        "sender": info.memo.sender,
        "signer": info.memo.signer,
        "department": info.bonus.department,
        "basis": info.bonus.basis,
        "period": period_text(info.criteria),
        "date": today,
        "today": today,
        "rows": rows,
        "people": len(paid),
        "employees": len(paid),
        "publications": total_publications,
        "count": total_publications,
        "accrued": format_amount(total_accrued),
        "capped": format_amount(
            int(paid["capped"].sum()) if not paid.empty else 0
        ),
        "cap": format_amount(info.bonus.person_cap),
        "fund": format_amount(info.bonus.fund),
        "share": f"{share:.4f}",
        "paid": format_amount(total_paid),
        "total": format_amount(total_paid),
        "total_words": amount_words(total_paid),
        "total_rubles": rubles(total_paid),
        "review": review,
        "registry": info.criteria.registry_version,
        "sha": info.registry_sha256,
        "run_id": info.run_id,
    }


def render_memo(template: Path, context: dict[str, Any], path: Path) -> None:
    from docxtpl import DocxTemplate  # type: ignore[import-untyped]

    path.parent.mkdir(parents=True, exist_ok=True)
    doc = DocxTemplate(str(template))
    doc.render(context)
    doc.save(str(path))


def amount_words(amount: int) -> str:
    if amount < 0:
        raise ValueError("сумма не может быть отрицательной")
    if amount == 0:
        return "Ноль рублей"
    ones = (
        "",
        "один",
        "два",
        "три",
        "четыре",
        "пять",
        "шесть",
        "семь",
        "восемь",
        "девять",
    )
    teens = (
        "десять",
        "одиннадцать",
        "двенадцать",
        "тринадцать",
        "четырнадцать",
        "пятнадцать",
        "шестнадцать",
        "семнадцать",
        "восемнадцать",
        "девятнадцать",
    )
    tens = (
        "",
        "",
        "двадцать",
        "тридцать",
        "сорок",
        "пятьдесят",
        "шестьдесят",
        "семьдесят",
        "восемьдесят",
        "девяносто",
    )
    hundreds = (
        "",
        "сто",
        "двести",
        "триста",
        "четыреста",
        "пятьсот",
        "шестьсот",
        "семьсот",
        "восемьсот",
        "девятьсот",
    )

    def triad(n: int, feminine: bool = False) -> str:
        parts = [hundreds[n // 100]]
        rest = n % 100
        if 10 <= rest < 20:
            parts.append(teens[rest - 10])
        else:
            last = n % 10
            word = ones[last]
            if feminine and last == 1:
                word = "одна"
            elif feminine and last == 2:
                word = "две"
            parts.extend([tens[rest // 10], word])
        return " ".join(x for x in parts if x)

    thousands, rest = divmod(amount, 1000)
    words = []
    if thousands:
        words.extend(
            [
                triad(thousands, True),
                plural(thousands, ("тысяча", "тысячи", "тысяч")),
            ]
        )
    if rest:
        words.append(triad(rest))
    return " ".join(words).capitalize() + " " + plural(amount, RUBLES)
