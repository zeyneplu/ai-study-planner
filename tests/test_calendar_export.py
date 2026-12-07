"""Calendar (.ics) export, checked with the independent `icalendar` parser."""

from datetime import date, datetime, time

import icalendar
import pytest

from study_planner.calendar_export import plan_to_ics
from study_planner.planner import StudyPlan, StudySession
from study_planner.syllabus import Course

COURSE = Course.model_validate({
    "title": "CS 4365: AI, search; logic",
    "topics": [{"name": "Search, uninformed"}, {"name": "Logic"}],
    "assessments": [{"title": "Midterm 1", "kind": "exam", "due": "2027-03-10", "weight": 16, "topics": ["Logic"]}],
})
PLAN = StudyPlan(sessions=[
    StudySession(date(2027, 2, 1), "Search, uninformed", 1.5),   # Monday
    StudySession(date(2027, 2, 1), "Search, uninformed", 0.5),
    StudySession(date(2027, 2, 6), "Logic", 1.0),                # Saturday
])
START = {0: time(18, 0), 5: time(10, 30)}


def parse(text):
    return icalendar.Calendar.from_ical(text)


def calendar_name(cal):
    # X- properties default to TEXT (RFC 5545, 3.8.8.2), but the parser leaves them
    # escaped, so decode the value as TEXT here.
    raw, out, i = str(cal["X-WR-CALNAME"]), [], 0
    while i < len(raw):
        if raw[i] == "\\" and i + 1 < len(raw):
            out.append({"n": "\n", "N": "\n"}.get(raw[i + 1], raw[i + 1])); i += 2
        else:
            out.append(raw[i]); i += 1
    return "".join(out)


def events(cal):
    return [c for c in cal.walk() if c.name == "VEVENT"]


def test_file_parses_and_names_the_calendar_after_the_course():
    cal = parse(plan_to_ics(COURSE, PLAN, START))
    assert str(cal["VERSION"]) == "2.0" and "PRODID" in cal
    assert calendar_name(cal) == "Study: CS 4365: AI, search; logic"


def test_one_event_per_session_and_one_all_day_event_per_assessment():
    evs = events(parse(plan_to_ics(COURSE, PLAN, START)))
    assert len(evs) == 4
    exam = [e for e in evs if "Midterm 1" in str(e["SUMMARY"])]
    assert len(exam) == 1 and exam[0].decoded("DTSTART") == date(2027, 3, 10)   # all-day: a date, not a datetime


def test_sessions_start_at_the_preferred_time_and_same_day_sessions_follow_each_other():
    evs = events(parse(plan_to_ics(COURSE, PLAN, START)))
    timed = sorted((e.decoded("DTSTART"), e.decoded("DTEND")) for e in evs if isinstance(e.decoded("DTSTART"), datetime))
    assert timed == [
        (datetime(2027, 2, 1, 18, 0), datetime(2027, 2, 1, 19, 30)),
        (datetime(2027, 2, 1, 19, 30), datetime(2027, 2, 1, 20, 0)),
        (datetime(2027, 2, 6, 10, 30), datetime(2027, 2, 6, 11, 30)),
    ]


def test_times_are_local_floating_times_without_a_time_zone():
    # Floating times appear at the same clock time in whatever zone the calendar uses.
    evs = events(parse(plan_to_ics(COURSE, PLAN, START)))
    assert all(e.decoded("DTSTART").tzinfo is None for e in evs if isinstance(e.decoded("DTSTART"), datetime))


def test_a_weekday_without_a_start_time_uses_the_default():
    plan = StudyPlan(sessions=[StudySession(date(2027, 2, 3), "Logic", 1.0)])   # Wednesday, not in START
    (ev,) = [e for e in events(parse(plan_to_ics(COURSE, plan, START))) if "Logic" in str(e["SUMMARY"])]
    assert ev.decoded("DTSTART") == datetime(2027, 2, 3, 18, 0)


def test_summary_round_trips_commas_and_semicolons():
    evs = events(parse(plan_to_ics(COURSE, PLAN, START)))
    assert any(str(e["SUMMARY"]) == "Study: Search, uninformed (CS 4365: AI, search; logic)" for e in evs)


def test_lines_end_with_crlf_and_are_at_most_75_octets():
    text = plan_to_ics(COURSE, PLAN, START)
    assert text.endswith("\r\n") and "\n" not in text.replace("\r\n", "")
    assert max(len(line.encode()) for line in text.split("\r\n")) <= 75


def test_long_non_ascii_text_is_folded_without_splitting_a_character():
    course = COURSE.model_copy(update={"title": "Ünïcødé " * 20})
    text = plan_to_ics(course, PLAN, START)
    assert max(len(line.encode()) for line in text.split("\r\n")) <= 75
    assert calendar_name(parse(text)) == "Study: " + ("Ünïcødé " * 20).strip()


def test_event_ids_are_unique_and_stable_between_exports():
    first = [str(e["UID"]) for e in events(parse(plan_to_ics(COURSE, PLAN, START)))]
    again = [str(e["UID"]) for e in events(parse(plan_to_ics(COURSE, PLAN, START)))]
    assert len(set(first)) == len(first) and first == again


def test_event_ids_differ_between_courses():
    other = COURSE.model_copy(update={"title": "MATH 2418"})
    a = {str(e["UID"]) for e in events(parse(plan_to_ics(COURSE, PLAN, START)))}
    b = {str(e["UID"]) for e in events(parse(plan_to_ics(other, PLAN, START)))}
    assert not a & b


def test_sessions_running_past_midnight_are_rejected():
    plan = StudyPlan(sessions=[StudySession(date(2027, 2, 1), "Logic", 7.0)])
    with pytest.raises(ValueError, match="midnight"):
        plan_to_ics(COURSE, plan, {0: time(20, 0)})


def test_text_values_escape_commas_semicolons_backslashes_and_newlines():
    # RFC 5545 3.3.11: required in TEXT values; some clients split on unescaped commas.
    course = COURSE.model_copy(update={"title": "A,B;C\\D"})
    plan = StudyPlan(sessions=[StudySession(date(2027, 2, 1), "Line one\nline two", 1.0)])
    lines = plan_to_ics(course, plan, START).replace("\r\n ", "").split("\r\n")
    assert r"SUMMARY:Study: Line one\nline two (A\,B\;C\\D)" in lines


def test_assessments_with_the_same_title_and_date_get_different_ids():
    course = Course.model_validate({"title": "C", "topics": [{"name": "Logic"}], "assessments": [
        {"title": "Quiz", "kind": "quiz", "due": "2027-03-02"}, {"title": "Quiz", "kind": "quiz", "due": "2027-03-02"}]})
    uids = [str(e["UID"]) for e in events(parse(plan_to_ics(course, StudyPlan(sessions=[]), START)))]
    assert len(uids) == 2 and len(set(uids)) == 2


def test_a_lone_carriage_return_cannot_break_a_line():
    course = COURSE.model_copy(update={"title": "A\rB"})
    text = plan_to_ics(course, PLAN, START)
    assert "\r" not in text.replace("\r\n", "")
