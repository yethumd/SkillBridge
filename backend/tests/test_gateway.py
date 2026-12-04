import asyncio
import json

import httpx
import pytest
from pydantic import BaseModel

from app.llm import gateway


class Skills(BaseModel):
    skills: list[str]


def _reply(content: str, done_reason: str = "stop") -> httpx.Response:
    return httpx.Response(200, json={"message": {"content": content}, "done_reason": done_reason})


@pytest.fixture
def llm(monkeypatch):
    """Queue of fake LLM responses; records every request sent."""
    queue: list[httpx.Response] = []
    requests: list[dict] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(json.loads(request.content))
        return queue.pop(0)

    async def no_sleep(_attempt: int) -> None:
        return None

    monkeypatch.setattr(gateway, "_client", httpx.AsyncClient(base_url="http://llm.test", transport=httpx.MockTransport(handler)))
    monkeypatch.setattr(gateway, "_semaphore", None)
    monkeypatch.setattr(gateway, "_backoff", no_sleep)
    return queue, requests


def run(coro):
    return asyncio.run(coro)


def test_valid_json_first_try(llm):
    queue, requests = llm
    queue.append(_reply('{"skills": ["React", "AWS"]}'))

    result = run(gateway.call_llm([{"role": "user", "content": "x"}], Skills, task="t"))

    assert result.data.skills == ["React", "AWS"]
    assert result.attempts == 1
    assert requests[0]["format"]["required"] == ["skills"]  # schema sent as structured output
    assert requests[0]["think"] is False


def test_fenced_and_chatty_output_is_parsed(llm):
    queue, _ = llm
    queue.append(_reply('Sure! Here it is:\n```json\n{"skills": ["Go"]}\n```\nHope this helps'))

    assert run(gateway.call_llm([], Skills, task="t")).data.skills == ["Go"]


def test_invalid_output_triggers_repair_prompt(llm):
    queue, requests = llm
    queue.append(_reply('{"skills": "React, AWS"}'))  # wrong type
    queue.append(_reply('{"skills": ["React", "AWS"]}'))

    result = run(gateway.call_llm([{"role": "user", "content": "x"}], Skills, task="t"))

    assert result.attempts == 2
    repair = requests[1]["messages"][-1]["content"]
    assert "schema validation failed" in repair


def test_server_error_is_retried(llm):
    queue, _ = llm
    queue.append(httpx.Response(503))
    queue.append(httpx.Response(524))
    queue.append(_reply('{"skills": []}'))

    assert run(gateway.call_llm([], Skills, task="t")).attempts == 3


def test_truncated_output_retries_with_bigger_budget(llm):
    queue, requests = llm
    queue.append(_reply('{"skills": ["Re', done_reason="length"))
    queue.append(_reply('{"skills": ["React"]}'))

    run(gateway.call_llm([], Skills, task="t", max_output_tokens=100))

    assert requests[1]["options"]["num_predict"] == 200


def test_gives_up_after_max_retries(llm):
    queue, _ = llm
    queue.extend([httpx.Response(500)] * 3)

    with pytest.raises(gateway.LLMError):
        run(gateway.call_llm([], Skills, task="t"))


def test_client_error_is_not_retried(llm):
    queue, requests = llm
    queue.append(httpx.Response(400, text="bad request"))

    with pytest.raises(gateway.LLMError):
        run(gateway.call_llm([], Skills, task="t"))
    assert len(requests) == 1


def test_chaos_bad_json_recovers(llm, monkeypatch):
    monkeypatch.setenv("LLM_CHAOS_MODE", "bad_json")
    queue, _ = llm
    queue.append(_reply('{"skills": ["React"]}'))

    result = run(gateway.call_llm([], Skills, task="t"))
    assert result.attempts == 2


def test_chaos_down_raises(llm, monkeypatch):
    monkeypatch.setenv("LLM_CHAOS_MODE", "down")

    with pytest.raises(gateway.LLMError):
        run(gateway.call_llm([], Skills, task="t"))
