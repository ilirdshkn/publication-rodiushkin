"""Типизированная модель предметной области публикаций."""

from dataclasses import dataclass, field
from datetime import date
from enum import Enum


class Quartile(Enum):
    """Квартиль научного издания."""

    Q1 = 1
    Q2 = 2
    Q3 = 3
    Q4 = 4


class Decision(Enum):
    """Решение по результатам проверки публикации."""

    ACCEPTED = "засчитана"
    REJECTED = "не засчитана"
    MANUAL = "направлена на ручную проверку"


@dataclass
class Journal:
    """Издание из справочника."""

    title: str
    issn_print: str | None
    issn_online: str | None
    level: int | None
    quartiles: dict[str, Quartile] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.level is not None and not 1 <= self.level <= 4:
            raise ValueError(f"недопустимый уровень: {self.level}")


@dataclass
class Publication:
    """Публикация из внешнего источника."""

    title: str
    year: int | None
    doi: str | None
    journal_title: str | None
    authors: list[str] = field(default_factory=list)
    issns: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        if not self.title.strip():
            raise ValueError("название публикации не должно быть пустым")
        if self.year is not None and not 1900 <= self.year <= 2100:
            raise ValueError(f"недопустимый год публикации: {self.year}")


@dataclass(frozen=True)
class CheckResult:
    """Неизменяемый результат проверки публикации."""

    doi: str | None
    decision: Decision
    reason: str
    registry_version: str
    checked_on: date
    confidence: float

    def __post_init__(self) -> None:
        if not 0 <= self.confidence <= 1:
            raise ValueError(
                f"недопустимая степень достоверности: {self.confidence}"
            )
