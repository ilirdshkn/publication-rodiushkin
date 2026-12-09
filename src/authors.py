"""Сопоставление авторов без ORCID со справочником сотрудников."""

import re

import numpy as np
import pandas as pd
from rapidfuzz import fuzz, process

from src.criteria import Matching
from src.matching import AUTO, REVIEW, assign

ONE_LETTER = dict(zip("абвгдезийклмнопрстуфыэ", "abvgdeziyklmnoprstufye"))
TRANSLIT = str.maketrans(
    ONE_LETTER
    | {"ё": "e", "ж": "zh", "х": "kh", "ц": "ts", "ч": "ch", "ш": "sh"}
    | {"щ": "shch", "ъ": "", "ь": "", "ю": "yu", "я": "ya"}
)


def translit(text: str) -> str:
    """Записывает русский текст латиницей."""
    return text.lower().translate(TRANSLIT)


def author_key(author: str) -> str:
    """Приводит запись автора к ключу для сравнения."""
    text = author.lower().replace("ё", "е")
    text = re.sub(r"[^\w\s]", " ", text)
    words = text.split()

    if not words:
        return ""

    return f"{words[0]} {''.join(words[1:])}"


def staff_keys(full_name: str) -> tuple[str, str]:
    """ФИО сотрудника -> запись кириллицей и латиницей."""
    surname, name, patronymic = full_name.lower().replace("ё", "е").split()
    cyrillic = f"{surname} {name[0]}{patronymic[0]}"
    initials = translit(name)[0] + translit(patronymic)[0]
    return cyrillic, f"{translit(surname)} {initials}"


def name_scores(authors: list[str], staff: pd.DataFrame) -> np.ndarray:
    """Сходство каждого автора с каждым сотрудником, %."""
    keys = [staff_keys(name) for name in staff["full_name"]]
    query = [author_key(author) for author in authors]

    cyrillic = process.cdist(
        query,
        [key[0] for key in keys],
        scorer=fuzz.ratio,
    )
    latin = process.cdist(
        query,
        [key[1] for key in keys],
        scorer=fuzz.ratio,
    )

    return np.maximum(cyrillic, latin)


def match_authors(
    candidates: pd.DataFrame,
    found: pd.DataFrame,
    staff: pd.DataFrame,
    rules: Matching,
) -> pd.DataFrame:
    """Сопоставляет авторов без ORCID с сотрудниками кафедры."""
    columns = [
        "doi",
        "author",
        "staff_id",
        "full_name",
        "score",
        "status",
    ]

    if candidates.empty or staff.empty:
        return pd.DataFrame(columns=columns)

    already_found = (
        found.groupby("doi")["staff_id"].agg(set).to_dict()
        if not found.empty
        else {}
    )

    rows = []

    for doi, group in candidates.groupby("doi"):
        excluded = already_found.get(doi, set())

        available = staff.loc[~staff["staff_id"].isin(excluded)].reset_index(
            drop=True
        )

        if available.empty:
            continue

        authors = group["author"].fillna("").astype(str).tolist()
        scores = name_scores(authors, available)

        for author_index, staff_index in assign(scores):
            score = float(scores[author_index, staff_index])

            if score < rules.author_review:
                continue

            employee = available.iloc[staff_index]

            rows.append(
                {
                    "doi": doi,
                    "author": authors[author_index],
                    "staff_id": employee["staff_id"],
                    "full_name": employee["full_name"],
                    "score": score,
                    "status": (
                        AUTO if score >= rules.author_accept else REVIEW
                    ),
                }
            )

    return pd.DataFrame(rows, columns=columns)


def name_rows(
    accepted: pd.DataFrame,
    authorships: pd.DataFrame,
    names: pd.DataFrame,
) -> pd.DataFrame:
    """Формирует строки премирования сотрудников, найденных по ФИО."""
    columns = [
        "doi",
        "year",
        "level",
        "n_authors",
        "staff_id",
        "full_name",
        "amount",
    ]

    if accepted.empty or names.empty:
        return pd.DataFrame(columns=columns)

    selected = names.loc[names["status"] == AUTO].copy()

    if selected.empty:
        return pd.DataFrame(columns=columns)

    counts = authorships.groupby("doi").size().reset_index(name="n_authors")

    rows = accepted.merge(
        counts,
        on="doi",
        how="inner",
        validate="one_to_one",
    )

    rows = rows.merge(
        selected[["doi", "staff_id", "full_name"]],
        on="doi",
        how="inner",
        validate="one_to_many",
    )

    rows["amount"] = rows["pub_amount"] // rows["n_authors"]

    return (
        rows[columns].sort_values(["full_name", "doi"]).reset_index(drop=True)
    )
