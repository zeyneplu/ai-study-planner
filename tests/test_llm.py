"""Tests for the LLM layer. No test touches the network or needs an API key.

AnthropicLLM is tested against a small fake of the SDK client: the Anthropic API is
external and paid, so the fake stands in for it, and the assertions are on what our
code sends and how it reads replies, not on the fake itself.
"""

from types import SimpleNamespace

import pytest

from study_planner.config import Settings
from study_planner.llm import AnthropicLLM, LLMError, MockLLM, get_llm


# --- MockLLM --------------------------------------------------------------------


def test_mock_returns_queued_responses_in_order_then_default():
    llm = MockLLM(responses=["first", "second"], default="fallback")
    assert llm.complete(system="s", prompt="a") == "first"
    assert llm.complete(system="s", prompt="b") == "second"
    assert llm.complete(system="s", prompt="c") == "fallback"


def test_mock_records_every_call():
    llm = MockLLM()
    llm.complete(system="You plan studies.", prompt="Make a plan")
    assert llm.calls == [{"system": "You plan studies.", "prompt": "Make a plan"}]


def test_mock_default_reply_is_deterministic():
    assert MockLLM().complete(system="s", prompt="p") == MockLLM().complete(system="s", prompt="p")


# --- AnthropicLLM ---------------------------------------------------------------


def _reply(*blocks, stop_reason="end_turn"):
    return SimpleNamespace(content=list(blocks), stop_reason=stop_reason, stop_details=None)


def _text(t):
    return SimpleNamespace(type="text", text=t)


class FakeClient:
    """Records keyword arguments sent to messages.create and returns a canned reply."""

    def __init__(self, reply):
        self.sent = []
        self._reply = reply
        create = lambda **kwargs: (self.sent.append(kwargs), self._reply)[1]  # noqa: E731
        self.messages = SimpleNamespace(create=create)
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=create))


def test_anthropic_sends_model_system_and_prompt():
    client = FakeClient(_reply(_text("ok")))
    AnthropicLLM(client=client, model="claude-opus-5-5").complete(
        system="You plan studies.", prompt="Make a plan"
    )
    sent = client.sent[0]
    assert sent["model"] == "claude-opus-5-5"
    assert sent["system"] == "You plan studies."
    assert sent["messages"] == [{"role": "user", "content": "Make a plan"}]
    assert sent["max_tokens"] > 0


def test_anthropic_joins_text_blocks_and_skips_thinking():
    thinking = SimpleNamespace(type="thinking", thinking="")
    client = FakeClient(_reply(thinking, _text("Week 1: "), _text("Graphs")))
    out = AnthropicLLM(client=client, model="claude-opus-5-5").complete(system="s", prompt="p")
    assert out == "Week 1: Graphs"


def test_anthropic_enables_refusal_fallback_for_supported_model():
    client = FakeClient(_reply(_text("ok")))
    AnthropicLLM(client=client, model="claude-opus-5-5").complete(system="s", prompt="p")
    assert client.sent[0]["fallbacks"] == "default"
    assert client.sent[0]["betas"] == ["server-side-fallback-2026-07-01"]


def test_anthropic_omits_fallback_for_other_models():
    client = FakeClient(_reply(_text("ok")))
    AnthropicLLM(client=client, model="claude-haiku-5-5").complete(system="s", prompt="p")
    assert "fallbacks" not in client.sent[0]
    assert "betas" not in client.sent[0]


def test_anthropic_raises_on_refusal():
    reply = _reply(stop_reason="refusal")
    reply.stop_details = SimpleNamespace(category="cyber", explanation="declined")
    with pytest.raises(LLMError, match="refus"):
        AnthropicLLM(client=FakeClient(reply), model="claude-opus-5-5").complete(
            system="s", prompt="p"
        )


def test_anthropic_raises_when_output_is_cut_off():
    reply = _reply(_text("Week 1: Gra"), stop_reason="max_tokens")
    with pytest.raises(LLMError, match="max_tokens"):
        AnthropicLLM(client=FakeClient(reply), model="claude-opus-5-5").complete(
            system="s", prompt="p"
        )


# --- get_llm --------------------------------------------------------------------


def test_get_llm_uses_mock_without_api_key():
    assert isinstance(get_llm(Settings(api_key=None)), MockLLM)


def test_get_llm_uses_anthropic_with_api_key():
    llm = get_llm(Settings(api_key="sk-test", model="claude-opus-5-5"))
    assert isinstance(llm, AnthropicLLM)
    assert llm.model == "claude-opus-5-5"


# --- review fixes: API failures and the serving model ------------------------------


def _raising_client(exc):
    def create(**kwargs):
        raise exc
    return SimpleNamespace(messages=SimpleNamespace(create=create), beta=SimpleNamespace(messages=SimpleNamespace(create=create)))


def _api_errors():
    import anthropic
    import httpx2

    request = httpx2.Request("POST", "https://api.anthropic.com/v1/messages")
    def status(cls, code):
        return cls("boom", response=httpx2.Response(code, request=request), body=None)
    return [
        (status(anthropic.AuthenticationError, 401), "key"),
        (status(anthropic.RateLimitError, 429), "rate"),
        (status(anthropic.NotFoundError, 404), "model"),
        (anthropic.APIConnectionError(message="down", request=request), "reach"),
        (status(anthropic.InternalServerError, 500), "500"),
    ]


@pytest.mark.parametrize("exc, hint", _api_errors())
def test_api_failures_become_llm_errors_with_a_readable_reason(exc, hint):
    llm = AnthropicLLM(client=_raising_client(exc), model="claude-opus-5-5")
    with pytest.raises(LLMError, match=hint):
        llm.complete(system="s", prompt="p")


def test_other_exceptions_are_not_swallowed():
    llm = AnthropicLLM(client=_raising_client(KeyError("bug")), model="claude-opus-5-5")
    with pytest.raises(KeyError):
        llm.complete(system="s", prompt="p")


def test_usage_records_the_model_that_actually_answered():
    reply = _reply(_text("ok"))
    reply.model = "claude-opus-5"           # a server-side fallback answered
    reply.usage = SimpleNamespace(input_tokens=5, output_tokens=7)
    llm = AnthropicLLM(client=FakeClient(reply), model="claude-opus-5-5")
    llm.complete(system="s", prompt="p")
    assert llm.usage[0]["model"] == "claude-opus-5"
