"""Save and load quiz progress as JSON, and export a study plan as Markdown.

A progress file holds the course, where it came from (demo or the user's files), the
answer history and the questions already seen. Study-time settings are not saved: the
plan is rebuilt from the course and the availability entered on the page.
"""

from __future__ import annotations

import json
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel, Field, ValidationError

from .adaptive import Answer
from .planner import StudyPlan
from .syllabus import Course

FORMAT = "study-planner-progress"
VERSION = 1
WEEKDAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")

Source = Literal["demo", "files"]


class ProgressFileError(ValueError):
    """The uploaded file is not a valid progress file."""


class _AnswerRecord(BaseModel):
    topic: str
    difficulty: int = Field(ge=1, le=5)
    correct: bool


class _ProgressFile(BaseModel):
    format: str
    version: int
    source: Source
    course: Course
    history: list[_AnswerRecord]
    seen: list[str]


@dataclass(frozen=True)
class Progress:
    course: Course
    history: list[Answer]
    seen: set[str]
    source: Source


def dump_progress(course: Course, history: Iterable[Answer], seen: Iterable[str], *, source: Source) -> str:
    data = {
        "format": FORMAT,
        "version": VERSION,
        "source": source,
        "course": course.model_dump(mode="json"),
        "history": [{"topic": a.topic, "difficulty": a.difficulty, "correct": a.correct} for a in history],
        "seen": sorted(seen),
    }
    return json.dumps(data, indent=2, ensure_ascii=False)


def load_progress(text: str) -> Progress:
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ProgressFileError(f"The progress file is not valid JSON: {exc}") from exc
    if not isinstance(data, dict) or data.get("format") != FORMAT:
        raise ProgressFileError("This is not a study planner progress file.")
    if data.get("version") != VERSION:
        raise ProgressFileError(
            f"This progress file is version {data.get('version')}; this app reads version {VERSION}."
        )
    try:
        parsed = _ProgressFile.model_validate(data)
    except ValidationError as exc:
        raise ProgressFileError(f"The progress file is invalid: {exc}") from exc
    topics = {t.name for t in parsed.course.topics}
    unknown = sorted({r.topic for r in parsed.history} - topics)
    if unknown:
        raise ProgressFileError(f"The progress file has answers for topics not in its course: {unknown}")
    history = [Answer(r.topic, r.difficulty, r.correct) for r in parsed.history]
    return Progress(course=parsed.course, history=history, seen=set(parsed.seen), source=parsed.source)


def _cell(value: object) -> str:
    return str(value).replace("|", "\\|").replace("\n", " ")


def _table(header: list[str], rows: Iterable[Iterable[object]]) -> list[str]:
    lines = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    lines += ["| " + " | ".join(_cell(v) for v in row) + " |" for row in rows]
    return lines


def plan_to_markdown(course: Course, plan: StudyPlan) -> str:
    total = sum(s.hours for s in plan.sessions)
    lines = [f"# Study plan: {course.title}", ""]
    if plan.sessions:
        lines += [f"{len(plan.sessions)} sessions, {total:g} hours, "
                  f"{plan.sessions[0].day.isoformat()} to {plan.sessions[-1].day.isoformat()}.", ""]
    if plan.warnings:
        lines += ["## Warnings", ""] + [f"- {w}" for w in plan.warnings] + [""]
    if course.assessments:
        lines += ["## Assessments", ""]
        lines += _table(["Due", "Assessment", "Covers"],
                        ([a.due.isoformat(), a.title, ", ".join(a.topics)] for a in course.assessments))
        lines.append("")
    lines += ["## Hours by topic", ""]
    lines += _table(["Topic", "Hours"], ([t, f"{h:g}"] for t, h in plan.hours_by_topic().items()))
    lines += ["", "## Sessions", ""]
    lines += _table(["Date", "Day", "Topic", "Hours"],
                    ([s.day.isoformat(), WEEKDAYS[s.day.weekday()], s.topic, f"{s.hours:g}"] for s in plan.sessions))
    return "\n".join(lines) + "\n"
