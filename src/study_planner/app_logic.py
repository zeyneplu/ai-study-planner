"""Helpers behind the Streamlit app, kept free of Streamlit so they are easy to test."""

from __future__ import annotations

from .config import Settings
from .ingest import Document
from .llm import LLMClient, get_llm
from .planner import StudyPlan

WEEKDAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")


def mode_message(settings: Settings) -> tuple[str, str]:
    """(kind, text) for the banner telling the user whether a real model is in use."""
    if settings.use_mock:
        return (
            "warning",
            "Mock mode: no ANTHROPIC_API_KEY is set, so no AI model is used. Your files are "
            "read and their text is shown, but they cannot be turned into a course. You can "
            "try the app with the built-in demo course instead.",
        )
    return ("caption", f"Live mode: syllabi are parsed by {settings.model} via the Anthropic API.")


def make_llm(settings: Settings) -> LLMClient:
    return get_llm(settings)


def combine_documents(docs: list[Document]) -> str:
    return "\n\n".join(f"=== File: {d.name} ===\n{d.text}" for d in docs)


def plan_rows(plan: StudyPlan) -> list[dict]:
    return [
        {"Date": s.day.isoformat(), "Day": WEEKDAYS[s.day.weekday()], "Topic": s.topic, "Hours": s.hours}
        for s in plan.sessions
    ]
