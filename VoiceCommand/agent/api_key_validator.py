"""API 키 검증용 최소 HTTP 클라이언트.

설정 화면의 '검증' 버튼은 이 모듈만 사용한다. openai/anthropic SDK와 그
네이티브 의존성(pydantic_core, httpx2 등)을 불러오지 않으므로, 첫 호출 때
SDK를 백그라운드 스레드에서 초기화하며 생길 수 있는 크래시를 피한다.

이 모듈은 GUI를 건드리지 않는다. 호출자는 데몬 스레드에서 실행하고 결과만
GUI 스레드로 넘긴다.
"""
from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from typing import Callable

from agent.provider_config import _PROVIDER_CONFIG

REQUEST_TIMEOUT_SECONDS = 10.0
_DEFAULT_OPENAI_BASE_URL = "https://api.openai.com/v1"
_ANTHROPIC_BASE_URL = "https://api.anthropic.com/v1"
_MAX_ERROR_BYTES = 65536


@dataclass(frozen=True)
class ValidationOutcome:
    """kind: ok | missing_model | invalid_key | model_not_found | network_error | http_error."""

    kind: str
    detail: str = ""
    model: str = ""


def _openai_base_url(provider: str, base_url: str, custom: bool) -> str:
    if custom:
        return base_url
    if provider == "openai":
        return _DEFAULT_OPENAI_BASE_URL
    config = _PROVIDER_CONFIG.get(provider, {})
    return config.get("base_url") or _DEFAULT_OPENAI_BASE_URL


def _build_request(
    provider: str, api_key: str, model: str, base_url: str, custom: bool
) -> tuple[str, dict[str, str], dict]:
    if provider == "anthropic" and not custom:
        url = _ANTHROPIC_BASE_URL.rstrip("/") + "/messages"
        headers = {
            "content-type": "application/json",
            "x-api-key": api_key,
            "anthropic-version": "2023-06-01",
        }
        body = {
            "model": model,
            "max_tokens": 1,
            "messages": [{"role": "user", "content": "hi"}],
        }
        return url, headers, body

    url = _openai_base_url(provider, base_url, custom).rstrip("/") + "/chat/completions"
    headers = {
        "content-type": "application/json",
        "authorization": f"Bearer {api_key or 'not-needed'}",
    }
    if provider == "openrouter" and not custom:
        headers["HTTP-Referer"] = "https://github.com/Ari-Assistant"
        headers["X-Title"] = "Ari Voice Assistant"
    body = {
        "model": model,
        "max_tokens": 5,
        "messages": [{"role": "user", "content": "hi"}],
    }
    return url, headers, body


def _post(
    url: str,
    body: dict,
    headers: dict[str, str],
    opener: Callable[..., object],
) -> tuple[int, bytes]:
    request = urllib.request.Request(
        url,
        data=json.dumps(body).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    try:
        with opener(request, timeout=REQUEST_TIMEOUT_SECONDS) as response:
            status = int(getattr(response, "status", 0) or 0)
            return status, response.read(_MAX_ERROR_BYTES)
    except urllib.error.HTTPError as exc:
        try:
            payload = exc.read(_MAX_ERROR_BYTES)
        except Exception:
            payload = b""
        return int(exc.code), payload


def _error_message(payload: bytes) -> str:
    try:
        data = json.loads(payload.decode("utf-8", "replace"))
    except ValueError:
        return ""
    if not isinstance(data, dict):
        return ""
    error = data.get("error")
    if isinstance(error, dict):
        message = error.get("message")
        if isinstance(message, str):
            return message
    if isinstance(error, str):
        return error
    message = data.get("message")
    return message if isinstance(message, str) else ""


def _looks_like_invalid_key(detail: str) -> bool:
    lowered = detail.lower()
    key_words = ("api key", "api_key", "apikey", "unauthorized")
    return any(word in lowered for word in key_words) and any(
        word in lowered for word in ("invalid", "not valid", "incorrect", "wrong", "missing")
    )


def _looks_like_missing_model(detail: str) -> bool:
    lowered = detail.lower()
    return any(
        marker in lowered
        for marker in ("model_not_found", "model not found", "does not exist", "no such model")
    )


def validate_provider_key(
    provider: str,
    api_key: str,
    model: str,
    *,
    base_url: str = "",
    custom: bool = False,
    opener: Callable[..., object] | None = None,
) -> ValidationOutcome:
    """제공자에 실제 요청을 한 번 보내 키와 모델을 확인한다. 예외를 밖으로 던지지 않는다."""
    model = (model or "").strip()
    if not model:
        return ValidationOutcome("missing_model")

    url, headers, body = _build_request(provider, api_key, model, base_url, custom)
    if urllib.parse.urlsplit(url).scheme.lower() not in {"http", "https"}:
        return ValidationOutcome("network_error", "unsupported URL scheme", model)
    # 기본 오프너는 호출 지점에서 바로 부르지 않는다(B310). URL은 사용자가 지정한 제공자 주소다.
    default_opener = urllib.request.urlopen  # nosec B310
    try:
        status, payload = _post(url, body, headers, opener or default_opener)
    except Exception as exc:
        return ValidationOutcome("network_error", str(exc), model)

    detail = _error_message(payload)
    if 200 <= status < 300:
        return ValidationOutcome("ok", "", model)
    if status in (401, 403):
        return ValidationOutcome("invalid_key", detail, model)
    if status == 404 or _looks_like_missing_model(detail):
        return ValidationOutcome("model_not_found", detail, model)
    if status == 400 and _looks_like_invalid_key(detail):
        return ValidationOutcome("invalid_key", detail, model)
    return ValidationOutcome("http_error", f"{status} {detail}".strip(), model)
