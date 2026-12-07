"""Turn a Course and the student's weekly availability into dated study sessions.

Plain, deterministic code (no LLM), so a plan is reproducible and testable:

1. Slots: every day from `start` up to (not including) the end date gets the hours
   available on its weekday, cut into sessions of `session_hours` (the last one may be
   shorter). The end date is the last assessment's due date unless given.
2. Allocation: slots are shared between topics in proportion to topic weight
   (largest-remainder rounding; ties go to the earlier topic). If there are at least as
   many slots as topics, every topic gets at least one.
3. Deadlines: topics are grouped by their first assessment still ahead and handled in
   deadline order. A group gets its share by weight, unless fewer slots exist before
   its assessment: then it gets all of those (split by weight within the group) and
   later topics share what is left. No topic is scheduled on or after its assessment.
4. Warnings: a topic that gets under 75 % of its share by weight before its assessment,
   or no time at all, is reported in `warnings`.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import date, timedelta

from .syllabus import Assessment, Course

SHORTFALL_WARNING = 0.75  # warn when a topic gets less than this share of its weight-based time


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
    weights = [t.weight for t in course.topics]
    fair = _allocate(weights, len(slots))  # each topic's share by weight over the whole period

    # A topic's deadline is its first assessment still ahead; topics without one run to the end.
    upcoming = sorted((a for a in course.assessments if a.due > avail.start), key=lambda a: a.due)
    first_due: dict[str, Assessment] = {}
    for a in upcoming:
        for name in a.topics:
            first_due.setdefault(name, a)
    groups: dict[date, list[int]] = {}
    for i, name in enumerate(names):
        deadline = min(first_due[name].due, end) if name in first_due else end
        groups.setdefault(deadline, []).append(i)

    sessions: list[StudySession] = []
    warnings: list[str] = []
    cursor = 0
    unplaced = list(range(len(names)))
    for deadline in sorted(groups):
        group = groups[deadline]
        rest = _allocate([weights[i] for i in unplaced], len(slots) - cursor)
        wanted = [rest[unplaced.index(i)] for i in group]
        before_deadline = sum(1 for day, _ in slots[cursor:] if day < deadline)
        capped = sum(wanted) > before_deadline
        counts = _allocate([weights[i] for i in group], before_deadline) if capped else wanted
        for i, count in zip(group, counts):
            name, due = names[i], first_due.get(names[i])
            mine = slots[cursor : cursor + count]
            cursor += count
            sessions.extend(StudySession(day=d, topic=name, hours=h) for d, h in mine)
            if count == 0 and capped and due is not None:
                warnings.append(f"Topic {name!r} gets no study time before {due.title!r} on {due.due.isoformat()}.")
            elif count == 0:
                warnings.append(f"Topic {name!r} gets no study time: there are fewer sessions than topics.")
            elif capped and due is not None and count < SHORTFALL_WARNING * fair[i]:
                warnings.append(
                    f"Topic {name!r} gets {count} session(s) before {due.title!r} on "
                    f"{due.due.isoformat()}; its share by weight would be {fair[i]}."
                )
        unplaced = [i for i in unplaced if i not in group]
    return StudyPlan(sessions=sessions, warnings=warnings)
