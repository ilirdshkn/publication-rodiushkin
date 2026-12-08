"""Входной контроль записей выгрузки Crossref."""

import csv
import json
import logging
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field, ValidationError

from src.models import Journal, Publication
from src.normalize import normalize_doi, normalize_issn

logger = logging.getLogger("publications")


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


def check_publications(
    records: list[dict[str, Any]],
) -> tuple[list[Publication], list[tuple[str | None, str]]]:
    """Выполняет входной контроль и приводит записи к модели Publication."""
    accepted, rejected = check_records(records)
    publications: list[Publication] = []
    for work in accepted:
        try:
            publications.append(to_publication(work))
        except ValueError as error:
            rejected.append((work.doi, str(error)))
    return publications, rejected


def load_registry_rows(path: Path) -> list[str]:
    """Возвращает строки справочника изданий без заголовка."""
    if not path.exists():
        raise FileNotFoundError(f"справочник изданий не найден: {path}")
    rows = path.read_text(encoding="utf-8").splitlines()
    if len(rows) < 2:
        raise ValueError(f"справочник изданий пуст: {path}")
    logger.info("загружено записей справочника: %d", len(rows) - 1)
    return rows[1:]


def journal_from_row(row: list[str]) -> Journal:
    """Строит издание из строки справочника."""
    if len(row) != 4:
        raise ValueError(f"неверное число столбцов: {len(row)}")
    title, issn_print, issn_online, level_text = (part.strip() for part in row)
    if level_text and not level_text.isdigit():
        raise ValueError(f"недопустимый уровень: {level_text}")
    level = int(level_text) if level_text else None
    return Journal(
        title=title,
        issn_print=normalize_issn(issn_print) if issn_print else None,
        issn_online=normalize_issn(issn_online) if issn_online else None,
        level=level,
    )


def load_registry(path: Path) -> dict[str, Journal]:
    """Читает справочник изданий и возвращает словарь по ISSN (задание 1)."""
    registry: dict[str, Journal] = {}
    for number, row in enumerate(
        csv.reader(load_registry_rows(path)), start=2
    ):
        try:
            journal = journal_from_row(row)
        except ValueError as error:
            raise ValueError(f"{path}, строка {number}: {error}") from error
        for issn in (journal.issn_print, journal.issn_online):
            if issn:
                registry[issn] = journal
    return registry
