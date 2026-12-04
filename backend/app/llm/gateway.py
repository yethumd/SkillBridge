"""LLM gateway: the only module that talks to gemma4:26b.

Treats the model as an unreliable dependency:
- structured output: the Pydantic model's JSON schema is sent as Ollama's `format`
- every response is parsed (with JSON repair) and validated against that model
- invalid output -> a repair prompt with the validation error is sent on the next attempt
- timeouts, connection errors, 429/5xx/Cloudflare 52x -> retry with exponential backoff
- truncated output (done_reason == "length") -> retry with a larger output budget
- after the last attempt -> LLMError, so the caller can use its rule-based fallback
- LLM_CHAOS_MODE simulates failures for demos and tests
"""

from __future__ import annotations

import asyncio
import json
import logging
import random
import re
import time
from dataclasses import dataclass
from typing import Any, Generic, TypeVar

import httpx
import json_repair
from pydantic import BaseModel, ValidationError

from app.core.config import get_settings

log = logging.getLogger("skillbridge.llm")

M = TypeVar("M", bound=BaseModel)

RETRYABLE_STATUS = {408, 425, 429, 500, 502, 503, 504, 520, 521, 522, 523, 524}

REPAIR_PROMPT = (
    "Your previous answer could not be used: {error}\n"
    "Return ONLY corrected JSON that matches the required schema. No explanations, no markdown."
)


class LLMError(Exception):
    """The LLM could not produce a valid result after all attempts."""


class _RetryableError(Exception):
    pass


@dataclass
class LLMResult(Generic[M]):
    data: M
    attempts: int
    seconds: float


_client: httpx.AsyncClient | None = None
_semaphore: asyncio.Semaphore | None = None


def _get_client() -> httpx.AsyncClient:
    global _client
    if _client is None:
        settings = get_settings()
        _client = httpx.AsyncClient(
            base_url=settings.llm_base_url.rstrip("/"),
            timeout=httpx.Timeout(settings.llm_timeout_seconds, connect=10.0),
            headers={"User-Agent": "SkillBridge/0.1"},
        )
    return _client


def _get_semaphore() -> asyncio.Semaphore:
    global _semaphore
    if _semaphore is None:
        _semaphore = asyncio.Semaphore(get_settings().llm_max_concurrency)
    return _semaphore


async def _backoff(attempt: int) -> None:
    await asyncio.sleep(min(2 ** (attempt - 1), 8) + random.uniform(0, 0.5))


def parse_json_object(content: str) -> dict[str, Any]:
    """Parse model output into a dict, tolerating fences, extra text and small JSON errors."""
    text = content.strip()
    try:
        value = json.loads(text)
    except json.JSONDecodeError:
        text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text, flags=re.IGNORECASE)
        start, end = text.find("{"), text.rfind("}")
        if start != -1 and end > start:
            text = text[start : end + 1]
        value = json_repair.loads(text)
    if not isinstance(value, dict) or not value:
        raise ValueError("response is not a JSON object")
    return value


def _short_error(err: Exception) -> str:
    if isinstance(err, ValidationError):
        parts = [f"{'.'.join(str(p) for p in e['loc'])}: {e['msg']}" for e in err.errors()[:5]]
        return "schema validation failed (" + "; ".join(parts) + ")"
    return str(err)[:300]


async def _chat(
    messages: list[dict[str, str]],
    schema: type[BaseModel],
    *,
    think: bool,
    temperature: float,
    max_output_tokens: int,
    attempt: int,
) -> tuple[str, str]:
    """One HTTP call to Ollama /api/chat. Returns (content, done_reason)."""
    settings = get_settings()

    chaos = settings.llm_chaos_mode
    if chaos == "down":
        raise _RetryableError("chaos mode: LLM endpoint unreachable")
    if chaos == "timeout":
        await asyncio.sleep(1)
        raise _RetryableError("chaos mode: request timed out")
    if chaos == "bad_json" and attempt == 1:
        return 'Sure! Here is the result: {"skills": [ {"name": "React", ', "stop"

    payload = {
        "model": settings.llm_model,
        "messages": messages,
        "stream": False,
        "think": think,
        "format": schema.model_json_schema(),
        "options": {"temperature": temperature, "num_predict": max_output_tokens},
    }
    try:
        resp = await _get_client().post("/api/chat", json=payload)
    except httpx.TimeoutException as e:
        raise _RetryableError(f"timeout after {settings.llm_timeout_seconds}s") from e
    except httpx.TransportError as e:
        raise _RetryableError(f"connection error: {e.__class__.__name__}") from e

    if resp.status_code in RETRYABLE_STATUS:
        raise _RetryableError(f"HTTP {resp.status_code}")
    if resp.status_code >= 400:
        raise LLMError(f"HTTP {resp.status_code}: {resp.text[:200]}")

    try:
        body = resp.json()
    except ValueError as e:
        raise _RetryableError("endpoint returned non-JSON body") from e
    content = (body.get("message") or {}).get("content") or ""
    return content, body.get("done_reason") or "stop"


async def call_llm(
    messages: list[dict[str, str]],
    schema: type[M],
    *,
    task: str,
    think: bool = False,
    temperature: float = 0.0,
    max_output_tokens: int = 4096,
) -> LLMResult[M]:
    """Call the LLM and return a validated instance of `schema`, or raise LLMError."""
    settings = get_settings()
    conversation = list(messages)
    last_error = "no attempts made"
    started = time.perf_counter()

    async with _get_semaphore():
        for attempt in range(1, settings.llm_max_retries + 1):
            t0 = time.perf_counter()
            try:
                content, done_reason = await _chat(
                    conversation,
                    schema,
                    think=think,
                    temperature=temperature,
                    max_output_tokens=max_output_tokens,
                    attempt=attempt,
                )
            except _RetryableError as e:
                last_error = str(e)
                log.warning("[LLM] %s attempt %d failed: %s", task, attempt, last_error)
                if attempt < settings.llm_max_retries:
                    await _backoff(attempt)
                continue

            if done_reason == "length":
                last_error = "output was cut off (token limit)"
                max_output_tokens *= 2
                log.warning("[LLM] %s attempt %d: %s, retrying with %d tokens", task, attempt, last_error, max_output_tokens)
                continue

            try:
                data = schema.model_validate(parse_json_object(content))
            except (ValueError, ValidationError) as e:
                last_error = _short_error(e)
                log.warning("[LLM] %s attempt %d invalid output: %s", task, attempt, last_error)
                conversation = [
                    *messages,
                    {"role": "assistant", "content": content[:4000]},
                    {"role": "user", "content": REPAIR_PROMPT.format(error=last_error)},
                ]
                continue

            elapsed = time.perf_counter() - started
            log.info("[LLM] %s attempt %d OK (%.1fs, total %.1fs)", task, attempt, time.perf_counter() - t0, elapsed)
            return LLMResult(data=data, attempts=attempt, seconds=elapsed)

    log.error("[LLM] %s failed after %d attempts: %s", task, settings.llm_max_retries, last_error)
    raise LLMError(f"{task}: {last_error}")


async def ping() -> bool:
    """True if the LLM endpoint is reachable and serves the configured model."""
    settings = get_settings()
    if settings.llm_chaos_mode == "down":
        return False
    try:
        resp = await _get_client().get("/api/tags", timeout=5.0)
        resp.raise_for_status()
        names = {m.get("name") for m in resp.json().get("models", [])}
        return settings.llm_model in names
    except (httpx.HTTPError, ValueError):
        return False
