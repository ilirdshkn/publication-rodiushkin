"""Входной контроль записей выгрузки Crossref."""

import csv
import json
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field, ValidationError

from src.models import Publication
from src.normalize import normalize_doi, normalize_issn


class CrossrefDate(BaseModel):
    """Дата выхода публикации."""

    date_parts: list[list[int | None]] = Field(alias="date-parts")


class CrossrefWork(BaseModel):
    """Запись выгрузки в формате Crossref (пункт 2.5 лекции 2)."""

    doi: str = Field(alias="DOI")
    title: list[str] = Field(min_length=1)
    issn: list[str] = Field(default_factory=list, alias="ISSN")
    journal: list[str] = Field(default_factory=list, alias="container-title")
    author: list[dict[str, Any]] = Field(default_factory=list)
    issued: CrossrefDate | None = None

    model_config = {"populate_by_name": True}


def load_items(path: str | Path) -> list[dict[str, Any]]:
    """Читает файл ответа Crossref и возвращает список записей."""
    data: dict[str, Any] = json.loads(Path(path).read_text(encoding="utf-8"))
    return data["message"]["items"]


def check_records(
    records: list[dict[str, Any]],
) -> tuple[list[CrossrefWork], list[tuple[str | None, str]]]:
    """Делит записи на принятые и отклонённые."""
    accepted: list[CrossrefWork] = []
    rejected: list[tuple[str | None, str]] = []
    for raw in records:
        try:
            accepted.append(CrossrefWork.model_validate(raw))
        except ValidationError as error:
            first = error.errors()[0]
            place = ".".join(str(part) for part in first["loc"])
            rejected.append((raw.get("DOI"), f"{place}: {first['msg']}"))
    return accepted, rejected


def save_rejected(
    rejected: list[tuple[str | None, str]], path: str | Path
) -> None:
    """Записывает журнал отклонений в файл CSV с заголовком doi,reason."""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["doi", "reason"])
        writer.writerows(rejected)


def get_year(work: CrossrefWork) -> int | None:
    """Год выхода публикации или None, если он не определён."""
    issued = work.issued
    if issued is None or not issued.date_parts:
        return None
    return issued.date_parts[0][0]


def author_name(author: dict[str, Any]) -> str:
    """Представление автора строкой по ключам given и family."""
    given = str(author.get("given", ""))
    family = str(author.get("family", ""))
    return " ".join(part for part in (given, family) if part)


def to_publication(work: CrossrefWork) -> Publication:
    """Приводит запись CrossrefWork к модели Publication."""
    title = work.title[0] if work.title else ""
    doi = normalize_doi(work.doi)
    issns = [s for s in (normalize_issn(i) for i in work.issn) if s]
    return Publication(
        title=title,
        year=get_year(work),
        doi=doi,
        journal_title=work.journal[0] if work.journal else None,
        authors=[author_name(a) for a in work.author],
        issns=issns,
    )
