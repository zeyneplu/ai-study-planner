"""Helpers behind the Streamlit app, kept free of Streamlit so they are easy to test."""

from __future__ import annotations

from datetime import time

from .calendar_export import plan_to_ics
from .config import Settings
from .ingest import Document
from .llm import LLMClient, get_llm
from .planner import StudyPlan
from .syllabus import Course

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


def estimate_input(text: str, model: str) -> tuple[int, float | None]:
    """Rough size of a request before it is sent: (tokens, input cost in USD or None if
    the model's price is unknown). Uses about four characters per token; the reply and any
    retry add to the real cost."""
    from .evals import PRICES

    tokens = len(text) // 4
    price = PRICES.get(model)
    return tokens, (round(tokens / 1e6 * price[0], 4) if price else None)


def calendar_file(course: Course, plan: StudyPlan, start: time) -> str:
    """The plan as .ics text, with every day's sessions starting at `start`."""
    return plan_to_ics(course, plan, {day: start for day in range(7)})


GOOGLE_IMPORT_STEPS = """**Put it in Google Calendar as its own calendar** (so you can switch it on and off):

1. Open Google Calendar on a computer. Click the gear icon, then **Settings**.
2. Under **Add calendar**, choose **Create new calendar**, name it after the course
   (e.g. "Study: CS 4365") and create it.
3. Go to **Import & export**, select the downloaded file, choose the new calendar under
   *Add to calendar*, and click **Import**.
4. The calendar appears under **My calendars**: its checkbox shows or hides the whole plan.

If the plan changes, delete that calendar and import the new file into a fresh one.
Apple Calendar and Outlook can import the same file."""
