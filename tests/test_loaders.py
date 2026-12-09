from pathlib import Path

import pytest

from src.loaders import load_registry, load_registry_rows

HEADER = "title,issn_print,issn_online,level\n"


def test_missing_registry(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError, match="не найден"):
        load_registry_rows(tmp_path / "missing.csv")


def test_empty_registry(tmp_path: Path) -> None:
    path = tmp_path / "registry.csv"
    path.write_text(HEADER, encoding="utf-8")

    with pytest.raises(ValueError, match="пуст"):
        load_registry_rows(path)


@pytest.mark.parametrize(
    "bad_row",
    [
        "Broken,1234-5678,",
        "Broken,1234-5678,,abc",
        "Broken,1234-5678,,5",
    ],
)
def test_invalid_registry_row(tmp_path: Path, bad_row: str) -> None:
    path = tmp_path / "registry.csv"
    path.write_text(
        HEADER + "Valid,0040-6090,,2\n" + bad_row + "\n",
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="строка 3"):
        load_registry(path)


def test_registry_two_issns(tmp_path: Path) -> None:
    path = tmp_path / "registry.csv"
    path.write_text(
        HEADER + "Journal,0040-6090,0012-365x,2\n",
        encoding="utf-8",
    )

    registry = load_registry(path)

    assert registry["00406090"] is registry["0012365X"]
    assert registry["00406090"].level == 2


def test_registry_unknown_level(tmp_path: Path) -> None:
    path = tmp_path / "registry.csv"
    path.write_text(
        HEADER + "Journal,0040-6090,,\n",
        encoding="utf-8",
    )

    assert load_registry(path)["00406090"].level is None
