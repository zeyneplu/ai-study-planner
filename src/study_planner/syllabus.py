"""Extract a structured, validated `Course` from syllabus text using the LLM.

The LLM is asked for JSON matching the `Course` schema. The reply is validated with
pydantic; if it is invalid, the model gets one retry that shows it its reply and the
validation error. Dates and weights are taken from the model as written: nothing is
invented in code.
"""

from __future__ import annotations

import json
from datetime import date
from typing import Literal

from pydantic import BaseModel, Field, model_validator

from .llm import LLMClient, complete_validated, extract_json

AssessmentKind = Literal["exam", "quiz", "assignment", "project", "other"]


class Topic(BaseModel):
    name: str = Field(min_length=1)
    weight: float = Field(default=1.0, gt=0, description="Relative importance; higher = more study time.")
    readings: list[str] = Field(
        default_factory=list,
        description="Chapters or sections of the student's reference textbook that cover this topic.",
    )


class Assessment(BaseModel):
    title: str = Field(min_length=1)
    kind: AssessmentKind
    due: date
    weight: float | None = Field(default=None, ge=0, description="Share of the final grade in percent, if stated.")
    topics: list[str] = Field(default_factory=list, description="Names of course topics this assessment covers.")


class Course(BaseModel):
    title: str = Field(min_length=1)
    topics: list[Topic] = Field(min_length=1)
    assessments: list[Assessment] = Field(default_factory=list)

    @model_validator(mode="after")
    def _check_topic_names(self) -> Course:
        canonical: dict[str, str] = {}
        for topic in self.topics:
            key = topic.name.strip().casefold()
            if key in canonical:
                raise ValueError(f"Duplicate topic name: {topic.name!r}")
            canonical[key] = topic.name
        for assessment in self.assessments:
            unknown = [t for t in assessment.topics if t.strip().casefold() not in canonical]
            if unknown:
                raise ValueError(
                    f"Assessment {assessment.title!r} refers to unknown topics {unknown}; "
                    f"known topics: {list(canonical.values())}"
                )
            assessment.topics = [canonical[t.strip().casefold()] for t in assessment.topics]
        return self


class SyllabusParseError(ValueError):
    """The LLM did not produce a valid Course, even after a retry."""


# About 50,000 tokens. Larger inputs are refused instead of silently truncated or billed.
MAX_INPUT_CHARS = 200_000

PROMPT_VERSION = "syllabus-v3"  # change whenever SYSTEM_PROMPT or the Course schema changes

SYSTEM_PROMPT = """You extract structured course information from university syllabi.
Reply with a single JSON object and nothing else. It must match this JSON Schema:

{schema}

Rules:
- topics: the main units of study, in teaching order, 4 to 15 of them. Give each a weight
  (relative importance, e.g. weeks spent or exam emphasis; 1 if unclear). A topic must
  have content the student has to study: leave out purely administrative or overview
  sessions (course introduction and logistics, review days, exam or assignment
  discussion days).
- assessments: only those with a concrete date in the syllabus, dates as YYYY-MM-DD.
  Their "topics" must use names from your topics list exactly.
- Do not invent information that is not in the syllabus."""

def parse_syllabus(text: str, llm: LLMClient, *, reference: str | None = None) -> Course:
    """Turn syllabus text into a validated Course, using at most two LLM calls.

    `reference` names the textbook (and edition) the student uses; the model is then
    asked for matching chapters per topic. These come from the model's memory of the
    book, not from the syllabus, so the app labels them as suggestions to check.
    """
    if not text.strip():
        raise ValueError("Syllabus text is empty.")
    if len(text) > MAX_INPUT_CHARS:
        raise ValueError(
            f"The course text is too long to send in one go ({len(text):,} characters; the limit is "
            f"{MAX_INPUT_CHARS:,}). Upload the syllabus on its own, without slides or textbook chapters."
        )
    system = SYSTEM_PROMPT.format(schema=json.dumps(Course.model_json_schema()))
    if reference and reference.strip():
        readings = (
            "Choose the topics from the syllabus alone, exactly as you would without a textbook; "
            "do not split or merge topics to fit the book's chapters. Then: "
            f"the student studies from this textbook: {reference.strip()}. For each topic, fill "
            "`readings` with the chapters or sections of that exact edition that cover it "
            '(for example "Ch. 3.1-3.4"). Leave `readings` empty for a topic if you are not '
            "sure where that edition covers it."
        )
    else:
        readings = "Leave every topic's `readings` empty unless the syllabus itself lists readings for it."
    prompt = f"Syllabus:\n<syllabus>\n{text}\n</syllabus>\n\n{readings}\n\nReturn the course as JSON."

    return complete_validated(
        llm,
        system=system,
        prompt=prompt,
        parse=lambda reply: Course.model_validate_json(extract_json(reply)),
        error=SyllabusParseError,
    )
