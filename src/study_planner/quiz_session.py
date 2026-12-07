"""An adaptive quiz session: which question to ask next, and what happens on an answer.

Plain Python (no Streamlit) so the flow is unit-tested. Questions come from a source:
`DemoQuestionSource` (hand-written bank, mock mode) or `LLMQuestionSource` (live mode).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol

from .adaptive import Answer, difficulty_for, next_topic, progress
from .llm import LLMClient
from .quiz import Question, generate_questions


class QuestionSource(Protocol):
    def get(self, topic: str, difficulty: int, seen: set[str], *, nearest: bool = False) -> Question | None:
        """An unseen question on `topic` at `difficulty`; with `nearest`, another level
        may be returned when that one has none. None when nothing is available."""
        ...


@dataclass(frozen=True)
class Feedback:
    correct: bool
    correct_option: str
    explanation: str


class QuizSession:
    def __init__(
        self,
        topics: Sequence[str],
        source: QuestionSource,
        *,
        history: Sequence[Answer] = (),
        seen: set[str] | None = None,
    ):
        self.topics = list(topics)
        self.source = source
        self.history: list[Answer] = list(history)
        self.current: Question | None = None
        self.seen: set[str] = set(seen or ())

    def next_question(self) -> Question | None:
        """Choose topic and level adaptively and fetch a question; None if none are left.

        Topics are tried in adaptive order for a question at their own level first; a
        question from another level is used only when no topic has one at the right level.
        """
        for nearest in (False, True):
            candidates = list(self.topics)
            while candidates:
                topic = next_topic(candidates, self.history)
                level = difficulty_for(topic, self.history)
                question = self.source.get(topic, level, set(self.seen), nearest=nearest)
                if question is not None:
                    self.current = question
                    self.seen.add(question.prompt)
                    return question
                candidates.remove(topic)
        self.current = None
        return None

    def answer(self, choice: int) -> Feedback:
        q = self.current
        if q is None:
            raise ValueError("There is no question to answer.")
        correct = choice == q.answer_index
        self.history.append(Answer(topic=q.topic, difficulty=q.difficulty, correct=correct))
        self.current = None
        return Feedback(correct, q.options[q.answer_index], q.explanation)

    def progress_rows(self) -> list[dict]:
        rows = []
        for topic in self.topics:
            p = progress(topic, self.history)
            accuracy = "-" if p.recent_accuracy is None else f"{round(p.recent_accuracy * 100)}%"
            rows.append({"Topic": topic, "Level": p.difficulty, "Answered": p.answered, "Recent accuracy": accuracy})
        return rows


class DemoQuestionSource:
    """Serves unseen questions from a fixed bank at the requested level; with `nearest`,
    falls back to the closest other level (ties go to the easier one)."""

    def __init__(self, questions: Sequence[Question]):
        self.questions = list(questions)

    def get(self, topic: str, difficulty: int, seen: set[str], *, nearest: bool = False) -> Question | None:
        pool = [q for q in self.questions if q.topic == topic and q.prompt not in seen]
        if not nearest:
            pool = [q for q in pool if q.difficulty == difficulty]
        if not pool:
            return None
        return min(pool, key=lambda q: (abs(q.difficulty - difficulty), q.difficulty))


class LLMQuestionSource:
    """Generates questions with the LLM, a small batch per topic and level at a time."""

    def __init__(self, llm: LLMClient, *, course: str, context: str | None = None, batch: int = 3):
        self.llm, self.course, self.context, self.batch = llm, course, context, batch
        self._buffer: dict[tuple[str, int], list[Question]] = {}

    def get(self, topic: str, difficulty: int, seen: set[str], *, nearest: bool = False) -> Question | None:
        key = (topic, difficulty)  # always generated at the exact level, so `nearest` changes nothing
        buffered = [q for q in self._buffer.get(key, []) if q.prompt not in seen]
        if not buffered:
            generated = generate_questions(
                self.llm, course=self.course, topic=topic, difficulty=difficulty,
                n=self.batch, context=self.context, avoid=sorted(seen),
            )
            # The model is asked not to repeat questions, but that is not guaranteed.
            buffered = [q for q in generated if q.prompt not in seen]
            if not buffered:
                return None
        self._buffer[key] = buffered[1:]
        return buffered[0]
