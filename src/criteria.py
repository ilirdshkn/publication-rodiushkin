"""Критерии проверки публикаций: описание и загрузка."""

import tomllib
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, model_validator


class Criteria(BaseModel):
    """Критерии из локального нормативного акта."""

    model_config = ConfigDict(strict=True, str_strip_whitespace=True)
    basis: str = Field(min_length=1)
    year_from: int
    year_to: int
    max_level: int = Field(ge=1, le=4)
    registry_version: str = Field(min_length=1)

    @model_validator(mode="after")
    def check_period(self) -> "Criteria":
        if self.year_from > self.year_to:
            raise ValueError("начало периода позже его конца")
        return self


class Quality(BaseModel):
    """Требования к качеству сведённой таблицы."""

    model_config = ConfigDict(strict=True)
    min_share: float = Field(gt=0, le=1)


class Bonus(BaseModel):
    """Условия премирования (учебный пример)."""

    model_config = ConfigDict(strict=True, str_strip_whitespace=True)
    basis: str = Field(min_length=1)
    department: str = Field(min_length=1)
    level_1: int = Field(gt=0)
    level_2: int = Field(gt=0)
    person_cap: int = Field(gt=0)
    fund: int = Field(gt=0)

    @model_validator(mode="after")
    def check_amounts(self) -> "Bonus":
        if self.level_1 < self.level_2:
            raise ValueError("сумма за У1 меньше суммы за У2")
        return self


class Matching(BaseModel):
    """Правила сопоставления по названию (сходство в процентах)."""

    model_config = ConfigDict(strict=True)
    auto_accept: int = Field(ge=0, le=100)
    manual_review: int = Field(ge=0, le=100)
    author_accept: int = Field(ge=0, le=100)
    author_review: int = Field(ge=0, le=100)
    abbreviations: dict[str, str] = {}

    @model_validator(mode="after")
    def check_thresholds(self) -> "Matching":
        if self.manual_review > self.auto_accept:
            raise ValueError("порог проверки выше порога принятия")
        if self.author_review > self.author_accept:
            raise ValueError("порог проверки автора выше порога принятия")
        return self


def read_section(path: Path, name: str) -> dict[str, object]:
    """Читает раздел конфигурационного файла."""
    with path.open("rb") as file:
        data = tomllib.load(file)
    section: dict[str, object] = data[name]
    return section


def load_criteria(path: Path) -> Criteria:
    """Читает критерии из файла и проверяет их."""
    return Criteria.model_validate(read_section(path, "criteria"))


def load_quality(path: Path) -> Quality:
    """Читает требования к качеству данных."""
    return Quality.model_validate(read_section(path, "quality"))


def load_bonus(path: Path) -> Bonus:
    """Читает условия премирования."""
    return Bonus.model_validate(read_section(path, "bonus"))


def load_matching(path: Path) -> Matching:
    """Читает правила сопоставления по названию."""
    return Matching.model_validate(read_section(path, "matching"))


class Api(BaseModel):
    """Обращение к сервису метаданных публикаций."""

    model_config = ConfigDict(strict=True, str_strip_whitespace=True)
    base_url: str = Field(min_length=1)
    mailto: str = Field(min_length=3)
    timeout: float = Field(gt=0)
    attempts: int = Field(ge=1, le=10)
    backoff: float = Field(ge=0)
    max_wait: float = Field(ge=0)
    concurrency: int = Field(ge=1)


class Memo(BaseModel):
    """Реквизиты служебной записки на премирование."""

    model_config = ConfigDict(strict=True, str_strip_whitespace=True)
    recipient: str = Field(min_length=1)
    sender: str = Field(min_length=1)
    signer: str = Field(min_length=1)


def load_api(path: Path) -> Api:
    """Читает параметры обращения к сервису."""
    return Api.model_validate(read_section(path, "api"))


def load_memo(path: Path) -> Memo:
    """Читает реквизиты служебной записки."""
    return Memo.model_validate(read_section(path, "memo"))
