"""SQLite-кэш ответов и история сверок."""

import hashlib
import json
import sqlite3
from datetime import datetime
from pathlib import Path

import pandas as pd

from src.client import UNAVAILABLE, WorkResult
from src.verify import CONFIRMED

SCHEMA = """
CREATE TABLE IF NOT EXISTS responses (
    doi TEXT PRIMARY KEY,
    status TEXT NOT NULL,
    body TEXT,
    fetched_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    started_at TEXT NOT NULL,
    registry_version TEXT NOT NULL,
    registry_sha256 TEXT NOT NULL,
    config_sha256 TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS decisions (
    run_id INTEGER NOT NULL REFERENCES runs(id),
    doi TEXT NOT NULL,
    decision TEXT NOT NULL,
    reason TEXT NOT NULL,
    PRIMARY KEY (run_id, doi)
);
"""


def now() -> str:
    return datetime.now().astimezone().isoformat(sep=" ", timespec="seconds")


def connect(path: Path) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path)
    db.execute("PRAGMA foreign_keys=ON")
    db.executescript(SCHEMA)
    return db


def save_result(connection: sqlite3.Connection, result: WorkResult) -> None:
    if result.status == UNAVAILABLE:
        return
    body = (
        None
        if result.work is None
        else json.dumps(result.work, ensure_ascii=False)
    )
    with connection:
        connection.execute(
            "INSERT OR REPLACE INTO responses VALUES(?,?,?,?)",
            (result.doi, result.status, body, now()),
        )


def load_cached(
    connection: sqlite3.Connection, dois: list[str]
) -> dict[str, WorkResult]:
    if not dois:
        return {}
    marks = ",".join("?" for _ in dois)
    rows = connection.execute(
        f"SELECT doi,status,body FROM responses WHERE doi IN ({marks})", dois
    ).fetchall()
    return {
        d: WorkResult(d, s, None if b is None else json.loads(b), 0)
        for d, s, b in rows
    }


async def fetch_cached(
    connection: sqlite3.Connection, dois: list[str], api
) -> list[WorkResult]:
    from src.client import fetch_all_async

    cache = load_cached(connection, dois)
    missing = [d for d in dois if d not in cache]
    if missing:
        for result in await fetch_all_async(missing, api):
            save_result(connection, result)
            cache[result.doi] = result
    return [cache[d] for d in dois]


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def start_run(
    connection: sqlite3.Connection,
    registry_version: str,
    registry: Path,
    config: Path,
) -> int:
    with connection:
        cur = connection.execute(
            """INSERT INTO runs(
                started_at, registry_version, registry_sha256, config_sha256
            ) VALUES (?, ?, ?, ?)""",
            (
                now(),
                registry_version,
                file_sha256(registry),
                file_sha256(config),
            ),
        )
    if cur.lastrowid is None:
        raise RuntimeError("не удалось получить ID запуска")
    return cur.lastrowid


def save_decisions(
    connection: sqlite3.Connection, run_id: int, decisions: pd.DataFrame
) -> None:
    rows = decisions[["doi", "decision", "reason"]].itertuples(
        index=False, name=None
    )
    with connection:
        connection.executemany(
            "INSERT OR REPLACE INTO decisions VALUES(?,?,?,?)",
            [(run_id, *r) for r in rows],
        )


def history(connection: sqlite3.Connection) -> pd.DataFrame:
    sql = """
        SELECT
            r.id,
            r.started_at,
            r.registry_version,
            substr(r.registry_sha256, 1, 12) AS registry_sha256,
            substr(r.config_sha256, 1, 12) AS config_sha256,
            sum(d.decision = ?) AS confirmed,
            sum(d.decision <> ?) AS not_confirmed
        FROM runs AS r
        LEFT JOIN decisions AS d ON d.run_id = r.id
        GROUP BY r.id
        ORDER BY r.id
    """
    return pd.read_sql_query(sql, connection, params=(CONFIRMED, CONFIRMED))


def run_info(connection: sqlite3.Connection, run_id: int) -> pd.Series:
    data = pd.read_sql_query(
        "SELECT * FROM runs WHERE id=?", connection, params=(run_id,)
    )
    if data.empty:
        raise ValueError(f"запуск {run_id} не найден")
    return data.iloc[0]


def last_run(connection: sqlite3.Connection) -> int | None:
    row = connection.execute("SELECT max(id) FROM runs").fetchone()
    return None if row[0] is None else int(row[0])


def run_decisions(connection: sqlite3.Connection, run_id: int) -> pd.DataFrame:
    return pd.read_sql_query(
        "SELECT doi,decision,reason FROM decisions WHERE run_id=?",
        connection,
        params=(run_id,),
    )


def compare_runs(
    connection: sqlite3.Connection, first: int, second: int
) -> pd.DataFrame:
    sql = """
        SELECT
            a.doi,
            a.decision AS decision_first,
            b.decision AS decision_second,
            a.reason AS reason_first,
            b.reason AS reason_second
        FROM decisions AS a
        JOIN decisions AS b ON a.doi = b.doi
        WHERE a.run_id = ?
          AND b.run_id = ?
          AND a.decision <> b.decision
        ORDER BY a.doi
    """
    return pd.read_sql_query(sql, connection, params=(first, second))
