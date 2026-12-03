"""Saving/loading progress as JSON, and exporting the plan as Markdown."""

import json
from datetime import date

import pytest

from study_planner.adaptive import Answer
from study_planner.demo import demo_course
from study_planner.persistence import (
    ProgressFileError, dump_progress, load_progress, plan_to_markdown,
)
from study_planner.planner import StudyPlan, StudySession
from study_planner.syllabus import Course

HISTORY = [Answer("Graphs", 2, True), Answer("Heaps", 2, False)]
SEEN = {"What is BFS?", "Where is the minimum?"}


def saved(**changes):
    data = json.loads(dump_progress(demo_course(), HISTORY, SEEN, source="demo"))
    data.update(changes)
    return json.dumps(data)


# --- progress file ----------------------------------------------------------------


def test_round_trip_restores_course_history_seen_and_source():
    p = load_progress(dump_progress(demo_course(), HISTORY, SEEN, source="demo"))
    assert p.course == demo_course()
    assert p.history == HISTORY
    assert p.seen == SEEN
    assert p.source == "demo"


def test_file_is_marked_with_format_and_version():
    data = json.loads(saved())
    assert (data["format"], data["version"]) == ("study-planner-progress", 1)


def test_not_json_is_rejected():
    with pytest.raises(ProgressFileError, match="JSON"):
        load_progress("this is not json")


def test_other_json_is_rejected():
    with pytest.raises(ProgressFileError, match="not a study planner progress file"):
        load_progress(saved(format="something-else"))


def test_newer_version_is_rejected_with_a_clear_message():
    with pytest.raises(ProgressFileError, match="version 2"):
        load_progress(saved(version=2))


def test_answer_for_a_topic_outside_the_course_is_rejected():
    data = json.loads(saved())
    data["history"].append({"topic": "Quantum computing", "difficulty": 2, "correct": True})
    with pytest.raises(ProgressFileError, match="Quantum computing"):
        load_progress(json.dumps(data))


def test_out_of_range_difficulty_is_rejected():
    data = json.loads(saved())
    data["history"][0]["difficulty"] = 9
    with pytest.raises(ProgressFileError):
        load_progress(json.dumps(data))


def test_invalid_course_is_rejected():
    data = json.loads(saved())
    data["course"]["topics"] = []
    with pytest.raises(ProgressFileError):
        load_progress(json.dumps(data))


# --- Markdown export ----------------------------------------------------------------

COURSE = Course.model_validate({
    "title": "CS 201", "topics": [{"name": "Graphs"}, {"name": "Sets | maps"}],
    "assessments": [{"title": "Final", "kind": "exam", "due": "2027-02-24", "topics": ["Graphs"]}],
})
PLAN = StudyPlan(
    sessions=[StudySession(date(2027, 2, 1), "Graphs", 1.5), StudySession(date(2027, 2, 3), "Sets | maps", 1.0)],
    warnings=["Topic 'Graphs' needs 3 session(s) but only 2 fit before 'Final' on 2027-02-24."],
)


def test_markdown_has_title_totals_and_one_row_per_session():
    md = plan_to_markdown(COURSE, PLAN)
    assert md.startswith("# Study plan: CS 201")
    assert "2 sessions, 2.5 hours, 2027-02-01 to 2027-02-03" in md
    assert "| 2027-02-01 | Mon | Graphs | 1.5 |" in md


def test_markdown_lists_warnings_and_assessments():
    md = plan_to_markdown(COURSE, PLAN)
    assert "## Warnings" in md and PLAN.warnings[0] in md
    assert "2027-02-24" in md and "Final" in md


def test_markdown_omits_the_warnings_section_when_there_are_none():
    md = plan_to_markdown(COURSE, StudyPlan(sessions=PLAN.sessions, warnings=[]))
    assert "## Warnings" not in md


def test_pipes_in_topic_names_do_not_break_the_table():
    assert "| 2027-02-03 | Wed | Sets \\| maps | 1 |" in plan_to_markdown(COURSE, PLAN)
