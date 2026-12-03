"""LLM access behind one small interface, with an offline mock.

Everything else in the app talks to `LLMClient.complete(system=..., prompt=...)` and
gets text back. `get_llm` picks the real Anthropic client when an API key is set and
the deterministic `MockLLM` otherwise, so the app and its tests run without a key.
"""

from __future__ import annotations

from typing import Any, Protocol

from .config import Settings

# Models that accept the server-side refusal fallback with `fallbacks: "default"`.
_FALLBACK_MODELS = {"claude-fable-5-2", "claude-fable-5-1", "claude-opus-5-5", "claude-opus-5", "claude-sonnet-5-5"}
_FALLBACK_BETA = "server-side-fallback-2026-07-01"

DEFAULT_MAX_TOKENS = 16000  # non-streaming requests; enough for a plan or a quiz batch


class LLMError(RuntimeError):
    """The model returned no usable answer (refusal, truncated output)."""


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

    def complete(self, *, system: str, prompt: str) -> str:
        request: dict[str, Any] = {
            "model": self.model,
            "max_tokens": self.max_tokens,
            "system": system,
            "messages": [{"role": "user", "content": prompt}],
        }
        if self.model in _FALLBACK_MODELS:
            request |= {"betas": [_FALLBACK_BETA], "fallbacks": "default"}
            response = self._client.beta.messages.create(**request)
        else:
            response = self._client.messages.create(**request)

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
