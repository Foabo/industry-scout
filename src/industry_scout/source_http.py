from __future__ import annotations

import json
from typing import Any

import httpx


class SourceFetchError(RuntimeError):
    pass


def fetch_json(
    url: str,
    method: str | None = None,
    headers: dict[str, str] | None = None,
    timeout: int = 20,
) -> Any:
    try:
        response = httpx.request(method or "GET", url, headers=headers or {}, timeout=timeout)
        response.raise_for_status()
        return response.json()
    except (httpx.HTTPError, json.JSONDecodeError) as exc:
        raise SourceFetchError(f"Failed to fetch {url}: {exc}") from exc


def post_json(url: str, payload: dict[str, Any], headers: dict[str, str] | None = None, timeout: int = 20) -> Any:
    request_headers = {"Content-Type": "application/json", "Accept": "application/json"}
    request_headers.update(headers or {})
    try:
        response = httpx.post(url, json=payload, headers=request_headers, timeout=timeout)
        response.raise_for_status()
        return response.json()
    except (httpx.HTTPError, json.JSONDecodeError) as exc:
        raise SourceFetchError(f"Failed to post {url}: {exc}") from exc
