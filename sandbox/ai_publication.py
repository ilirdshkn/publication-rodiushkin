from dataclasses import dataclass


@dataclass
class Publication:
    title: str
    authors: str
    year: str
    doi: str = ""
    issn: str = ""


def same_publication(a: Publication, b: Publication) -> bool:
    """Проверяет, описывают ли две записи одну публикацию."""
    return a.title.normalize() == b.title.normalize()
