"""HTTP-клиент сервиса Crossref-подобных метаданных."""

import asyncio
import os
from dataclasses import dataclass
from typing import Any

import httpx
from tenacity import (
    AsyncRetrying,
    RetryCallState,
    Retrying,
    retry_if_exception_type,
    stop_after_attempt,
)

from src.criteria import Api

FOUND = "found"
NOT_FOUND = "not_found"
UNAVAILABLE = "unavailable"
MAILTO = "PUBLICATIONS_MAILTO"


@dataclass
class WorkResult:
    doi: str
    status: str
    work: dict[str, Any] | None = None
    attempts: int = 0


class Retryable(Exception):
    def __init__(self, code: int, retry_after: float | None) -> None:
        super().__init__(f"сервис ответил {code}")
        self.code = code
        self.retry_after = retry_after


RETRY_ON = (Retryable, httpx.TransportError)


def headers(api: Api) -> dict[str, str]:
    mailto = os.environ.get(MAILTO, api.mailto)
    return {"User-Agent": f"publications/0.1 (mailto:{mailto})"}


def make_client(api: Api) -> httpx.Client:
    return httpx.Client(
        base_url=api.base_url, timeout=api.timeout, headers=headers(api)
    )


def make_async_client(api: Api) -> httpx.AsyncClient:
    return httpx.AsyncClient(
        base_url=api.base_url, timeout=api.timeout, headers=headers(api)
    )


def retry_after(response: httpx.Response) -> float | None:
    try:
        return float(response.headers["Retry-After"])
    except (KeyError, TypeError, ValueError):
        return None


def parse_response(response: httpx.Response) -> dict[str, Any] | None:
    if response.status_code == 404:
        return None
    if response.status_code == 429 or response.status_code >= 500:
        raise Retryable(response.status_code, retry_after(response))
    response.raise_for_status()
    payload = response.json()
    message = payload.get("message") if isinstance(payload, dict) else None
    if not isinstance(message, dict):
        raise TypeError("в ответе отсутствует объект message")
    return message


def delay(api: Api, error: BaseException | None, attempt: int) -> float:
    if isinstance(error, Retryable) and error.retry_after is not None:
        return min(error.retry_after, api.max_wait)
    return min(api.backoff * 2 ** max(0, attempt - 1), api.max_wait)


def retry_options(api: Api) -> dict[str, Any]:
    def wait(state: RetryCallState) -> float:
        error = state.outcome.exception() if state.outcome else None
        return delay(api, error, state.attempt_number)

    return {
        "stop": stop_after_attempt(api.attempts),
        "wait": wait,
        "retry": retry_if_exception_type(RETRY_ON),
        "reraise": True,
    }


def fetch_work(client: httpx.Client, doi: str, api: Api) -> WorkResult:
    attempts = 0
    try:
        for attempt in Retrying(**retry_options(api)):
            with attempt:
                attempts = attempt.retry_state.attempt_number
                work = parse_response(client.get(f"/works/{doi}"))
                return WorkResult(
                    doi, NOT_FOUND if work is None else FOUND, work, attempts
                )
    except RETRY_ON:
        return WorkResult(doi, UNAVAILABLE, None, attempts)
    return WorkResult(doi, UNAVAILABLE, None, attempts)


def fetch_all(dois: list[str], api: Api) -> list[WorkResult]:
    with make_client(api) as client:
        return [fetch_work(client, d, api) for d in dois]


async def fetch_work_async(
    client: httpx.AsyncClient, doi: str, api: Api, limit: asyncio.Semaphore
) -> WorkResult:
    attempts = 0
    try:
        async for attempt in AsyncRetrying(**retry_options(api)):
            async with attempt:
                attempts = attempt.retry_state.attempt_number
                work = parse_response(await client.get(f"/works/{doi}"))
                return WorkResult(
                    doi, NOT_FOUND if work is None else FOUND, work, attempts
                )
    except RETRY_ON:
        return WorkResult(doi, UNAVAILABLE, None, attempts)
    return WorkResult(doi, UNAVAILABLE, None, attempts)


async def fetch_all_async(dois: list[str], api: Api) -> list[WorkResult]:
    semaphore = asyncio.Semaphore(api.concurrency)
    async with make_async_client(api) as client:

        async def one(doi: str) -> WorkResult:
            async with semaphore:
                return await fetch_work_async(client, doi, api, semaphore)

        return list(await asyncio.gather(*(one(doi) for doi in dois)))


def service_available(api: Api) -> bool:
    try:
        with make_client(api) as client:
            return client.get("/works", params={"rows": 0}).is_success
    except httpx.TransportError:
        return False
