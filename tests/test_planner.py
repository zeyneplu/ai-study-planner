"""Study plan generation. Expected values are worked out by hand in comments."""

from datetime import date

import pytest

from study_planner.planner import Availability, StudyPlan, build_plan
from study_planner.syllabus import Course

MON, TUE, WED = 0, 1, 2


def course(midterm_due="2027-02-10"):
    return Course.model_validate({
        "title": "Test course",
        "topics": [{"name": "A", "weight": 1}, {"name": "B", "weight": 1}, {"name": "C", "weight": 2}],
        "assessments": [
            {"title": "Midterm", "kind": "exam", "due": midterm_due, "topics": ["A"]},
            {"title": "Final", "kind": "exam", "due": "2027-02-24", "topics": ["B", "C"]},
        ],
    })


# Mon 2h + Wed 2h from Mon 2027-02-01 up to (not including) the final on Wed 2027-02-24:
# study days 02-01, 02-03, 02-08, 02-10, 02-15, 02-17, 02-22 -> 7 days x 2 = 14 one-hour slots.
# Weights 1:1:2 of 14 -> 3.5, 3.5, 7 -> largest remainder, ties by teaching order -> A4, B3, C7.
AVAIL = Availability(start=date(2027, 2, 1), hours_by_weekday={MON: 2, WED: 2}, session_hours=1)


def by_topic(plan: StudyPlan, name: str) -> list[date]:
    return [s.day for s in plan.sessions if s.topic == name]


def test_sessions_fall_only_on_available_days_before_the_last_assessment():
    days = sorted({s.day for s in build_plan(course(), AVAIL).sessions})
    assert days == [date(2027, 2, d) for d in (1, 3, 8, 10, 15, 17, 22)]


def test_hours_are_split_by_topic_weight():
    assert build_plan(course(), AVAIL).hours_by_topic() == {"A": 4, "B": 3, "C": 7}


def test_topics_are_studied_in_order_of_their_earliest_deadline():
    plan = build_plan(course(), AVAIL)
    assert by_topic(plan, "A") == [date(2027, 2, 1)] * 2 + [date(2027, 2, 3)] * 2
    assert by_topic(plan, "B") == [date(2027, 2, 8)] * 2 + [date(2027, 2, 10)]
    assert by_topic(plan, "C")[0] == date(2027, 2, 10)
    assert plan.warnings == []


def test_warns_when_a_topic_cannot_be_finished_before_its_assessment():
    # Midterm on Tue 02-02: only Mon 02-01 (2 slots) comes before it, but A needs 4.
    plan = build_plan(course(midterm_due="2027-02-02"), AVAIL)
    assert len(plan.warnings) == 1
    assert "A" in plan.warnings[0] and "Midterm" in plan.warnings[0]


def test_daily_hours_are_cut_into_sessions_with_a_shorter_last_one():
    avail = Availability(start=date(2027, 2, 1), hours_by_weekday={MON: 2.5}, session_hours=1)
    first_day = [s.hours for s in build_plan(course(), avail).sessions if s.day == date(2027, 2, 1)]
    assert first_day == [1, 1, 0.5]


def test_every_topic_gets_a_session_when_there_are_enough_slots():
    # Only Mon 02-22 comes before the final: 3 slots. Weights 1:1:20 would round A and B
    # down to zero (quotas 0.14, 0.14, 2.73 -> C gets all 3) without the minimum-one rule.
    heavy = course().model_copy(deep=True)
    heavy.topics[2].weight = 20
    avail = Availability(start=date(2027, 2, 22), hours_by_weekday={MON: 3}, session_hours=1)
    assert build_plan(heavy, avail).hours_by_topic() == {"A": 1, "B": 1, "C": 1}


def test_warns_about_topics_left_out_when_slots_are_fewer_than_topics():
    avail = Availability(start=date(2027, 2, 22), hours_by_weekday={MON: 2}, session_hours=1)
    plan = build_plan(course(), avail)
    assert sum(plan.hours_by_topic().values()) == 2
    assert any("no study time" in w for w in plan.warnings)


