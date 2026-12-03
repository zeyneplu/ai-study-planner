"""Turn a Course and the student's weekly availability into dated study sessions.

Plain, deterministic code (no LLM), so a plan is reproducible and testable:

1. Slots: every day from `start` up to (not including) the end date gets the hours
   available on its weekday, cut into sessions of `session_hours` (the last one may be
   shorter). The end date is the last assessment's due date unless given.
2. Allocation: slots are shared between topics in proportion to topic weight
   (largest-remainder rounding; ties go to the earlier topic). If there are at least as
   many slots as topics, every topic gets at least one.
3. Order: topics are studied in order of their earliest assessment deadline, then
   teaching order, filling the slots chronologically.
4. Warnings: a topic whose sessions run into or past the due date of an assessment
   covering it, or a topic that got no time at all, is reported in `warnings`.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import date, timedelta

from .syllabus import Assessment, Course


@dataclass(frozen=True)
class Availability:
    start: date
    hours_by_weekday: Mapping[int, float]  # 0 = Monday ... 6 = Sunday
    session_hours: float = 1.0
    end: date | None = None  # exclusive; defaults to the last assessment's due date

    def __post_init__(self) -> None:
        if self.session_hours <= 0:
            raise ValueError("session_hours must be positive")
        for weekday, hours in self.hours_by_weekday.items():
            if weekday not in range(7):
                raise ValueError(f"weekday must be 0-6, got {weekday}")
            if hours < 0:
                raise ValueError(f"hours must not be negative, got {hours} for weekday {weekday}")


@dataclass(frozen=True)
class StudySession:
    day: date
    topic: str
    hours: float


@dataclass
class StudyPlan:
    sessions: list[StudySession]
    warnings: list[str] = field(default_factory=list)

    def hours_by_topic(self) -> dict[str, float]:
        totals: dict[str, float] = {}
        for s in self.sessions:
            totals[s.topic] = totals.get(s.topic, 0) + s.hours
        return totals


def _slots(avail: Availability, end: date) -> list[tuple[date, float]]:
    slots = []
    day = avail.start
    while day < end:
        remaining = avail.hours_by_weekday.get(day.weekday(), 0)
        while remaining > 1e-9:
            length = min(avail.session_hours, remaining)
            slots.append((day, length))
            remaining -= length
        day += timedelta(days=1)
    return slots


def _allocate(weights: list[float], n_slots: int) -> list[int]:
    total = sum(weights)
    quotas = [w * n_slots / total for w in weights]
    counts = [int(q) for q in quotas]
    by_remainder = sorted(range(len(weights)), key=lambda i: (-(quotas[i] - counts[i]), i))
    for i in by_remainder[: n_slots - sum(counts)]:
        counts[i] += 1
    if n_slots >= len(weights):
        for i in range(len(counts)):
            if counts[i] == 0:
                donor = max(range(len(counts)), key=lambda j: (counts[j], -j))
                counts[donor] -= 1
                counts[i] = 1
    return counts


def build_plan(course: Course, avail: Availability) -> StudyPlan:
    if avail.end is not None:
        end = avail.end
    elif course.assessments:
        end = max(a.due for a in course.assessments)
    else:
        raise ValueError("The course has no dated assessments; give an end date in Availability.")

    slots = _slots(avail, end)
    if not slots:
        raise ValueError(f"There is no study time between {avail.start} and {end}.")

    names = [t.name for t in course.topics]
    counts = _allocate([t.weight for t in course.topics], len(slots))

    first_due: dict[str, Assessment] = {}
    for a in sorted(course.assessments, key=lambda a: a.due):
        for name in a.topics:
            first_due.setdefault(name, a)

    order = sorted(range(len(names)), key=lambda i: (first_due[names[i]].due if names[i] in first_due else end, i))

    sessions: list[StudySession] = []
    warnings: list[str] = []
    cursor = 0
    for i in order:
        name = names[i]
        if counts[i] == 0:
            warnings.append(f"Topic {name!r} gets no study time: there are fewer sessions than topics.")
            continue
        mine = slots[cursor : cursor + counts[i]]
        cursor += counts[i]
        sessions.extend(StudySession(day=d, topic=name, hours=h) for d, h in mine)
        due = first_due.get(name)
        if due is not None and mine[-1][0] >= due.due:
            on_time = sum(1 for d, _ in mine if d < due.due)
            warnings.append(
                f"Topic {name!r} needs {len(mine)} session(s) but only {on_time} fit before "
                f"{due.title!r} on {due.due.isoformat()}."
            )
    sessions.sort(key=lambda s: s.day)  # stable: same-day sessions keep topic order
    return StudyPlan(sessions=sessions, warnings=warnings)
