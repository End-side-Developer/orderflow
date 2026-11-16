from __future__ import annotations

import pytest

from orderflow_api.core import groq_client
from orderflow_api.core.groq_client import (
    GroqAuthError,
    GroqQuotaError,
    call_groq_json,
    extract_groq_text,
    parse_groq_api_keys,
)


@pytest.fixture(autouse=True)
def fresh_key_pool(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(groq_client, "_key_pool", groq_client._GroqKeyPool())


def _ok(text: str) -> dict[str, object]:
    return {"candidates": [{"content": {"parts": [{"text": text}]}}]}


def _call(model: str = "llama-test") -> str:
    response = call_groq_json(
        api_key="key-a, key-b,key-c",
        model=model,
        prompt="p",
        temperature=0.0,
        request_label="test",
    )
    return extract_groq_text(response)


def test_parse_groq_api_keys_splits_strips_and_dedupes() -> None:
    assert parse_groq_api_keys(" a, b ,,a ") == ["a", "b"]
    assert parse_groq_api_keys("single") == ["single"]
    assert parse_groq_api_keys(None) == []


def test_requests_rotate_round_robin(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(groq_client, "_post_groq_chat", lambda **kw: _ok(kw["api_key"]))

    assert [_call() for _ in range(4)] == ["key-a", "key-b", "key-c", "key-a"]


def test_rate_limited_key_is_skipped_until_retry_after(monkeypatch: pytest.MonkeyPatch) -> None:
    attempted: list[str] = []

    def fake_post(**kw: object) -> dict[str, object]:
        key = str(kw["api_key"])
        attempted.append(key)
        if key == "key-a":
            raise GroqQuotaError("limited", retry_after_seconds=30)
        return _ok(key)

    monkeypatch.setattr(groq_client, "_post_groq_chat", fake_post)

    assert _call() == "key-b"
    assert [_call() for _ in range(3)] == ["key-b", "key-c", "key-b"]
    assert attempted.count("key-a") == 1


def test_rate_limit_only_rests_the_model_that_hit_it(monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_post(**kw: object) -> dict[str, object]:
        if kw["api_key"] == "key-a" and kw["model"] == "big-model":
            raise GroqQuotaError("limited", retry_after_seconds=30)
        return _ok(f"{kw['api_key']}:{kw['model']}")

    monkeypatch.setattr(groq_client, "_post_groq_chat", fake_post)

    assert _call("big-model") == "key-b:big-model"
    # Next call starts at key-b; the one after starts at key-c, then key-a again.
    assert _call("small-model") == "key-b:small-model"
    assert _call("small-model") == "key-c:small-model"
    assert _call("small-model") == "key-a:small-model"


def test_all_keys_rate_limited_reports_soonest_retry(monkeypatch: pytest.MonkeyPatch) -> None:
    retry_after = {"key-a": 30, "key-b": 5, "key-c": 90}

    def fake_post(**kw: object) -> dict[str, object]:
        raise GroqQuotaError("limited", retry_after_seconds=retry_after[str(kw["api_key"])])

    monkeypatch.setattr(groq_client, "_post_groq_chat", fake_post)

    with pytest.raises(GroqQuotaError) as exc_info:
        _call()
    assert exc_info.value.retry_after_seconds == 5

    # While every key is resting, calls fail fast without hitting Groq.
    monkeypatch.setattr(groq_client, "_post_groq_chat", lambda **kw: pytest.fail("should not call"))
    with pytest.raises(GroqQuotaError):
        _call()


def test_rejected_key_falls_through_to_next(monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_post(**kw: object) -> dict[str, object]:
        if kw["api_key"] == "key-a":
            raise GroqAuthError("bad key")
        return _ok(str(kw["api_key"]))

    monkeypatch.setattr(groq_client, "_post_groq_chat", fake_post)

    assert _call() == "key-b"


def test_missing_key_raises_auth_error() -> None:
    with pytest.raises(GroqAuthError):
        call_groq_json(api_key="", prompt="p", temperature=0.0, request_label="test")