def test_explicit_end_date_overrides_the_last_assessment():
    avail = Availability(start=date(2027, 2, 1), end=date(2027, 2, 8), hours_by_weekday={MON: 2, WED: 2})
    assert max(s.day for s in build_plan(course(), avail).sessions) == date(2027, 2, 3)


def test_no_available_time_is_an_error():
    with pytest.raises(ValueError, match="no study time"):
        build_plan(course(), Availability(start=date(2027, 2, 1), hours_by_weekday={TUE: 0}))


def test_course_without_assessments_needs_an_end_date():
    no_exams = course().model_copy(update={"assessments": []})
    with pytest.raises(ValueError, match="end"):
        build_plan(no_exams, Availability(start=date(2027, 2, 1), hours_by_weekday={MON: 2}))


def test_time_before_an_early_exam_goes_to_its_topics_first():
    # Midterm on 02-10 covers C (taught last, weight 2). By weight C's share is 7 of 14
    # slots, but only 6 slots come before 02-10 (02-01, 02-03, 02-08, two each). C gets
    # all 6 (86 % of its share, so no warning); A and B split the other 8 evenly.
    swapped = Course.model_validate({
        "title": "Swapped",
        "topics": [{"name": "A", "weight": 1}, {"name": "B", "weight": 1}, {"name": "C", "weight": 2}],
        "assessments": [
            {"title": "Midterm", "kind": "exam", "due": "2027-02-10", "topics": ["C"]},
            {"title": "Final", "kind": "exam", "due": "2027-02-24", "topics": ["A", "B"]},
        ],
    })
    plan = build_plan(swapped, AVAIL)
    assert by_topic(plan, "C") == [date(2027, 2, d) for d in (1, 1, 3, 3, 8, 8)]
    assert plan.hours_by_topic() == {"A": 4, "B": 4, "C": 6}
    assert by_topic(plan, "A")[0] == date(2027, 2, 10)
    assert plan.warnings == []


def test_short_time_before_an_exam_is_split_by_weight_and_warned_about():
    # Midterm on 02-10 covers A (weight 1) and B (weight 3); C (weight 1) is on the final.
    # Shares by weight of 14 slots: 2.8, 8.4, 2.8 -> A3, B8, C3. Only 6 slots precede the
    # midterm: split 1:3 -> 1.5, 4.5 -> A2, B4. Both are under 75 % of their share
    # (2 < 2.25, 4 < 6), so both are warned about. C gets the remaining 8.
    course_ = Course.model_validate({
        "title": "Tight",
        "topics": [{"name": "A", "weight": 1}, {"name": "B", "weight": 3}, {"name": "C", "weight": 1}],
        "assessments": [
            {"title": "Midterm", "kind": "exam", "due": "2027-02-10", "topics": ["A", "B"]},
            {"title": "Final", "kind": "exam", "due": "2027-02-24", "topics": ["C"]},
        ],
    })
    plan = build_plan(course_, AVAIL)
    assert plan.hours_by_topic() == {"A": 2, "B": 4, "C": 8}
    assert max(by_topic(plan, "A") + by_topic(plan, "B")) == date(2027, 2, 8)
    assert len(plan.warnings) == 2
    assert all("Midterm" in w for w in plan.warnings)


def test_no_session_for_a_topic_falls_on_or_after_its_assessment():
    plan = build_plan(course(midterm_due="2027-02-02"), AVAIL)
    assert max(by_topic(plan, "A")) < date(2027, 2, 2)


def test_demo_course_plan_has_no_early_exam_warning():
    from study_planner.demo import demo_course

    avail = Availability(start=date(2027, 1, 18), hours_by_weekday={MON: 2, WED: 2, 5: 3}, session_hours=1.5)
    plan = build_plan(demo_course(), avail)
    assert plan.warnings == []
    midterm_topics = {"Asymptotic analysis", "Linked lists, stacks and queues", "Trees and BSTs"}
    assert max(s.day for s in plan.sessions if s.topic in midterm_topics) < date(2027, 3, 10)
