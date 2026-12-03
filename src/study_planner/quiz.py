"""Generate multiple-choice questions for one topic at a given difficulty (1-5).

The model writes the questions as JSON; our code validates them, stamps the requested
topic and difficulty on each, and shuffles the options deterministically, because
models tend to put the correct answer first.
"""

from __future__ import annotations

import json
import random
import zlib

from pydantic import BaseModel, Field, field_validator

from .llm import LLMClient, complete_validated, extract_json

MIN_DIFFICULTY, MAX_DIFFICULTY = 1, 5
MAX_QUESTIONS = 10

DIFFICULTY_RUBRIC = {
    1: "Recall: a definition or basic fact stated directly in course material.",
    2: "Understanding: explain or recognise a concept in slightly different words.",
    3: "Application: apply a concept to a small, concrete example.",
    4: "Analysis: compare approaches, trace an algorithm, or find the error in a step.",
    5: "Evaluation: multi-step reasoning, edge cases, or choosing the best approach under constraints.",
}


class QuestionContent(BaseModel):
    prompt: str = Field(min_length=1)
    options: list[str] = Field(min_length=4, max_length=4)
    answer_index: int = Field(ge=0, le=3)
    explanation: str = Field(min_length=1)

    @field_validator("options")
    @classmethod
    def _distinct_options(cls, options: list[str]) -> list[str]:
        seen = set()
        for option in options:
            key = option.strip().casefold()
            if not key:
                raise ValueError("Options must not be empty")
            if key in seen:
                raise ValueError(f"Duplicate option: {option!r}")
            seen.add(key)
        return options


class Question(QuestionContent):
    topic: str = Field(min_length=1)
    difficulty: int = Field(ge=MIN_DIFFICULTY, le=MAX_DIFFICULTY)


class _Reply(BaseModel):
    questions: list[QuestionContent]


class QuizGenerationError(ValueError):
    """The LLM did not produce valid questions, even after a retry."""


SYSTEM_PROMPT = """You write multiple-choice quiz questions for university students.
Reply with a single JSON object and nothing else, matching this JSON Schema:

{schema}

Each question has exactly 4 distinct options and one correct answer (answer_index,
0-based). Wrong options must be plausible. The explanation says why the answer is right.
Write questions that test understanding of the topic, not trivia about the course."""

def _shuffled(content: QuestionContent, topic: str, difficulty: int) -> Question:
    rng = random.Random(zlib.crc32(content.prompt.encode()))
    order = list(range(len(content.options)))
    rng.shuffle(order)
    return Question(
        topic=topic,
        difficulty=difficulty,
        prompt=content.prompt,
        options=[content.options[i] for i in order],
        answer_index=order.index(content.answer_index),
        explanation=content.explanation,
    )


def _parse(reply: str, n: int) -> list[QuestionContent]:
    parsed = _Reply.model_validate_json(extract_json(reply))
    if len(parsed.questions) < n:
        raise ValueError(f"Expected {n} questions, got {len(parsed.questions)}.")
    return parsed.questions[:n]


def generate_questions(
    llm: LLMClient,
    *,
    course: str,
    topic: str,
    difficulty: int,
    n: int = 3,
    context: str | None = None,
    avoid: list[str] | None = None,
) -> list[Question]:
    if difficulty not in DIFFICULTY_RUBRIC:
        raise ValueError(f"difficulty must be {MIN_DIFFICULTY}-{MAX_DIFFICULTY}, got {difficulty}")
    if not 1 <= n <= MAX_QUESTIONS:
        raise ValueError(f"n must be 1-{MAX_QUESTIONS}, got {n}")

    system = SYSTEM_PROMPT.format(schema=json.dumps(_Reply.model_json_schema()))
    parts = [
        f"Course: {course}",
        f"Topic: {topic}",
        f"Difficulty: {difficulty} of {MAX_DIFFICULTY} - {DIFFICULTY_RUBRIC[difficulty]}",
        f"Write {n} question(s).",
    ]
    if context:
        parts.append(f"Base the questions on this course material:\n<material>\n{context}\n</material>")
    if avoid:
        listed = "\n".join(f"- {a}" for a in avoid)
        parts.append(f"The student has already seen these questions; do not repeat them:\n{listed}")
    prompt = "\n\n".join(parts)

    contents = complete_validated(
        llm, system=system, prompt=prompt, parse=lambda reply: _parse(reply, n), error=QuizGenerationError
    )
    return [_shuffled(c, topic, difficulty) for c in contents]
