"""Загрузка Crossref и входной контроль записей."""

import csv
import json
import logging
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field, ValidationError

from src.models import Journal, Publication
from src.normalize import normalize_doi, normalize_issn


class CrossrefAuthor(BaseModel):
    """Автор в формате Crossref."""

    given: str | None = None
    family: str | None = None


class CrossrefDate(BaseModel):
    """Дата публикации в формате Crossref."""

    date_parts: list[list[int | None]] = Field(alias="date-parts")


class CrossrefWork(BaseModel):
    """Схема записи Crossref; имена полей источника заданы через alias."""

    doi: str = Field(alias="DOI")
    title: list[str] = Field(min_length=1)
    issn: list[str] = Field(default_factory=list, alias="ISSN")
    journal: list[str] = Field(default_factory=list, alias="container-title")
    author: list[CrossrefAuthor] = Field(default_factory=list)
    issued: CrossrefDate | None = None


def load_items(path: Path) -> list[dict[str, Any]]:
    """Читает ответ Crossref и возвращает message.items."""
    with path.open(encoding="utf-8") as file:
        data: dict[str, Any] = json.load(file)
    items: list[dict[str, Any]] = data["message"]["items"]
    return items


def check_records(
    records: list[dict[str, Any]],
) -> tuple[list[CrossrefWork], list[tuple[Any, str]]]:
    """Делит сырые записи на принятые схемой и отклонённые."""
    accepted: list[CrossrefWork] = []
    rejected: list[tuple[Any, str]] = []
    for raw in records:
        try:
            accepted.append(CrossrefWork.model_validate(raw))
        except ValidationError as error:
            first = error.errors()[0]
            place = ".".join(str(part) for part in first["loc"])
            rejected.append((raw.get("DOI"), f"{place}: {first['msg']}"))
    return accepted, rejected


def to_publication(work: CrossrefWork) -> Publication:
    """Преобразует проверенную запись Crossref в модель предметной области."""
    year: int | None = None
    if work.issued is not None and work.issued.date_parts:
        first_date = work.issued.date_parts[0]
        if first_date:
            year = first_date[0]

    authors = [
        " ".join(part for part in (person.given, person.family) if part)
        for person in work.author
    ]
    authors = [author for author in authors if author]
    issns = [
        normalized
        for value in work.issn
        if (normalized := normalize_issn(value)) is not None
    ]
    doi = normalize_doi(work.doi)
    journal_title = work.journal[0] if work.journal else None

    return Publication(
        title=work.title[0],
        year=year,
        doi=doi,
        journal_title=journal_title,
        authors=authors,
        issns=issns,
    )


def save_rejected(rejected: list[tuple[Any, str]], path: Path) -> None:
    """Сохраняет журнал отклонений с заголовком doi,reason."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["doi", "reason"])
        writer.writerows(rejected)


logger = logging.getLogger("publications")


def check_publications(
    records: list[dict[str, Any]],
) -> tuple[list[Publication], list[tuple[Any, str]]]:
    """Входной контроль и приведение записей к модели публикации."""
    accepted, rejected = check_records(records)
    publications: list[Publication] = []
    for work in accepted:
        try:
            publications.append(to_publication(work))
        except ValueError as error:
            rejected.append((work.doi, str(error)))
    logger.info("принято: %d, отклонено: %d", len(publications), len(rejected))
    return publications, rejected


def load_registry_rows(path: Path) -> list[str]:
    """Читает строки справочника без заголовка."""
    if not path.exists():
        raise FileNotFoundError(f"справочник изданий не найден: {path}")

    rows = path.read_text(encoding="utf-8").splitlines()[1:]

    if not any(row.strip() for row in rows):
        raise ValueError(f"справочник пуст: {path}")

    logger.info("загружено записей справочника: %d", len(rows))
    return rows


def load_registry(path: Path) -> dict[str, Journal]:
    """Строит справочник изданий: ISSN -> издание."""
    registry: dict[str, Journal] = {}

    for number, row in enumerate(
        csv.reader(load_registry_rows(path)), start=2
    ):
        try:
            title, issn_print, issn_online, level = row
            journal = Journal(
                title=title,
                issn_print=normalize_issn(issn_print),
                issn_online=normalize_issn(issn_online),
                level=int(level) if level else None,
            )
        except ValueError as error:
            raise ValueError(f"{path}, строка {number}: {error}") from error

        for issn in (journal.issn_print, journal.issn_online):
            if issn is not None:
                registry[issn] = journal

    return registry
