from pathlib import Path

import pytest

from src.loaders import load_registry, load_registry_rows


def test_missing_registry(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError, match="не найден"):
        load_registry_rows(tmp_path / "registry.csv")


def test_header_only_registry(tmp_path: Path) -> None:
    path = tmp_path / "registry.csv"
    path.write_text("title,issn_print,issn_online,level\n", encoding="utf-8")
    with pytest.raises(ValueError, match="пуст"):
        load_registry_rows(path)


def test_registry_wrong_columns(tmp_path: Path) -> None:
    path = tmp_path / "registry.csv"
    path.write_text(
        "title,issn_print,issn_online,level\nЖурнал,0040-6090\n",
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="строка 2"):
        load_registry(path)


def test_registry_non_number_level(tmp_path: Path) -> None:
    path = tmp_path / "registry.csv"
    path.write_text(
        "title,issn_print,issn_online,level\nЖурнал,0040-6090,,нечисло\n",
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="строка 2"):
        load_registry(path)


def test_registry_level_out_of_range(tmp_path: Path) -> None:
    path = tmp_path / "registry.csv"
    path.write_text(
        "title,issn_print,issn_online,level\nЖурнал,0040-6090,,7\n",
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="строка 2"):
        load_registry(path)


def test_load_registry_single_record(tmp_path: Path) -> None:
    path = tmp_path / "registry.csv"
    path.write_text(
        "title,issn_print,issn_online,level\nЖурнал,0040-6090,0012-365X,\n",
        encoding="utf-8",
    )
    registry = load_registry(path)
    journal = registry["00406090"]
    assert journal.issn_print == "00406090"
    assert journal.issn_online == "0012365X"
    assert journal.level is None
    assert registry["0012365X"] is journal
