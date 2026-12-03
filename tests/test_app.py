"""The Streamlit page, driven headlessly with streamlit.testing.v1.AppTest. No network:
mock mode uses no LLM, and live-mode tests replace app_logic.make_llm with MockLLM."""

import json
from datetime import date
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from study_planner import app_logic
from study_planner.llm import MockLLM
from test_syllabus import GOOD

APP = str(Path(__file__).parents[1] / "app.py")
SYLLABUS = (Path(__file__).parent / "fixtures" / "sample_syllabus.md").read_bytes()


def run_app():
    at = AppTest.from_file(APP, default_timeout=30)
    at.run()
    assert not at.exception, at.exception
    return at


@pytest.fixture
def mock_mode(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "")


@pytest.fixture
def live_mode(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test")


def texts(elements):
    return " | ".join(str(e.value) for e in elements)


def set_sample_availability(at):
    # Same inputs as the step-5 run that produced the early-exam warning.
    at.date_input(key="start").set_value(date(2027, 1, 18))
    for day in range(7):
        at.number_input(key=f"hours_{day}").set_value({0: 2.0, 2: 2.0, 5: 3.0}.get(day, 0.0))
    at.number_input(key="session_hours").set_value(1.5)
    at.run()


def test_mock_mode_is_announced_plainly(mock_mode):
    at = run_app()
    assert "Mock mode" in texts(at.warning)


def test_mock_mode_reads_uploads_but_does_not_pretend_to_parse_them(mock_mode):
    at = run_app()
    at.file_uploader(key="uploads").upload("syllabus.md", SYLLABUS, "text/markdown").run()
    assert "Week 9-11: Graphs" in texts(at.code)            # extracted text is shown
    assert not any(b.key == "parse" for b in at.button)    # no parse button without a key


def test_demo_course_shows_course_plan_and_early_exam_warning(mock_mode):
    at = run_app()
    at.button(key="demo").click().run()
    assert "built-in demo" in texts(at.info)
    set_sample_availability(at)
    assert not at.exception
    assert "CS 201" in texts(at.subheader) + texts(at.markdown)
    plan = at.dataframe[-1].value
    assert len(plan) == 100 and set(plan.columns) >= {"Date", "Topic", "Hours"}
    assert "Trees and BSTs" in texts(at.warning) and "Midterm" in texts(at.warning)


def test_start_after_last_assessment_shows_an_error_not_a_crash(mock_mode):
    at = run_app()
    at.button(key="demo").click().run()
    at.date_input(key="start").set_value(date(2027, 6, 1)).run()
    assert not at.exception
    assert "no study time" in texts(at.error)


def test_live_mode_parses_uploaded_syllabus(live_mode, monkeypatch):
    llm = MockLLM([json.dumps(GOOD)])
    monkeypatch.setattr(app_logic, "make_llm", lambda settings: llm)
    at = run_app()
    assert "Mock mode" not in texts(at.warning)
    at.file_uploader(key="uploads").upload("syllabus.md", SYLLABUS, "text/markdown").run()
    at.button(key="parse").click().run()
    assert not at.exception
    assert "Week 9-11: Graphs" in llm.calls[0]["prompt"]
    assert "CS 201" in texts(at.subheader) + texts(at.markdown)
    assert "built-in demo" not in texts(at.info)


def test_live_mode_shows_parse_failure_as_an_error(live_mode, monkeypatch):
    monkeypatch.setattr(app_logic, "make_llm", lambda settings: MockLLM(["junk", "junk"]))
    at = run_app()
    at.file_uploader(key="uploads").upload("syllabus.md", SYLLABUS, "text/markdown").run()
    at.button(key="parse").click().run()
    assert not at.exception
    assert "invalid" in texts(at.error).lower()


def test_unsupported_upload_is_reported(mock_mode):
    at = run_app()
    at.file_uploader(key="uploads").upload("slides.docx", b"x", "application/octet-stream").run()
    assert not at.exception
    assert ".docx" in texts(at.error)
