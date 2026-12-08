# Разбор кода, предложенного ИИ-ассистентом (ai_publication.py)
from dataclasses import dataclass

@dataclass
class Publication:
    title: str
    authors: str  # авторы через запятую
    year: str
    doi: str = ""  # пустая строка — DOI не указан
    issn: str = ""

def same_publication(a: Publication, b: Publication) -> bool:
    """Проверяет, описывают ли две записи одну публикацию."""
    return a.title.normalize() == b.title.normalize()

| № | Что в коде ИИ | Требование таблицы 2.3 | Как исправить |
|---|---|---|---|
| 1 | `authors: str` (авторы через запятую) | `authors` — список строк `list[str]` | Заменить на `authors: list[str]` |
| 2 | `year: str` | `year` — целое от 1900 до 2100 или `None` | Заменить на `year: int \| None`, контролировать диапазон |
| 3 | `doi: str = ""` для «нет DOI» | `doi` — строка или `None` | Использовать `None`: `doi: str \| None = None` |
| 4 | `issn: str = ""` | `issns` — список строк | Заменить на `issns: list[str]` |
| 5 | Нет поля `journal_title` | Поле `journal_title` обязательно | Добавить `journal_title: str \| None` |
| 6 | Нет проверки пустого названия | `title` не пустой и не из одних пробелов | Добавить `__post_init__` с проверкой `title.strip()` |
| 7 | Нет диапазона года | `year` от 1900 до 2100 | Добавить проверку диапазона в `__post_init__` |
| 8 | `a.title.normalize()` | `str.normalize()` не существует | Заменить на собственную функцию нормализации |
| 9 | DOI/ISSN не нормализуются | Идентификаторы приводятся к каноническому виду | Применять `normalize_doi` / `normalize_issn` |

Всего ошибок: 9 (≥7).