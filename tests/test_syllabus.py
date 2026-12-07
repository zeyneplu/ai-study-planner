"""Syllabus parsing: LLM text -> validated Course. Runs offline against MockLLM."""

import json
from datetime import date
from pathlib import Path

import pytest
from pydantic import ValidationError

from study_planner.llm import MockLLM
from study_planner.syllabus import Course, SyllabusParseError, parse_syllabus

SYLLABUS = (Path(__file__).parent / "fixtures" / "sample_syllabus.md").read_text()

# What a correct extraction of the fixture looks like, written by hand.
GOOD = {
    "title": "CS 201: Data Structures and Algorithms",
    "topics": [
        {"name": "Asymptotic analysis", "weight": 2},
        {"name": "Linked lists, stacks and queues", "weight": 2},
        {"name": "Trees and BSTs", "weight": 2},
        {"name": "Heaps", "weight": 2},
        {"name": "Graphs", "weight": 3},
        {"name": "Dynamic programming", "weight": 2},
    ],
    "assessments": [
        {"title": "Midterm exam", "kind": "exam", "due": "2027-03-10", "weight": 30,
         "topics": ["Asymptotic analysis", "Linked lists, stacks and queues", "Trees and BSTs"]},
        {"title": "Final exam", "kind": "exam", "due": "2027-05-14", "weight": 50,
         "topics": ["graphs", "Dynamic programming"]},
    ],
}


def test_parses_valid_json_into_course():
    course = parse_syllabus(SYLLABUS, MockLLM([json.dumps(GOOD)]))
    assert course.title == "CS 201: Data Structures and Algorithms"
    assert [t.name for t in course.topics][4] == "Graphs"
    assert course.topics[4].weight == 3
    final = course.assessments[1]
    assert final.kind == "exam"
    assert final.due == date(2027, 5, 14)


def test_accepts_json_inside_markdown_fence():
    reply = "Here is the course:\n```json\n" + json.dumps(GOOD) + "\n```"
    assert parse_syllabus(SYLLABUS, MockLLM([reply])).title.startswith("CS 201")


def test_prompt_contains_syllabus_text_and_asks_for_json():
    llm = MockLLM([json.dumps(GOOD)])
    parse_syllabus(SYLLABUS, llm)
    call = llm.calls[0]
    assert "Week 9-11: Graphs" in call["prompt"]
    assert "JSON" in call["system"] + call["prompt"]


def test_retries_once_with_the_validation_error():
    llm = MockLLM(["not json at all", json.dumps(GOOD)])
    course = parse_syllabus(SYLLABUS, llm)
    assert course.title.startswith("CS 201")
    assert len(llm.calls) == 2
    assert "not json at all" in llm.calls[1]["prompt"]  # model sees its bad reply...
    assert "error" in llm.calls[1]["prompt"].lower()   # ...and what was wrong with it


def test_gives_up_after_one_retry():
    llm = MockLLM(["nope", "{}"])
    with pytest.raises(SyllabusParseError):
        parse_syllabus(SYLLABUS, llm)
    assert len(llm.calls) == 2


def test_empty_syllabus_is_rejected_without_calling_the_llm():
    llm = MockLLM()
    with pytest.raises(ValueError):
        parse_syllabus("   \n", llm)
    assert llm.calls == []


# --- Course validation rules ------------------------------------------------------


def _course(**changes):
    data = json.loads(json.dumps(GOOD))
    data.update(changes)
    return Course.model_validate(data)


def test_assessment_topics_are_matched_case_insensitively_to_canonical_names():
    final = _course().assessments[1]
    assert final.topics == ["Graphs", "Dynamic programming"]


def test_assessment_with_unknown_topic_is_rejected():
    bad = json.loads(json.dumps(GOOD["assessments"]))
    bad[0]["topics"] = ["Quantum computing"]
    with pytest.raises(ValidationError, match="Quantum computing"):
        _course(assessments=bad)


def test_duplicate_topic_names_are_rejected():
    with pytest.raises(ValidationError, match="[Dd]uplicate"):
        _course(topics=[{"name": "Graphs"}, {"name": "graphs"}])


def test_course_needs_at_least_one_topic():
    with pytest.raises(ValidationError):
        _course(topics=[], assessments=[])


def test_topic_weight_must_be_positive():
    with pytest.raises(ValidationError):
        _course(topics=[{"name": "Graphs", "weight": 0}], assessments=[])


def test_topic_weight_defaults_to_one():
    assert _course(topics=[{"name": "Graphs"}], assessments=[]).topics[0].weight == 1


def test_unknown_assessment_kind_is_rejected():
    bad = json.loads(json.dumps(GOOD["assessments"]))
    bad[0]["kind"] = "party"
    with pytest.raises(ValidationError):
        _course(assessments=bad)


# --- reference textbook and readings ----------------------------------------------

BOOK = "Artificial Intelligence: A Modern Approach, 3rd edition"


def test_topics_can_carry_readings_and_default_to_none():
    c = _course(topics=[{"name": "Graphs", "readings": ["Ch. 3.1-3.4"]}, {"name": "Heaps"}], assessments=[])
    assert c.topics[0].readings == ["Ch. 3.1-3.4"] and c.topics[1].readings == []


def test_reference_textbook_is_named_in_the_prompt_with_a_request_for_readings():
    llm = MockLLM([json.dumps(GOOD)])
    parse_syllabus(SYLLABUS, llm, reference=BOOK)
    prompt = llm.calls[0]["prompt"]
    assert BOOK in prompt and "readings" in prompt


def test_without_a_reference_the_model_is_told_to_leave_readings_empty():
    llm = MockLLM([json.dumps(GOOD)])
    parse_syllabus(SYLLABUS, llm)
    assert BOOK not in llm.calls[0]["prompt"]
    assert "readings" in llm.calls[0]["prompt"] and "empty" in llm.calls[0]["prompt"]


def test_blank_reference_counts_as_no_reference():
    a, b = MockLLM([json.dumps(GOOD)]), MockLLM([json.dumps(GOOD)])
    parse_syllabus(SYLLABUS, a, reference="   ")
    parse_syllabus(SYLLABUS, b)
    assert a.calls[0]["prompt"] == b.calls[0]["prompt"]


# --- review fix: input size guard ---------------------------------------------------


def test_oversized_input_is_refused_before_any_model_call():
    from study_planner.syllabus import MAX_INPUT_CHARS

    llm = MockLLM([json.dumps(GOOD)])
    with pytest.raises(ValueError, match="too long"):
        parse_syllabus("x" * (MAX_INPUT_CHARS + 1), llm)
    assert llm.calls == []


def test_input_at_the_limit_is_accepted():
    from study_planner.syllabus import MAX_INPUT_CHARS

    llm = MockLLM([json.dumps(GOOD)])
    parse_syllabus("x" * MAX_INPUT_CHARS, llm)
    assert len(llm.calls) == 1
