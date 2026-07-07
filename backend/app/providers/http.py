"""Shared HTTP helper: an httpx.AsyncClient with retry/timeout policy.

External APIs (Twelve Labs, OpenAI) are wrapped so transient failures
(timeouts, 429, 5xx) retry with exponential backoff and clear errors surface.
"""
from __future__ import annotations

import httpx
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)


class ExternalAPIError(RuntimeError):
    """Raised when an external provider call fails after retries."""


def make_client(base_url: str, timeout_s: float, headers: dict[str, str] | None = None) -> httpx.AsyncClient:
    return httpx.AsyncClient(
        base_url=base_url,
        timeout=httpx.Timeout(timeout_s),
        headers=headers or {},
    )


_RETRYABLE = (httpx.TimeoutException, httpx.TransportError)


def with_retries(max_attempts: int):
    """Decorator applying exponential backoff to an async provider call."""

    return retry(
        reraise=True,
        stop=stop_after_attempt(max_attempts),
        wait=wait_exponential(multiplier=1, min=2, max=16),
        retry=retry_if_exception_type(_RETRYABLE),
    )


def raise_for_status(resp: httpx.Response, provider: str) -> None:
    if resp.status_code >= 400:
        raise ExternalAPIError(
            f"{provider} API error {resp.status_code}: {resp.text[:500]}"
        )
