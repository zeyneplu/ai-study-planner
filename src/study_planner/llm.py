"""LLM access behind one small interface, with an offline mock.

Everything else in the app talks to `LLMClient.complete(system=..., prompt=...)` and
gets text back. `get_llm` picks the real Anthropic client when an API key is set and
the deterministic `MockLLM` otherwise, so the app and its tests run without a key.
"""

from __future__ import annotations

import re
import time
from collections.abc import Callable
from typing import Any, Protocol, TypeVar

from .config import Settings

# Models that accept the server-side refusal fallback with `fallbacks: "default"`.
_FALLBACK_MODELS = {"claude-fable-5-2", "claude-fable-5-1", "claude-opus-5-5", "claude-opus-5", "claude-sonnet-5-5"}
_FALLBACK_BETA = "server-side-fallback-2026-07-01"

DEFAULT_MAX_TOKENS = 16000  # non-streaming requests; enough for a plan or a quiz batch


class LLMError(RuntimeError):
    """The model gave no usable answer: the API call failed, or the reply was a refusal
    or was cut off."""


class LLMClient(Protocol):
    def complete(self, *, system: str, prompt: str) -> str: ...


class MockLLM:
    """Deterministic stand-in: returns queued responses in order, then `default`."""

    def __init__(self, responses: list[str] | None = None, default: str = "[mock LLM reply]"):
        self._queue = list(responses or [])
        self.default = default
        self.calls: list[dict[str, str]] = []

    def complete(self, *, system: str, prompt: str) -> str:
        self.calls.append({"system": system, "prompt": prompt})
        return self._queue.pop(0) if self._queue else self.default


class AnthropicLLM:
    """Calls Claude through the official Anthropic SDK."""

    def __init__(self, *, client: Any, model: str, max_tokens: int = DEFAULT_MAX_TOKENS):
        self._client = client
        self.model = model
        self.max_tokens = max_tokens
        self.usage: list[dict[str, Any]] = []  # one record per API call: tokens and seconds

    def complete(self, *, system: str, prompt: str) -> str:
        request: dict[str, Any] = {
            "model": self.model,
            "max_tokens": self.max_tokens,
            "system": system,
            "messages": [{"role": "user", "content": prompt}],
        }
        import anthropic

        started = time.perf_counter()
        try:
            if self.model in _FALLBACK_MODELS:
                request |= {"betas": [_FALLBACK_BETA], "fallbacks": "default"}
                response = self._client.beta.messages.create(**request)
            else:
                response = self._client.messages.create(**request)
        except anthropic.AuthenticationError as exc:
            raise LLMError("The Anthropic API rejected the API key. Check ANTHROPIC_API_KEY.") from exc
        except anthropic.PermissionDeniedError as exc:
            raise LLMError("This API key is not allowed to use the requested model or feature.") from exc
        except anthropic.NotFoundError as exc:
            raise LLMError(f"The API does not know the model {self.model!r}. Check ANTHROPIC_MODEL.") from exc
        except anthropic.RateLimitError as exc:
            raise LLMError("The API rate limit was reached, even after retries. Try again in a minute.") from exc
        except anthropic.APIStatusError as exc:
            raise LLMError(f"The Anthropic API returned an error (HTTP {exc.status_code}).") from exc
        except anthropic.APIConnectionError as exc:
            raise LLMError("Could not reach the Anthropic API. Check your internet connection.") from exc
        tokens = getattr(response, "usage", None)
        self.usage.append({
            # the model that answered: a server-side fallback may differ from self.model
            "model": getattr(response, "model", None) or self.model,
            "input_tokens": getattr(tokens, "input_tokens", 0) or 0,
            "output_tokens": getattr(tokens, "output_tokens", 0) or 0,
            "seconds": time.perf_counter() - started,
        })

        if response.stop_reason == "refusal":
            details = getattr(response, "stop_details", None)
            category = getattr(details, "category", None) or "unspecified"
            raise LLMError(f"The model refused the request (category: {category}).")
        if response.stop_reason == "max_tokens":
            raise LLMError(f"The reply was cut off at max_tokens={self.max_tokens}.")
        return "".join(block.text for block in response.content if block.type == "text")


def get_llm(settings: Settings) -> LLMClient:
    """Real client when an API key is configured, otherwise the offline mock."""
    if settings.use_mock:
        return MockLLM()
    import anthropic

    client = anthropic.Anthropic(api_key=settings.api_key)
    return AnthropicLLM(client=client, model=settings.model)


T = TypeVar("T")
_FENCE = re.compile(r"```(?:json)?\s*(.*?)```", re.DOTALL)


def extract_json(reply: str) -> str:
    """Return the JSON text of a reply, unwrapping a ```json fenced block if present."""
    match = _FENCE.search(reply)
    return (match.group(1) if match else reply).strip()


def complete_validated(
    llm: LLMClient,
    *,
    system: str,
    prompt: str,
    parse: Callable[[str], T],
    error: type[Exception],
) -> T:
    """Ask the model, parse its reply; on a ValueError (incl. pydantic's ValidationError)
    retry once, showing the model its reply and the error; then raise `error`."""
    reply = llm.complete(system=system, prompt=prompt)
    try:
        return parse(reply)
    except ValueError as first_error:
        retry_prompt = (
            f"{prompt}\n\nYour previous reply was:\n<reply>\n{reply}\n</reply>\n\n"
            f"It failed validation with this error:\n{first_error}\n\nReturn corrected JSON only."
        )
        reply = llm.complete(system=system, prompt=retry_prompt)
        try:
            return parse(reply)
        except ValueError as second_error:
            raise error(f"The model's reply was still invalid after a retry: {second_error}") from second_error
