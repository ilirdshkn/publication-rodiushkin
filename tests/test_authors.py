import pandas as pd

from src.authors import author_key, match_authors, name_rows, translit
from src.criteria import Matching


def rules():
    return Matching(
        auto_accept=95,
        manual_review=85,
        author_accept=100,
        author_review=95,
        abbreviations={},
    )


def test_author_initials_are_joined():
    assert author_key("Воробьёв Ю.П.") == "воробьев юп"


def test_latin_transliteration():
    assert translit("Воробьёв") == "vorobev"


def test_found_by_orcid_are_excluded():
    staff = pd.DataFrame(
        {
            "staff_id": ["S1", "S2"],
            "full_name": [
                "Иванов Иван Иванович",
                "Петров Пётр Петрович",
            ],
        }
    )
    candidates = pd.DataFrame(
        {
            "doi": ["a"],
            "author": ["Иванов И. И."],
        }
    )
    found = pd.DataFrame(
        {
            "doi": ["a"],
            "staff_id": ["S1"],
        }
    )

    result = match_authors(candidates, found, staff, rules())

    assert "S1" not in result["staff_id"].tolist()


def test_author_review_threshold_is_applied():
    staff = pd.DataFrame(
        {
            "staff_id": ["S1"],
            "full_name": ["Иванов Иван Иванович"],
        }
    )
    candidates = pd.DataFrame(
        {
            "doi": ["a"],
            "author": ["Completely Different Z. Q."],
        }
    )
    found = pd.DataFrame(columns=["doi", "staff_id"])

    result = match_authors(candidates, found, staff, rules())

    assert result.empty


def test_name_rows_divides_by_all_authors():
    accepted = pd.DataFrame(
        {
            "doi": ["a"],
            "year": [2025],
            "level": [1],
            "pub_amount": [1000],
        }
    )
    authorships = pd.DataFrame(
        {
            "doi": ["a", "a", "a", "a"],
            "author": ["A", "B", "C", "D"],
        }
    )
    names = pd.DataFrame(
        {
            "doi": ["a"],
            "staff_id": ["S1"],
            "full_name": ["Иванов Иван Иванович"],
            "status": ["принято"],
        }
    )

    result = name_rows(accepted, authorships, names)

    assert len(result) == 1
    assert result.iloc[0]["amount"] == 250
