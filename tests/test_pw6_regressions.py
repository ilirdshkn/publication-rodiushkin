"""Регрессионные тесты ПР №6."""

import asyncio
import hashlib
from pathlib import Path

import httpx
import pandas as pd
import pytest
import respx

from src.client import (
    FOUND,
    NOT_FOUND,
    UNAVAILABLE,
    Retryable,
    WorkResult,
    delay,
    fetch_work,
    parse_response,
)
from src.criteria import Api
from src.memo import PUBLICATIONS, plural, table_rows
from src.storage import connect, file_sha256, load_cached, save_result
from src.verify import (
    CONFIRMED,
    NOT_IN_SERVICE,
    YEAR_MISMATCH,
    confirmed_rows,
    decide,
)

BASE = "http://service.test"
API = Api(
    base_url=BASE,
    mailto="test@example.org",
    timeout=1.0,
    attempts=3,
    backoff=0.0,
    max_wait=0.0,
    concurrency=2,
)
WORK = {
    "DOI": "10.1/a",
    "title": ["Статья"],
    "issued": {"date-parts": [[2025]]},
}


def response(code, **kwargs):
    return httpx.Response(
        code, request=httpx.Request("GET", f"{BASE}/works/10.1/a"), **kwargs
    )


def test_http_statuses_and_retry_after():
    assert parse_response(response(404)) is None
    with pytest.raises(Retryable) as e:
        parse_response(response(429, headers={"Retry-After": "2"}))
    assert e.value.retry_after == 2.0
    with pytest.raises(Retryable):
        parse_response(response(503))
    api = API.model_copy(update={"max_wait": 4.0, "backoff": 0.5})
    assert delay(api, Retryable(429, 2.0), 1) == 2.0
    assert delay(api, Retryable(429, 30.0), 1) == 4.0
    assert [delay(api, None, n) for n in (1, 2, 3, 6)] == [0.5, 1.0, 2.0, 4.0]


@respx.mock
def test_retries_stop_at_attempt_limit_and_return_unavailable():
    route = respx.get(f"{BASE}/works/10.1/a").mock(return_value=response(503))
    api = API.model_copy(update={"attempts": 2})
    with httpx.Client(base_url=BASE) as client:
        result = fetch_work(client, "10.1/a", api)
    assert (result.status, result.attempts, route.call_count) == (
        UNAVAILABLE,
        2,
        2,
    )


@respx.mock
def test_transport_errors_are_retried():
    route = respx.get(f"{BASE}/works/10.1/a").mock(
        side_effect=httpx.ConnectError("offline")
    )
    with httpx.Client(base_url=BASE) as client:
        result = fetch_work(client, "10.1/a", API)
    assert result.status == UNAVAILABLE and route.call_count == API.attempts


def test_async_concurrency_and_input_order(monkeypatch):
    import src.client as module

    async def run():
        active = 0
        peak = 0

        async def handler(request):
            nonlocal active, peak
            active += 1
            peak = max(peak, active)
            await asyncio.sleep(0.01)
            active -= 1
            doi = request.url.path.rsplit("/", 1)[-1]
            if doi == "b":
                return httpx.Response(404)
            return httpx.Response(200, json={"message": {**WORK, "DOI": doi}})

        transport = httpx.MockTransport(handler)

        def make(api):
            return httpx.AsyncClient(
                base_url=api.base_url, transport=transport, timeout=api.timeout
            )

        monkeypatch.setattr(module, "make_async_client", make)
        dois = ["10.1/a", "10.1/b", "10.1/c", "10.1/d"]
        got = await module.fetch_all_async(dois, API)
        assert [r.doi for r in got] == dois
        assert peak <= API.concurrency and peak > 1

    asyncio.run(run())


def test_cache_does_not_store_unavailable(tmp_path: Path):
    db = connect(tmp_path / "cache.db")
    save_result(db, WorkResult("a", FOUND, WORK, 1))
    save_result(db, WorkResult("b", NOT_FOUND, None, 1))
    save_result(db, WorkResult("c", UNAVAILABLE, None, 4))
    found = load_cached(db, ["a", "b", "c"])
    assert set(found) == {"a", "b"} and found["a"].attempts == 0


def test_sha256_is_real_sha256(tmp_path: Path):
    path = tmp_path / "x"
    path.write_bytes(b"publication data")
    assert file_sha256(path) == hashlib.sha256(b"publication data").hexdigest()


def test_decision_checks_year_and_missing_doi():
    good = WorkResult("a", FOUND, WORK, 1)
    wrong = {**WORK, "issued": {"date-parts": [[2024]]}}
    assert decide(good, 2025) == (CONFIRMED, "")
    assert decide(WorkResult("b", FOUND, wrong, 1), 2025)[0] == YEAR_MISMATCH
    assert (
        decide(WorkResult("c", NOT_FOUND, None, 1), 2025)[0] == NOT_IN_SERVICE
    )


def test_only_confirmed_rows_are_retained():
    rows = pd.DataFrame(
        {"doi": ["a", "b"], "staff_id": ["S1", "S2"], "amount": [1, 2]}
    )
    decisions = pd.DataFrame(
        {"doi": ["a", "b"], "decision": [CONFIRMED, NOT_IN_SERVICE]}
    )
    assert confirmed_rows(rows, decisions)["doi"].tolist() == ["a"]


def test_plural_handles_teens_and_compounds():
    assert [
        plural(n, PUBLICATIONS) for n in [1, 2, 5, 11, 14, 21, 22, 111]
    ] == [
        "публикация",
        "публикации",
        "публикаций",
        "публикаций",
        "публикаций",
        "публикация",
        "публикации",
        "публикаций",
    ]


def test_table_uses_actual_paid_not_accrued():
    paid = pd.DataFrame(
        {
            "full_name": ["Иванов"],
            "accrued": [100],
            "capped": [90],
            "paid": [45],
            "publications": [2],
        }
    )
    assert table_rows(paid)[0]["paid"] == "45"
