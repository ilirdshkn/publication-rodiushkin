"""Модель данных сквозной задачи: перечисления и классы данных."""

from dataclasses import dataclass, field
from datetime import date
from enum import Enum


class Quartile(Enum):
    """Квартиль издания."""

    Q1 = 1
    Q2 = 2
    Q3 = 3
    Q4 = 4


class Decision(Enum):
    """Решение по публикации."""

    ACCEPTED = "засчитана"
    REJECTED = "не засчитана"
    MANUAL = "направлена на ручную проверку"


@dataclass
class Journal:
    """Издание из справочника."""

    title: str
    issn_print: str | None
    issn_online: str | None
    level: int | None  # None — уровень не указан
    quartiles: dict[str, Quartile] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.level is not None and not 1 <= self.level <= 4:
            raise ValueError(f"недопустимый уровень: {self.level}")


@dataclass(frozen=True)
class CheckResult:
    """Результат проверки одной публикации."""

    doi: str | None
    decision: Decision
    reason: str  # обоснование решения
    registry_version: str  # версия справочника изданий
    checked_on: date  # дата проверки
    confidence: float  # степень достоверности: от 0 до 1

    def __post_init__(self) -> None:
        if not 0 <= self.confidence <= 1:
            raise ValueError(f"недопустимая степень: {self.confidence}")


@dataclass
class Publication:
    """Публикация из выгрузки (требования таблицы 2.3)."""

    title: str
    year: int | None
    doi: str | None
    journal_title: str | None
    authors: list[str] = field(default_factory=list)
    issns: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        if not self.title.strip():
            raise ValueError("название публикации не может быть пустым")
        if self.year is not None and not 1900 <= self.year <= 2100:
            raise ValueError(f"недопустимый год: {self.year}")
