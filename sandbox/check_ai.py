from sandbox.ai_publication import Publication, same_publication


def main() -> None:
    a = Publication("", "Иванов, Петров", "двадцать пятый")
    b = Publication("Статья", "Сидоров", "1025")
    print("1. Текстовый год:", a.year)
    print("2. Авторы:", type(a.authors).__name__, a.authors)
    print("3. Пустые DOI равны:", a.doi == b.doi)
    print("4. ISSN:", type(a.issn).__name__)
    print("5. Название журнала:", hasattr(a, "journal_title"))
    print("6. Пустое название:", repr(a.title))
    print("7. Недопустимый год:", b.year)
    try:
        same_publication(a, b)
    except AttributeError as error:
        print("8.", error)
    c = Publication("Статья", "Другой автор", "2025", "10.5555/x")
    print("9. Совпадение названий:", b.title.lower() == c.title.lower())


if __name__ == "__main__":
    main()
