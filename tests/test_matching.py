import pandas as pd
import pytest

from src.criteria import Matching
from src.matching import (
    AUTO,
    NOT_FOUND,
    REVIEW,
    by_issn,
    classify,
    normalize_title,
    quality,
)


@pytest.fixture
def rules() -> Matching:
    return Matching(
        auto_accept=95,
        manual_review=85,
        author_accept=100,
        author_review=95,
        abbreviations={
            "вестн": "вестник",
            "изв": "известия",
            "тр": "труды",
            "j": "journal",
            "int": "international",
        },
    )


def test_normalize_lowercase(rules):
    assert normalize_title("JOURNAL", rules.abbreviations) == "journal"


def test_normalize_yo(rules):
    assert normalize_title("Ёлка", rules.abbreviations) == "елка"


def test_normalize_punctuation(rules):
    assert normalize_title("Journal: Science!", rules.abbreviations) == (
        "journal science"
    )


def test_normalize_ampersand(rules):
    assert normalize_title("Science & Technology", rules.abbreviations) == (
        "science and technology"
    )


def test_normalize_abbreviation(rules):
    assert normalize_title("Вестн науки", rules.abbreviations) == (
        "вестник науки"
    )


def test_classify_numbers_must_match(rules):
    assert classify(99, False, rules) == NOT_FOUND


@pytest.mark.parametrize(
    ("score", "expected"),
    [
        (95, AUTO),
        (100, AUTO),
        (94, REVIEW),
        (85, REVIEW),
        (84, NOT_FOUND),
    ],
)
def test_classify_thresholds(rules, score, expected):
    assert classify(score, True, rules) == expected


def test_by_issn_uses_registry():
    from src.models import Journal, Publication

    journal = Journal(
        title="Test Journal",
        issn_print="12345678",
        issn_online=None,
        level=1,
    )
    publication = Publication(
        title="Test publication",
        year=2025,
        doi="10.1234/test",
        journal_title="Unknown",
        authors=[],
        issns=["12345678"],
    )

    result = by_issn(publication, {"12345678": journal})

    assert result[1] == journal
    assert result[2] == 1.0


def test_quality_recall_uses_all_relevant_labels():
    found = pd.DataFrame(
        {
            "container_title": ["A", "B"],
            "journal_id": [1, 2],
            "score": [99, 90],
            "same_numbers": [True, True],
        }
    )
    labels = pd.DataFrame(
        {
            "container_title": ["A", "B", "C", "D"],
            "journal_id": [1, 2, 3, 4],
        }
    )

    precision, recall = quality(found, labels, 95)

    assert precision == 1.0
    assert recall == 0.25
