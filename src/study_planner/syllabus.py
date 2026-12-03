"""Extract a structured, validated `Course` from syllabus text using the LLM.

The LLM is asked for JSON matching the `Course` schema. The reply is validated with
pydantic; if it is invalid, the model gets one retry that shows it its reply and the
validation error. Dates and weights are taken from the model as written: nothing is
invented in code.
"""

from __future__ import annotations

import json
import re
from datetime import date
from typing import Literal

from pydantic import BaseModel, Field, ValidationError, model_validator

from .llm import LLMClient

AssessmentKind = Literal["exam", "quiz", "assignment", "project", "other"]


class Topic(BaseModel):
    name: str = Field(min_length=1)
    weight: float = Field(default=1.0, gt=0, description="Relative importance; higher = more study time.")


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


SYSTEM_PROMPT = """You extract structured course information from university syllabi.
Reply with a single JSON object and nothing else. It must match this JSON Schema:

{schema}

Rules:
- topics: the main units of study, in teaching order, 4 to 15 of them. Give each a weight
  (relative importance, e.g. weeks spent or exam emphasis; 1 if unclear).
- assessments: only those with a concrete date in the syllabus, dates as YYYY-MM-DD.
  Their "topics" must use names from your topics list exactly.
- Do not invent information that is not in the syllabus."""

_FENCE = re.compile(r"```(?:json)?\s*(.*?)```", re.DOTALL)


def _extract_json(reply: str) -> str:
    match = _FENCE.search(reply)
    return (match.group(1) if match else reply).strip()


def parse_syllabus(text: str, llm: LLMClient) -> Course:
    """Turn syllabus text into a validated Course, using at most two LLM calls."""
    if not text.strip():
        raise ValueError("Syllabus text is empty.")
    system = SYSTEM_PROMPT.format(schema=json.dumps(Course.model_json_schema()))
    prompt = f"Syllabus:\n<syllabus>\n{text}\n</syllabus>\n\nReturn the course as JSON."

    reply = llm.complete(system=system, prompt=prompt)
    try:
        return Course.model_validate_json(_extract_json(reply))
    except ValidationError as first_error:
        retry_prompt = (
            f"{prompt}\n\nYour previous reply was:\n<reply>\n{reply}\n</reply>\n\n"
            f"It failed validation with this error:\n{first_error}\n\n"
            "Return corrected JSON only."
        )
        reply = llm.complete(system=system, prompt=retry_prompt)
        try:
            return Course.model_validate_json(_extract_json(reply))
        except ValidationError as second_error:
            raise SyllabusParseError(
                f"The model did not return a valid course after a retry: {second_error}"
            ) from second_error
