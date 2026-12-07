"""Export a study plan as an iCalendar (.ics) file, one calendar per course.

Import the file into a calendar created for the course (e.g. "Study: CS 4365") and it can
be shown or hidden with the calendar app's own on/off checkbox. Written by hand against
RFC 5545 (no extra runtime dependency): CRLF line endings, lines folded at 75 octets,
TEXT values escaped. Session times are floating local times, so they appear at the same
clock time in whatever time zone the calendar uses.
"""

from __future__ import annotations

import hashlib
from collections.abc import Mapping
from datetime import date, datetime, time, timedelta, timezone

from .planner import StudyPlan
from .syllabus import Course

DEFAULT_START = time(18, 0)
_PRODID = "-//ai-study-planner//study plan export//EN"


def _escape(text: str) -> str:
    """Escape a TEXT value (RFC 5545 section 3.3.11)."""
    return (text.replace("\\", r"\\").replace(";", r"\;").replace(",", r"\,")
            .replace("\r\n", r"\n").replace("\n", r"\n").replace("\r", r"\n"))


def _fold(line: str) -> str:
    """Split a content line into pieces of at most 75 octets without cutting a UTF-8
    character; continuation lines start with one space."""
    pieces, current, limit = [], "", 75
    for char in line:
        if len((current + char).encode()) > limit:
            pieces.append(current)
            current, limit = char, 74          # the leading space takes one octet
        else:
            current += char
    pieces.append(current)
    return "\r\n ".join(pieces)


def _uid(course: Course, kind: str, key: str) -> str:
    digest = hashlib.sha1(f"{course.title}|{kind}|{key}".encode()).hexdigest()[:20]
    return f"{digest}@ai-study-planner"


def _stamp(dt: datetime) -> str:
    return dt.strftime("%Y%m%dT%H%M%S")


def plan_to_ics(
    course: Course,
    plan: StudyPlan,
    start_times: Mapping[int, time] | None = None,
    *,
    default_start: time = DEFAULT_START,
) -> str:
    """Sessions become timed events starting at the weekday's preferred time
    (0 = Monday), stacked back to back on the same day; assessments become all-day events."""
    start_times = start_times or {}
    now = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    title = course.title.strip()
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", f"PRODID:{_PRODID}", "CALSCALE:GREGORIAN",
             "METHOD:PUBLISH", f"X-WR-CALNAME:{_escape('Study: ' + title)}"]

    next_free: dict[date, datetime] = {}
    per_day: dict[date, int] = {}
    for s in plan.sessions:
        begin = next_free.get(s.day) or datetime.combine(s.day, start_times.get(s.day.weekday(), default_start))
        end = begin + timedelta(hours=s.hours)
        if end.date() != s.day and end.time() != time(0, 0):
            raise ValueError(f"Sessions on {s.day} run past midnight; choose an earlier start time.")
        next_free[s.day] = end
        n = per_day[s.day] = per_day.get(s.day, 0) + 1
        lines += ["BEGIN:VEVENT", f"UID:{_uid(course, 'session', f'{s.day.isoformat()}#{n}')}",
                  f"DTSTAMP:{now}", f"DTSTART:{_stamp(begin)}", f"DTEND:{_stamp(end)}",
                  f"SUMMARY:{_escape(f'Study: {s.topic} ({title})')}",
                  f"DESCRIPTION:{_escape(f'{s.hours:g} h on {s.topic}. From the AI Study Planner.')}",
                  "TRANSP:OPAQUE", "END:VEVENT"]

    for n, a in enumerate(course.assessments):
        weight = f" ({a.weight:g}%)" if a.weight is not None else ""
        covers = f"Covers: {', '.join(a.topics)}." if a.topics else ""
        lines += ["BEGIN:VEVENT", f"UID:{_uid(course, 'assessment', f'{a.title}#{a.due.isoformat()}#{n}')}",
                  f"DTSTAMP:{now}", f"DTSTART;VALUE=DATE:{a.due.strftime('%Y%m%d')}",
                  f"DTEND;VALUE=DATE:{(a.due + timedelta(days=1)).strftime('%Y%m%d')}",
                  f"SUMMARY:{_escape(f'{a.title}{weight}: {title}')}",
                  f"DESCRIPTION:{_escape(covers)}", "TRANSP:TRANSPARENT", "END:VEVENT"]

    lines.append("END:VCALENDAR")
    return "".join(_fold(line) + "\r\n" for line in lines)
