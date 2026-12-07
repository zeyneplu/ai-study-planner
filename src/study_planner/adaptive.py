"""Adaptive quiz difficulty: pure functions over the student's answer history.

Difficulty per topic follows a 2-up/1-down staircase: start at level 2; two correct
answers in a row at the current level move up one; a wrong answer moves down one;
levels stay within 1-5. This rule settles where the student answers about 71% of
questions correctly (Levitt, 1971), hard enough to learn from, easy enough to keep going.

Nothing is stored besides the history itself, so state can always be rebuilt from it.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

MIN_LEVEL, MAX_LEVEL = 1, 5
START_LEVEL = 2
STREAK_TO_LEVEL_UP = 2
RECENT_WINDOW = 6


@dataclass(frozen=True)
class Answer:
    topic: str
    difficulty: int
    correct: bool

    def __post_init__(self) -> None:
        if not MIN_LEVEL <= self.difficulty <= MAX_LEVEL:
            raise ValueError(f"difficulty must be {MIN_LEVEL}-{MAX_LEVEL}, got {self.difficulty}")


@dataclass(frozen=True)
class TopicProgress:
    topic: str
    difficulty: int
    answered: int
    recent_accuracy: float | None  # share correct in the last RECENT_WINDOW answers


def _topic_answers(topic: str, history: Sequence[Answer]) -> list[Answer]:
    return [a for a in history if a.topic == topic]


def difficulty_for(topic: str, history: Sequence[Answer]) -> int:
    level, streak = START_LEVEL, 0
    for answer in _topic_answers(topic, history):
        if answer.correct:
            if answer.difficulty >= level:  # an easier question says nothing about moving up
                streak += 1
                if streak == STREAK_TO_LEVEL_UP:
                    level, streak = min(level + 1, MAX_LEVEL), 0
        else:
            streak = 0
            if answer.difficulty <= level:  # missing a harder question is no reason to move down
                level = max(level - 1, MIN_LEVEL)
    return level


def progress(topic: str, history: Sequence[Answer]) -> TopicProgress:
    mine = _topic_answers(topic, history)
    recent = mine[-RECENT_WINDOW:]
    accuracy = sum(a.correct for a in recent) / len(recent) if recent else None
    return TopicProgress(topic, difficulty_for(topic, history), len(mine), accuracy)


def next_topic(topics: Sequence[str], history: Sequence[Answer]) -> str:
    """Pick the topic to quiz next: unquizzed topics first (in the given order), then the
    weakest (lowest level, then lowest recent accuracy), then the least recently quizzed."""
    if not topics:
        raise ValueError("next_topic needs at least one topic")
    last_seen = {a.topic: i for i, a in enumerate(history)}
    for topic in topics:
        if topic not in last_seen:
            return topic

    def weakness(topic: str) -> tuple[int, float, int]:
        p = progress(topic, history)
        return (p.difficulty, p.recent_accuracy or 0.0, last_seen[topic])

    return min(topics, key=weakness)
